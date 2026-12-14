"""'Pour the smallest countries into Việt Nam like sand' Short, v2: resolution-independent sand, Phú Quốc first, camera follows.
usage: python3 sand2.py specs/sand_001.json out/x.mp4 [test t1 t2 ...]"""
import os, sys, json, math, subprocess
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import engine as E
from sand import F, B, SB, PAL, HS, TS, BG, LAND, EDGE, GOLD, WHITE, voice
from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30
LON0, LAT0, S, YC = 108.6, 15.9, 66.0, 800
C = math.cos(math.radians(16))
MY0, MH = 250, 1060
K = 2; BW, BH = W * K, MH * K
PQ_PT = (103.97, 10.2)
def XYb(lon, lat): return ((W / 2 + (lon - LON0) * C * S) * K, (YC - (lat - LAT0) * S - MY0) * K)

def rings10():
    js = json.load(open(os.path.join(HERE, "data", "ne_10m_admin_0_countries.geojson")))
    f = next(x for x in js["features"] if x["properties"]["ADMIN"] == "Vietnam")
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [p[0] for p in polys if len(p[0]) > 3]

def inside(r, p):
    x, y = p; c = False
    for i in range(len(r)):
        x1, y1 = r[i]; x2, y2 = r[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

def hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

class Sand2:
    def __init__(self, spec):
        self.spec = spec; self.countries = spec["countries"]; self.total = spec["total"]
        self.rings = rings10()
        self.pq = [r for r in self.rings if inside(r, PQ_PT)]
        self.main = [r for r in self.rings if r not in self.pq]
        rng = np.random.RandomState(11)
        self.noise = rng.uniform(-1, 1, (BH // 10 + 4, BW // 10 + 4))
        self.noise = ndimage.gaussian_filter(self.noise, 1.0) * 2.2
        # base rasters (used for the key -> area table, row centres and label anchors)
        mm = Image.new("L", (BW, BH), 0); ImageDraw.Draw(mm).polygon if False else None
        dm = ImageDraw.Draw(mm)
        for r in self.main: dm.polygon([XYb(*p) for p in r], fill=255)
        mp = Image.new("L", (BW, BH), 0); dp = ImageDraw.Draw(mp)
        for r in self.pq: dp.polygon([XYb(*p) for p in r], fill=255)
        main, pq = np.asarray(mm) > 127, np.asarray(mp) > 127
        self.cen, self.hw = np.zeros(BH), np.ones(BH); self.pcen, self.phw = np.zeros(BH), np.ones(BH)
        my, mx = np.nonzero(main)
        for y in np.unique(my):
            row = mx[my == y]; self.cen[y] = row.mean(); self.hw[y] = max(8, (row.max() - row.min()) / 2)
        qy, qx = np.nonzero(pq)
        for y in np.unique(qy):
            row = qx[qy == y]; self.pcen[y] = row.mean(); self.phw[y] = max(4, (row.max() - row.min()) / 2)
        ys, xs = np.nonzero(main | pq)
        ym = np.nonzero(main)[0]; self.ybot = ym.max()
        yp, xp = np.nonzero(pq); self.pq_bot, self.pq_top = yp.max(), yp.min(); self.pq_cx = xp.mean()
        self.pq_hw = (xp.max() - xp.min()) / 2
        isp = pq[ys, xs]
        k = self.key(xs.astype(float), ys.astype(float), isp)
        lat = LAT0 + (YC - (ys / K + MY0)) / S
        w = np.cos(np.radians(lat)); w = w * self.total / w.sum()
        self.pq_area = w[isp].sum()
        # Phú Quốc at 10x finer resolution so even Vatican (0.44 km²) is resolved
        KF = 10
        bx0, by0 = int(xp.min()) - 2, int(self.pq_top) - 2
        fw, fh = (int(xp.max()) + 3 - bx0) * KF, (int(self.pq_bot) + 3 - by0) * KF
        mf = Image.new("L", (fw, fh), 0); df = ImageDraw.Draw(mf)
        for r in self.pq: df.polygon([((x - bx0) * KF, (y - by0) * KF) for x, y in (XYb(*p) for p in r)], fill=255)
        fy, fx = np.nonzero(np.asarray(mf) > 127)
        fbx = bx0 + (fx + 0.5) / KF; fby = by0 + (fy + 0.5) / KF
        kf = self.key(fbx, fby, np.ones(len(fx), bool))
        wf = np.full(len(fx), self.pq_area / len(fx))
        km = ~isp
        of = np.argsort(kf); om = np.argsort(k[km])
        self.ksort = np.concatenate([kf[of], k[km][om]])
        self.acum = np.cumsum(np.concatenate([wf[of], w[km][om]]))
        pxa = np.concatenate([fbx[of], xs[km][om]]); pya = np.concatenate([fby[of], ys[km][om]])
        cntw = np.concatenate([np.full(len(fx), 1.0 / KF ** 2), np.ones(km.sum())])
        acc, self.bounds = 0.0, []
        for name, code, a in self.countries:
            lo = acc; acc = min(self.total, acc + a); self.bounds.append((lo, acc))
            if acc >= self.total - 1e-6: break
        self.hi = np.array([b[1] for b in self.bounds]); self.npx = float(len(xs))
        cid = np.minimum(np.searchsorted(self.hi, self.acum, side="left"), len(self.bounds) - 1)
        self.anchor = {}
        for i in range(len(self.bounds)):
            sel = cid == i
            if sel.sum() > 0: self.anchor[i] = (pxa[sel].mean(), pya[sel].mean(), cntw[sel].sum())
        self.flags = {}
        self.build_timeline(); self.track()

    def key(self, bx, by, isp):
        yi = np.clip(by.astype(int), 0, BH - 1)
        bell = np.exp(-((bx - self.cen[yi]) / (0.85 * self.hw[yi])) ** 2)
        nz = ndimage.map_coordinates(self.noise, [by / 10.0, bx / 10.0], order=1, mode="nearest") * K
        k = (self.ybot - by) - 18 * K * bell + nz
        if np.any(isp):
            bp = np.exp(-((bx - self.pcen[yi]) / (0.85 * self.phw[yi])) ** 2)
            kp = -1e6 + (self.pq_bot - by) - 6 * K * bp + nz * 0.5
            k = np.where(isp, kp, k)
        return k

    def flag(self, code, size):
        kk = (code, size)
        if kk not in self.flags:
            p = os.path.join(HERE, "data", "flags", code + ".png")
            self.flags[kk] = Image.open(p).convert("RGBA").resize((size, size), Image.LANCZOS) if os.path.exists(p) else None
        return self.flags[kk]

    def build_timeline(self):
        self._bt()
        from scipy.interpolate import PchipInterpolator
        cum = [0.0] + [b[1] for b in self.bounds]
        kt, kv = [], []
        t = self.spec["hook"]["dur"]
        for b in self.spec["beats"]:
            a, z = b.get("from", 0), min(b.get("to", 0), len(self.bounds))
            if z > a:
                if not kt: kt.append(t + 0.3); kv.append(math.log(0.3))
                kt.append(t + b["dur"] - 0.3); kv.append(math.log(cum[z]))
            t += b["dur"]
        self.fc = PchipInterpolator(kt, kv, extrapolate=False); self.f0, self.f1 = kt[0], kt[-1]

    def _bt(self):
        sp = self.spec; t = sp["hook"]["dur"]
        self.segs = [dict(kind="hook", t0=0, t1=t, cap=sp["hook"]["text"])]; self.slot = {}
        for b in sp["beats"]:
            self.segs.append(dict(kind="beat", t0=t, t1=t + b["dur"], cap=b["cap"]))
            a, z = b.get("from", 0), min(b.get("to", 0), len(self.bounds))
            if z > a:
                span = b["dur"]; ts = [t + span * q / (z - a) for q in range(z - a + 1)]
                for q, i in enumerate(range(a, z)): self.slot[i] = (ts[q], ts[q + 1])
            t += b["dur"]
        n = sp["next"]; self.segs.append(dict(kind="next", t0=t, t1=t + n["dur"], cap=n["text"], outro=n.get("outro"))); self.dur = t + n["dur"]

    def state(self, t):
        filled, cur, u = 0.0, -1, 0.0
        for i, (lo, hi) in enumerate(self.bounds):
            s0 = self.slot.get(i)
            if s0 is None or t < s0[0]: break
            frac = (hi - lo) / self.countries[i][2]
            u = min(1.0, (t - s0[0]) / ((s0[1] - s0[0]) * frac))
            filled = lo + (hi - lo) * u; cur = i
        return filled, cur, u

    def state_old(self, t):
        if t <= self.f0: return 0.0, -1, 0.0
        filled = self.total if t >= self.f1 else min(self.total, math.exp(float(self.fc(t))))
        if filled < 0.31: filled = 0.0
        if filled <= 0: return 0.0, -1, 0.0
        cur = int(min(len(self.bounds) - 1, np.searchsorted(self.hi, filled - 1e-9, side="left")))
        lo, hi = self.bounds[cur]
        u = 1.0 if filled >= hi - 1e-6 else (filled - lo) / (hi - lo)
        return filled, cur, u

    def kth(self, filled):
        return float(np.interp(filled, self.acum, self.ksort)) if filled > 0 else -1e9

    def surf_pt(self, filled):
        """base-coord point on the sand surface under the pour"""
        if filled <= self.pq_area:
            kt = self.kth(filled) + 1e6
            y = min(max(self.pq_bot - (kt + 6 * K), self.pq_top), self.pq_bot)
            return self.pcen[int(y)], y
        kt = self.kth(filled); y = self.ybot - (kt + 18 * K)
        y = min(max(y, 0), self.ybot); return self.cen[int(y)], y

    def track(self):
        """camera: the country being poured always takes about the same share of the screen,
        so the sand rises at a steady on-screen speed; slow, smooth moves."""
        nf = int(self.dur * FPS) + 2; cams = []; full = (BW / 2, BH / 2, BH)
        pxkm = (BW * BH) / 0 if False else self.npx / self.total
        pqh = (self.pq_bot - self.pq_top) * 1.6
        cx, cy, h = full
        for q in range(nf):
            t = q / FPS
            filled, cur, u = self.state(t + 0.8)
            if cur < 0:
                tgt = full if (t < 1.0 or self.spec.get("start_full")) else (self.pcen[int(self.pq_bot) - 1], self.pq_bot - 2, 5.0)
            elif filled >= self.total - 1e-6:
                tgt = full
            else:
                a_cur = self.countries[cur][2]
                th = min(BH, max(5.0, 3.0 * math.sqrt(a_cur * pxkm)))
                sx, sy = self.surf_pt(filled)
                tgt = (sx, sy + th * 0.12, th)
            if q == 0: cx, cy, h = tgt
            dist = math.hypot(tgt[0] - cx, tgt[1] - cy)
            th = min(BH, max(tgt[2], 1.6 * dist))       # far away: pull back first, then glide in
            a = 0.045
            h = math.exp(math.log(h) + (math.log(th) - math.log(h)) * a); cx += (tgt[0] - cx) * a; cy += (tgt[1] - cy) * a
            cams.append((cx, cy, h))
        self.cams = cams

    def view(self, t):
        cx, cy, h = self.cams[min(len(self.cams) - 1, int(t * FPS))]
        w = h * BW / BH
        return min(max(0, cx - w / 2), BW - w), min(max(0, cy - h / 2), BH - h), w, h

    def grain(self, bx, by, zs):
        """world-anchored grain texture, grain ≈ 2–4 screen px at any zoom (crossfades octaves)"""
        lv = math.log2(max(1e-3, zs / 2.6)); l0 = math.floor(lv); f = lv - l0
        out = 0
        for L, wgt in ((l0, 1 - f), (l0 + 1, f)):
            q = 2.0 ** L
            out = out + wgt * hash2(np.floor(bx * q), np.floor(by * q), 3 + int(L) * 17)
        return out

    def frame(self, t):
        filled, cur, u = self.state(t)
        x0, y0, vw, vh = self.view(t); zs = W / vw
        # screen-res rasters for this view
        def T(lon, lat):
            bx, by = XYb(lon, lat); return ((bx - x0) * zs, (by - y0) * zs)
        mm = Image.new("L", (W, MH), 0); dm = ImageDraw.Draw(mm)
        for r in self.main: dm.polygon([T(*p) for p in r], fill=255)
        mp = Image.new("L", (W, MH), 0); dp = ImageDraw.Draw(mp)
        for r in self.pq: dp.polygon([T(*p) for p in r], fill=255)
        main = np.asarray(mm) > 127; pq = np.asarray(mp) > 127; land = main | pq
        jj, ii = np.nonzero(land)
        bx = x0 + (ii + 0.5) / zs; by = y0 + (jj + 0.5) / zs
        g = self.grain(bx, by, zs)
        arr = np.zeros((MH, W, 3), np.float32); arr[:] = BG
        landc = np.array(LAND, np.float32)
        arr[jj, ii] = landc[None, :] * (0.88 + 0.16 * g[:, None])
        if cur >= 0:
            k = self.key(bx, by, pq[jj, ii]); kt = self.kth(filled)
            sel = k <= kt
            if sel.any():
                a = np.interp(k[sel], self.ksort, self.acum)
                cid = np.minimum(np.searchsorted(self.hi, a, side="left"), len(self.bounds) - 1)
                pal = np.array([PAL[i % len(PAL)] for i in range(len(self.bounds))], np.float32)
                gs = g[sel][:, None]
                col = pal[cid] * (0.72 + 0.45 * gs)
                # a little shade just below each layer top and on the free surface
                edge = np.clip((kt - k[sel]) / (3.0 * K), 0, 1)[:, None]
                col = col * (0.82 + 0.18 * edge)
                arr[jj[sel], ii[sel]] = col
        img = Image.new("RGBA", (W, H), BG + (255,))
        img.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), (0, MY0))
        d = ImageDraw.Draw(img)
        for r in self.rings:
            pts = [(x, y + MY0) for x, y in (T(*p) for p in r)]
            d.line(pts + [pts[0]], fill=EDGE + (255,), width=3)
        for lo, la in HS + TS:
            x, y = T(lo, la)
            if 0 < y < MH: d.ellipse([x - 5, y + MY0 - 5, x + 5, y + MY0 + 5], fill=EDGE + (255,))
        for (lo, la, txt, f, c) in ((112.0, 17.5, "Hoàng Sa", F(SB, 26), EDGE), (114.2, 12.0, "Trường Sa", F(SB, 26), EDGE), (112.4, 14.0, "BIỂN ĐÔNG", F(B, 32), (90, 130, 180))):
            x, y = T(lo, la)
            if 20 < y < MH - 20 and 0 < x < W: d.text((x, y + MY0), txt, font=f, fill=c + (255,), anchor="mm")
        x, y = T(104.28, 10.12)
        if t > self.segs[0]['t1'] - 1.5 and 30 < y < MH - 30 and 60 < x < W - 60 and filled <= self.pq_area * 1.5:
            d.text((x, y + MY0), "Phú Quốc", font=F(B, 34), fill=WHITE + (255,), anchor="mm", stroke_width=3, stroke_fill=(10, 10, 14))
        # sand stream + splash (only inside the territory)
        if cur >= 0 and filled < self.total - 1e-6:
            sbx, sby = self.surf_pt(filled); sx, sy = (sbx - x0) * zs, (sby - y0) * zs
            if 0 < sy < MH:
                colr = PAL[cur % len(PAL)]; lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
                L = 150.0
                for q in range(220):
                    r0 = (math.sin(q * 12.9898 + 78.233) * 43758.5453) % 1.0
                    r1 = (math.sin(q * 39.3468 + 11.135) * 24634.6345) % 1.0
                    ph = (t * 1.2 + q / 220.0) % 1.0
                    yy = sy - L + L * ph * ph
                    xx = sx + (r0 * 2 - 1) * (2 + 5 * ph)
                    iy, ix = int(yy), int(xx)
                    if not (0 <= iy < MH and 0 <= ix < W and land[iy, ix]): continue
                    rr = 1.3 + r1 * 1.2
                    ld.ellipse([xx - rr, yy + MY0 - rr, xx + rr, yy + MY0 + rr], fill=tuple(int(c * (0.75 + 0.4 * r1)) for c in colr) + (int(120 + 120 * ph),))
                for q in range(36):
                    r0 = (math.sin(q * 7.23 + 1.7) * 9871.13) % 1.0; r1 = (math.sin(q * 3.11 + 9.2) * 5531.7) % 1.0
                    ph = (t * 1.6 + q / 36.0) % 1.0
                    ang = math.pi * (0.1 + 0.8 * r0); dist = 4 + 16 * ph
                    xx = sx - math.cos(ang) * dist; yy = sy - math.sin(ang) * dist * 0.6 + 14 * ph * ph
                    iy, ix = int(yy), int(xx)
                    if not (0 <= iy < MH and 0 <= ix < W and land[iy, ix]): continue
                    rr = 1.1 + r1 * 1.2
                    ld.ellipse([xx - rr, yy + MY0 - rr, xx + rr, yy + MY0 + rr], fill=colr + (int(200 * (1 - ph)),))
                img.alpha_composite(lay); d = ImageDraw.Draw(img)
        # labels
        placed = []
        for i in sorted(self.anchor, key=lambda q: -self.anchor[q][2]):
            ax, ay, cnt = self.anchor[i]
            if i > cur or (i == cur and u < 0.98): continue
            ap = cnt * zs * zs
            if ap < 2600: continue
            sx, sy = (ax - x0) * zs, (ay - y0) * zs + MY0
            if not (MY0 + 25 < sy < MY0 + MH - 25 and 40 < sx < W - 40): continue
            if not land[int(sy - MY0), int(sx)]: continue
            name = self.countries[i][0]; f = F(B, 32 if ap > 12000 else 24)
            bw, bh = f.getlength(name) / 2 + 6, f.size / 2 + 4
            bb = (sx - bw, sy - bh, sx + bw, sy + bh)
            if bb[0] < 10 or bb[2] > W - 10: continue
            if any(not (bb[2] < q[0] or bb[0] > q[2] or bb[3] < q[1] or bb[1] > q[3]) for q in placed): continue
            placed.append(bb); d.text((sx, sy), name, font=f, fill=WHITE + (255,), anchor="mm", stroke_width=3, stroke_fill=(15, 15, 20))
        return self.ui(img, t, filled, cur, u)

    def ui(self, img, t, filled, cur, u):
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, MY0 - 1], fill=BG + (255,)); d.rectangle([0, MY0 + MH, W, H], fill=BG + (255,))
        d.text((W / 2, 110), self.spec.get("title1", "Bao nhiêu nước nhỏ"), font=F(B, 72), fill=WHITE + (255,), anchor="mm")
        t2a, t2b = self.spec.get("title2", ["lấp đầy ", "Việt Nam?"]); tw1 = F(B, 72).getlength(t2a); tw2 = F(B, 72).getlength(t2b); x0 = W / 2 - (tw1 + tw2) / 2
        d.text((x0, 200), t2a, font=F(B, 72), fill=WHITE + (255,), anchor="lm")
        d.text((x0 + tw1, 200), t2b, font=F(B, 72), fill=GOLD + (255,), anchor="lm")
        nfull = sum(1 for i, (lo, hi) in enumerate(self.bounds) if (i < cur or (i == cur and u >= 1)) and hi - lo >= self.countries[i][2] - 1e-6)
        bx, by = 610, 275
        d.rounded_rectangle([bx, by, bx + 420, by + 175], 24, fill=(14, 20, 34, 235), outline=(60, 72, 96, 255), width=2)
        d.text((bx + 26, by + 52), self.spec.get("counter_label", "Đã lấp"), font=F(SB, 32), fill=(190, 198, 215, 255), anchor="lm")
        d.text((bx + 396, by + 52), self.spec.get("counter_fmt", "{n} nước").format(n=nfull), font=F(B, 64), fill=GOLD + (255,), anchor="rm")
        pct = filled / self.total * 100
        d.rounded_rectangle([bx + 24, by + 104, bx + 396, by + 120], 8, fill=(40, 50, 70, 255))
        if pct > 0: d.rounded_rectangle([bx + 24, by + 104, bx + 24 + max(16, 372 * pct / 100), by + 120], 8, fill=GOLD + (255,))
        d.text((bx + 210, by + 148), f"{pct:.1f}% diện tích".replace(".", ","), font=F(SB, 28), fill=(200, 205, 215, 255), anchor="mm")
        if cur >= 0:
            name, code, a = self.countries[cur]; cy = 1335
            d.rounded_rectangle([40, cy, W - 40, cy + 140], 30, fill=(14, 20, 34, 240), outline=(60, 72, 96, 255), width=2)
            fl = self.flag(code, 104)
            if fl: img.alpha_composite(fl, (64, cy + 18))
            d = ImageDraw.Draw(img)
            d.text((190, cy + 40), self.spec.get("rank_fmt", "Nhỏ thứ {n}").format(n=cur + 1), font=F(SB, 30), fill=(150, 160, 180, 255), anchor="lm")
            nf = 56
            while F(B, nf).getlength(name) > 520 and nf > 30: nf -= 2
            d.text((190, cy + 95), name, font=F(B, nf), fill=WHITE + (255,), anchor="lm")
            af = (f"{a:.2f}".rstrip("0").rstrip(".").replace(".", ",") if a < 10 else f"{a:,.0f}".replace(",", "."))
            partial = cur == len(self.bounds) - 1 and self.bounds[cur][1] - self.bounds[cur][0] < a - 1e-6
            if partial and u >= 1:
                d.text((W - 70, cy + 70), f"+{round((self.bounds[cur][1] - self.bounds[cur][0]) / a * 100)}%", font=F(B, 62), fill=GOLD + (255,), anchor="rm")
            else:
                d.text((W - 140, cy + 70), af, font=F(B, 58), fill=GOLD + (255,), anchor="rm")
                d.text((W - 70, cy + 78), "km²", font=F(SB, 30), fill=(220, 220, 225, 255), anchor="rm")
            d.text((W / 2, 1540), name, font=F(B, 64), fill=GOLD + (255,), anchor="mm")
        d.text((W / 2, 1615), self.spec.get("note", "Diện tích: số liệu Liên Hợp Quốc · mỗi lớp cát chỉ đúng về diện tích"), font=F(SB, 26), fill=(170, 175, 190, 255), anchor="mm")
        tmp = E.Episode.__new__(E.Episode); tmp.W, tmp.H, tmp.k = W, H, 1.0
        tmp.layer = lambda: Image.new("RGBA", (W, H), (0, 0, 0, 0)); tmp.rich_lines = E.Episode.rich_lines.__get__(tmp)
        cap = lambda text, a, y, font, box=True: E.Episode.caption(tmp, img, text, a, y, font, box=box, maxw=960)
        for sg in self.segs:
            if not (sg["t0"] - 0.1 <= t <= sg["t1"] + 0.1): continue
            a = E.win(t, sg["t0"] + 0.15, sg["t1"] - 0.1, 0.3)
            if sg["kind"] == "hook": cap(sg["cap"], E.win(t, 0.3, sg["t1"] - 0.1, 0.4), 1745, F(B, 54))
            elif sg["kind"] == "beat": cap(sg["cap"], a, 1745, F(B, 44))
            else:
                if sg.get("outro"): cap(sg["outro"], E.ease((t - sg["t0"] - 0.2) / 0.5), 1700, F(B, 54), box=False)
                cap(sg["cap"], E.ease((t - sg["t0"] - 1.2) / 0.5), 1810, F(B, 40))
        return img.convert("RGB")

def _part(args):
    spec, a, b, out = args; ep = Sand2(spec)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for q in range(a, b): p.stdin.write(ep.frame(q / FPS).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    work = os.path.splitext(out)[0] + "_parts"; os.makedirs(work, exist_ok=True)
    spec, clips = voice(spec, os.path.join(work, "voice")); ep = Sand2(spec)
    print("Phú Quốc km2", round(ep.pq_area))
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
