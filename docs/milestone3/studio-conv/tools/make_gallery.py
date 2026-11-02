"""Contact sheets: per building, massing render | Brick Studio render of the converted spec | gallery original (if any).

python3 make_gallery.py SHOTS MASSING_SHOTS STATS_JSONL OUT.png [--prefix s-] [--title TEXT]
"""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageChops
SH, MS, ST, OUT = sys.argv[1:5]
prefix = sys.argv[sys.argv.index('--prefix') + 1] if '--prefix' in sys.argv else ''
title = sys.argv[sys.argv.index('--title') + 1] if '--title' in sys.argv else ''
COMPARE = os.path.join(os.path.dirname(__file__), '..', '..', 'compare')
GALLERY = {'esb': 'esb', 'petronas': 'petronas', 'taipei': 'taipei', 'burj': 'burj', 'arc': 'arc', 'cctv': 'cctv', 'willis': 'willis', 'washington': 'washington'}
def font(n):
    for f in ['/System/Library/Fonts/Helvetica.ttc', '/System/Library/Fonts/Supplemental/Arial.ttf']:
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
F1, F2 = font(22), font(15)
def crop(im, pad=16):
    rgb = im.convert('RGB'); bg = Image.new('RGB', rgb.size, rgb.getpixel((3, 3)))
    b = ImageChops.difference(rgb, bg).convert('L').point(lambda v: 255 if v > 18 else 0).getbbox()
    return rgb.crop((max(0, b[0]-pad), max(0, b[1]-pad), min(rgb.width, b[2]+pad), min(rgb.height, b[3]+pad))) if b else rgb
def fit(im, w, h):
    s = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
stats = [json.loads(l) for l in open(ST) if l.strip()]
stats = [s for s in stats if s['key'].startswith(prefix) and 'pieces' in s]
CW, CH, top = 420, 470, 70
cols = 3
rows = []
for s in stats:
    k = s['key'][len(prefix):]
    cells = []
    m = os.path.join(MS, ('s-' if prefix else 't-') + k + '.png')
    cells.append(('massing engine (same spec, ~2,500 pcs)', crop(Image.open(m)) if os.path.exists(m) else None))
    cells.append((f"Brick Studio via spec_studio.js: {s['pieces']:,} pcs, {s['nerr']} errors", crop(Image.open(os.path.join(SH, s['key'] + '.png')))))
    g = GALLERY.get(k)
    gp = os.path.join(COMPARE, f'{g}-after.png') if g else None
    cells.append(('gallery original (hand-written studio program)' if gp else 'no gallery original', crop(Image.open(gp)) if gp and os.path.exists(gp) else None))
    rows.append((s, cells))
W = cols * CW + 40
H = (60 if title else 0) + len(rows) * (CH + top)
c = Image.new('RGB', (W, H), (250, 250, 248)); d = ImageDraw.Draw(c)
y = 0
if title: d.text((20, 18), title, fill=(20, 20, 20), font=F1); y = 60
for s, cells in rows:
    st = s['style']
    d.text((20, y + 10), f"{s['name']}  ·  1 stud = {s['mps']} m  ·  {st['material']} / {st['windows']} windows / {st['setting']}", fill=(20, 20, 20), font=F1)
    for n, (lab, im) in enumerate(cells):
        x0 = 20 + n * CW
        d.text((x0, y + 42), lab, fill=(90, 90, 90), font=F2)
        if im is not None:
            f = fit(im, CW - 20, CH - 10); c.paste(f, (x0 + (CW - 20 - f.width) // 2, y + top + (CH - 10 - f.height) // 2))
    y += CH + top
c.save(OUT, optimize=True)
print('wrote', OUT, c.size)
