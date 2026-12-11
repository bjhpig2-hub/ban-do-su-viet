import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.dirname(os.path.abspath(__file__)))
import merc, engine as E
from PIL import Image, ImageDraw, ImageFont
s = json.load(open('specs/merc_001.json'))
for b in s['beats']: b['cap'] = ''
s['hook']['text'] = ''; s['next']['text'] = ''; s['next']['outro'] = ''
def F(n, z):
    f = ImageFont.truetype('fonts/' + n, z)
    try: f.set_variation_by_axes([800])
    except Exception: pass
    return f
for fmt, cam, out in (('short', [-41.0, 75.5, 58.0], 'out/merc_001_thumb_short.jpg'), ('long', [-78.0, 70.0, 110.0], 'out/merc_001_thumb_16x9.jpg')):
    sp = json.loads(json.dumps(s)); sp['beats'][6]['cam'] = cam
    ep = merc.Merc(sp, fmt); ep.thumb = True; seg = [x for x in ep.segs if x['kind'] == 'beat'][6]
    im = ep.frame(seg['t1'] - 0.3).convert('RGBA'); W, H = im.size
    g = Image.new('L', (1, H))
    if fmt == 'short':
        for y in range(H): g.putpixel((0, y), int(225 * max(0, 1 - y / (H * 0.38))))
        g = g.resize((W, H))
    else:
        g = Image.new('L', (W, 1))
        for x in range(W): g.putpixel((x, 0), int(225 * max(0, 1 - x / (W * 0.6))))
        g = g.resize((W, H))
    sh = Image.new('RGBA', (W, H), (12, 16, 22, 255)); sh.putalpha(g); im = Image.alpha_composite(im, sh)
    d = ImageDraw.Draw(im); gold, white, red, ink = (246, 196, 72), (250, 246, 236), (200, 50, 45), (10, 10, 12)
    if fmt == 'short':
        def c(t, f, fill, y):
            w = d.textlength(t, font=f); d.text(((W - w) / 2, y), t, font=f, fill=fill, stroke_width=6, stroke_fill=ink)
        c('VIỆT NAM ĐẶT LÊN', F('BeVietnamPro-Bold.ttf', 80), white, 230)
        c('GREENLAND', F('Playfair.ttf', 170), gold, 340)
        t = 'TO GẤP 10 LẦN?'; f = F('BeVietnamPro-Bold.ttf', 70); w = d.textlength(t, font=f)
        d.rounded_rectangle(((W - w) / 2 - 36, 580, (W + w) / 2 + 36, 685), 50, fill=red); d.text(((W - w) / 2, 592), t, font=f, fill=white)
    else:
        x = 80
        d.text((x, 90), 'VIỆT NAM ĐẶT LÊN', font=F('BeVietnamPro-Bold.ttf', 70), fill=white, stroke_width=5, stroke_fill=ink)
        d.text((x, 180), 'GREENLAND', font=F('Playfair.ttf', 170), fill=gold, stroke_width=6, stroke_fill=ink)
        t = 'TO GẤP 10 LẦN?'; f = F('BeVietnamPro-Bold.ttf', 62); w = d.textlength(t, font=f)
        d.rounded_rectangle((x, 420, x + w + 64, 515), 46, fill=red); d.text((x + 32, 430), t, font=f, fill=white)
    im = im.convert('RGB')
    if fmt != 'short': im = im.resize((1280, 720))
    im.save(out, quality=92); print(out)
