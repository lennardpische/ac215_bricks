"""gallery_assets.py WORK OUT_PUBLIC OUT_DATA: renders + photos in WORK -> web images in OUT_PUBLIC, entries in OUT_DATA (JSON)."""
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops
work, pub, data_out = map(Path, sys.argv[1:4]); pub.mkdir(parents=True, exist_ok=True)
CITY = {"arc": "Paris", "burj": "Dubai", "cctv": "Beijing", "citic": "Beijing", "esb": "New York", "giza": "Giza",
        "hallgrimskirkja": "Reykjavík", "harvard-hall": "Cambridge, MA", "memorial-hall": "Cambridge, MA", "patneff": "Waco, TX",
        "petronas": "Kuala Lumpur", "shanghai": "Shanghai", "taipei": "Taipei", "washington": "Washington, DC", "willis": "Chicago"}
ORDER = ["harvard-hall", "memorial-hall", "esb", "taipei", "petronas", "burj", "hallgrimskirkja", "arc", "cctv", "shanghai",
         "willis", "giza", "citic", "washington", "patneff"]
credits = json.loads((work / "photos" / "credits.json").read_text())

def trimmed(path, side, pad=0.06):
    """A square cut from the render around the model, keeping the render's own background (no seams)."""
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((2, im.height // 2)))
    l, t, r, b = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    s = min(int(max(r - l, b - t) * (1 + 2 * pad)), min(im.size))
    cx, cy = (l + r) // 2, (t + b) // 2
    x = min(max(cx - s // 2, 0), im.width - s); y = min(max(cy - s // 2, 0), im.height - s)
    return im.crop((x, y, x + s, y + s)).resize((side, side), Image.LANCZOS)


def square(path, side):
    im = Image.open(path).convert("RGB"); s = min(im.size)
    l, t = (im.width - s) // 2, max(0, (im.height - s) // 3)       # a little above centre: towers keep their tops
    return im.crop((l, t, l + s, t + s)).resize((side, side), Image.LANCZOS)

entries = []
for key in ORDER:
    summary = json.loads((work / f"{key}.summary.json").read_text())
    trimmed(work / f"{key}-card.png", 560).save(pub / f"{key}-card.webp", quality=82)
    trimmed(work / f"{key}-front.png", 800, 0.04).save(pub / f"{key}-lego.webp", quality=82)
    e = {"key": key, "title": summary.get("name") or key, "city": CITY[key], "pieces": summary["pieces"],
         "score": summary["validation"]["score"]}
    if key in credits:
        square(work / "photos" / f"{key}.jpg", 800).save(pub / f"{key}-photo.webp", quality=80)
        e["photo"] = credits[key]
    entries.append(e)
data_out.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n")
print(len(entries), "entries;", sum(f.stat().st_size for f in pub.glob("*.webp")) // 1024, "KB of images")
