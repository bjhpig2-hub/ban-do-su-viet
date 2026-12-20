"""Make Shorts (1080x1920) and 16:9 (1280x720) thumbnails from a small JSON config.
usage: python3 thumb.py thumbs/NNN.json out/NNN_thumb   -> out/NNN_thumb_short.jpg, out/NNN_thumb_16x9.jpg
config: {"era": "...", "cam_short": [lon,lat,w], "cam_long": [lon,lat,w], "do": [map actions as in SPEC.md, t=0],
         "small": "TOP LINE", "big": ["BIG", "LINES"], "chip": "NĂM 1954"}"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
from engine import Episode
from PIL import Image, ImageDraw, ImageFont

def frame(fmt, cam, do, era, style=None, target=None):
    spec = {"slug": "thumb", "style": style, "notag": style == "v2", "era": era, "title_vi": "x", "music_seed": 1, "start_cam": cam,
            "hook": {"dur": 0.1, "cam_from": cam, "cam": cam, "text": ""},
            "beats": [{"dur": 6.0, "cam": cam, "cap": "", "do": do}], "next": {"dur": 0.5, "cam": cam, "text": ""}}
    ep = Episode(spec, fmt); im = ep.frame(3.8).convert("RGBA")
    if target: return im, ep.cam.xy(*target)
    return im

def F(n, s):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", n), s)
    try: f.set_variation_by_axes([800])
    except Exception: pass
    return f

def make(cfg, fmt, out):
    if cfg.get("style") == "v2": return make2(cfg, fmt, out)
    do = [dict(a, t=0.0, hold=0) for a in cfg.get("do", [])]
    im = frame(fmt, cfg["cam_short" if fmt == "short" else "cam_long"], do, cfg.get("era", ""))
    W, H = im.size
    g = Image.new("L", (1, H))
    reach = H * (0.5 if fmt == "short" else 0.8)
    for y in range(H): g.putpixel((0, y), int(215 * max(0, 1 - y / reach)))
    sh = Image.new("RGBA", (W, H), (14, 16, 20, 255)); sh.putalpha(g.resize((W, H)))
    im = Image.alpha_composite(im, sh); d = ImageDraw.Draw(im)
    gold, white, red, ink = (246, 196, 72), (250, 246, 236), (200, 50, 45), (10, 10, 12)
    big = cfg["big"]
    if fmt == "short":
        f1, f3 = F("BeVietnamPro-Bold.ttf", 84), F("BeVietnamPro-Bold.ttf", 58)
        size = 168
        while size > 90 and max(d.textlength(t, font=F("Playfair.ttf", size)) for t in big) > W - 90: size -= 6
        f2 = F("Playfair.ttf", size)
        y = 250
        def c(txt, font, fill, yy, st):
            w = d.textlength(txt, font=font); d.text(((W - w) / 2, yy), txt, font=font, fill=fill, stroke_width=st, stroke_fill=ink)
        if cfg.get("small"): c(cfg["small"], f1, white, y, 6); y += 120
        for t in big: c(t, f2, gold, y, 6); y += int(size * 1.1)
        if cfg.get("chip"):
            t = cfg["chip"]; w = d.textlength(t, font=f3); y += cfg.get("chip_gap", 20)
            d.rounded_rectangle(((W - w) / 2 - 34, y, (W + w) / 2 + 34, y + 90), 44, fill=red)
            d.text(((W - w) / 2, y + 8), t, font=f3, fill=white)
    else:
        f1, f3 = F("BeVietnamPro-Bold.ttf", 66), F("BeVietnamPro-Bold.ttf", 48)
        lines = [" ".join(big)]; size = 150
        while size > 100 and d.textlength(lines[0], font=F("Playfair.ttf", size)) > W - 180: size -= 6
        if d.textlength(lines[0], font=F("Playfair.ttf", size)) > W - 180:
            lines = list(big); size = 150
            while size > 70 and max(d.textlength(t, font=F("Playfair.ttf", size)) for t in lines) > W - 180: size -= 6
        f2 = F("Playfair.ttf", size); x, y = 90, 110
        if cfg.get("small"): d.text((x, y), cfg["small"], font=f1, fill=white, stroke_width=5, stroke_fill=ink); y += 95
        for line in lines:
            d.text((x, y), line, font=f2, fill=gold, stroke_width=6, stroke_fill=ink); y += int(size * 1.15)
        y += int(size * 0.25)
        if cfg.get("chip"):
            t = cfg["chip"]; w = d.textlength(t, font=f3)
            d.rounded_rectangle((x, y, x + w + 56, y + 75), 38, fill=red); d.text((x + 28, y + 7), t, font=f3, fill=white)
    im = im.convert("RGB")
    if fmt != "short": im = im.resize((1280, 720), Image.LANCZOS)
    im.save(out, quality=92); print(out)

def make2(cfg, fmt, out):
    """v2: bright satellite map, big black boxes with heavy white text (first line red), white curved arrow, red ring.
    cfg: style "v2", lines [..], target [lon,lat], ring (px radius), cam_short/cam_long, do."""
    import math
    do = [dict(a, t=0.0, hold=0) for a in cfg.get("do", [])]
    im, (tx, ty) = frame(fmt, cfg["cam_short" if fmt == "short" else "cam_long"], do, cfg.get("era", ""), "v2", cfg["target"])
    W, H = im.size; d = ImageDraw.Draw(im)
    lines = cfg["lines"]
    short = fmt == "short"
    size = 180 if short else 165
    f = F("BeVietnamPro-Black.ttf", size)
    while max(d.textlength(t, font=f) for t in lines) > W * (0.86 if short else 0.44): size -= 6; f = F("BeVietnamPro-Black.ttf", size)
    pad, gap = int(size * 0.22), int(size * 0.12)
    x0, y = (None, 230) if short else (70, 0)
    bh = int(size * 1.22)
    if not short: y = (H - len(lines) * (bh + gap)) // 2
    boxes = []
    for i, t in enumerate(lines):
        w = d.textlength(t, font=f)
        x = (W - w) / 2 - pad if short else x0
        d.rounded_rectangle((x, y, x + w + 2 * pad, y + bh), int(size * 0.18), fill=(12, 12, 14))
        d.text((x + pad, y + bh / 2), t, font=f, fill=(235, 40, 40) if i == 0 else (255, 255, 255), anchor="lm")
        boxes.append((x, y, x + w + 2 * pad, y + bh)); y += bh + gap
    R = cfg.get("ring", 110 if short else 120)
    # arrow from text block to ring
    if short: sx, sy = (boxes[-1][0] + boxes[-1][2]) / 2 + 160, boxes[-1][3] + 40
    else: sx, sy = boxes[0][2] + 60, boxes[0][1] + bh / 2
    ang0 = math.atan2(ty - sy, tx - sx)
    ex, ey = tx - math.cos(ang0) * (R + 40), ty - math.sin(ang0) * (R + 40)
    mx, my = (sx + ex) / 2, (sy + ey) / 2; dx, dy = ex - sx, ey - sy
    bend = 0.3 if short else -0.3
    cx, cy = mx - dy * bend, my + dx * bend
    pts = [((1-u)**2*sx + 2*(1-u)*u*cx + u*u*ex, (1-u)**2*sy + 2*(1-u)*u*cy + u*u*ey) for u in [i / 60 for i in range(61)]]
    lw = 26 if short else 24
    d.line(pts, fill=(0, 0, 0), width=lw + 10, joint="curve"); 
    a = math.atan2(pts[-1][1] - pts[-4][1], pts[-1][0] - pts[-4][0]); hx, hy = pts[-1]; L = lw * 2.6
    head = [(hx + math.cos(a) * L * 0.6, hy + math.sin(a) * L * 0.6), (hx + math.cos(a + 2.4) * L, hy + math.sin(a + 2.4) * L), (hx + math.cos(a - 2.4) * L, hy + math.sin(a - 2.4) * L)]
    d.polygon(head, fill=(255, 255, 255), outline=(0, 0, 0), width=5)
    d.line(pts[:-2], fill=(255, 255, 255), width=lw, joint="curve")
    d.ellipse((tx - R - 8, ty - R - 8, tx + R + 8, ty + R + 8), outline=(255, 255, 255), width=10)
    d.ellipse((tx - R, ty - R, tx + R, ty + R), outline=(230, 30, 30), width=16)
    d.ellipse((tx - R + 14, ty - R + 14, tx + R - 14, ty + R - 14), outline=(255, 255, 255), width=5)
    im = im.convert("RGB")
    if not short: im = im.resize((1280, 720), Image.LANCZOS)
    im.save(out, quality=92); print(out)

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1])); base = sys.argv[2]
    make(cfg, "short", base + "_short.jpg"); make(cfg, "long", base + "_16x9.jpg")
