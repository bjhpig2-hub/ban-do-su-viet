"""True-size Short v2: satellite-style Mercator world (Blue Marble colour), Việt Nam moved onto countries
that are highlighted with their real area.  usage: python3 merc2.py test|short specs/merc_002.json [t...|out.mp4]"""
import os, sys, json, math
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import engine as E, merc
from merc import merc_y, mover, parea, HS, TS
from PIL import Image, ImageDraw, ImageFilter
Image.MAX_IMAGE_PIXELS = None
GOLD = (246, 196, 72); RED = (225, 70, 58); WHITE = (250, 247, 240)
_BM = None
def bm():
    global _BM
    if _BM is None: _BM = np.asarray(Image.open(os.path.join(HERE, "data", "bm4k.jpg")).convert("RGB")).astype(np.float32)
    return _BM

def countries():
    js = json.load(open(os.path.join(HERE, "data", "ne_50m_admin_0_countries.geojson"))); out = {}
    for f in js["features"]:
        g = f["geometry"]; P = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        out[f["properties"]["ADMIN"]] = [p[0] for p in P]
    return out

class Merc2(merc.Merc):
    def __init__(self, spec, fmt):
        super().__init__(spec, fmt); self.C = countries()

    def frame(self, t):
        cam = self.camera_at(t); W, H = self.W, self.H; cl, cla, w = cam; s = W / w
        # --- satellite background (reprojected each frame) ---
        xs = np.arange(W, dtype=np.float32); ys = np.arange(H, dtype=np.float32)
        lon = cl + (xs - W / 2) / s
        my = merc_y(cla) - (ys - H / 2) / s
        lat = np.degrees(2 * np.arctan(np.exp(np.radians(my))) - np.pi / 2)
        B = bm(); bh, bw = B.shape[:2]
        px = ((lon + 180) % 360) / 360 * bw - 0.5; py = (90 - lat) / 180 * bh - 0.5
        PX, PY = np.meshgrid(px, py)
        col = np.stack([ndimage.map_coordinates(B[..., c], [PY, PX], order=1, mode="wrap") for c in range(3)], -1)
        # crisp land mask from vector coastlines
        lm = Image.new("L", (W, H), 0); ld = ImageDraw.Draw(lm)
        lon0, lon1 = cl - w / 2 - 2, cl + w / 2 + 2; ym, yh = merc_y(cla), H / 2 / s
        for r, (x0, x1, y0, y1) in zip(self.world, self.bb):
            if x1 < lon0 or x0 > lon1 or merc_y(y1) < ym - yh - 2 or merc_y(y0) > ym + yh + 2: continue
            pts = [self.xy(a, b, cam) for a, b in r]
            if len(pts) > 2: ld.polygon(pts, fill=255)
        m = np.asarray(lm.filter(ImageFilter.GaussianBlur(0.7))).astype(np.float32)[..., None] / 255
        lum = col.mean(-1, keepdims=True)
        land = np.clip((col - 110) * 1.18 + 110, 0, 255) * 0.92
        sea = np.array([8, 20, 40], np.float32) + (lum - 40) * np.array([0.10, 0.20, 0.35])
        arr = sea * (1 - m) + land * m
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        d = ImageDraw.Draw(img)
        y = self.xy(0, 0, cam)[1]
        if 0 <= y <= H:
            d.line([(0, y), (W, y)], fill=GOLD + (170,), width=3)
            if 40 <= y <= H - 40: d.text((30, y - 44), "XÍCH ĐẠO", font=self.f.small, fill=GOLD + (255,), stroke_width=3, stroke_fill=(0, 0, 0))
        edge = lm.filter(ImageFilter.FIND_EDGES).point(lambda v: 150 if v > 60 else 0)
        img = Image.composite(Image.new("RGBA", (W, H), (205, 222, 232, 255)), img, edge)
        seg = next((x for x in self.segs if x["t0"] <= t < x["t1"]), self.segs[-1])
        beats = [x for x in self.segs if x["kind"] == "beat"]
        beat = self.spec["beats"][beats.index(seg)] if seg["kind"] == "beat" else {}
        a_in = E.ease((t - seg["t0"] - 0.3) / 0.6)
        # --- highlighted comparison country ---
        hl = beat.get("hl")
        if hl and hl in self.C:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
            for r in self.C[hl]:
                pts = [self.xy(a, b, cam) for a, b in r]
                if len(pts) > 2:
                    dd.polygon(pts, fill=(255, 220, 120, int(45 * a_in)))
                    dd.line(pts + [pts[0]], fill=(255, 225, 140, int(255 * a_in)), width=5)
            self.add_glow(img, lay, 12, 1.2)
        # --- Việt Nam (home ghost + moving copy) ---
        pos = self.target_at(t, "vn", self.vn_c)
        moved = abs(pos[0] - self.vn_c[0]) + abs(pos[1] - self.vn_c[1]) > 0.05
        if moved: self.draw_shape(img, self.vn, cam, GOLD, (255, 230, 160), 0.35)
        mv = mover(self.vn_c, pos); rings = [mv(r) for r in self.vn]
        self.draw_shape(img, rings, cam, RED, (255, 235, 225), 1.0, extra=mv(HS + TS))
        xs_ = [self.xy(a, b, cam) for r in rings for a, b in r]
        cx = sum(p[0] for p in xs_) / len(xs_); top = min(p[1] for p in xs_)
        if seg["kind"] == "beat" and moved and not beat.get("gl") and not getattr(self, "thumb", False):
            ratio = sum(parea(r) for r in rings) / self.vn_area0
            self.label(img, (cx, max(250, top - 10)), "Việt Nam ×" + f"{ratio:.1f}".replace(".", ","), 1.0, color=(255, 255, 255), bg=(150, 40, 32), dy=-30)
        elif seg["kind"] == "beat" and not moved and beat.get("vn_tag"):
            self.label(img, (cx, max(250, top - 10)), beat["vn_tag"], 1.0, color=(255, 255, 255), bg=(150, 40, 32), dy=-30)
        if hl and hl in self.C and beat.get("hl_label"):
            lx, ly = self.xy(*beat["hl_label_pos"], cam)
            hw_ = self.f.lab.getlength(beat["hl_label"]) / 2 + 30
            lx = min(max(lx, hw_), W - hw_); ly = min(max(ly, 300), H - 700)
            self.label(img, (lx, ly), beat["hl_label"], a_in, color=(30, 22, 6), bg=(255, 214, 110), dy=0)
        # Greenland copy for the last comparison
        if beat.get("gl"):
            gpos = self.target_at(t, "gl", self.gl_c)
            self.draw_shape(img, self.gl, cam, (120, 190, 235), (220, 240, 255), 0.8)
            g = mover(self.gl_c, gpos); self.draw_shape(img, [g(r) for r in self.gl], cam, (120, 190, 235), (220, 240, 255), 1.0)
        if getattr(self, "thumb", False): return img.convert("RGB")
        # continent chip
        hd = ImageDraw.Draw(img)
        tw = self.f.lab.getlength("BẢN ĐỒ CŨNG BIẾT NÓI DỐI")
        hd.rounded_rectangle([W / 2 - tw / 2 - 28, 118, W / 2 + tw / 2 + 28, 184], 30, fill=(12, 16, 22, 215))
        hd.text((W / 2, 150), "BẢN ĐỒ CŨNG BIẾT NÓI DỐI", font=self.f.lab, fill=(240, 226, 186, 255), anchor="mm")
        if beat.get("chip"):
            cw = self.f.chip.getlength(beat["chip"])
            hd.rounded_rectangle([40, 210, 40 + cw + 44, 266], 28, fill=(200, 50, 45, int(235 * a_in)))
            hd.text((62, 238), beat["chip"], font=self.f.chip, fill=(255, 255, 255, int(255 * a_in)), anchor="lm")
        out = img; cap_y = 1330
        for sg in self.segs:
            if not (sg["t0"] - 0.1 <= t <= sg["t1"] + 0.1): continue
            a = E.win(t, sg["t0"] + 0.15, sg["t1"] - 0.1, 0.3)
            if sg["kind"] == "hook": self.caption(out, sg["cap"], E.win(t, 0.5, sg["t1"] - 0.1, 0.4), 1180, self.f.hook)
            elif sg["kind"] == "beat": self.caption(out, sg["cap"], a, beat.get("cap_y", cap_y) if sg is seg else cap_y, self.f.cap)
            elif sg.get("outro"):
                self.caption(out, sg["outro"], E.ease((t - sg["t0"] - 0.2) / 0.5), 1060, self.f.hook, box=False, maxw=940, lh=1.25)
                self.caption(out, sg["cap"], E.ease((t - sg["t0"] - 1.4) / 0.5), 1420, self.f.cap, maxw=1010)
        return out.convert("RGB")

if __name__ == "__main__":
    mode, spec = sys.argv[1], json.load(open(sys.argv[2]))
    E.Episode = Merc2
    if mode == "test":
        spec, _ = E.apply_voice(spec, "short", os.path.join(HERE, "out", "voice_test"))
        ep = Merc2(spec, "short"); segs = ep.segs
        idx = [int(x) for x in sys.argv[3].split(",")]
        ims = [ep.frame(segs[i]["t0"] + 0.75 * (segs[i]["t1"] - segs[i]["t0"])).resize((360, 640)) for i in idx]
        sh = Image.new("RGB", (360 * len(ims), 640))
        for i, im in enumerate(ims): sh.paste(im, (i * 360, 0))
        sh.save(os.path.join(HERE, "test.jpg"), quality=85); print("dur", round(ep.dur, 1))
    else:
        print("rendered", sys.argv[3], round(E.render(spec, "short", sys.argv[3]), 2))
