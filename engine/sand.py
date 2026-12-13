"""'Pour the smallest countries into Việt Nam like sand' Short.
usage: python3 sand.py specs/sand_001.json out/x.mp4 [test t1 t2 ...]"""
import os, sys, json, math, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import engine as E
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
BG = (8, 12, 22); LAND = (34, 48, 72); EDGE = (120, 140, 175); GOLD = (246, 205, 80); WHITE = (248, 246, 240)
PAL = [(231, 76, 60), (52, 140, 230), (46, 196, 140), (150, 100, 240), (245, 200, 60), (240, 140, 40), (40, 190, 210),
       (230, 100, 190), (120, 200, 90), (255, 120, 110), (100, 160, 255), (200, 130, 255)]
HS = [(111.2, 16.5), (111.6, 16.9), (112.3, 16.8), (112.0, 16.2), (111.75, 15.8), (112.6, 16.5)]
TS = [(114.3, 10.4), (113.9, 9.9), (114.8, 10.8), (115.5, 9.8), (114.1, 8.9), (112.8, 8.6), (114.6, 11.2)]
LON0, LAT0, S, YC = 108.6, 15.9, 66.0, 800
C = math.cos(math.radians(16))
def XY(lon, lat): return (W / 2 + (lon - LON0) * C * S, YC - (lat - LAT0) * S)

_fc = {}
def F(name, size):
    if (name, size) not in _fc:
        f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
        try: f.set_variation_by_axes([800])
        except Exception: pass
        _fc[(name, size)] = f
    return _fc[(name, size)]
B, SB = "BeVietnamPro-Bold.ttf", "BeVietnamPro-SemiBold.ttf"

def vn_rings():
    js = json.load(open(os.path.join(HERE, "data", "ne_50m_admin_0_countries.geojson")))
    f = next(x for x in js["features"] if x["properties"]["ADMIN"] == "Vietnam")
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [p[0] for p in polys]

class Sand:
    def __init__(self, spec):
        self.spec = spec; self.countries = spec["countries"]; self.total = spec["total"]
        self.rings = vn_rings()
        m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
        for r in self.rings: d.polygon([XY(*p) for p in r], fill=255)
        mask = np.asarray(m) > 127
        ys, xs = np.nonzero(mask); y1 = ys.max()
        # row centre / half width for the sand mound
        cen = np.zeros(H); hw = np.ones(H)
        for y in np.unique(ys):
            row = xs[ys == y]; cen[y] = row.mean(); hw[y] = max(8, (row.max() - row.min()) / 2)
        rng = np.random.RandomState(7)
        bell = np.exp(-((xs - cen[ys]) / (0.8 * hw[ys])) ** 2)
        key = (y1 - ys) - 22 * bell + rng.uniform(-2.5, 2.5, len(ys))
        order = np.argsort(key)
        self.py, self.px = ys[order], xs[order]
        lat = LAT0 + (YC - self.py - 0.5) / S
        w = (1 / (C * S) * 111.32 * np.cos(np.radians(lat))) * (1 / S * 110.57)
        w *= self.total / w.sum(); self.cum = np.cumsum(w)
        # country of each sorted pixel
        acc, self.bounds = 0.0, []
        for name, code, a in self.countries:
            lo = acc; acc = min(self.total, acc + a); self.bounds.append((lo, acc))
            if acc >= self.total - 1e-6: break
        edges = np.array([b[1] for b in self.bounds])
        self.cid = np.minimum(np.searchsorted(edges, self.cum, side="left"), len(self.bounds) - 1)
        grain = rng.uniform(0.78, 1.12, len(self.py))[:, None]
        pal = np.array([PAL[i % len(PAL)] for i in range(len(self.bounds))], float)
        self.rgb = np.clip(pal[self.cid] * grain, 0, 255).astype(np.uint8)
        self.base = np.zeros((H, W, 3), np.uint8); self.base[:] = BG
        landtex = np.clip(np.array(LAND, float)[None, :] * rng.uniform(0.9, 1.08, (len(ys), 1)), 0, 255).astype(np.uint8)
        self.base[ys, xs] = landtex
        # label anchors
        self.anchor = {}
        for i in range(len(self.bounds)):
            sel = self.cid == i
            if sel.sum() > 2200: self.anchor[i] = (self.px[sel].mean(), self.py[sel].mean(), sel.sum())
        self.flags = {}
        self.build_timeline()

    def flag(self, code, size):
        k = (code, size)
        if k not in self.flags:
            p = os.path.join(HERE, "data", "flags", code + ".png")
            self.flags[k] = Image.open(p).convert("RGBA").resize((size, size), Image.LANCZOS) if os.path.exists(p) else None
        return self.flags[k]

    def build_timeline(self):
        sp = self.spec; t = sp["hook"]["dur"]
        self.segs = [dict(kind="hook", t0=0, t1=t, cap=sp["hook"]["text"])]
        self.slot = {}
        for b in sp["beats"]:
            self.segs.append(dict(kind="beat", t0=t, t1=t + b["dur"], cap=b["cap"]))
            a, z = b.get("from", 0), min(b.get("to", 0), len(self.bounds))
            if z > a:
                span = b["dur"] - 0.4; e = b.get("ease", 1.0)
                ts = [t + 0.2 + span * ((k / (z - a)) ** e) for k in range(z - a + 1)]
                for k, i in enumerate(range(a, z)): self.slot[i] = (ts[k], ts[k + 1])
            t += b["dur"]
        n = sp["next"]; self.segs.append(dict(kind="next", t0=t, t1=t + n["dur"], cap=n["text"], outro=n.get("outro"))); self.dur = t + n["dur"]

    def state(self, t):
        filled, cur, u = 0.0, -1, 0.0
        for i, (lo, hi) in enumerate(self.bounds):
            s = self.slot.get(i)
            if s is None or t < s[0]: break
            u = min(1.0, (t - s[0]) / max(0.15, (s[1] - s[0]) * 0.92)); u = 1 - (1 - u) ** 1.6
            filled = lo + (hi - lo) * u; cur = i
        return filled, cur, u

    def caption(self, img, text, a, y, font, box=True, maxw=960):
        tmp = E.Episode.__new__(E.Episode); tmp.W, tmp.H, tmp.k = W, H, 1.0
        tmp.layer = lambda: Image.new("RGBA", (W, H), (0, 0, 0, 0)); tmp.rich_lines = E.Episode.rich_lines.__get__(tmp)
        E.Episode.caption(tmp, img, text, a, y, font, box=box, maxw=maxw)

    def frame(self, t):
        filled, cur, u = self.state(t)
        n = int(np.searchsorted(self.cum, filled - 1e-9, side="right")) if cur >= 0 else 0
        arr = self.base.copy()
        if n: arr[self.py[:n], self.px[:n]] = self.rgb[:n]
        img = Image.fromarray(arr).convert("RGBA"); d = ImageDraw.Draw(img)
        for r in self.rings:
            pts = [XY(*p) for p in r]; d.line(pts + [pts[0]], fill=EDGE + (255,), width=2)
        for lo, la in HS + TS:
            x, y = XY(lo, la); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=EDGE + (255,))
        x, y = XY(112.0, 17.5); d.text((x, y), "Hoàng Sa", font=F(SB, 26), fill=EDGE + (255,), anchor="mm")
        x, y = XY(114.2, 12.0); d.text((x, y), "Trường Sa", font=F(SB, 26), fill=EDGE + (255,), anchor="mm")
        x, y = XY(112.4, 14.0); d.text((x, y), "BIỂN ĐÔNG", font=F(B, 32), fill=(90, 130, 180, 255), anchor="mm")
        # falling sand stream
        if cur >= 0 and u < 1.0 and n > 0:
            sy, sx = self.py[min(n, len(self.py) - 1)], self.px[min(n, len(self.px) - 1)]
            col = PAL[cur % len(PAL)]; lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            top = max(260, sy - 420)
            for k in range(160):
                ph = (t * 2.2 + k / 160.0) % 1.0
                yy = top + (sy - top) * ph ** 1.6
                rnd = (math.sin(k * 12.9898 + 78.233) * 43758.5453) % 1.0 * 2 - 1
                xx = sx + rnd * (5 + 22 * ph * ph) 
                r = 3 + (k % 3)
                ld.ellipse([xx - r, yy - r, xx + r, yy + r], fill=col + (230,))
            img.alpha_composite(lay)
        # labels on finished layers
        placed = []
        for i in sorted(self.anchor, key=lambda k: -self.anchor[k][2]):
            ax, ay, cnt = self.anchor[i]
            if i > cur or (i == cur and u < 0.98) or cnt < 5000: continue
            name = self.countries[i][0]; f = F(B, 30 if cnt > 9000 else 24)
            bw, bh = f.getlength(name) / 2 + 6, f.size / 2 + 4
            box = (ax - bw, ay - bh, ax + bw, ay + bh)
            if any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed): continue
            placed.append(box)
            d.text((ax, ay), name, font=f, fill=WHITE + (255,), anchor="mm", stroke_width=3, stroke_fill=(15, 15, 20))
        # title
        d.text((W / 2, 110), "Bao nhiêu nước nhỏ", font=F(B, 72), fill=WHITE + (255,), anchor="mm")
        tw1 = F(B, 72).getlength("lấp đầy "); tw2 = F(B, 72).getlength("Việt Nam?")
        x0 = W / 2 - (tw1 + tw2) / 2
        d.text((x0, 200), "lấp đầy ", font=F(B, 72), fill=WHITE + (255,), anchor="lm")
        d.text((x0 + tw1, 200), "Việt Nam?", font=F(B, 72), fill=GOLD + (255,), anchor="lm")
        # counter (top-right over the sea)
        nfull = sum(1 for i, (lo, hi) in enumerate(self.bounds) if (i < cur or (i == cur and u >= 1)) and hi - lo >= self.countries[i][2] - 1e-6)
        bx, by = 610, 300
        d.rounded_rectangle([bx, by, bx + 420, by + 110], 24, fill=(14, 20, 34, 235), outline=(60, 72, 96, 255), width=2)
        d.text((bx + 26, by + 55), "Đã lấp", font=F(SB, 32), fill=(190, 198, 215, 255), anchor="lm")
        d.text((bx + 396, by + 55), f"{nfull} nước", font=F(B, 64), fill=GOLD + (255,), anchor="rm")
        pct = filled / self.total * 100
        d.rounded_rectangle([bx, by + 128, bx + 420, by + 146], 9, fill=(40, 50, 70, 255))
        if pct > 0: d.rounded_rectangle([bx, by + 128, bx + max(18, 420 * pct / 100), by + 146], 9, fill=GOLD + (255,))
        d.text((bx + 210, by + 178), f"{pct:.1f}% diện tích".replace(".", ","), font=F(SB, 28), fill=(200, 205, 215, 255), anchor="mm")
        # current-country card
        if cur >= 0:
            name, code, a = self.countries[cur]
            cy = 1335
            d.rounded_rectangle([40, cy, W - 40, cy + 140], 30, fill=(14, 20, 34, 240), outline=(60, 72, 96, 255), width=2)
            fl = self.flag(code, 104)
            if fl: img.alpha_composite(fl, (64, cy + 18))
            d = ImageDraw.Draw(img)
            d.text((190, cy + 40), f"Nhỏ thứ {cur + 1}", font=F(SB, 30), fill=(150, 160, 180, 255), anchor="lm")
            nf = 56
            while F(B, nf).getlength(name) > 520 and nf > 30: nf -= 2
            d.text((190, cy + 95), name, font=F(B, nf), fill=WHITE + (255,), anchor="lm")
            af = (f"{a:.2f}".rstrip("0").rstrip(".").replace(".", ",") if a < 10 else f"{a:,.0f}".replace(",", "."))
            partial = cur == len(self.bounds) - 1 and self.bounds[cur][1] - self.bounds[cur][0] < a - 1e-6
            if partial and u >= 1:
                af2 = f"+{round((self.bounds[cur][1] - self.bounds[cur][0]) / a * 100)}%"
                d.text((W - 70, cy + 70), af2, font=F(B, 62), fill=GOLD + (255,), anchor="rm")
            else:
                d.text((W - 140, cy + 70), af, font=F(B, 58), fill=GOLD + (255,), anchor="rm")
                d.text((W - 70, cy + 78), "km²", font=F(SB, 30), fill=(220, 220, 225, 255), anchor="rm")
            d.text((W / 2, 1540), name, font=F(B, 64), fill=GOLD + (255,), anchor="mm")
        d.text((W / 2, 1615), "Diện tích: số liệu Liên Hợp Quốc · mỗi lớp cát chỉ đúng về diện tích", font=F(SB, 26), fill=(170, 175, 190, 255), anchor="mm")
        for sg in self.segs:
            if not (sg["t0"] - 0.1 <= t <= sg["t1"] + 0.1): continue
            a = E.win(t, sg["t0"] + 0.15, sg["t1"] - 0.1, 0.3)
            if sg["kind"] == "hook": self.caption(img, sg["cap"], E.win(t, 0.3, sg["t1"] - 0.1, 0.4), 1745, F(B, 54))
            elif sg["kind"] == "beat": self.caption(img, sg["cap"], a, 1745, F(B, 44))
            else:
                if sg.get("outro"): self.caption(img, sg["outro"], E.ease((t - sg["t0"] - 0.2) / 0.5), 1700, F(B, 54), box=False)
                self.caption(img, sg["cap"], E.ease((t - sg["t0"] - 1.2) / 0.5), 1810, F(B, 40))
        return img.convert("RGB")

def voice(spec, cache):
    import copy
    sp = copy.deepcopy(spec); clips = []; lead, tail = 0.25, 0.45
    p, dd = E.tts(E.narr_text(sp["hook"].get("say", sp["hook"]["text"])), cache); sp["hook"]["dur"] = max(sp["hook"]["dur"], lead + dd + tail); clips.append((lead, p)); t = sp["hook"]["dur"]
    for b in sp["beats"]:
        p, dd = E.tts(E.narr_text(b.get("say", b["cap"])), cache); b["dur"] = max(b["dur"], lead + dd + tail); clips.append((t + lead, p)); t += b["dur"]
    n = sp["next"]; txt = n.get("say") or ((n.get("outro") or "") + " " + n["text"])
    p, dd = E.tts(E.narr_text(txt), cache); n["dur"] = max(n["dur"], lead + dd + 0.8); clips.append((t + lead, p))
    return sp, clips

def _part(args):
    spec, a, b, out = args; ep = Sand(spec)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(a, b): p.stdin.write(ep.frame(k / FPS).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    work = os.path.splitext(out)[0] + "_parts"; os.makedirs(work, exist_ok=True)
    spec, clips = voice(spec, os.path.join(work, "voice")); ep = Sand(spec)
    if len(sys.argv) > 3 and sys.argv[3] == "test":
        ts = [float(x) for x in sys.argv[4:]]; ims = [ep.frame(x).resize((360, 640)) for x in ts]
        sh = Image.new("RGB", (360 * len(ims), 640))
        for i, im in enumerate(ims): sh.paste(im, (i * 360, 0))
        sh.save("test.jpg", quality=85); print("dur", round(ep.dur, 2), [round(s["t0"], 1) for s in ep.segs]); sys.exit()
    from multiprocessing import Pool
    nf = int(round(ep.dur * FPS)); ch = max(4, os.cpu_count() or 2); bd = [round(nf * i / ch) for i in range(ch + 1)]
    with Pool(os.cpu_count()) as pool: parts = pool.map(_part, [(spec, bd[i], bd[i + 1], f"{work}/p{i:02d}.mp4") for i in range(ch)])
    with open(f"{work}/list.txt", "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{work}/list.txt", "-c", "copy", f"{work}/silent.mp4"])
    E.music(ep.dur, f"{work}/music.wav", seed=spec.get("music_seed", 1), cuts=[s["t0"] for s in ep.segs[1:]])
    E.mix_voice(f"{work}/music.wav", clips, f"{work}/mix.wav")
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/silent.mp4", "-i", f"{work}/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out])
    print("rendered", out, round(ep.dur, 2))
