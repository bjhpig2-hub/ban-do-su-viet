import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import sand
from PIL import Image, ImageDraw
spec = json.load(open(sys.argv[1])); base = sys.argv[2]
for b in spec['beats']: b['cap'] = ''
spec['hook']['text'] = ''; spec['next']['text'] = ''; spec['next']['outro'] = ''
ep = sand.Sand(spec); seg = [s for s in ep.segs if s['kind'] == 'beat'][-1]
im = ep.frame(seg['t1'] - 0.2).convert('RGBA')
d = ImageDraw.Draw(im); d.rectangle([0, 1310, 1080, 1920], fill=sand.BG + (255,))
ink = (10, 10, 12)
def c(t, f, fill, y):
    w = d.textlength(t, font=f); d.text(((1080 - w) / 2, y), t, font=f, fill=fill, stroke_width=6, stroke_fill=ink)
c(sys.argv[3], sand.F('Playfair.ttf', 170), sand.GOLD, 1400)
c(sys.argv[4], sand.F(sand.B, 70), sand.WHITE, 1630)
im.convert('RGB').save(base + '_short.jpg', quality=92)
L = Image.new('RGB', (1920, 1080), sand.BG); crop = im.convert('RGB').crop((0, 260, 1080, 1310)).resize((1080, 1050))
L.paste(crop, (840, 15)); d = ImageDraw.Draw(L)
d.text((80, 300), sys.argv[3], font=sand.F('Playfair.ttf', 190), fill=sand.GOLD, stroke_width=7, stroke_fill=ink)
y = 560
for line in sys.argv[5].split('|'):
    d.text((84, y), line, font=sand.F(sand.B, 70), fill=sand.WHITE, stroke_width=5, stroke_fill=ink); y += 95
L.resize((1280, 720)).save(base + '_16x9.jpg', quality=92); print('ok')
