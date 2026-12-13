"""'Fill Việt Nam with the smallest countries' Short. usage: python3 fill.py specs/fill_001.json out/x.mp4 [test t1 t2 ...]"""
import os, sys, json, math, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import engine as E
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
SEA = (14, 26, 42); LAND = (36, 52, 74); EDGE = (230, 214, 170); GOLD = (246, 196, 72); WHITE = (250, 247, 240)
PAL = [(231, 76, 60), (52, 152, 219), (46, 204, 113), (155, 89, 182), (241, 196, 15), (230, 126, 34), (26, 188, 156),
       (236, 112, 160), (93, 173, 226), (171, 200, 66), (199, 120, 221), (240, 150, 90)]
HS = [(111.2, 16.5), (111.6, 16.9), (112.3, 16.8), (112.0, 16.2), (111.75, 15.8), (112.6, 16.5)]
TS = [(114.3, 10.4), (113.9, 9.9), (114.8, 10.8), (115.5, 9.8), (114.1, 8.9), (112.8, 8.6), (114.6, 11.2)]
LON0, LAT0, S = 109.0, 15.9, 74.0   # centre and px per degree of latitude
C = math.cos(math.radians(16))
def XY(lon, lat): return (W / 2 + (lon - LON0) * C * S, 900 - (lat - LAT0) * S)

def F(name, size):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_axes([800])
    except Exception: pass
    return f

def vn_rings():
    js = json.load(open(os.path.join(HERE, "data", "ne_50m_admin_0_countries.geojson")))
    f = next(x for x in js["features"] if x["properties"]["ADMIN"] == "Vietnam")
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [p[0] for p in polys]

class Fill:
    def __init__(self, spec):
        self.spec = spec
        self.rings = vn_rings()
        m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
        for r in self.rings: d.polygon([XY(*p) for p in r], fill=255)
        self.mask = np.asarray(m) > 127
        rows = np.where(self.mask.any(1))[0]; self.y0, self.y1 = rows.min(), rows.max()
        # km² per pixel row (equirectangular local scale), normalised to the official area
        lat = LAT0 + (900 - np.arange(H) - 0.5) / S
        px_km2 = (1 / (C * S) * 111.32 * np.cos(np.radians(lat))) * (1 / S * 110.57)
        row_km2 = self.mask.sum(1) * px_km2
        self.total = spec["total"]; row_km2 *= self.total / row_km2.sum()
        # fill from the bottom (Cà Mau) upward
        cum = np.cumsum(row_km2[::-1])[::-1]       # area at or below each row
        self.cum = cum
        self.countries = spec["countries"]
        acc, self.bounds = 0.0, []
        for name, a in self.countries:
            lo = acc; acc = min(self.total, acc + a); self.bounds.append((lo, acc))
            if acc >= self.total: break
        self.build_timeline()
        self.f_hook, self.f_cap = F("BeVietnamPro-Bold.ttf", 66), F("BeVietnamPro-Bold.ttf", 50)
        self.f_big, self.f_mid, self.f_small = F("BeVietnamPro-Bold.ttf", 120), F("BeVietnamPro-Bold.ttf", 40), F("BeVietnamPro-SemiBold.ttf", 30)
        self.f_lab = F("BeVietnamPro-Bold.ttf", 30)

    def build_timeline(self):
        sp, t = self.spec, 0.0
        self.segs = [dict(kind="hook", t0=0, t1=sp["hook"]["dur"], cap=sp["hook"]["text"])]; t = sp["hook"]["dur"]
        self.ctime = {}
        for b in sp["beats"]:
            s = dict(kind="beat", t0=t, t1=t + b["dur"], cap=b["cap"]); self.segs.append(s)
            a, z = b.get("from", 0), b.get("to", 0)
            if z > a:
                span = b["dur"] - 0.6
                for k, i in enumerate(range(a, z)):
                    self.ctime[i] = t + 0.25 + span * (k / max(1, z - a)) ** b.get("ease", 1.0)
            t += b["dur"]
        n = sp["next"]; self.segs.append(dict(kind="next", t0=t, t1=t + n["dur"], cap=n["text"], outro=n.get("outro")))
        self.dur = t + n["dur"]

    def level(self, t):
        """filled area (km²) and index of the country being filled"""
        filled, cur = 0.0, -1
        for i, (lo, hi) in enumerate(self.bounds):
            ti = self.ctime.get(i)
            if ti is None or t < ti: break
            u = E.easeo(min(1, (t - ti) / 0.35)); filled = lo + (hi - lo) * u; cur = i
        return filled, cur

    def caption(self, img, text, a, y, font, box=True, maxw=940):
        tmp = E.Episode.__new__(E.Episode); tmp.W, tmp.H, tmp.k = W, H, 1.0
        tmp.layer = lambda: Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tmp.rich_lines = E.Episode.rich_lines.__get__(tmp)
        E.Episode.caption(tmp, img, text, a, y, font, box=box, maxw=maxw)

    def frame(self, t):
        img = Image.new("RGBA", (W, H), SEA + (255,))
        filled, cur = self.level(t)
        # base land
        col = np.zeros((H, W, 4), np.uint8); col[self.mask] = LAND + (255,)
        # bands
        labels = []
        for i, (lo, hi) in enumerate(self.bounds):
            if i > cur: break
            top_area = min(hi, filled) if i == cur else hi
            sel = (self.cum > lo) & (self.cum - 0 <= 1e18)
            rows = np.where((self.cum > lo) & (self.cum <= top_area + 1e-9) | ((self.cum > top_area) & (np.roll(self.cum, -1) < top_area) & (self.cum > lo)))[0]
            if len(rows) == 0: continue
            c = PAL[i % len(PAL)]
            band = np.zeros((H, W), bool); band[rows] = True; band &= self.mask
            col[band] = c + (255,)
            if len(rows) >= 34 and i < cur + 1:
                labels.append((i, rows))
        lay = Image.fromarray(col, "RGBA"); img.alpha_composite(lay)
        d = ImageDraw.Draw(img)
        for r in self.rings:
            pts = [XY(*p) for p in r]; d.line(pts + [pts[0]], fill=EDGE + (255,), width=3)
        for lo, la in HS + TS:
            x, y = XY(lo, la); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=EDGE + (255,))
        x, y = XY(112.0, 17.55); d.text((x, y), "Hoàng Sa", font=self.f_small, fill=EDGE + (255,), anchor="mm")
        x, y = XY(114.2, 12.0); d.text((x, y), "Trường Sa", font=self.f_small, fill=EDGE + (255,), anchor="mm")
        x, y = XY(112.6, 13.9); d.text((x, y), "BIỂN ĐÔNG", font=self.f_mid, fill=(120, 170, 210, 255), anchor="mm")
        for i, rows in labels:
            yc = int(rows.mean()); xs = np.where(self.mask[yc])[0]
            if len(xs) == 0: continue
            # widest run on that row
            runs = np.split(xs, np.where(np.diff(xs) > 1)[0] + 1); run = max(runs, key=len)
            name = self.countries[i][0]; f = self.f_lab
            while f.size > 18 and f.getlength(name) > len(run) - 10: f = F("BeVietnamPro-Bold.ttf", f.size - 2)
            if f.getlength(name) > len(run) - 6: continue
            d.text(((run[0] + run[-1]) / 2, yc), name, font=f, fill=WHITE + (255,), anchor="mm", stroke_width=3, stroke_fill=(20, 20, 24))
        # title
        d.text((W / 2, 120), "LẤP ĐẦY VIỆT NAM", font=F("BeVietnamPro-Bold.ttf", 62), fill=WHITE + (255,), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((W / 2, 196), "bằng các nước nhỏ nhất thế giới", font=self.f_mid, fill=GOLD + (255,), anchor="mm")
        # counter panel (top right, over the sea)
        n_full = sum(1 for i, (lo, hi) in enumerate(self.bounds) if i <= cur and (i < cur or filled >= hi - 1e-6) and hi - lo >= self.countries[i][1] - 1e-6)
        partial = cur == len(self.bounds) - 1 and (self.bounds[cur][1] - self.bounds[cur][0]) < self.countries[cur][1] - 1e-6
        if cur >= 0:
            px, py = 640, 300
            d.rounded_rectangle([px, py, px + 400, py + 300], 30, fill=(10, 14, 22, 225))
            d.text((px + 200, py + 80), f"{n_full}", font=self.f_big, fill=GOLD + (255,), anchor="mm")
            d.text((px + 200, py + 160), "nước", font=self.f_mid, fill=WHITE + (255,), anchor="mm")
            name, a = self.countries[cur]
            af = f"{a:,.2f}".rstrip("0").rstrip(".") if a < 10 else f"{a:,.0f}"
            af = af.replace(",", "X").replace(".", ",").replace("X", ".")
            nf = self.f_small
            while nf.size > 18 and nf.getlength(name) > 370: nf = F("BeVietnamPro-SemiBold.ttf", nf.size - 2)
            d.text((px + 200, py + 218), name, font=nf, fill=PAL[cur % len(PAL)] + (255,), anchor="mm")
            if partial:
                pc = round((filled - self.bounds[cur][0]) / self.countries[cur][1] * 100)
                af = f"+ {pc}% diện tích"
            d.text((px + 200, py + 260), af if partial else f"{af} km²", font=self.f_small, fill=(200, 200, 205, 255), anchor="mm")
            pct = filled / self.total * 100
            bx, by = px, py + 320
            d.rounded_rectangle([bx, by, bx + 400, by + 26], 13, fill=(40, 50, 66, 255))
            d.rounded_rectangle([bx, by, bx + max(26, 400 * pct / 100), by + 26], 13, fill=GOLD + (255,))
            d.text((bx + 200, by + 58), f"{pct:.1f}%".replace(".", ",") + " diện tích", font=self.f_small, fill=WHITE + (255,), anchor="mm")
        # captions
        for sg in self.segs:
            if not (sg["t0"] - 0.1 <= t <= sg["t1"] + 0.1): continue
            a = E.win(t, sg["t0"] + 0.15, sg["t1"] - 0.1, 0.3)
            if sg["kind"] == "hook": self.caption(img, sg["cap"], E.win(t, 0.4, sg["t1"] - 0.1, 0.4), 1660, self.f_hook)
            elif sg["kind"] == "beat": self.caption(img, sg["cap"], a, 1690, self.f_cap)
            else:
                if sg.get("outro"): self.caption(img, sg["outro"], E.ease((t - sg["t0"] - 0.2) / 0.5), 1610, self.f_hook, box=False)
                self.caption(img, sg["cap"], E.ease((t - sg["t0"] - 1.2) / 0.5), 1790, self.f_cap)
        return img.convert("RGB")

def voice(spec, cache):
    import copy
    sp = copy.deepcopy(spec); clips, t = [], 0.0; lead, tail = 0.25, 0.45
    p, dd = E.tts(E.narr_text(sp["hook"].get("say", sp["hook"]["text"])), cache); sp["hook"]["dur"] = max(sp["hook"]["dur"], lead + dd + tail); clips.append((lead, p)); t = sp["hook"]["dur"]
    for b in sp["beats"]:
        p, dd = E.tts(E.narr_text(b.get("say", b["cap"])), cache); b["dur"] = max(b["dur"], lead + dd + tail); clips.append((t + lead, p)); t += b["dur"]
    n = sp["next"]; txt = n.get("say") or ((n.get("outro") or "") + " " + n["text"])
    p, dd = E.tts(E.narr_text(txt), cache); n["dur"] = max(n["dur"], lead + dd + 0.8); clips.append((t + lead, p))
    return sp, clips

def _part(args):
    spec, a, b, out = args; ep = Fill(spec)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(a, b): p.stdin.write(ep.frame(k / FPS).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    work = os.path.splitext(out)[0] + "_parts"; os.makedirs(work, exist_ok=True)
    spec, clips = voice(spec, os.path.join(work, "voice"))
    ep = Fill(spec)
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
