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
