"""Spec-driven renderer for the Vietnamese history map series.

python3 engine.py short specs/001.json out.mp4      -> 9:16 Short (hook + beats + next), with music
python3 engine.py long  specs/001.json seg.mp4      -> 16:9 long-form segment (beats only, silent)
python3 engine.py test  specs/001.json short 3 9.5  -> contact sheet test.jpg of frames at those times
See SPEC.md for the spec format.
"""
import json, math, os, sys, subprocess, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops, ImageEnhance
import maps, icons

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
COLORS = {"gold": (240, 178, 60), "red": (214, 84, 52), "blue": (80, 150, 220), "green": (90, 170, 100),
          "purple": (150, 100, 190), "teal": (60, 170, 170), "gray": (150, 150, 150), "orange": (235, 130, 50)}
GOLD = (246, 196, 72)
SEA_BLUE = (110, 200, 235)
RED = (214, 70, 52)
V2COL = {"gold": (250, 98, 60), "red": (230, 60, 50), "purple": (232, 234, 240), "teal": (150, 220, 205), "gray": (225, 225, 225)}
PIN_COLORS = {"red": ((150, 40, 30), (196, 60, 40)), "dark": ((20, 22, 26), (120, 160, 120)), "blue": ((16, 48, 70), (80, 150, 220)),
              "gold": ((84, 54, 14), (240, 178, 60)), "green": ((30, 70, 40), (90, 170, 100))}

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def easeo(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def lerp(a, b, t): return a + (b - a) * t
def win(t, a, b, f=0.35):
    return max(0.0, min(ease((t - a) / f), ease((b - t) / f)))
def col(c):
    if isinstance(c, str): return COLORS.get(c, COLORS["gold"])
    return tuple(c)

class Fonts:
    def __init__(self, k):
        F = lambda n, s: ImageFont.truetype(os.path.join(HERE, "fonts", n), int(s * k))
        self.cap = F("BeVietnamPro-Bold.ttf", 54)
        self.hook = F("BeVietnamPro-Bold.ttf", 76)
        self.small = F("BeVietnamPro-SemiBold.ttf", 34)
        self.lab = F("BeVietnamPro-Bold.ttf", 38)
        self.terr = F("BeVietnamPro-Bold.ttf", 50)
        self.riv = F("BeVietnamPro-SemiBold.ttf", 30)
        self.chip = F("BeVietnamPro-Bold.ttf", 34)
        self.cap2 = F("BeVietnamPro-ExtraBold.ttf", 56)
        self.hook2 = F("BeVietnamPro-Black.ttf", 84)
        self.big2 = F("BeVietnamPro-Black.ttf", 140)
        self.terr2 = F("BeVietnamPro-ExtraBold.ttf", 44)
        self.chip2 = F("BeVietnamPro-ExtraBold.ttf", 32)
        self.tag2 = F("BeVietnamPro-Bold.ttf", 30)
        self.big = ImageFont.truetype(os.path.join(HERE, "fonts", "Playfair.ttf"), int(130 * k))
        try: self.big.set_variation_by_axes([800])
        except Exception: pass

class Episode:
    def __init__(self, spec, fmt):
        self.spec, self.fmt = spec, fmt
        if fmt == "short":
            self.W, self.H, self.k = 1080, 1920, 1.0
        else:
            self.W, self.H, self.k = 1920, 1080, 0.85
        self.f = Fonts(self.k)
        self.cam = maps.Camera(self.W, self.H)
        self.v2 = spec.get("style") == "v2"
        if self.v2:
            for kk in list(self.cam.tex):
                t_ = self.cam.tex[kk]
                t_ = ImageEnhance.Color(t_).enhance(1.2)
                t_ = ImageEnhance.Contrast(t_).enhance(1.08)
                self.cam.tex[kk] = ImageEnhance.Brightness(t_).enhance(1.06)
        self.riv = maps.rivers()
        self.riv_len = {k: sum(np.hypot(*np.diff(np.array(l), axis=0).T).sum() for l in v if len(l) > 1) for k, v in self.riv.items()}
        self._icons = {}
        self._vig = None
        self.build_timeline()

    # ---------- timeline ----------
    def build_timeline(self):
        sp = self.spec
        segs = []
        t = 0.0
        if self.fmt == "short" and sp.get("hook"):
            h = sp["hook"]
            segs.append(dict(kind="hook", t0=0.0, t1=h.get("dur", 4.5), cam=h.get("cam", sp["beats"][0]["cam"]), cam_from=h.get("cam_from"), cap=h["text"], do=h.get("do", [])))
            t = segs[-1]["t1"]
        for b in sp["beats"]:
            segs.append(dict(kind="beat", t0=t, t1=t + b["dur"], cam=b["cam"], cap=b.get("cap", ""), do=b.get("do", []), move=b.get("move")))
            t = segs[-1]["t1"]
        if self.fmt == "short" and sp.get("next"):
            n = sp["next"]
            segs.append(dict(kind="next", t0=t, t1=t + n.get("dur", 4.0), cam=n.get("cam", segs[-1]["cam"]), cap=n.get("text", ""), outro=n.get("outro"), do=[]))
            t = segs[-1]["t1"]
        self.segs, self.dur = segs, t
        # camera keys
        keys = []
        first = segs[0]
        start = first.get("cam_from") or (sp.get("start_cam") if self.fmt == "long" else None) or first["cam"]
        keys.append((0.0, start))
        for s in segs:
            if s["kind"] == "hook":
                keys.append((s["t1"], s["cam"]))
            elif s["kind"] == "next":
                c = s["cam"]
                keys.append((s["t0"], keys[-1][1]))
                keys.append((s["t1"], [c[0], c[1], c[2] * 1.15]))
            else:
                mv = s.get("move") or min(1.8, (s["t1"] - s["t0"]) * 0.55)
                keys.append((s["t0"], keys[-1][1]))
                keys.append((s["t0"] + mv, s["cam"]))
        if self.fmt == "long":
            keys = [(t, [c[0], c[1], c[2] * 1.25]) for t, c in keys]
        self.keys = keys
        # actions
        acts = []
        nseg = len(segs)
        for i, s in enumerate(segs):
            for a in s["do"]:
                a = dict(a)
                default_hold = {"pin": 0, "text": 0, "river": 0, "region": 0, "title": 2, "chip": 0, "arrow": 2, "dots": 1, "orb": 1,
                                "burst": 2, "card": 1, "battle": 2, "boats": 1, "recolor": 0, "remove": 0}.get(a["type"], 1)
                hold = a.get("hold", default_hold)
                j = nseg - 1 if hold == 0 else min(nseg - 1, i + hold - 1)
                a["t_on"] = s["t0"] + a.get("t", 0.3)
                a["t_off"] = segs[j]["t1"] if not (hold == 0 and segs[j]["kind"] == "next") else self.dur + 1
                if hold != 0 and segs[j]["kind"] == "next":
                    a["t_off"] = segs[j]["t0"]
                acts.append(a)
        # chips/regions in long: stop chips at segment end
        self.acts = acts
        # recolor / remove events per region id
        self.region_events = {}
        for a in acts:
            if a["type"] in ("recolor", "remove"):
                self.region_events.setdefault(a["id"], []).append(a)

    def camera_at(self, t):
        K = self.keys
        if t <= K[0][0]: return K[0][1]
        for (t0, a), (t1, b) in zip(K, K[1:]):
            if t0 <= t <= t1:
                if t1 - t0 < 1e-6: return b
                u = ease((t - t0) / (t1 - t0))
                return (lerp(a[0], b[0], u), lerp(a[1], b[1], u), math.exp(lerp(math.log(a[2]), math.log(b[2]), u)))
        return K[-1][1]

    # ---------- drawing helpers ----------
    def layer(self):
        return Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))

    def rich_lines(self, text, font, maxw):
        words, hl = [], False
        for tok in text.split(" "):
            w = tok
            if w.startswith("*"): hl = True; w = w[1:]
            h = hl
            end = "*" in w
            w = w.replace("*", "")
            if end: hl = False
            words.append((w, h))
        lines, cur, curw = [], [], 0
        sp = font.getlength(" ")
        for w, h in words:
            lw = font.getlength(w)
            if cur and curw + sp + lw > maxw:
                lines.append(cur); cur, curw = [], 0
            cur.append((w, h)); curw += (sp if len(cur) > 1 else 0) + lw
        if cur: lines.append(cur)
        return lines

    def caption(self, img, text, a, y, font, box=True, maxw=None, lh=1.32):
        if a <= 0 or not text: return
        if self.v2: return self.caption2(img, text, a, y, font, maxw, lh)
        W = self.W
        maxw = maxw or (900 if self.fmt == "short" else 1500)
        lines = self.rich_lines(text, font, maxw)
        asc = font.size
        tot_h = int(len(lines) * asc * lh)
        lay = self.layer(); d = ImageDraw.Draw(lay)
        widths = [sum(font.getlength(w) for w, _ in ln) + font.getlength(" ") * (len(ln) - 1) for ln in lines]
        bw = max(widths) + 70 * self.k
        yy = y - tot_h / 2 + (1 - easeo(a)) * 24
        if box:
            d.rounded_rectangle([W / 2 - bw / 2, yy - 30 * self.k, W / 2 + bw / 2, yy + tot_h + 18 * self.k], int(26 * self.k), fill=(12, 16, 22, 205))
        for ln, lw in zip(lines, widths):
            x = W / 2 - lw / 2
            for w, h in ln:
                if not box: d.text((x + 3, yy + 4), w, font=font, fill=(0, 0, 0, 170))
                d.text((x, yy), w, font=font, fill=(GOLD if h else (250, 247, 240)) + (255,))
                x += font.getlength(w) + font.getlength(" ")
            yy += asc * lh
        if a < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(lay)

    def caption2(self, img, text, a, y, font, maxw=None, lh=1.28):
        W, k = self.W, self.k
        font = {id(self.f.cap): self.f.cap2, id(self.f.hook): self.f.hook2}.get(id(font), font)
        maxw = maxw or (920 if self.fmt == "short" else 1500)
        lines = self.rich_lines(text, font, maxw)
        asc = font.size; tot_h = int(len(lines) * asc * lh)
        widths = [sum(font.getlength(w) for w, _ in ln) + font.getlength(" ") * (len(ln) - 1) for ln in lines]
        yy0 = y - tot_h / 2 + (1 - easeo(a)) * 20
        sh = self.layer(); ds = ImageDraw.Draw(sh)
        lay = self.layer(); d = ImageDraw.Draw(lay)
        st = max(4, int(font.size * 0.11))
        yy = yy0
        for ln, lw in zip(lines, widths):
            x = W / 2 - lw / 2
            for w, h in ln:
                ds.text((x, yy + 6), w, font=font, fill=(0, 0, 0, 200), stroke_width=st + 4, stroke_fill=(0, 0, 0, 200))
                d.text((x, yy), w, font=font, fill=((255, 214, 10) if h else (255, 255, 255)) + (255,), stroke_width=st, stroke_fill=(0, 0, 0, 255))
                x += font.getlength(w) + font.getlength(" ")
            yy += asc * lh
        sh = sh.filter(ImageFilter.GaussianBlur(10 * k))
        sh.alpha_composite(lay)
        if a < 1: sh.putalpha(sh.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(sh)

    def label(self, img, xy, text, a, color=(250, 246, 236), bg=(20, 22, 26), dot=None, dy=-64):
        if a <= 0: return
        k = self.k
        lay = self.layer(); d = ImageDraw.Draw(lay)
        x, y = xy
        f = self.f.lab
        tw = f.getlength(text)
        dy *= k
        bx, by = x - tw / 2 - 20 * k, y + dy - 30 * k
        d.rounded_rectangle([bx, by, bx + tw + 40 * k, by + 60 * k], int(14 * k), fill=bg + (225,))
        d.polygon([(x - 12 * k, by + 60 * k), (x + 12 * k, by + 60 * k), (x, by + 74 * k)], fill=bg + (225,))
        d.text((x, by + 30 * k), text, font=f, fill=color, anchor="mm")
        if dot:
            r = 11 * k
            d.ellipse([x - r, y - r, x + r, y + r], fill=dot + (255,), outline=(255, 255, 255, 255), width=max(2, int(4 * k)))
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(lay)

    def country_mask(self, code):
        if not hasattr(self, "_cty"): self._cty = {}
        if code not in self._cty:
            js = json.load(open(os.path.join(HERE, "data", "ne_10m_admin_0_countries.geojson")))
            rings = []
            for f in js["features"]:
                if f["properties"].get("ADM0_A3") != code: continue
                g = f["geometry"]
                polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
                for pg in polys: rings.append(pg[0])
            self._cty[code] = rings
        key = (code, self.cam.clon, self.cam.clat, self.cam.wd)
        if getattr(self, "_cty_key", None) != key:
            m = Image.new("L", (self.W, self.H), 0); d = ImageDraw.Draw(m)
            for r in self._cty[code]: d.polygon([self.cam.xy(x, y) for x, y in r], fill=255)
            self._cty_img, self._cty_key = m.filter(ImageFilter.GaussianBlur(1.2)), key
        return self._cty_img

    def add_glow(self, img, layer, radius=18, strength=1.6):
        blur = layer.filter(ImageFilter.GaussianBlur(radius))
        blur.putalpha(blur.getchannel("A").point(lambda v: min(255, int(v * strength))))
        img.alpha_composite(blur); img.alpha_composite(layer)

    def vignette(self, img):
        W, H = self.W, self.H
        if self._vig is None:
            yy, xx = np.mgrid[0:H, 0:W]
            r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
            v = np.clip(1.12 - r * 0.42, 0.5, 1.0)
            band = 420 if self.fmt == "short" else 200
            top = np.where(yy < band, np.clip(yy / band, 0, 1) * 0.35 + 0.65, 1.0)
            self._vig = (v * top).astype(np.float32)[..., None]
        a = np.asarray(img.convert("RGB")).astype(np.float32) * self._vig
        return Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert("RGBA")

    def icon(self, name, size):
        key = (name, size)
        if key not in self._icons:
            self._icons[key] = icons.make_icon(name, size)
        return self._icons[key]

    def draw_river(self, d, line_sets, key, prog, width):
        if prog <= 0: return
        total = self.riv_len.get(key, 0) * prog if key else sum(np.hypot(*np.diff(np.array(l), axis=0).T).sum() for l in line_sets) * prog
        acc = 0.0
        for line in line_sets:
            pts = [self.cam.xy(x, y) for x, y in line]
            seg = []
            for (p, q), (gp, gq) in zip(zip(pts, pts[1:]), zip(line, line[1:])):
                L = math.hypot(gq[0] - gp[0], gq[1] - gp[1])
                if acc + L > total:
                    f = (total - acc) / L if L else 0
                    seg += [p, (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)]
                    acc = total; break
                seg += [p, q]; acc += L
            if len(seg) > 1:
                d.line(seg, fill=(232, 222, 190, 255), width=width + 4, joint="curve")
                d.line(seg, fill=(66, 140, 176, 255), width=width, joint="curve")
            if acc >= total: break

    # ---------- frame ----------
    def frame(self, t):
        W, H, k = self.W, self.H, self.k
        clon, clat, wd = self.camera_at(t)
        self.cam.setup(clon, clat, wd)
        base, lm = self.cam.render(with_mask=True)
        img = base.convert("RGBA")
        pxdeg = self.cam.s * maps.C
        acts = [a for a in self.acts if a["t_on"] - 0.01 <= t <= a["t_off"] + 0.6]
        seg = next((s for s in self.segs if s["t0"] <= t < s["t1"]), self.segs[-1])

        # regions
        groups = {}
        for a in acts:
            if a["type"] != "region": continue
            al = win(t, a["t_on"], a["t_off"], 0.6) if a["t_off"] < self.dur else ease((t - a["t_on"]) / 0.6)
            c0 = col(a.get("color", "gold")); cc = c0
            if self.v2: cc = c0 = V2COL.get(a.get("color", "gold"), c0)
            for ev in self.region_events.get(a.get("id"), []):
                if ev["type"] == "recolor" and t >= ev["t_on"]:
                    u = ease((t - ev["t_on"]) / 1.4)
                    tc = V2COL.get(ev["color"], col(ev["color"])) if self.v2 else col(ev["color"])
                    cc = tuple(int(lerp(x, y, u)) for x, y in zip(cc, tc))
                if ev["type"] == "remove" and t >= ev["t_on"]:
                    al *= 1 - ease((t - ev["t_on"]) / 0.8)
            if al <= 0: continue
            fp = ease((t - a["t_on"]) / a.get("grow", 2.2))
            m = Image.new("L", (W, H), 0)
            poly = a["poly"]
            if a.get("smooth", bool(a.get("glow"))):
                if "_sm" not in a:
                    P = [tuple(p) for p in poly]
                    for _ in range(3):
                        Q = []
                        for i in range(len(P)):
                            p0, p1 = P[i], P[(i + 1) % len(P)]
                            Q += [(0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]), (0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1])]
                        P = Q
                    a["_sm"] = P
                poly = a["_sm"]
            ImageDraw.Draw(m).polygon([self.cam.xy(*p) for p in poly], fill=255)
            m_raw = m
            m = m.filter(ImageFilter.GaussianBlur(6))
            if fp < 1:
                gx, gy = self.cam.xy(*(a.get("grow_from") or np.mean(a["poly"], axis=0)))
                rad = Image.new("L", (W, H), 0)
                R = max(W, H) * easeo(fp)
                ImageDraw.Draw(rad).ellipse([gx - R, gy - R, gx + R, gy + R], fill=255)
                m = ImageChops.multiply(m, rad.filter(ImageFilter.GaussianBlur(40)))
            if not a.get("sea", False):
                m = ImageChops.multiply(m, lm)
            if a.get("clip"):
                m = ImageChops.multiply(m, self.country_mask(a["clip"]))
            if a.get("group"):
                g = a["group"]; mm = m.point(lambda v, al=al: int(v * al))
                groups[g] = (ImageChops.lighter(groups[g][0], mm) if g in groups else mm, cc, a.get("alpha2", 0.7))
                continue
            if a.get("dim_outside", True) and not self.v2:
                outside = ImageChops.subtract(lm, m).point(lambda v: int(v * 0.18 * fp * al))
                img = Image.composite(Image.new("RGBA", (W, H), (30, 30, 34, 255)), img, outside)
            fa = a.get("alpha", 0.33)
            if self.v2: fa = a.get("alpha2", 0.5 if a.get("color", "gold") in ("gold", "red", "orange") else 0.38)
            img = Image.composite(Image.new("RGBA", (W, H), cc + (255,)), img, m.point(lambda v, fa=fa: int(v * fa * al)))
            edge = m.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 18 else 0).filter(ImageFilter.GaussianBlur(1.5))
            edge = ImageChops.multiply(edge, lm.point(lambda v: 255 if v > 200 else 0))
            if self.v2:
                er = m_raw.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 100 else 0)
                if fp < 1: er = ImageChops.multiply(er, m.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(5)))
                er = ImageChops.multiply(er, lm.point(lambda v: 255 if v > 200 else 0)).filter(ImageFilter.MaxFilter(3))
                if a.get("clip"): er = ImageChops.multiply(er, self.country_mask(a["clip"]).point(lambda v: 255 if v > 200 else 0))
                img = Image.composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), img, er.filter(ImageFilter.GaussianBlur(0.8)).point(lambda v: int(v * 0.9 * al)))
            elif a.get("glow"):
                # territory look: soft outer glow + solid border line
                er = m_raw.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 100 else 0)
                if fp < 1: er = ImageChops.multiply(er, m.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(5)))
                er = ImageChops.multiply(er, lm.point(lambda v: 255 if v > 200 else 0))
                thick = er.filter(ImageFilter.MaxFilter(5))
                g1 = thick.filter(ImageFilter.GaussianBlur(14 * k)).point(lambda v: min(255, int(v * 1.6 * al)))
                img = Image.composite(Image.new("RGBA", (W, H), cc + (255,)), img, g1)
                img = Image.composite(Image.new("RGBA", (W, H), tuple(int(c * 0.85) for c in cc) + (255,)), img, thick.filter(ImageFilter.GaussianBlur(1)).point(lambda v: int(v * al)))
            else:
                img = Image.composite(Image.new("RGBA", (W, H), tuple(int(c * 0.75) for c in cc) + (255,)), img, edge.point(lambda v: int(v * al)))
            if a.get("label"):
                lx, ly = self.cam.xy(*(a.get("label_pos") or np.mean(a["poly"], axis=0)))
                if self.v2:
                    hw = self.f.terr2.getlength(a["label"]) / 2 + 40
                    lx = min(max(lx, hw), W - hw); ly = max(ly, 300)
                    if self.fmt == "short" and 1150 < ly < 1520: ly = 1150
                    tl = max([win(t, b["t_on"], b["t_off"], 0.6) for b in acts if b["type"] in ("title", "card")] + [0])
                    al = al * (1 - tl) * (0 if seg["kind"] == "next" else 1)
                txt = "  ".join(a["label"]) if a.get("spaced", True) and not self.v2 else a["label"]
                lay = self.layer(); ld = ImageDraw.Draw(lay)
                if self.v2: cc_s = (0, 0, 0)
                else: cc_s = cc
                ld.text((lx, ly), txt, font=self.f.terr2 if self.v2 else self.f.terr, fill=(255, 255, 255, int(255 * al * fp)), anchor="mm",
                        stroke_width=max(3, int(5 * k)), stroke_fill=tuple(int(c * 0.35) for c in cc_s) + (int(230 * al * fp),))
                img.alpha_composite(lay)
            if a.get("note"):
                nx, ny = self.cam.xy(*a["note_pos"])
                lay = self.layer()
                ImageDraw.Draw(lay).text((nx, ny), a["note"], font=self.f.riv, fill=(240, 234, 214, int(230 * al * fp)), anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0, int(160 * al * fp)))
                img.alpha_composite(lay)

        for g, (gm, cc, fa) in groups.items():
            gm = ImageChops.multiply(gm.filter(ImageFilter.MaxFilter(9)), lm)
            img = Image.composite(Image.new("RGBA", (W, H), cc + (255,)), img, gm.point(lambda v, fa=fa: int(v * fa)))
            er = gm.point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
            er = ImageChops.multiply(er, lm.point(lambda v: 255 if v > 200 else 0))
            img = Image.composite(Image.new("RGBA", (W, H), (255, 236, 220, 255)), img, er.filter(ImageFilter.GaussianBlur(0.8)).point(lambda v: int(v * 0.85)))

        # rivers
        rl = self.layer(); rd = ImageDraw.Draw(rl)
        rw = max(3, int(pxdeg / 55))
        river_labels = []
        for a in acts:
            if a["type"] != "river": continue
            p = ease((t - a["t_on"]) / a.get("dur", 2.6))
            key = a.get("key")
            lines = self.riv.get(key, []) if key else [a["path"]]
            self.draw_river(rd, lines, key, p, rw)
            if a.get("label"):
                river_labels.append((a, ease((t - a["t_on"] - 1.2) / 0.6)))
        img.alpha_composite(rl)
        for a, al in river_labels:
            x, y = self.cam.xy(*a["label_pos"])
            if al > 0 and -200 < x < W + 200:
                lay = self.layer(); ld = ImageDraw.Draw(lay)
                ld.text((x + 2, y + 2), a["label"], font=self.f.riv, fill=(255, 250, 235, int(200 * al)), anchor="mm")
                ld.text((x, y), a["label"], font=self.f.riv, fill=(36, 92, 122, int(255 * al)), anchor="mm")
                img.alpha_composite(lay)

        # place texts (sea names etc)
        for a in acts:
            if a["type"] != "text": continue
            al = win(t, a["t_on"], a["t_off"], 0.6)
            x, y = self.cam.xy(*a["pos"])
            style = a.get("style", "sea")
            fill = (170, 220, 240) if style == "sea" else (240, 234, 214)
            lay = self.layer()
            ImageDraw.Draw(lay).text((x, y), a["text"], font=self.f.lab if style == "sea" else self.f.riv, fill=fill + (int(210 * al),), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, int(150 * al)))
            img.alpha_composite(lay)

        # dots
        for a in acts:
            if a["type"] != "dots": continue
            out_a = 1 - ease((t - a["t_off"] + 0.4) / 0.6)
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            c = col(a.get("color", "red"))
            for i, p in enumerate(a["points"]):
                al = easeo((t - a["t_on"] - i * a.get("stagger", 0.12)) / 0.3) * out_a
                if al <= 0: continue
                x, y = self.cam.xy(*p)
                r = max(1.0, (14 * al + 3 * math.sin(t * 4 + i) * al) * k)
                ld.ellipse([x - r - 6 * k, y - r - 6 * k, x + r + 6 * k, y + r + 6 * k], fill=(255, 255, 255, int(220 * al)))
                ld.ellipse([x - r, y - r, x + r, y + r], fill=c + (int(255 * al),))
            self.add_glow(img, lay, 10, 1.0)

        # battles
        for a in acts:
            if a["type"] != "battle": continue
            al = win(t, a["t_on"], a["t_off"], 0.4)
            x, y = self.cam.xy(*a["pos"])
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            for i in range(3):
                ph = ((t - a["t_on"]) * 0.9 + i / 3) % 1
                R = (30 + 110 * ph) * k
                ld.ellipse([x - R, y - R, x + R, y + R], outline=RED + (int(220 * al * (1 - ph)),), width=max(2, int(6 * k)))
            ic = self.icon("swords", int(120 * k))
            ic2 = ic.copy(); ic2.putalpha(ic2.getchannel("A").point(lambda v: int(v * al)))
            lay.alpha_composite(ic2, (int(x - ic.width / 2), int(y - ic.height / 2)))
            img.alpha_composite(lay)
            if a.get("label"):
                self.label(img, (x, y - 50 * k), a["label"], al, color=(255, 230, 220), bg=(130, 30, 22), dy=-70)

        # arrows
        for a in acts:
            if a["type"] != "arrow": continue
            p = ease((t - a["t_on"]) / a.get("dur", 1.8))
            fa = 1 - ease((t - a["t_off"] + 0.6) / 0.6)
            if fa <= 0: continue
            s0 = self.cam.xy(*a["from"]); s1 = self.cam.xy(*a["to"])
            bend = a.get("bend", 0.25)
            mx, my = (s0[0] + s1[0]) / 2, (s0[1] + s1[1]) / 2
            dx, dy = s1[0] - s0[0], s1[1] - s0[1]
            ctrl = (mx - dy * bend, my + dx * bend)
            pts = []
            N = 60
            for i in range(int(N * p) + 1):
                u = i / N
                pts.append(((1 - u) ** 2 * s0[0] + 2 * (1 - u) * u * ctrl[0] + u * u * s1[0], (1 - u) ** 2 * s0[1] + 2 * (1 - u) * u * ctrl[1] + u * u * s1[1]))
            c = col(a.get("color", "red"))
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            if len(pts) > 1:
                ld.line(pts, fill=(255, 255, 255, int(255 * fa)), width=int(30 * k), joint="curve")
                ld.line(pts, fill=c + (int(255 * fa),), width=int(20 * k), joint="curve")
                (x1, y1), (x0, y0) = pts[-1], pts[-2]
                ang = math.atan2(y1 - y0, x1 - x0)
                hd = [(x1 + math.cos(ang) * 40 * k, y1 + math.sin(ang) * 40 * k), (x1 + math.cos(ang + 2.3) * 44 * k, y1 + math.sin(ang + 2.3) * 44 * k),
                      (x1 + math.cos(ang - 2.3) * 44 * k, y1 + math.sin(ang - 2.3) * 44 * k)]
                ld.polygon(hd, fill=c + (int(255 * fa),), outline=(255, 255, 255, int(255 * fa)))
            img.alpha_composite(lay)
            if a.get("label"):
                la = ease((t - a["t_on"] + 0.2) / 0.5) * (1 - ease((t - a["t_on"] - a.get("label_hold", 3.0)) / 0.4))
                self.label(img, s0, a["label"], la * fa, color=(255, 230, 220), bg=tuple(int(v * 0.6) for v in c), dot=c)

        # boats along a path
        for a in acts:
            if a["type"] != "boats": continue
            al = win(t, a["t_on"], a["t_off"], 0.4)
            path = [self.cam.xy(*p) for p in a["path"]]
            seglen = [math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(path, path[1:])]
            total = sum(seglen) or 1
            n = a.get("n", 5)
            c = col(a.get("color", "red"))
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            prog = ease((t - a["t_on"]) / a.get("dur", 3.0))
            for i in range(n):
                dpos = max(0.0, min(1.0, prog - i * 0.07)) * total
                acc = 0
                for (p, q), L in zip(zip(path, path[1:]), seglen):
                    if acc + L >= dpos:
                        f = (dpos - acc) / L if L else 0
                        x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                        ang = math.atan2(q[1] - p[1], q[0] - p[0]); break
                    acc += L
                else:
                    x, y = path[-1]; ang = 0
                off = (i % 2 - 0.5) * 30 * k
                x += -math.sin(ang) * off; y += math.cos(ang) * off
                ca, sa = math.cos(ang), math.sin(ang)
                def P(u, v): return (x + u * ca - v * sa, y + u * sa + v * ca)
                L_, Wb = 34 * k, 11 * k
                ld.polygon([P(L_, 0), P(L_ * 0.4, -Wb), P(-L_, -Wb * 0.8), P(-L_, Wb * 0.8), P(L_ * 0.4, Wb)], fill=c + (int(255 * al),), outline=(255, 255, 255, int(255 * al)))
            self.add_glow(img, lay, 6, 0.8)
            if a.get("label"):
                self.label(img, path[0], a["label"], al * (1 - ease((t - a["t_on"] - 2.5) / 0.4)), color=(255, 230, 220), bg=tuple(int(v * 0.6) for v in c), dot=c)

        # orbs (legend figures as glowing lights)
        orb = self.layer(); od = ImageDraw.Draw(orb); orbs = []
        for a in acts:
            if a["type"] != "orb": continue
            al = easeo((t - a["t_on"]) / 0.6) * (1 - ease((t - a["t_off"] + 0.3) / 0.3))
            if al <= 0: continue
            pos = a["pos"]
            if a.get("to"):
                u = ease((t - (a["t_off"] - a.get("move", 1.6))) / a.get("move", 1.6))
                pos = (lerp(a["pos"][0], a["to"][0], u), lerp(a["pos"][1], a["to"][1], u))
            x, y = self.cam.xy(*pos)
            c = col(a.get("color", "blue")) if a.get("color") != "sea" else SEA_BLUE
            r = (26 + 4 * math.sin(t * 5)) * al * k
            od.ellipse([x - r, y - r, x + r, y + r], fill=c + (255,))
            od.ellipse([x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45], fill=(255, 255, 255, 255))
            orbs.append((a, x, y, al, c))
        if orbs:
            self.add_glow(img, orb, 30, 2.2)
            for a, x, y, al, c in orbs:
                if a.get("label"):
                    la = al * (1 - ease((t - (a["t_off"] - (a.get("move", 1.6) if a.get("to") else 0) - 0.2)) / 0.4))
                    self.label(img, (x, y), a["label"], la, color=(255, 245, 225), bg=tuple(int(v * 0.35) for v in c), dy=-70)

        # burst of particles that can split to targets (e.g. 100 eggs)
        for a in acts:
            if a["type"] != "burst": continue
            if "_p" not in a:
                rnd = random.Random(a.get("seed", 5))
                tg = a.get("split", [])
                ps = []
                for i in range(a.get("n", 100)):
                    g = tg[i * len(tg) // a.get("n", 100)] if tg else None
                    ps.append(dict(a=rnd.uniform(0, 6.283), r=math.sqrt(rnd.uniform(0, 1)), g=g,
                                   tx=(g["pos"][0] + rnd.gauss(0, 0.35)) if g else 0, ty=(g["pos"][1] + rnd.gauss(0, 0.3)) if g else 0,
                                   delay=rnd.uniform(0, 0.8), ph=rnd.uniform(0, 6)))
                a["_p"] = ps
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            cx, cy = self.cam.xy(*a["pos"])
            burst = easeo((t - a["t_on"]) / 1.1)
            st = a["t_on"] + a.get("split_at", 4.5)
            fade = 1 - ease((t - a["t_off"] + 0.6) / 0.6)
            for e in a["_p"]:
                bx = cx + math.cos(e["a"]) * e["r"] * 150 * k * burst + math.sin(t * 2 + e["ph"]) * 4
                by = cy + math.sin(e["a"]) * e["r"] * 150 * k * burst + math.cos(t * 2 + e["ph"]) * 4
                sp_ = ease((t - st - e["delay"]) / 2.0) if e["g"] else 0
                x, y = bx, by
                c = (255, 248, 230)
                if e["g"]:
                    tx, ty = self.cam.xy(e["tx"], e["ty"])
                    x, y = lerp(bx, tx, sp_), lerp(by, ty, sp_) - math.sin(sp_ * math.pi) * 60 * k
                    if sp_ > 0.05: c = col(e["g"].get("color", "gold")) if e["g"].get("color") != "sea" else SEA_BLUE
                r = 9 * k
                ld.ellipse([x - r, y - r * 1.25, x + r, y + r * 1.25], fill=c + (int(255 * fade),))
            self.add_glow(img, lay, 12, 1.4)
            if a.get("counter") and t < st:
                n = int(a.get("n", 100) * easeo((t - a["t_on"] - 0.1) / 1.2))
                ca = win(t, a["t_on"] + 0.2, st - 0.1, 0.3)
                lay2 = self.layer()
                ImageDraw.Draw(lay2).text((cx, cy - 250 * k), f"{n}", font=self.f.big, fill=(255, 240, 200, int(255 * ca)), anchor="mm")
                self.add_glow(img, lay2, 16, 1.2)
            for g in a.get("split", []):
                if g.get("label") and t >= st + 1.2:
                    gx, gy = self.cam.xy(*g["pos"])
                    c = col(g.get("color", "gold")) if g.get("color") != "sea" else SEA_BLUE
                    self.label(img, (gx, gy - 30 * k), g["label"], ease((t - st - 1.2) / 0.5) * fade, color=(255, 245, 225), bg=tuple(int(v * 0.35) for v in c), dy=-80)

        # pins
        for a in acts:
            if a["type"] != "pin": continue
            pa = win(t, a["t_on"], a["t_off"], 0.5)
            if pa <= 0: continue
            x, y = self.cam.xy(*a["pos"])
            bg, dot = PIN_COLORS.get(a.get("color", "red"), PIN_COLORS["red"])
            if a.get("pulse", True):
                ring = self.layer()
                ph = (t * 0.8) % 1
                rr = (18 + 40 * ph) * k
                ImageDraw.Draw(ring).ellipse([x - rr, y - rr, x + rr, y + rr], outline=dot + (int(255 * pa * (1 - ph)),), width=max(2, int(5 * k)))
                img.alpha_composite(ring)
            self.label(img, (x, y), a["label"], pa, color=(255, 240, 220), bg=bg, dot=dot, dy=a.get("dy", -64))

        # big title
        for a in acts:
            if a["type"] != "title": continue
            al = win(t, a["t_on"], a["t_off"], 0.6)
            if al <= 0: continue
            lay = self.layer(); ld = ImageDraw.Draw(lay)
            y = (520 if self.fmt == "short" else 190) + (1 - easeo(al)) * 30
            c = col(a.get("color")) if a.get("color") else (255, 232, 170)
            c = tuple(min(255, int(v * 0.5 + 255 * 0.5)) for v in c) if a.get("color") else c
            if self.v2:
                ld.text((W / 2, y), a["text"], font=self.f.big2, fill=(255, 176, 32, int(255 * al)), anchor="mm", stroke_width=int(8 * k), stroke_fill=(0, 0, 0, int(220 * al)))
            else:
                ld.text((W / 2 + 4, y + 6), a["text"], font=self.f.big, fill=(0, 0, 0, int(150 * al)), anchor="mm")
                ld.text((W / 2, y), a["text"], font=self.f.big, fill=c + (int(255 * al),), anchor="mm")
            img.alpha_composite(lay)

        # icon card
        for a in acts:
            if a["type"] != "card": continue
            dra = win(t, a["t_on"], a["t_off"], 0.6)
            if dra <= 0: continue
            img.alpha_composite(Image.new("RGBA", (W, H), (10, 8, 6, int(185 * dra))))
            base_sz = 900 if self.fmt == "short" else 640
            cy = 860 if self.fmt == "short" else 500
            sc = 0.88 + 0.12 * easeo((t - a["t_on"]) / 1.2)
            dsz = int(base_sz * sc)
            ic = self.icon(a.get("icon", "drum"), base_sz)
            rot = (t - a["t_on"]) * (6 if a.get("icon", "drum") == "drum" else 2)
            dr = ic.rotate(rot, resample=Image.BICUBIC).resize((dsz, dsz), Image.BILINEAR)
            sh = self.layer()
            ImageDraw.Draw(sh).ellipse([W / 2 - dsz / 2 + 20, cy - dsz / 2 + 40, W / 2 + dsz / 2 + 20, cy + dsz / 2 + 40], fill=(0, 0, 0, int(170 * dra)))
            img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
            dr.putalpha(dr.getchannel("A").point(lambda v: int(v * dra)))
            img.alpha_composite(dr, (int(W / 2 - dsz / 2), int(cy - dsz / 2)))
            if a.get("title"):
                lay = self.layer()
                ty = 345 if self.fmt == "short" else 95
                ImageDraw.Draw(lay).text((W / 2, ty), a["title"], font=self.f.lab, fill=(255, 220, 160, int(255 * dra)), anchor="mm")
                img.alpha_composite(lay)

        # end dim
        if seg["kind"] == "next":
            ea = ease((t - seg["t0"]) / 0.8)
            img.alpha_composite(Image.new("RGBA", (W, H), (8, 10, 14, int(150 * ea))))

        out = img if self.v2 else self.vignette(img)

        # chips (top-left)
        cy0 = self.spec.get("chip_y", 300) if self.fmt == "short" else 60
        for a in acts:
            if a["type"] != "chip": continue
            al = win(t, a["t_on"], a["t_off"] if a["t_off"] < self.dur else self.dur - 0.2, 0.5)
            if al <= 0: continue
            lay = self.layer(); d = ImageDraw.Draw(lay)
            tw = self.f.chip.getlength(a["text"])
            x0 = 70 * k
            if self.v2:
                tw = self.f.chip2.getlength(a["text"])
                d.rounded_rectangle([x0, cy0, x0 + tw + 36 * k, cy0 + 54 * k], int(10 * k), fill=(255, 204, 0, 255))
                d.text((x0 + 18 * k, cy0 + 27 * k), a["text"], font=self.f.chip2, fill=(16, 16, 16), anchor="lm")
            else:
                d.rounded_rectangle([x0, cy0, x0 + tw + 50 * k, cy0 + 62 * k], int(31 * k), fill=(150, 40, 30, 235))
                d.text((x0 + 25 * k, cy0 + 31 * k), a["text"], font=self.f.chip, fill=(255, 240, 220), anchor="lm")
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * al)))
            out.alpha_composite(lay)

        # series tag
        if self.fmt == "short" and not self.spec.get("notag"):
            sa = win(t, 0.2, self.dur - 0.2, 0.5)
            lay = self.layer(); d = ImageDraw.Draw(lay)
            if self.v2:
                txt = "Lịch sử Việt Nam  ·  " + self.spec.get("era", "")
                tw = self.f.tag2.getlength(txt)
                d.rounded_rectangle([W / 2 - tw / 2 - 26, 180, W / 2 + tw / 2 + 26, 236], 28, fill=(0, 0, 0, int(150 * sa)))
                d.text((W / 2, 208), txt, font=self.f.tag2, fill=(255, 255, 255, int(240 * sa)), anchor="mm")
            else:
                txt = "LỊCH SỬ VIỆT NAM  ·  " + self.spec.get("era", "").upper()
                d.text((W / 2, 205), txt, font=self.f.small, fill=(255, 236, 190, int(235 * sa)), anchor="mm")
                tw = self.f.small.getlength(txt)
                d.line([(W / 2 - tw * 0.35, 238), (W / 2 + tw * 0.35, 238)], fill=(246, 196, 72, int(200 * sa)), width=3)
            out.alpha_composite(lay)

        # date clock
        if self.spec.get("clock") and self.fmt == "short":
            K = self.spec["clock"]
            import datetime as _dt
            ds = [(k[0], _dt.date.fromisoformat(k[1])) for k in K]
            if t >= ds[0][0] - 0.3:
                cur = ds[-1][1]
                for (t0, d0), (t1, d1) in zip(ds, ds[1:]):
                    if t0 <= t < t1:
                        cur = d0 + _dt.timedelta(days=int((d1 - d0).days * (t - t0) / (t1 - t0))); break
                if t < ds[0][0]: cur = ds[0][1]
                ca = ease((t - ds[0][0] + 0.3) / 0.4)
                lay = self.layer(); d = ImageDraw.Draw(lay)
                txt = f"{cur.day}/{cur.month}/{cur.year}"
                d.text((W / 2, self.spec.get("clock_y", 330)), txt, font=self.f.big2, fill=(255, 255, 255, int(255 * ca)), anchor="mm",
                       stroke_width=9, stroke_fill=(0, 0, 0, int(230 * ca)))
                out.alpha_composite(lay)

        # captions
        cap_y = self.spec.get("cap_y", 1330 if self.fmt == "short" else 905)
        for s in self.segs:
            if not (s["t0"] - 0.1 <= t <= s["t1"] + 0.1): continue
            a = win(t, s["t0"] + 0.15, s["t1"] - 0.1, 0.3)
            if s["kind"] == "hook":
                self.caption(out, s["cap"], win(t, 0.5, s["t1"] - 0.1, 0.4), self.spec.get("hook_y", 1180), self.f.hook, box=True)
            elif s["kind"] == "beat":
                self.caption(out, s["cap"], a, cap_y, self.f.cap)
            elif s["kind"] == "next":
                if s.get("outro"):
                    self.caption(out, s["outro"], ease((t - s["t0"] - 0.2) / 0.5), 1060, self.f.hook, box=False, maxw=940, lh=1.25)
                    self.caption(out, s["cap"], ease((t - s["t0"] - 1.4) / 0.5), 1420, self.f.cap, maxw=1010)
                else:
                    self.caption(out, s["cap"], ease((t - s["t0"] - 0.2) / 0.5), 1180, self.f.hook, box=True)
        return out.convert("RGB")

# ---------- music ----------
def music(dur, path, seed=1, cuts=()):
    import wave
    SR = 44100; N = int(SR * dur)
    rng = np.random.default_rng(seed)
    L = np.zeros(N); R = np.zeros(N)
    def add(sig, t, g=1.0, pan=0.0):
        i = int(t * SR); j = min(N, i + len(sig))
        if j <= i: return
        L[i:j] += sig[:j - i] * g * (1 - pan) * 0.9; R[i:j] += sig[:j - i] * g * (1 + pan) * 0.9
    note = lambda f: 440 * 2 ** ((f - 69) / 12)
    k = np.arange(N) / SR
    prog = [[50, 57, 62], [48, 55, 60], [50, 57, 65], [46, 53, 62], [45, 52, 60]]
    bounds = [0.0] + [c for c in cuts if 0 < c < dur] + [dur]
    pad = np.zeros(N)
    for idx in range(len(bounds) - 1):
        t0, t1 = bounds[idx], bounds[idx + 1]
        ns = prog[(idx + seed) % len(prog)]
        i0, i1 = int(t0 * SR), int(t1 * SR); kk = np.arange(i1 - i0) / SR
        seg = sum(np.sin(2 * np.pi * note(n) * kk + np.sin(2 * np.pi * 0.2 * kk) * 0.5) * 0.33 + np.sin(2 * np.pi * note(n) * 2.003 * kk) * 0.08 for n in ns)
        env = np.clip(np.minimum(1, kk / 1.2) * np.minimum(1, (t1 - t0 - kk) / 1.0 + 0.15), 0, 1)
        pad[i0:i1] += seg * env
    pad *= 0.10 * np.minimum(1, k / 2) * np.minimum(1, (dur - k) / 2.5)
    L += pad; R += pad
    def drum(t, g=0.55):
        kk = np.arange(int(2.0 * SR)) / SR
        f = 70 * np.exp(-kk * 3) + 48
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-kk * 3.2)
        metal = sum(np.sin(2 * np.pi * fr * kk) * a for fr, a in [(341, 0.3), (523, 0.2), (797, 0.15), (1180, 0.08)]) * np.exp(-kk * 2.2)
        add(body * 0.9 + metal * 0.5 + rng.normal(0, 1, len(kk)) * np.exp(-kk * 60) * 0.3, t, g)
    for c in [0.0] + list(cuts):
        if c < dur - 0.5: drum(c)
    beat = 60 / 72
    t = 4.0
    while t < dur - 4:
        kk = np.arange(int(0.5 * SR)) / SR
        add(np.sin(2 * np.pi * (55 + 40 * np.exp(-kk * 20)) * kk) * np.exp(-kk * 9), t, 0.22)
        t += beat * 2
    def pluck(f, d=1.4):
        n = int(SR / f); buf = rng.uniform(-1, 1, n); out = np.zeros(int(d * SR))
        for i in range(len(out)):
            out[i] = buf[i % n]; buf[i % n] = 0.5 * (buf[i % n] + buf[(i + 1) % n]) * 0.996
        return out * np.minimum(1, (d - np.arange(len(out)) / SR) / 0.2)
    scale = [62, 65, 67, 69, 72, 74, 77]
    t = 4.4; i = 3
    while t < dur - 4.5:
        i = int(np.clip(i + rng.choice([-2, -1, -1, 1, 1, 2]), 0, 6))
        add(pluck(note(scale[i])), t, 0.16, pan=rng.uniform(-0.4, 0.4))
        t += beat * rng.choice([1, 1, 2, 0.5, 1.5])
    fade = np.minimum(1, (dur - k) / 1.5)
    L *= fade; R *= fade
    m = max(np.abs(L).max(), np.abs(R).max(), 1e-6)
    st = np.stack([L, R], 1) / m * 0.85
    w = wave.open(path, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes()); w.close()


# ---------- narration (Piper TTS, Vietnamese VAIS1000) ----------
VOICE_MODEL = os.path.join(HERE, "data", "vi_VN-vais1000-medium.onnx")
_DIG = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]

def _tens(n):
    t, u = divmod(n, 10)
    if t == 0: return _DIG[u]
    if t == 1: w = "mười"
    else: w = _DIG[t] + " mươi"
    if u == 0: return w
    if u == 1: return w + (" một" if t == 1 else " mốt")
    if u == 4 and t > 1: return w + " tư"
    if u == 5: return w + " lăm"
    return w + " " + _DIG[u]

def _hundreds(n, force=False):
    h, r = divmod(n, 100)
    if h == 0 and not force: return _tens(r)
    w = _DIG[h] + " trăm"
    if r == 0: return w
    if r < 10: return w + " linh " + _DIG[r]
    return w + " " + _tens(r)

def num_vi(n):
    if n < 100: return _tens(n)
    if n < 1000: return _hundreds(n)
    th, r = divmod(n, 1000)
    w = (_hundreds(th) if th < 1000 else str(th)) + " nghìn"
    if r == 0: return w
    return w + " " + _hundreds(r, force=True)

def narr_text(s):
    import re
    s = s.replace("*", "")
    s = re.sub(r"\bTCN\b", "trước Công nguyên", s)
    s = re.sub(r"\bSCN\b", "sau Công nguyên", s)
    s = re.sub(r"(\d+)\s*[–-]\s*(\d+)", lambda m: m.group(1) + " đến " + m.group(2), s)
    s = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{3,4})\b", lambda m: f"ngày {m.group(1)} tháng {m.group(2)} năm {m.group(3)}", s)
    s = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", lambda m: f"ngày {m.group(1)} tháng {m.group(2)}", s)
    s = re.sub(r"\d+", lambda m: num_vi(int(m.group(0))), s)
    s = s.replace("(", ", ").replace(")", ", ").replace(":", ",").replace("·", ",").replace("–", ",")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([,.!?])", r"\1", s)
    s = re.sub(r",\s*([,.!?])", r"\1", s)
    return s.strip(" ,")

def tts(text, cache_dir, length_scale=0.95):
    import hashlib, wave
    os.makedirs(cache_dir, exist_ok=True)
    key = hashlib.md5((text + str(length_scale)).encode()).hexdigest()[:16]
    path = os.path.join(cache_dir, key + ".wav")
    if not os.path.exists(path):
        subprocess.run([sys.executable, "-m", "piper", "-m", VOICE_MODEL, "-f", path, "--length-scale", str(length_scale)],
                       input=text.encode(), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(path) as w:
        return path, w.getnframes() / w.getframerate()

def apply_voice(spec, fmt, cache_dir):
    """Returns (spec with durations stretched to fit narration, [(t_start, wav_path)])."""
    import copy
    if not spec.get("voice", True) or not os.path.exists(VOICE_MODEL):
        return spec, []
    sp = copy.deepcopy(spec)
    lead, tail = 0.25, 0.45
    clips, t = [], 0.0
    if fmt == "short" and sp.get("hook"):
        p, d = tts(narr_text(sp["hook"].get("say", sp["hook"]["text"])), cache_dir)
        sp["hook"]["dur"] = max(sp["hook"]["dur"], lead + d + tail)
        clips.append((t + lead, p)); t += sp["hook"]["dur"]
    for b in sp["beats"]:
        txt = b.get("say", b.get("cap", ""))
        if txt:
            p, d = tts(narr_text(txt), cache_dir)
            b["dur"] = max(b["dur"], lead + d + tail)
            clips.append((t + lead, p))
        t += b["dur"]
    if fmt == "short" and sp.get("next"):
        n = sp["next"]
        txt = n.get("say") or ((n.get("outro", "") + " ") if n.get("outro") else "") + n.get("text", "")
        p, d = tts(narr_text(txt), cache_dir)
        n["dur"] = max(n.get("dur", 4.0), lead + d + 0.8)
        clips.append((t + lead, p))
    return sp, clips

def mix_voice(music_wav, clips, out_wav, duck=0.38):
    import wave
    with wave.open(music_wav) as w:
        sr = w.getframerate(); ch = w.getnchannels()
        m = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, ch) / 32767
    v = np.zeros(len(m), np.float32)
    for t0, p in clips:
        with wave.open(p) as w:
            vs = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
            vsr = w.getframerate()
        if vsr != sr:
            idx = np.arange(0, len(vs) - 1, vsr / sr)
            vs = np.interp(idx, np.arange(len(vs)), vs)
        i = int(t0 * sr); j = min(len(v), i + len(vs))
        v[i:j] += vs[:j - i]
    env = np.convolve((np.abs(v) > 0.01).astype(np.float32), np.ones(int(sr * 0.25)) / (sr * 0.25), mode="same")
    gain = 1.0 - (1.0 - duck) * np.clip(env * 3, 0, 1)
    out = m * gain[:, None] + (v * 1.15)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.95)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())

# ---------- rendering ----------
def _render_range(args):
    spec, fmt, a, b, out = args
    ep = Episode(spec, fmt)
    tmp = out + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ep.W}x{ep.H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for n in range(a, b):
        p.stdin.write(ep.frame(n / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0: raise RuntimeError("ffmpeg failed")
    os.replace(tmp, out)
    return out

def render(spec, fmt, out, workers=None, with_audio=None):
    from multiprocessing import Pool
    work0 = os.path.splitext(out)[0] + "_parts"
    spec, clips = apply_voice(spec, fmt, os.path.join(work0, "voice"))
    ep = Episode(spec, fmt)
    nframes = int(round(ep.dur * FPS))
    workers = workers or max(1, os.cpu_count() or 2)
    chunks = max(workers, 4)
    bounds = [round(nframes * i / chunks) for i in range(chunks + 1)]
    work = os.path.splitext(out)[0] + "_parts"
    os.makedirs(work, exist_ok=True)
    jobs = [(spec, fmt, bounds[i], bounds[i + 1], f"{work}/p{i:02d}.mp4") for i in range(chunks)]
    with Pool(workers) as pool:
        parts = pool.map(_render_range, jobs)
    lst = f"{work}/list.txt"
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    silent = f"{work}/silent.mp4"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    with_audio = (fmt == "short") if with_audio is None else with_audio
    if with_audio:
        wav = f"{work}/music.wav"
        cuts = [s["t0"] for s in ep.segs[1:]]
        music(ep.dur, wav, seed=spec.get("music_seed", 1), cuts=cuts)
        if clips:
            mix_voice(wav, clips, f"{work}/mix.wav"); wav = f"{work}/mix.wav"
        subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                               "-c:a", "aac", "-b:a", "192k", "-shortest", out])
    else:
        os.replace(silent, out)
    render.clips = clips
    return ep.dur

if __name__ == "__main__":
    mode = sys.argv[1]
    spec = json.load(open(sys.argv[2]))
    if mode == "test":
        fmt = sys.argv[3]
        spec, _ = apply_voice(spec, fmt, os.path.join(HERE, "out", "voice_test"))
        ep = Episode(spec, fmt)
        ts = [float(x) for x in sys.argv[4:]]
        sw = 360 if fmt == "short" else 640
        sh = 640 if fmt == "short" else 360
        ims = [ep.frame(t).resize((sw, sh)) for t in ts]
        sheet = Image.new("RGB", (sw * len(ims), sh))
        for i, im in enumerate(ims): sheet.paste(im, (i * sw, 0))
        sheet.save("test.jpg", quality=85)
        print("duration", round(ep.dur, 2))
    elif mode in ("short", "long"):
        d = render(spec, mode, sys.argv[3])
        print("rendered", sys.argv[3], round(d, 2), "s")
