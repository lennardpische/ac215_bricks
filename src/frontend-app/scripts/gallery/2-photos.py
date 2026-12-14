"""Lead photo of each landmark from Wikipedia, only when it is a free file on Wikimedia Commons; with its credit."""
import json
import re
import sys
import html
from pathlib import Path
import httpx
OUT = Path(sys.argv[1])
UA = {"User-Agent": "BrickedUp-gallery/1.0 (https://github.com/lennardpische/ac215_bricks)"}
PAGES = {"arc": "Arc de Triomphe", "burj": "Burj Khalifa", "cctv": "CCTV Headquarters", "citic": "CITIC Tower",
         "esb": "Empire State Building", "giza": "Giza pyramid complex", "hallgrimskirkja": "Hallgrímskirkja",
         "harvard-hall": "Harvard Hall", "memorial-hall": "Memorial Hall (Harvard University)", "patneff": "Pat Neff Hall",
         "petronas": "Petronas Towers", "shanghai": "Shanghai Tower", "taipei": "Taipei 101",
         "washington": "Washington Monument", "willis": "Willis Tower"}
strip = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()
credits = {}
with httpx.Client(headers=UA, timeout=30, follow_redirects=True) as c:
    for key, title in PAGES.items():
        r = c.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "titles": title, "prop": "pageimages",
                  "piprop": "name", "format": "json", "redirects": 1}).json()
        page = next(iter(r["query"]["pages"].values()))
        name = page.get("pageimage")
        if not name:
            print(key, "no lead image"); continue
        info = c.get("https://commons.wikimedia.org/w/api.php", params={"action": "query", "titles": f"File:{name}",
                     "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1280, "format": "json"}).json()
        p = next(iter(info["query"]["pages"].values()))
        if "imageinfo" not in p:
            print(key, name, "not on Commons (likely non-free)"); continue
        ii = p["imageinfo"][0]; md = ii.get("extmetadata", {})
        lic = strip(md.get("LicenseShortName", {}).get("value"))
        if not re.search(r"CC|Public domain|PD|GFDL", lic, re.I):
            print(key, name, "licence?", lic); continue
        img = c.get(ii["thumburl"]).content
        (OUT / f"{key}.jpg").write_bytes(img)
        credits[key] = {"file": name, "author": strip(md.get("Artist", {}).get("value"))[:120], "licence": lic,
                        "url": ii["descriptionurl"]}
        print(key, lic, "|", credits[key]["author"][:50])
(OUT / "credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False))
