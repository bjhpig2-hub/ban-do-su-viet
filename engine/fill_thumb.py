import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import fill
from PIL import Image, ImageDraw
spec = json.load(open(sys.argv[1])); base = sys.argv[2]
for b in spec['beats']: b['cap'] = ''
spec['hook']['text'] = ''; spec['next']['text'] = ''; spec['next']['outro'] = ''
ep = fill.Fill(spec); seg = [s for s in ep.segs if s['kind'] == 'beat'][-1]
im = ep.frame(seg['t1'] - 0.2).convert('RGBA'); base_im = im.copy(); d = ImageDraw.Draw(im)
gold, white, red, ink = fill.GOLD, fill.WHITE, (200, 50, 45), (10, 10, 12)
F = fill.F
def c(t, f, fill_, y):
    w = d.textlength(t, font=f); d.text(((1080 - w) / 2, y), t, font=f, fill=fill_, stroke_width=6, stroke_fill=ink)
c(sys.argv[3], F('Playfair.ttf', 150), gold, 1480)
c(sys.argv[4], F('BeVietnamPro-Bold.ttf', 66), white, 1680)
im.convert('RGB').save(base + '_short.jpg', quality=92)
# 16:9: map crop on the right, text on the left
L = Image.new('RGB', (1920, 1080), fill.SEA); crop = base_im.convert('RGB').crop((0, 230, 1080, 1700)).resize((790, 1075))
L.paste(crop, (1080, 5)); d = ImageDraw.Draw(L)
d.text((80, 300), sys.argv[3], font=F('Playfair.ttf', 190), fill=gold, stroke_width=7, stroke_fill=ink)
y = 560
for line in sys.argv[5].split('|'):
    d.text((84, y), line, font=F('BeVietnamPro-Bold.ttf', 70), fill=white, stroke_width=5, stroke_fill=ink); y += 95
L.resize((1280, 720)).save(base + '_16x9.jpg', quality=92); print('ok')
