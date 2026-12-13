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
MY0, MH = 250, 1060          # map rectangle on screen (y from MY0, height MH, full width)
K = 2                        # base raster scale
BW, BH = W * K, MH * K
def XY(lon, lat): return (W / 2 + (lon - LON0) * C * S, YC - (lat - LAT0) * S)
def XYb(lon, lat):
    x, y = XY(lon, lat); return (x * K, (y - MY0) * K)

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
        m = Image.new("L", (BW, BH), 0); d = ImageDraw.Draw(m)
        for r in self.rings: d.polygon([XYb(*p) for p in r], fill=255)
        mask = np.asarray(m) > 127
        ys, xs = np.nonzero(mask); y1 = ys.max(); self.ybot = y1
        cen = np.zeros(BH); hw = np.ones(BH)
        for y in np.unique(ys):
            row = xs[ys == y]; cen[y] = row.mean(); hw[y] = max(8, (row.max() - row.min()) / 2)
        self.cen = cen
        rng = np.random.RandomState(7)
        bell = np.exp(-((xs - cen[ys]) / (0.8 * hw[ys])) ** 2)
        key = (y1 - ys) - 22 * K * bell + rng.uniform(-2.5 * K, 2.5 * K, len(ys))
        order = np.argsort(key)
        self.py, self.px = ys[order], xs[order]
        lat = LAT0 + (YC - (self.py / K + MY0)) / S
        w = np.cos(np.radians(lat)); w = w * self.total / w.sum(); self.cum = np.cumsum(w)
        acc, self.bounds = 0.0, []
        for name, code, a in self.countries:
            lo = acc; acc = min(self.total, acc + a); self.bounds.append((lo, acc))
            if acc >= self.total - 1e-6: break
        edges = np.array([b[1] for b in self.bounds])
        self.cid = np.minimum(np.searchsorted(edges, self.cum, side="left"), len(self.bounds) - 1)
        # grains: 2x2 blocks share one brightness so the sand reads as grains
        gk = rng.uniform(0.74, 1.14, (BH // 2 + 1, BW // 2 + 1))
        grain = gk[self.py // 2, self.px // 2][:, None]
        pal = np.array([PAL[i % len(PAL)] for i in range(len(self.bounds))], float)
        self.rgb = np.clip(pal[self.cid] * grain, 0, 255).astype(np.uint8)
        base = Image.new("RGB", (BW, BH), BG)
        arr = np.asarray(base).copy()
        arr[ys, xs] = np.clip(np.array(LAND, float)[None, :] * gk[ys // 2, xs // 2][:, None] * 0.6 + np.array(LAND) * 0.4, 0, 255).astype(np.uint8)
        self.base = arr
        # static overlay (coast, islands, sea labels) drawn at 2x
        ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for r in self.rings:
            pts = [XYb(*p) for p in r]; od.line(pts + [pts[0]], fill=EDGE + (255,), width=2 * K)
        for lo, la in HS + TS:
            x, y = XYb(lo, la); od.ellipse([x - 4 * K, y - 4 * K, x + 4 * K, y + 4 * K], fill=EDGE + (255,))
        x, y = XYb(112.0, 17.5); od.text((x, y), "Hoàng Sa", font=F(SB, 26 * K), fill=EDGE + (255,), anchor="mm")
        x, y = XYb(114.2, 12.0); od.text((x, y), "Trường Sa", font=F(SB, 26 * K), fill=EDGE + (255,), anchor="mm")
        x, y = XYb(112.4, 14.0); od.text((x, y), "BIỂN ĐÔNG", font=F(B, 32 * K), fill=(90, 130, 180, 255), anchor="mm")
        self.overlay = ov
        # label anchors
        self.anchor = {}
        for i in range(len(self.bounds)):
            sel = self.cid == i
            if sel.sum() > 30: self.anchor[i] = (self.px[sel].mean(), self.py[sel].mean(), sel.sum())
        self.flags = {}
        self.build_timeline()
        self.track()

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

    def surface(self, t):
        filled, cur, u = self.state(t)
        n = int(np.searchsorted(self.cum, filled - 1e-9, side="right")) if cur >= 0 else 0
        return filled, cur, u, n

    def track(self):
        nf = int(self.dur * FPS) + 2; cams = []; full = (BW / 2, BH / 2, BH)
        cx, cy, h = full
        for k in range(nf):
            t = k / FPS; filled, cur, u, n = self.surface(t + 0.25)
            if cur < 0 or n == 0: tgt = full
            else:
                ys = self.py[max(0, n - 200):n].mean()
                hf = self.ybot - ys
                th = min(BH, max(150, hf * 2.3 + 170))
                tcy = ys + th * 0.08
                tcx = self.cen[int(min(self.ybot, max(0, ys)))]
                tgt = (tcx, tcy, th)
            a = 0.07 if k else 1.0
            lh = math.log(h) + (math.log(tgt[2]) - math.log(h)) * a; h = math.exp(lh)
            cx += (tgt[0] - cx) * a; cy += (tgt[1] - cy) * a
            cams.append((cx, cy, h))
        self.cams = cams

    def view(self, t):
        cx, cy, h = self.cams[min(len(self.cams) - 1, int(t * FPS))]
        w = h * BW / BH
        x0 = min(max(0, cx - w / 2), BW - w); y0 = min(max(0, cy - h / 2), BH - h)
        return x0, y0, w, h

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
        filled, cur, u, n = self.surface(t)
        arr = self.base.copy()
        if n: arr[self.py[:n], self.px[:n]] = self.rgb[:n]
        x0, y0, vw, vh = self.view(t); zs = W / vw          # screen px per base px
        box = (int(x0), int(y0), int(x0 + vw), int(y0 + vh))
        mp = Image.fromarray(arr).convert("RGBA"); mp.alpha_composite(self.overlay)
        mp = mp.crop(box).resize((W, MH), Image.BILINEAR)
        img = Image.new("RGBA", (W, H), BG + (255,)); img.paste(mp, (0, MY0))
        d = ImageDraw.Draw(img)
        def scr(bx, by): return ((bx - box[0]) * W / (box[2] - box[0]), MY0 + (by - box[1]) * MH / (box[3] - box[1]))
        if cur >= 0 and u < 1.0 and n > 0:
            sx, sy = scr(self.px[n - 1], self.py[max(0, n - 1)])
            col = PAL[cur % len(PAL)]; lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            top = max(MY0, sy - 520)
            gr = max(3.0, min(9.0, 2.2 * zs))
            for k in range(170):
                ph = (t * 2.0 + k / 170.0) % 1.0
                yy = top + (sy - top) * ph ** 1.6
                rnd = (math.sin(k * 12.9898 + 78.233) * 43758.5453) % 1.0 * 2 - 1
                xx = sx + rnd * (6 + 26 * ph * ph)
                r = gr * (0.7 + 0.15 * (k % 3))
                ld.ellipse([xx - r, yy - r, xx + r, yy + r], fill=col + (235,))
            img.alpha_composite(lay)
            d = ImageDraw.Draw(img)
        placed = []
        for i in sorted(self.anchor, key=lambda k: -self.anchor[k][2]):
            ax, ay, cnt = self.anchor[i]
            if i > cur or (i == cur and u < 0.98): continue
            area_px = cnt * zs * zs
            if area_px < 1800: continue
            ax, ay = scr(ax, ay)
            if not (MY0 + 20 < ay < MY0 + MH - 20 and 30 < ax < W - 30): continue
            name = self.countries[i][0]; f = F(B, 32 if area_px > 9000 else 24)
            bw, bh = f.getlength(name) / 2 + 6, f.size / 2 + 4
            bx = (ax - bw, ay - bh, ax + bw, ay + bh)
            if any(not (bx[2] < b[0] or bx[0] > b[2] or bx[3] < b[1] or bx[1] > b[3]) for b in placed): continue
            placed.append(bx)
            d.text((ax, ay), name, font=f, fill=WHITE + (255,), anchor="mm", stroke_width=3, stroke_fill=(15, 15, 20))
        zoom = BH / vh
        if zoom > 1.15:
            d.rounded_rectangle([40, MY0 + 10, 210, MY0 + 60], 25, fill=(14, 20, 34, 220))
            d.text((125, MY0 + 35), f"🔍 ×{zoom:.1f}".replace(".", ",").replace("🔍 ", "Phóng "), font=F(SB, 26), fill=(200, 205, 215, 255), anchor="mm")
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
