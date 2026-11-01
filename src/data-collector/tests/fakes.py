"""Offline stand-in for Fetcher: serves tiny fixtures by URL so tests never touch the network."""

import gzip
import hashlib
from pathlib import Path

from data_collector import rebrickable
from data_collector.fetch import FetchError

THEMES = "id,name,parent_id\n252,Architecture,\n999,Architecture Skylines,252\n1,Technic,\n"
SETS = (
    "set_num,name,year,theme_id,num_parts,img_url\n"
    "21058-1,Great Pyramid of Giza,2022,252,1476,x\n"
    "21042-1,Statue of Liberty,2018,252,1685,x\n"
    "21028-1,New York City,2016,999,598,x\n"
    "42044-1,Display Team Jet,2016,1,145,x\n"
)
INVENTORIES = "id,version,set_num\n10,1,21058-1\n11,1,21042-1\n12,2,21042-1\n13,1,42044-1\n"
INVENTORY_PARTS = (
    "inventory_id,part_num,color_id,quantity,is_spare,img_url\n"
    "10,3001,19,4,f,x\n11,3002,15,9,f,x\n12,3003,15,2,f,x\n13,3004,0,1,f,x\n"
)

LEGO_PAGE = (
    '{"buildingInstructions":[{"__typename":"BuildingInstruction","isAdditionalInfoBooklet":false,'
    '"sequence":{"__typename":"Sequence","total":"2","element":"1"},"pdf":{"__typename":"PDF",'
    '"pdfUrl":"https:\\u002F\\u002Fwww.lego.com\\u002Fcdn\\u002Fproduct.bi.core.pdf\\u002F111.pdf","fileSize":"12"}},'
    '{"__typename":"BuildingInstruction","isAdditionalInfoBooklet":false,'
    '"sequence":{"__typename":"Sequence","total":"2","element":"2"},"pdf":{"__typename":"PDF",'
    '"pdfUrl":"https://www.lego.com/cdn/product.bi.core.pdf/222.pdf","fileSize":"12"}},'
    '{"__typename":"BuildingInstruction","isAdditionalInfoBooklet":true,'
    '"sequence":{"__typename":"Sequence","total":"1","element":"1"},"pdf":{"__typename":"PDF",'
    '"pdfUrl":"https://www.lego.com/cdn/product.bi.core.pdf/333.pdf","fileSize":"12"}}]}'
)
OMR_PAGE = (
    '<img src="https://library.ldraw.org/media/omr_models/77/21058-1.png?v=1" alt="21058-1 - Great Pyramid of Giza">'
    '<a href="https://library.ldraw.org/media/omr_models/77/21058-1.mpd?v=1">Download</a>'
    '<a href="https://library.ldraw.org/media/omr_models/77/21058-1.mpd?v=1">again</a>'
)
MPD = "0 FILE main.ldr\n0 Main\n1 19 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat\n1 19 0 -24 0 1 0 0 0 1 0 0 0 1 3001.dat\n"


def gz(text: str) -> bytes:
    return gzip.compress(text.encode())


class FakeFetcher:
    def __init__(self, *_, fail=(), **__):
        self.fail = set(fail)
        self.calls: list[str] = []
        tables = {t: gz("id\n") for t in rebrickable.TABLES}
        tables.update(themes=gz(THEMES), sets=gz(SETS), inventories=gz(INVENTORIES), inventory_parts=gz(INVENTORY_PARTS))
        self.files = {rebrickable.CDN.format(table=t): body for t, body in tables.items()}
        self.files["https://library.ldraw.org/media/omr_models/77/21058-1.mpd"] = MPD.encode()
        for n in (111, 222, 333):
            self.files[f"https://www.lego.com/cdn/product.bi.core.pdf/{n}.pdf"] = b"%PDF-1.4 fake"
        self.pages = {
            "https://www.lego.com/en-us/service/building-instructions/21058": LEGO_PAGE,
            "https://www.lego.com/en-us/service/building-instructions/21042": "<html>no booklets</html>",
        }

    def _check(self, url):
        self.calls.append(url)
        if any(f in url for f in self.fail):
            raise FetchError(f"HTTP 503 after 3 attempts: {url}")

    def get_text(self, url):
        self._check(url)
        return self.pages.get(url)

    def download(self, url, dest: Path, max_bytes=None):
        self._check(url)
        if url not in self.files:
            raise FetchError(f"HTTP 404: {url}")
        body = self.files[url]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        return len(body), hashlib.sha256(body).hexdigest()

    def close(self):
        pass


# ---------------------------------------------------------------- buildings (Wikipedia + Overpass)

import json as _json  # noqa: E402
import math as _math  # noqa: E402
from urllib.parse import unquote_plus as _unquote  # noqa: E402

M_LAT = 1 / 111194.93  # degrees per metre north (EARTH_R = 6371008.8)


def m_lon(lat):
    return M_LAT / _math.cos(_math.radians(lat))


def rect(lat, lon, w, d, dx=0.0, dz=0.0):
    """Closed (lat, lon) ring of a w (east) x d (north) metre rectangle centred dx east / dz north of the point."""
    pts = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2), (-w / 2, -d / 2)]
    return [{"lat": lat + (z + dz) * M_LAT, "lon": lon + (x + dx) * m_lon(lat)} for x, z in pts]


TOWER = (42.0, -71.0)
HALL = (42.1, -71.1)
COURT = (42.2, -71.2)

BUILDINGS_CSV = (
    "key,name,city,country,continent,type,wiki_title,benchmark,university,lat,lon\n"
    "test-tower,Test Tower,Boston,United States,North America,tower,Test Tower,1,,,\n"
    "test-hall,Test Hall,Cambridge MA,United States,North America,campus,Test Hall,0,Harvard,,\n"
    "courtyard,Courtyard Block,Paris,France,Europe,civic,,0,,42.2,-71.2\n"
    "missing,Missing Place,Nowhere,Nowhere,Europe,monument,Missing Place,1,,,\n"
)

WIKI = {
    "Test_Tower": {"type": "standard", "title": "Test Tower", "wikibase_item": "Q1",
                   "coordinates": {"lat": TOWER[0], "lon": TOWER[1]},
                   "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Test_Tower"}},
                   "extract": "Test Tower is a skyscraper. " + "word " * 120},
    "Test_Hall": {"type": "standard", "title": "Test Hall", "wikibase_item": "Q2",
                  "coordinates": {"lat": HALL[0], "lon": HALL[1]}, "extract": "Test Hall is a university building."},
}
WIKITEXT = {
    "Test Hall": "{{Infobox building\n| name = Test Hall\n| height = {{convert|30|m|ft}}<ref>x</ref>\n| floor_count = 4\n}}\nText.",
}

OVERPASS = {
    # the article's id is on both the 1 ha site and the 40 x 20 m tower; the tower must win, with its part's height
    f"{TOWER[0]:.6f}": {"elements": [
        {"type": "way", "id": 10, "tags": {"landuse": "commercial", "wikidata": "Q1", "name": "Test Tower site"},
         "geometry": rect(*TOWER, 100, 100)},
        {"type": "way", "id": 11, "tags": {"building": "office", "wikidata": "Q1", "name": "Test Tower", "height": "150",
                                           "building:levels": "40", "roof:shape": "flat"},
         "geometry": rect(*TOWER, 40, 20)},
        {"type": "way", "id": 12, "tags": {"building:part": "yes", "height": "200 m"}, "geometry": rect(*TOWER, 10, 10)},
        {"type": "way", "id": 13, "tags": {"building": "yes", "height": "900"}, "geometry": rect(*TOWER, 10, 10, dx=60)},
    ]},
    # no wikidata tag: matched by name, no OSM height -> Wikipedia infobox
    f"{HALL[0]:.6f}": {"elements": [
        {"type": "way", "id": 20, "tags": {"building": "university", "name": "Test Hall", "building:levels": "4"},
         "geometry": rect(*HALL, 30, 60)},
        {"type": "way", "id": 21, "tags": {"building": "yes"}, "geometry": rect(*HALL, 10, 10, dx=40)},
    ]},
    # multipolygon whose outer ring is split over two ways, with a courtyard; only levels -> levels * 3.5
    f"{COURT[0]:.6f}": {"elements": [
        {"type": "relation", "id": 30, "tags": {"type": "multipolygon", "building": "yes", "building:levels": "2"},
         "members": [
             {"type": "way", "ref": 1, "role": "outer", "geometry": rect(*COURT, 50, 50)[:3]},
             {"type": "way", "ref": 2, "role": "outer", "geometry": rect(*COURT, 50, 50)[2:]},
             {"type": "way", "ref": 3, "role": "inner", "geometry": rect(*COURT, 20, 20)},
         ]},
    ]},
}


class BuildingsFetcher:
    """Serves Wikipedia summary / wikitext and Overpass JSON by URL, like the real APIs (404 -> None)."""

    def __init__(self, fail=()):
        self.fail = set(fail)
        self.calls: list[str] = []

    def get_text(self, url):
        self.calls.append(url)
        if any(f in url for f in self.fail):
            raise FetchError(f"HTTP 504 after 5 attempts: {url}")
        if "/page/summary/" in url:
            body = WIKI.get(_unquote(url.rsplit("/", 1)[1]))
        elif "w/api.php" in url:
            page = _unquote(url.split("page=", 1)[1].split("&", 1)[0])
            body = {"parse": {"title": page, "wikitext": WIKITEXT[page]}} if page in WIKITEXT else None
        elif "overpass-api.de" in url:
            q = _unquote(url)
            body = next((v for k, v in OVERPASS.items() if k in q), {"elements": []})
        else:
            body = None
        return None if body is None else _json.dumps(body)

    def close(self):
        pass
