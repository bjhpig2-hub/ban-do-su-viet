"""Builds styled map textures for the Vietnam history series and gives a camera to film them."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

C = math.cos(math.radians(21.0))
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

TEX = {
    # name: (lon0, lon1, lat0, lat1, px per projected unit)
    "A": (92.0, 126.0, 0.0, 32.0, 120),
    "B": (101.5, 110.5, 8.0, 24.5, 400),
}

def _features(path, bbox):
    js = json.load(open(path))
    out = []
    for f in js["features"]:
        g = f["geometry"]
        if g is None: continue
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]] if g["type"] == "Polygon" else None
        if polys is None: continue
        for poly in polys:
            ring = np.array(poly[0])
            if ring[:, 0].max() < bbox[0] or ring[:, 0].min() > bbox[1] or ring[:, 1].max() < bbox[2] or ring[:, 1].min() > bbox[3]:
                continue
            out.append(poly)
    return out

def tex_xy(name, lon, lat):
    lon0, lon1, lat0, lat1, S = TEX[name]
    return ((lon - lon0) * C * S, (lat1 - lat) * S)

def build(name):
    lon0, lon1, lat0, lat1, S = TEX[name]
    tw, th = int((lon1 - lon0) * C * S), int((lat1 - lat0) * S)
    ss = 2
    mask = Image.new("L", (tw * ss, th * ss), 0)
    d = ImageDraw.Draw(mask)
    for poly in _features(f"{DATA}/ne_10m_land.geojson", (lon0, lon1, lat0, lat1)):
        for i, ring in enumerate(poly):
            pts = [tuple(v * ss for v in tex_xy(name, x, y)) for x, y in ring]
            if len(pts) > 2:
                d.polygon(pts, fill=255 if i == 0 else 0)
    for poly in _features(f"{DATA}/ne_10m_lakes.geojson", (lon0, lon1, lat0, lat1)):
        pts = [tuple(v * ss for v in tex_xy(name, x, y)) for x, y in poly[0]]
        if len(pts) > 2: d.polygon(pts, fill=0)
    mask = mask.resize((tw, th), Image.LANCZOS)
    m = np.asarray(mask).astype(np.float32) / 255.0
    rs = np.random.RandomState(4)

    def fbm(scale, octaves=4):
        acc = np.zeros((th, tw), np.float32); amp = 1.0; tot = 0
        for o in range(octaves):
            sh = (max(2, int(th / scale * 2 ** o)), max(2, int(tw / scale * 2 ** o)))
            n = rs.rand(*sh).astype(np.float32)
            n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((tw, th), Image.BICUBIC)).astype(np.float32) / 255
            acc += n * amp; tot += amp; amp *= 0.5
        return acc / tot

    big = fbm(S * 1.2, 5)
    fine = fbm(S * 0.08, 3)
    dist = ndimage.distance_transform_edt(m > 0.5) / S
    land = np.array([221, 204, 164], np.float32)[None, None, :] * (0.95 + 0.07 * big[..., None]) * (0.985 + 0.03 * fine[..., None])
    edge_in = np.clip(dist * S / 10.0, 0, 1)
    land = land * (0.86 + 0.14 * edge_in[..., None])
    # sea
    yy = np.linspace(0, 1, th)[:, None]
    sea = np.stack([np.full((th, tw), 14.0), np.full((th, tw), 34.0), np.full((th, tw), 48.0)], -1)
    sea = sea * (0.9 + 0.25 * big[..., None]) * (1.0 + 0.1 * fine[..., None])
    dsea = ndimage.distance_transform_edt(m < 0.5) / S
    glow = np.exp(-dsea * S / 14.0)[..., None]
    sea = sea + glow * np.array([40, 70, 72], np.float32)
    shallow = np.exp(-dsea * 1.6)[..., None]
    sea = sea + shallow * np.array([8, 22, 26], np.float32)
    img = sea * (1 - m[..., None]) + land * m[..., None]
    out = Image.fromarray(img.clip(0, 255).astype(np.uint8))
    # graticule
    gd = ImageDraw.Draw(out, "RGBA")
    for lon in range(int(lon0), int(lon1) + 1):
        x, _ = tex_xy(name, lon, lat0)
        gd.line([(x, 0), (x, th)], fill=(150, 190, 200, 22), width=max(1, S // 200))
    for lat in range(int(lat0), int(lat1) + 1):
        _, y = tex_xy(name, lon0, lat)
        gd.line([(0, y), (tw, y)], fill=(150, 190, 200, 22), width=max(1, S // 200))
    # old-map mountain glyphs inland (decorative)
    delta = [(105.15, 21.55), (106.0, 21.65), (107.0, 21.05), (106.6, 20.15), (106.0, 19.75), (105.45, 19.95), (105.05, 20.6)]
    dl = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(dl).polygon([tex_xy(name, x, y) for x, y in delta], fill=255)
    dla = np.asarray(dl)
    rr = np.random.RandomState(11)
    step = 0.3
    md = ImageDraw.Draw(out, "RGBA")
    lat = lat1
    row = 0
    while lat > lat0:
        lon = lon0 + (step / 2 if row % 2 else 0)
        while lon < lon1:
            jx, jy = lon + rr.uniform(-0.07, 0.07), lat + rr.uniform(-0.06, 0.06)
            x, y = tex_xy(name, jx, jy)
            xi, yi = int(x), int(y)
            if 0 <= xi < tw and 0 <= yi < th and m[yi, xi] > 0.5 and dist[yi, xi] > 0.55 and dla[yi, xi] == 0 and big[yi, xi] > 0.5 and rr.rand() < (big[yi, xi] - 0.45) * 3.5:
                sz = S * rr.uniform(0.07, 0.11)
                hgt = sz * rr.uniform(0.7, 1.05)
                md.polygon([(x - sz, y), (x, y - hgt), (x + sz, y)], fill=(212, 194, 152, 255))
                md.polygon([(x, y - hgt), (x + sz, y), (x + sz * 0.15, y)], fill=(188, 168, 126, 255))
                md.line([(x - sz, y), (x, y - hgt), (x + sz, y)], fill=(160, 140, 102, 255), width=max(1, int(S / 160)))
            lon += step
        lat -= step * 0.75
        row += 1
    # coastline stroke
    edge = mask.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.GaussianBlur(0.8))
    out = Image.composite(Image.new("RGB", out.size, (232, 222, 190)), out, edge.point(lambda v: int(v * 0.55)))
    out.save(f"{DATA}/tex_{name}.png"); mask.save(f"{DATA}/mask_{name}.png")

HAND_RIVERS = {
    "Ma": [[(103.75, 21.25), (104.05, 21.0), (104.45, 20.85), (104.8, 20.6), (105.05, 20.35), (105.35, 20.1), (105.62, 19.95), (105.9, 19.78)]],
    "Lo": [[(104.95, 22.85), (105.1, 22.45), (105.2, 22.1), (105.3, 21.75), (105.38, 21.5), (105.42, 21.32)]],
    "Duong": [[(105.85, 21.08), (106.0, 21.08), (106.15, 21.07), (106.3, 21.04)]],
    "ThaiBinh": [[(106.3, 21.04), (106.42, 20.95), (106.55, 20.8), (106.6, 20.68)]],
    "BachDang": [[(106.62, 21.02), (106.7, 20.96), (106.76, 20.9), (106.82, 20.85)]],
    "CauRiver": [[(105.75, 22.2), (105.85, 21.85), (105.95, 21.55), (106.1, 21.3), (106.3, 21.04)]],
    "Huong": [[(107.45, 16.3), (107.52, 16.38), (107.57, 16.46), (107.6, 16.55)]],
    "Gianh": [[(105.95, 17.95), (106.2, 17.85), (106.45, 17.75), (106.5, 17.71)]],
    "BenHai": [[(106.75, 17.0), (106.9, 17.0), (107.1, 17.0)]],
    "SaiGon": [[(106.55, 11.45), (106.62, 11.1), (106.7, 10.85), (106.75, 10.76), (106.85, 10.62), (106.95, 10.5)]],
    "DongNai": [[(107.4, 11.5), (107.1, 11.15), (106.9, 10.95), (106.85, 10.7), (106.95, 10.5)]],
}

def rivers():
    js = json.load(open(f"{DATA}/ne_10m_rivers_lake_centerlines.geojson"))
    out = {}
    for f in js["features"]:
        nm = f["properties"].get("name")
        if not nm: continue
        g = f["geometry"]
        cs = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        if not any(98 < x < 116 and 6 < y < 27 for c in cs for x, y in c): continue
        out.setdefault(nm, []).extend(cs)
    for k, v in HAND_RIVERS.items():
        out[k] = v
    return out

class Camera:
    def __init__(self, W=1080, H=1920):
        self.W, self.H = W, H
        style = os.environ.get("MAP_STYLE", "sat")
        def tp(k):
            p = f"{DATA}/tex_{k}_sat.png"
            return p if style == "sat" and os.path.exists(p) else f"{DATA}/tex_{k}.png"
        self.tex = {k: Image.open(tp(k)).convert("RGB") for k in TEX}
        self.mask = {k: Image.open(f"{DATA}/mask_{k}.png").convert("L") for k in TEX}

    def setup(self, clon, clat, width_deg):
        W, H = self.W, self.H
        self.clon, self.clat, self.wd = clon, clat, width_deg
        self.s = W / (width_deg * C)   # screen px per projected unit

    def xy(self, lon, lat):
        W, H = self.W, self.H
        return (W / 2 + (lon - self.clon) * C * self.s, H / 2 - (lat - self.clat) * self.s)

    def _pick(self):
        W, H = self.W, self.H
        lonL = self.clon - W / 2 / (self.s * C); lonR = self.clon + W / 2 / (self.s * C)
        latT = self.clat + H / 2 / self.s; latB = self.clat - H / 2 / self.s
        b = TEX["B"]
        if self.s > 170 and lonL >= b[0] and lonR <= b[1] and latB >= b[2] and latT <= b[3]:
            return "B", (lonL, lonR, latB, latT)
        return "A", (lonL, lonR, latB, latT)

    def render(self, with_mask=False):
        W, H = self.W, self.H
        k, (lonL, lonR, latB, latT) = self._pick()
        x0, y0 = tex_xy(k, lonL, latT); x1, y1 = tex_xy(k, lonR, latB)
        img = self.tex[k].resize((W, H), Image.BILINEAR, box=(x0, y0, x1, y1), reducing_gap=2.0)
        if with_mask:
            msk = self.mask[k].resize((W, H), Image.BILINEAR, box=(x0, y0, x1, y1), reducing_gap=2.0)
            return img, msk
        return img

if __name__ == "__main__":
    for k in TEX:
        build(k); print("built", k)
