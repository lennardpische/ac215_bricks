# usage: python3 compare.py WORKTREE SHOTS STATS.jsonl LIVELY.txt
import sys, json, csv, shutil, os
from PIL import Image, ImageDraw, ImageFont, ImageChops
W, SHOTS, STATS = sys.argv[1:4]
out = os.path.join(W, 'docs/milestone3/compare'); os.makedirs(out, exist_ok=True)
m0 = {r['building']: r for r in csv.DictReader(open(os.path.join(W, 'milestone1/baseline/metrics.csv')))}
st = {j['key']: j for j in map(json.loads, open(STATS))}
def font(n):
    for f in ['/System/Library/Fonts/Helvetica.ttc', '/System/Library/Fonts/Supplemental/Arial.ttf']:
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
F1, F2 = font(26), font(20)
def autocrop(im, pad=30):
    rgb = im.convert('RGB'); bg = Image.new('RGB', rgb.size, rgb.getpixel((5, 5)))
    diff = ImageChops.difference(rgb, bg).convert('L').point(lambda v: 255 if v > 18 else 0)
    b = diff.getbbox()
    if not b: return rgb
    return rgb.crop((max(0, b[0]-pad), max(0, b[1]-pad), min(rgb.width, b[2]+pad), min(rgb.height, b[3]+pad)))
H = 820
for k, s in st.items():
    before = os.path.join(W, 'milestone1/baseline/renders', k + '-v0.png'); after = os.path.join(SHOTS, k + '.png')
    if not os.path.exists(after): continue
    shutil.copy(before, os.path.join(out, k + '-before.png'))
    a = Image.open(after).convert('RGB'); a.quantize(256, method=Image.FASTOCTREE).save(os.path.join(out, k + '-after.png'), optimize=True)
    b = Image.open(before).convert('RGB')
    fit = lambda im: im.resize((max(1, round(im.width * H / im.height)), H), Image.LANCZOS) if im.height > H or im.width > 900 * im.height / H else im
    b2 = b.resize((round(b.width * H / b.height), H), Image.LANCZOS)
    sc = min(H / a.height, 1093 / a.width); a2 = a.resize((round(a.width * sc), round(a.height * sc)), Image.LANCZOS)
    top = 110; Wd = b2.width + 1093 + 60
    c = Image.new('RGB', (Wd, H + top + 20), a.getpixel((3, 3))); d = ImageDraw.Draw(c)
    c.paste(b2, (20, top)); c.paste(a2, (b2.width + 40 + (1093 - a2.width) // 2, top + (H - a2.height) // 2))
    r = m0[k]
    d.text((20, 18), f"{s['title']}", fill=(20, 20, 20), font=F1)
    d.text((20, 60), f"Before: model 0 (massing)  {int(r['pieces']):,} pcs · {r['colours']} colours · score {r['validator_score']} · {r['dropped_cells']} dropped cells", fill=(80, 80, 80), font=F2)
    d.text((b2.width + 40, 60), f"After: studio engine  {s['pieces']:,} pcs · {s['colours']} colours · {s['errors']} errors · {s['weak']} weak joints", fill=(80, 80, 80), font=F2)
    c.quantize(256, method=Image.FASTOCTREE).save(os.path.join(out, k + '-compare.png'), optimize=True)
    print('wrote', k)
