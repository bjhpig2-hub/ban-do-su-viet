"""Bronze medallion icons (Đông Sơn line-art style). make_icon(name, size) -> RGBA."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LINE = (255, 214, 150, 235)
DARK = (70, 44, 22, 220)

def _disc(S, seed=9):
    c = S / 2
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.hypot(xx - c, yy - c) / (S / 2)
    ang = np.arctan2(yy - c, xx - c)
    k = np.cos(ang - 2.3) * r
    base = np.stack([150 + 50 * k, 108 + 34 * k, 58 + 18 * k], -1)
    rs = np.random.RandomState(seed)
    noise = np.asarray(Image.fromarray((rs.rand(S // 16, S // 16) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)).astype(np.float32) / 255
    patina = np.clip((noise - 0.55) * 3, 0, 1)[..., None]
    base = base * (1 - patina * 0.55) + np.array([70, 120, 100]) * patina * 0.55
    alpha = (r <= 1.0).astype(np.uint8) * 255
    return Image.fromarray(np.dstack([base.clip(0, 255).astype(np.uint8), alpha])), alpha

def _finish(img, alpha, S, size):
    c = S / 2
    d = ImageDraw.Draw(img)
    d.ellipse([c - S * 0.465, c - S * 0.465, c + S * 0.465, c + S * 0.465], outline=DARK, width=10)
    d.ellipse([c - S * 0.49, c - S * 0.49, c + S * 0.49, c + S * 0.49], outline=(60, 38, 18, 255), width=14)
    for i in range(120):
        a = math.pi * 2 * i / 120
        r1, r2 = S * 0.43, S * 0.455
        d.line([(c + math.cos(a) * r1, c + math.sin(a) * r1), (c + math.cos(a + 0.03) * r2, c + math.sin(a + 0.03) * r2)], fill=DARK, width=5)
    d.ellipse([c - S * 0.425, c - S * 0.425, c + S * 0.425, c + S * 0.425], outline=DARK, width=8)
    hl = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hl).ellipse([S * 0.02, S * 0.02, S * 0.98, S * 0.98], outline=200, width=10)
    hl = hl.filter(ImageFilter.GaussianBlur(8))
    img = Image.composite(Image.new("RGBA", (S, S), (255, 230, 180, 255)), img, hl.point(lambda v: v // 2))
    img.putalpha(Image.fromarray(alpha))
    return img.resize((size, size), Image.LANCZOS)

def drum(size=900):
    S = size * 2
    img, alpha = _disc(S)
    d = ImageDraw.Draw(img)
    c = S / 2
    def ring(rr, w=6, col=DARK):
        d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=col, width=w)
    pts = []
    for i in range(28):
        a = math.pi * 2 * i / 28 - math.pi / 2
        rr = S * 0.13 if i % 2 == 0 else S * 0.045
        pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
    d.polygon(pts, fill=(255, 222, 160, 255))
    d.ellipse([c - S * 0.03, c - S * 0.03, c + S * 0.03, c + S * 0.03], fill=(255, 236, 190, 255))
    ring(S * 0.15, 8)
    for i in range(22):
        a = math.pi * 2 * i / 22
        x, y = c + math.cos(a) * S * 0.18, c + math.sin(a) * S * 0.18
        rr = S * 0.022
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=LINE, width=5)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=LINE)
    ring(S * 0.21, 8)
    for i in range(120):
        a = math.pi * 2 * i / 120
        r1, r2 = S * 0.215, S * 0.245
        d.line([(c + math.cos(a) * r1, c + math.sin(a) * r1), (c + math.cos(a + 0.03) * r2, c + math.sin(a + 0.03) * r2)], fill=DARK, width=5)
    ring(S * 0.25, 8)
    for i in range(16):
        a = math.pi * 2 * i / 16
        x, y = c + math.cos(a) * S * 0.29, c + math.sin(a) * S * 0.29
        ca, sa = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        def P(u, v): return (x + u * ca - v * math.cos(a), y + u * sa - v * math.sin(a))
        if i % 4 == 0:
            d.polygon([P(-40, -10), P(40, -10), P(25, 35), P(-25, 35)], fill=LINE)
            d.line([P(-20, -10), P(-20, -40)], fill=LINE, width=6); d.line([P(20, -10), P(20, -40)], fill=LINE, width=6)
        else:
            hx, hy = P(0, 26)
            d.ellipse([hx - 9, hy - 9, hx + 9, hy + 9], fill=LINE)
            d.line([P(0, 18), P(0, -18)], fill=LINE, width=7)
            d.line([P(0, -18), P(-12, -40)], fill=LINE, width=6); d.line([P(0, -18), P(12, -40)], fill=LINE, width=6)
            for k in range(5):
                d.line([P(0, 34), P(-30 + k * 15, 62)], fill=LINE, width=4)
    ring(S * 0.335, 8)
    for i in range(120):
        a = math.pi * 2 * i / 120
        r1, r2 = S * 0.34, S * 0.365
        d.line([(c + math.cos(a) * r1, c + math.sin(a) * r1), (c + math.cos(a - 0.03) * r2, c + math.sin(a - 0.03) * r2)], fill=DARK, width=5)
    ring(S * 0.37, 8)
    for i in range(14):
        a = math.pi * 2 * i / 14
        x, y = c + math.cos(a) * S * 0.415, c + math.sin(a) * S * 0.415
        ta = a + math.pi / 2
        ca, sa = math.cos(ta), math.sin(ta)
        nx, ny = math.cos(a), math.sin(a)
        def Q(u, v): return (x + u * ca + v * nx, y + u * sa + v * ny)
        d.polygon([Q(70, 0), Q(30, -8), Q(-30, -12), Q(-75, -4), Q(-60, 6), Q(-30, 10), Q(30, 8)], fill=LINE)
        d.line([Q(70, 0), Q(120, 2)], fill=LINE, width=6)
        d.polygon([Q(10, -8), Q(-20, -60), Q(-35, -55), Q(-20, -8)], fill=LINE)
        d.polygon([Q(-60, 0), Q(-100, -25), Q(-105, 20)], fill=LINE)
    ring(S * 0.465, 10)
    ring(S * 0.49, 14, (60, 38, 18, 255))
    hl = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hl).ellipse([S * 0.02, S * 0.02, S * 0.98, S * 0.98], outline=200, width=10)
    hl = hl.filter(ImageFilter.GaussianBlur(8))
    img = Image.composite(Image.new("RGBA", (S, S), (255, 230, 180, 255)), img, hl.point(lambda v: v // 2))
    img.putalpha(Image.fromarray(alpha))
    return img.resize((size, size), Image.LANCZOS)

def _medallion(size, draw_fn, seed=9):
    S = size * 2
    img, alpha = _disc(S, seed)
    d = ImageDraw.Draw(img)
    # inner dark field
    c = S / 2
    d.ellipse([c - S * 0.40, c - S * 0.40, c + S * 0.40, c + S * 0.40], fill=(64, 44, 26, 255))
    draw_fn(d, c, S)
    return _finish(img, alpha, S, size)

def crossbow(size=900):
    def f(d, c, S):
        w = S / 900
        # bow arc
        d.arc([c - 300 * w, c - 260 * w, c + 300 * w, c + 120 * w], 200, 340, fill=LINE, width=int(26 * w))
        # string
        bl = (c - 282 * w, c - 120 * w); br = (c + 282 * w, c - 120 * w)
        d.line([bl, (c, c + 40 * w), br], fill=LINE, width=int(7 * w))
        # stock
        d.line([(c, c - 250 * w), (c, c + 300 * w)], fill=LINE, width=int(34 * w))
        d.rounded_rectangle([c - 40 * w, c + 60 * w, c + 40 * w, c + 120 * w], int(10 * w), fill=LINE)
        d.line([(c + 20 * w, c + 120 * w), (c + 60 * w, c + 190 * w)], fill=LINE, width=int(16 * w))  # trigger
        # bolt
        d.line([(c, c - 300 * w), (c, c + 40 * w)], fill=(255, 240, 200, 255), width=int(10 * w))
        d.polygon([(c, c - 340 * w), (c - 22 * w, c - 285 * w), (c + 22 * w, c - 285 * w)], fill=(255, 240, 200, 255))
    return _medallion(size, f, 3)

def citadel(size=900):
    def f(d, c, S):
        w = S / 900
        rs = np.random.RandomState(2)
        for k, R in enumerate((320, 220, 120)):
            pts = []
            n = 90
            for i in range(n + 1):
                a = 2 * math.pi * i / n
                rr = R * w * (1 + 0.08 * math.sin(a * 3 + k) + 0.04 * math.sin(a * 7 + k * 2))
                pts.append((c + math.cos(a) * rr * 1.1, c + math.sin(a) * rr * 0.9))
            gap = (k * 30 + 10) % n
            seg = pts[gap + 4:] + pts[:gap]
            d.line(seg, fill=LINE, width=int(22 * w), joint="curve")
            # gate marks
            gx, gy = pts[gap + 2]
            d.ellipse([gx - 14 * w, gy - 14 * w, gx + 14 * w, gy + 14 * w], fill=(255, 240, 200, 255))
        d.polygon([(c - 40 * w, c + 20 * w), (c, c - 30 * w), (c + 40 * w, c + 20 * w)], fill=LINE)
        d.rectangle([c - 30 * w, c + 20 * w, c + 30 * w, c + 60 * w], fill=LINE)
    return _medallion(size, f, 4)

def swords(size=900):
    def f(d, c, S):
        w = S / 900
        for sgn in (-1, 1):
            a = math.radians(45 * sgn)
            def P(u, v):
                return (c + u * math.cos(a) - v * math.sin(a), c + u * math.sin(a) + v * math.cos(a))
            d.polygon([P(-14 * w, -300 * w), P(0, -340 * w), P(14 * w, -300 * w), P(16 * w, 150 * w), P(-16 * w, 150 * w)], fill=(255, 236, 196, 255))
            d.line([P(0, -290 * w), P(0, 140 * w)], fill=(200, 160, 100, 255), width=int(4 * w))
            d.rounded_rectangle([*P(-70 * w, 150 * w), *P(70 * w, 150 * w)], 1, fill=LINE) if False else None
            d.line([P(-75 * w, 155 * w), P(75 * w, 155 * w)], fill=LINE, width=int(26 * w))
            d.line([P(0, 165 * w), P(0, 280 * w)], fill=LINE, width=int(30 * w))
            px, py = P(0, 300 * w)
            d.ellipse([px - 24 * w, py - 24 * w, px + 24 * w, py + 24 * w], fill=LINE)
    return _medallion(size, f, 5)

def boat(size=900):
    def f(d, c, S):
        w = S / 900
        # waves
        for k in range(3):
            y = c + (170 + k * 55) * w
            pts = [(c - 330 * w + i * 10 * w, y + math.sin(i * 0.5 + k) * 10 * w) for i in range(67)]
            d.line(pts, fill=(140, 190, 180, 255), width=int(9 * w))
        # hull
        d.polygon([(c - 320 * w, c + 40 * w), (c + 300 * w, c + 40 * w), (c + 240 * w, c + 140 * w), (c - 250 * w, c + 140 * w)], fill=LINE)
        # dragon prow
        d.line([(c + 300 * w, c + 40 * w), (c + 330 * w, c - 60 * w), (c + 290 * w, c - 110 * w)], fill=LINE, width=int(26 * w), joint="curve")
        d.ellipse([c + 260 * w, c - 140 * w, c + 320 * w, c - 90 * w], fill=LINE)
        d.line([(c - 320 * w, c + 40 * w), (c - 350 * w, c - 40 * w)], fill=LINE, width=int(22 * w))
        # oars + rowers
        for i in range(6):
            x = c - 220 * w + i * 80 * w
            d.line([(x, c + 30 * w), (x - 50 * w, c + 190 * w)], fill=LINE, width=int(9 * w))
            d.ellipse([x - 16 * w, c - 40 * w, x + 16 * w, c - 8 * w], fill=LINE)
            d.line([(x, c - 8 * w), (x, c + 40 * w)], fill=LINE, width=int(12 * w))
        # sail/banner
        d.line([(c - 40 * w, c + 40 * w), (c - 40 * w, c - 260 * w)], fill=LINE, width=int(12 * w))
        d.polygon([(c - 34 * w, c - 260 * w), (c + 120 * w, c - 220 * w), (c - 34 * w, c - 160 * w)], fill=(214, 90, 60, 255))
    return _medallion(size, f, 6)

def crown(size=900):
    def f(d, c, S):
        w = S / 900
        base_y = c + 120 * w
        pts = [(c - 260 * w, base_y), (c - 260 * w, c - 120 * w), (c - 150 * w, c), (c - 60 * w, c - 200 * w), (c, c - 40 * w),
               (c + 60 * w, c - 200 * w), (c + 150 * w, c), (c + 260 * w, c - 120 * w), (c + 260 * w, base_y)]
        d.polygon(pts, fill=LINE)
        d.rectangle([c - 270 * w, base_y, c + 270 * w, base_y + 70 * w], fill=(255, 236, 196, 255))
        for x in (-260, -60, 60, 260):
            d.ellipse([c + x * w - 26 * w, (c - 120 * w if abs(x) == 260 else c - 200 * w) - 26 * w, c + x * w + 26 * w, (c - 120 * w if abs(x) == 260 else c - 200 * w) + 26 * w], fill=(255, 240, 200, 255))
        for x in (-150, 0, 150):
            d.ellipse([c + x * w - 22 * w, base_y + 13 * w, c + x * w + 22 * w, base_y + 57 * w], fill=(196, 70, 50, 255))
    return _medallion(size, f, 7)

def scroll(size=900):
    def f(d, c, S):
        w = S / 900
        d.rectangle([c - 220 * w, c - 230 * w, c + 220 * w, c + 230 * w], fill=(240, 222, 180, 255))
        for y in (-230, 230):
            d.rounded_rectangle([c - 260 * w, c + y * w - 30 * w, c + 260 * w, c + y * w + 30 * w], int(30 * w), fill=LINE)
        for i in range(7):
            x = c + 150 * w - i * 50 * w
            d.line([(x, c - 170 * w), (x, c + 170 * w)], fill=(90, 60, 30, 255), width=int(10 * w))
            for k in range(6):
                y = c - 160 * w + k * 60 * w
                d.line([(x - 14 * w, y), (x + 14 * w, y)], fill=(240, 222, 180, 255), width=int(8 * w))
        d.rectangle([c + 150 * w, c + 120 * w, c + 200 * w, c + 170 * w], fill=(196, 60, 40, 255))
    return _medallion(size, f, 8)

def flag(size=900):
    def f(d, c, S):
        w = S / 900
        d.line([(c - 180 * w, c + 300 * w), (c - 180 * w, c - 300 * w)], fill=LINE, width=int(22 * w))
        d.polygon([(c - 172 * w, c - 290 * w), (c + 260 * w, c - 230 * w), (c + 150 * w, c - 120 * w), (c + 270 * w, c - 10 * w), (c - 172 * w, c - 40 * w)], fill=(206, 70, 50, 255))
        d.ellipse([c - 30 * w, c - 210 * w, c + 70 * w, c - 110 * w], outline=(255, 220, 150, 255), width=int(10 * w))
        d.ellipse([c - 200 * w, c - 330 * w, c - 160 * w, c - 290 * w], fill=LINE)
    return _medallion(size, f, 10)

def rice(size=900):
    def f(d, c, S):
        w = S / 900
        for k, ox in enumerate((-120, 0, 120)):
            base = (c + ox * w * 0.4, c + 300 * w)
            top = (c + ox * w, c - 200 * w)
            d.line([base, top], fill=LINE, width=int(12 * w))
            for i in range(9):
                t = i / 9
                x = base[0] + (top[0] - base[0]) * (0.35 + t * 0.65)
                y = base[1] + (top[1] - base[1]) * (0.35 + t * 0.65)
                for sgn in (-1, 1):
                    d.ellipse([x + sgn * 26 * w - 18 * w, y - 12 * w, x + sgn * 26 * w + 18 * w, y + 12 * w], fill=(255, 226, 150, 255))
        d.line([(c - 300 * w, c + 300 * w), (c + 300 * w, c + 300 * w)], fill=(140, 190, 180, 255), width=int(10 * w))
    return _medallion(size, f, 11)

ICONS = {"drum": drum, "crossbow": crossbow, "citadel": citadel, "swords": swords, "boat": boat, "crown": crown,
         "scroll": scroll, "flag": flag, "rice": rice}

def make_icon(name, size=900):
    return ICONS.get(name, crown)(size)

if __name__ == "__main__":
    ims = [make_icon(k, 300) for k in ICONS]
    sheet = Image.new("RGB", (300 * len(ims), 300), (30, 30, 30))
    for i, im in enumerate(ims): sheet.paste(im, (i * 300, 0), im)
    sheet.save("icons.jpg")
