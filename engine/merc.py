"""World Mercator 'true size' Shorts: move a country's outline around a Mercator world map.
usage: python3 merc.py test specs/merc_NNN.json t1 t2 ...   |   python3 merc.py short specs/merc_NNN.json out/x.mp4
Beat keys: cam [lon,lat,width_deg], cap, say, vn [lon,lat] (target centroid for the moving shape),
           gl [lon,lat] (show Greenland moved there), home (show the faint home outline, default true)."""
import os, sys, json, math, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import engine as E
from PIL import Image, ImageDraw, ImageFilter

DATA = os.path.join(HERE, "data", "ne_50m_admin_0_countries.geojson")
LAND = (222, 204, 160); LAND_EDGE = (186, 164, 118); SEA = (18, 38, 60); GRID = (60, 90, 120)
GOLD = (246, 196, 72); RED = (214, 70, 58)
# Hoàng Sa / Trường Sa (approximate island points) travel with Việt Nam
HS = [(111.2, 16.5), (111.6, 16.9), (112.3, 16.8), (112.0, 16.2), (111.75, 15.8), (112.6, 16.5)]
TS = [(114.3, 10.4), (113.9, 9.9), (114.8, 10.8), (115.5, 9.8), (114.1, 8.9), (112.8, 8.6), (114.6, 11.2)]

def merc_y(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))

def load():
    js = json.load(open(DATA)); world, shapes = [], {}
    for f in js["features"]:
        name = f["properties"]["ADMIN"]; g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = [p[0] for p in polys]
        world += rings
        if name in ("Vietnam", "Greenland"): shapes[name] = rings
    return world, shapes

def to3(lon, lat):
    lo, la = math.radians(lon), math.radians(lat)
    return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])

def rot(axis, ang):
    axis = axis / np.linalg.norm(axis); x, y, z = axis; c, s = math.cos(ang), math.sin(ang); C = 1 - c
    return np.array([[c + x*x*C, x*y*C - z*s, x*z*C + y*s], [y*x*C + z*s, c + y*y*C, y*z*C - x*s], [z*x*C - y*s, z*y*C + x*s, c + z*z*C]])

def mover(c0, c1):
    """Rigid rotation on the sphere: slide along c0's meridian to c1's latitude, then spin around the pole."""
    lo0 = math.radians(c0[0]); east = np.array([-math.sin(lo0), math.cos(lo0), 0.0])
    R1 = rot(east, -math.radians(c1[1] - c0[1]))
    R2 = rot(np.array([0, 0, 1.0]), math.radians(c1[0] - c0[0]))
    R = R2 @ R1
    if np.linalg.norm(R @ to3(*c0) - to3(*c1)) > 1e-6:  # fix sign convention once
        R1 = rot(east, math.radians(c1[1] - c0[1])); R = R2 @ R1
    def f(pts):
        a = np.array([to3(lo, la) for lo, la in pts]) @ R.T
        return [(math.degrees(math.atan2(v[1], v[0])), math.degrees(math.asin(max(-1, min(1, v[2]))))) for v in a]
    return f

def centroid(rings):
    a = max(rings, key=len); xs = [p[0] for p in a]; ys = [p[1] for p in a]
    return (sum(xs) / len(xs), sum(ys) / len(ys))

def parea(pts):
    xs = np.array([p[0] for p in pts]); ys = np.array([merc_y(p[1]) for p in pts])
    return 0.5 * abs(np.dot(xs, np.roll(ys, 1)) - np.dot(ys, np.roll(xs, 1)))

class Merc(E.Episode):
    def __init__(self, spec, fmt):
        super().__init__(spec, fmt)
        self.world, sh = load()
        self.vn = [r for r in sh["Vietnam"] if len(r) > 3]; self.gl = sh["Greenland"]
        self.vn_c = centroid(self.vn); self.gl_c = centroid(self.gl)
        self.vn_area0 = sum(parea(r) for r in self.vn)
        bb = []
        for r in self.world:
            xs = [p[0] for p in r]; ys = [p[1] for p in r]; bb.append((min(xs), max(xs), min(ys), max(ys)))
        self.bb = bb

    def xy(self, lon, lat, cam):
        cl, cla, w = cam; s = self.W / w
        return (self.W / 2 + (lon - cl) * s, self.H / 2 - (merc_y(lat) - merc_y(cla)) * s)

    def target_at(self, t, key, home):
        pos = home; prev = home
        for s, b in zip([x for x in self.segs if x["kind"] == "beat"], self.spec["beats"]):
            tgt = b.get(key)
            if t < s["t0"]: break
            if tgt is None: pos = prev if key == "vn" else home; continue
            u = E.ease((t - s["t0"]) / 2.0)
            if prev is None: prev = home
            pos = (E.lerp(prev[0], tgt[0], u), E.lerp(prev[1], tgt[1], u))
            if t >= s["t0"] + 2.0: prev = tuple(tgt)
            else: prev = tuple(tgt) if t >= s["t1"] else prev
            if t < s["t1"]: return pos
        return pos

    def draw_shape(self, img, rings, cam, fill, edge, a, extra=()):
        lay = self.layer(); d = ImageDraw.Draw(lay)
        for r in rings:
            pts = [self.xy(lo, la, cam) for lo, la in r]
            d.polygon(pts, fill=fill + (int(170 * a),))
            d.line(pts + [pts[0]], fill=edge + (int(255 * a),), width=4)
        for lo, la in extra:
            x, y = self.xy(lo, la, cam); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=edge + (int(255 * a),))
        self.add_glow(img, lay, 10, 1.0)

    def frame(self, t):
        cam = self.camera_at(t)
        W, H = self.W, self.H
        img = Image.new("RGBA", (W, H), SEA + (255,)); d = ImageDraw.Draw(img)
        cl, cla, w = cam; s = W / w
        lon0, lon1 = cl - w / 2 - 2, cl + w / 2 + 2
        ym, yh = merc_y(cla), H / 2 / s
        # graticule
        for la in (-60, -30, 0, 30, 60):
            y = self.xy(0, la, cam)[1]
            if 0 <= y <= H:
                d.line([(0, y), (W, y)], fill=(GOLD if la == 0 else GRID) + (255,), width=3 if la == 0 else 2)
        # land (no borders)
        for r, (x0, x1, y0, y1) in zip(self.world, self.bb):
            if x1 < lon0 or x0 > lon1: continue
            if merc_y(y1) < ym - yh - 2 or merc_y(y0) > ym + yh + 2: continue
            pts = [self.xy(lo, la, cam) for lo, la in r]
            if len(pts) > 2: d.polygon(pts, fill=LAND + (255,))
        y = self.xy(0, 0, cam)[1]
        if 40 <= y <= H - 40:
            d.text((30, y - 44), "XÍCH ĐẠO", font=self.f.small, fill=GOLD + (255,))
        # Việt Nam (home ghost + moving copy)
        seg = next((x for x in self.segs if x["t0"] <= t < x["t1"]), self.segs[-1])
        bi = [x for x in self.segs if x["kind"] == "beat"].index(seg) if seg["kind"] == "beat" else -1
        beat = self.spec["beats"][bi] if bi >= 0 else {}
        pos = self.target_at(t, "vn", self.vn_c)
        moved = abs(pos[0] - self.vn_c[0]) + abs(pos[1] - self.vn_c[1]) > 0.05
        if moved:
            self.draw_shape(img, self.vn, cam, GOLD, (255, 230, 160), 0.35)
        mv = mover(self.vn_c, pos)
        rings = [mv(r) for r in self.vn]
        self.draw_shape(img, rings, cam, RED, (255, 210, 190), 1.0, extra=mv(HS + TS))
        if moved and seg["kind"] == "beat" and not beat.get("gl") and not getattr(self, "thumb", False):
            ratio = sum(parea(r) for r in rings) / self.vn_area0
            txt = "×" + (f"{ratio:.1f}".replace(".", ","))
            xs = [self.xy(lo, la, cam) for r in rings for lo, la in r]
            cx = sum(p[0] for p in xs) / len(xs); top = min(p[1] for p in xs)
            self.label(img, (cx, max(160, top - 10)), txt, 1.0, color=(255, 255, 255), bg=(150, 40, 32), dot=None, dy=-30)
        # Greenland comparison
        gpos = self.target_at(t, "gl", self.gl_c)
        if gpos is not None and beat.get("gl"):
            self.draw_shape(img, self.gl, cam, (120, 190, 235), (220, 240, 255), 0.8)
            g = mover(self.gl_c, gpos); grings = [g(r) for r in self.gl]
            self.draw_shape(img, grings, cam, (120, 190, 235), (220, 240, 255), 1.0)
        # header
        hd = ImageDraw.Draw(img)
        if getattr(self, "thumb", False): return img.convert("RGB")
        tw = self.f.lab.getlength("BẢN ĐỒ CŨNG BIẾT NÓI DỐI")
        hd.rounded_rectangle([W / 2 - tw / 2 - 28, 118, W / 2 + tw / 2 + 28, 184], 30, fill=(12, 16, 22, 210))
        hd.text((W / 2, 150), "BẢN ĐỒ CŨNG BIẾT NÓI DỐI", font=self.f.lab, fill=(235, 220, 180, 255), anchor="mm")
        # captions (reuse engine logic)
        out = img
        cap_y = 1330 if self.fmt == "short" else 905
        for sg in self.segs:
            if not (sg["t0"] - 0.1 <= t <= sg["t1"] + 0.1): continue
            a = E.win(t, sg["t0"] + 0.15, sg["t1"] - 0.1, 0.3)
            if sg["kind"] == "hook": self.caption(out, sg["cap"], E.win(t, 0.5, sg["t1"] - 0.1, 0.4), 1180, self.f.hook)
            elif sg["kind"] == "beat": self.caption(out, sg["cap"], a, beat.get("cap_y", cap_y) if sg is seg else cap_y, self.f.cap)
            else:
                if sg.get("outro"):
                    self.caption(out, sg["outro"], E.ease((t - sg["t0"] - 0.2) / 0.5), 1060, self.f.hook, box=False, maxw=940, lh=1.25)
                    self.caption(out, sg["cap"], E.ease((t - sg["t0"] - 1.4) / 0.5), 1420, self.f.cap, maxw=1010)
        return out.convert("RGB")

E.Episode_orig = E.Episode
if __name__ == "__main__":
    mode, spec = sys.argv[1], json.load(open(sys.argv[2]))
    E.Episode = Merc  # render() and workers build Merc episodes
    if mode == "test":
        spec, _ = E.apply_voice(spec, "short", os.path.join(HERE, "out", "voice_test"))
        ep = Merc(spec, "short"); ts = [float(x) for x in sys.argv[3:]]
        ims = [ep.frame(x).resize((360, 640)) for x in ts]
        sh = Image.new("RGB", (360 * len(ims), 640))
        for i, im in enumerate(ims): sh.paste(im, (i * 360, 0))
        sh.save(os.path.join(HERE, "test.jpg"), quality=85)
        print("duration", round(ep.dur, 2), [round(x["t0"], 1) for x in ep.segs])
    else:
        print("rendered", sys.argv[3], round(E.render(spec, "short", sys.argv[3]), 2))
