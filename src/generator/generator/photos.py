"""Reference photos for the designer agent, from Wikimedia Commons (free licences, no key).

    find_photos("Memorial Hall Harvard", 4) -> [Photo(title, page_url, licence, media_type, data_b64), ...]

One search request (the MediaWiki API, File: namespace, bitmaps only), then each image is downloaded as an
800 px wide thumbnail, small enough to send to Claude. `fetch` is injectable so tests never touch the network.
The User-Agent is the generic project one that Wikimedia's policy asks automated clients for.
"""

from __future__ import annotations

import base64
import html
import re
from dataclasses import dataclass
from typing import Callable

API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia blocks cloud IPs (GKE) whose User-Agent has no contact: a URL is enough (https://w.wiki/4wJS).
UA = "BrickedUp-generator/1.0 (https://github.com/lennardpische/ac215_bricks)"


@dataclass
class Photo:
    title: str
    page_url: str
    licence: str
    media_type: str
    data_b64: str


def _http_get(url: str, params: dict | None = None, timeout: float = 20.0) -> tuple[bytes, str]:
    import httpx
    r = httpx.get(url, params=params, headers={"User-Agent": UA}, timeout=timeout, follow_redirects=True)
    r.raise_for_status()
    return r.content, r.headers.get("content-type", "")


def find_photos(query: str, count: int = 4, width: int = 800, fetch: Callable = _http_get) -> list[Photo]:
    count = max(1, min(int(count), 6))
    params = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
              "gsrnamespace": 6, "gsrlimit": count * 2, "prop": "imageinfo", "iiprop": "url|mime|extmetadata",
              "iiurlwidth": width}
    import json
    body, _ = fetch(API, params)
    pages = (json.loads(body).get("query") or {}).get("pages") or {}
    out: list[Photo] = []
    for pg in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (pg.get("imageinfo") or [{}])[0]
        mime = info.get("mime", "")
        if mime not in ("image/jpeg", "image/png"):
            continue
        thumb = info.get("thumburl") or info.get("url")
        if not thumb:
            continue
        try:
            data, ctype = fetch(thumb, None)
        except Exception:
            continue
        media = "image/png" if "png" in (ctype or mime) else "image/jpeg"
        meta = info.get("extmetadata") or {}
        lic = re.sub(r"<[^>]+>", "", html.unescape((meta.get("LicenseShortName") or {}).get("value", ""))) or "see page"
        out.append(Photo(pg.get("title", ""), info.get("descriptionurl", ""), lic, media, base64.b64encode(data).decode()))
        if len(out) >= count:
            break
    return out
