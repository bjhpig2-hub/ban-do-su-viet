"""Make Shorts (1080x1920) and 16:9 (1280x720) thumbnails from a small JSON config.
usage: python3 thumb.py thumbs/NNN.json out/NNN_thumb   -> out/NNN_thumb_short.jpg, out/NNN_thumb_16x9.jpg
config: {"era": "...", "cam_short": [lon,lat,w], "cam_long": [lon,lat,w], "do": [map actions as in SPEC.md, t=0],
         "small": "TOP LINE", "big": ["BIG", "LINES"], "chip": "NĂM 1954"}"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
from engine import Episode
from PIL import Image, ImageDraw, ImageFont

def frame(fmt, cam, do, era):
    spec = {"slug": "thumb", "era": era, "title_vi": "x", "music_seed": 1, "start_cam": cam,
            "hook": {"dur": 0.1, "cam_from": cam, "cam": cam, "text": ""},
            "beats": [{"dur": 6.0, "cam": cam, "cap": "", "do": do}], "next": {"dur": 0.5, "cam": cam, "text": ""}}
    return Episode(spec, fmt).frame(3.8).convert("RGBA")

def F(n, s):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", n), s)
    try: f.set_variation_by_axes([800])
    except Exception: pass
    return f

def make(cfg, fmt, out):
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
            t = cfg["chip"]; w = d.textlength(t, font=f3); y += 20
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

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1])); base = sys.argv[2]
    make(cfg, "short", base + "_short.jpg"); make(cfg, "long", base + "_16x9.jpg")
