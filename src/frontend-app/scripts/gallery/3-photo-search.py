"""gallery_search.py OUTDIR key=query[#n] ...: n-th free Commons search result per key (default 0), merged into credits.json."""
import json
import re
import sys
import html
from pathlib import Path
import httpx
OUT = Path(sys.argv[1]); credits = json.loads((OUT / "credits.json").read_text())
UA = {"User-Agent": "BrickedUp-gallery/1.0 (https://github.com/lennardpische/ac215_bricks)"}
strip = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()
c = httpx.Client(headers=UA, timeout=30, follow_redirects=True)
for arg in sys.argv[2:]:
    key, q = arg.split("=", 1)
    q, _, n = q.partition("#")
    n = int(n or 0)
    r = c.get("https://commons.wikimedia.org/w/api.php", params={"action": "query", "generator": "search", "gsrsearch": q + " filetype:bitmap",
              "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280, "format": "json"}).json()
    pages = sorted(r["query"]["pages"].values(), key=lambda p: p["index"])
    ok = [p for p in pages if re.search(r"CC|Public domain|PD", strip(p["imageinfo"][0]["extmetadata"].get("LicenseShortName", {}).get("value")), re.I)
          and p["imageinfo"][0]["width"] >= 800]
    print(key, [p["title"][5:60] for p in ok[:6]])
    p = ok[n]; ii = p["imageinfo"][0]; md = ii["extmetadata"]
    (OUT / f"{key}.jpg").write_bytes(c.get(ii["thumburl"]).content)
    credits[key] = {"file": p["title"][5:], "author": strip(md.get("Artist", {}).get("value"))[:120],
                    "licence": strip(md.get("LicenseShortName", {}).get("value")), "url": ii["descriptionurl"]}
(OUT / "credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False))
