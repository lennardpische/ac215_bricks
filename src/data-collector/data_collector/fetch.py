"""Polite HTTP: one shared client, a browser-like User-Agent, a delay between requests, retries with backoff,
and streamed downloads that hash as they write. Every source module goes through Fetcher so rate limits live
in one place (Rebrickable bans IPs that ignore 429s)."""

import hashlib
import logging
import threading
import time
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

# lego.com serves a stripped page to unknown agents; a plain browser string gets the normal one.
USER_AGENT = "Mozilla/5.0 (compatible; BrickedUp-data-collector/0.1; AC215 course project)"
# Wikimedia's robot policy (w.wiki/4wJS) wants tool/version (contact URL) library/version, and answers 403 to an
# agent without a contact; Overpass asks for a descriptive agent too.
API_USER_AGENT = (f"BrickedUp-data-collector/0.2 (https://github.com/lennardpische/ac215_bricks; Harvard AC215 course "
                  f"project, non-commercial) httpx/{httpx.__version__}")
RETRY_STATUSES = {429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    pass


class Fetcher:
    def __init__(self, delay: float = 1.0, retries: int = 3, timeout: float = 60.0, user_agent: str = USER_AGENT):
        self.delay = delay
        self.retries = retries
        self.client = httpx.Client(headers={"User-Agent": user_agent}, follow_redirects=True, timeout=timeout)
        self._lock = threading.Lock()
        self._last = 0.0

    def _wait_turn(self) -> None:
        # Spaces requests across all threads, so `delay` is a global rate, not a per-thread one.
        with self._lock:
            pause = self._last + self.delay - time.monotonic()
            if pause > 0:
                time.sleep(pause)
            self._last = time.monotonic()

    def _request(self, url: str, stream: bool = False):
        for attempt in range(1, self.retries + 1):
            self._wait_turn()
            try:
                req = self.client.build_request("GET", url)
                resp = self.client.send(req, stream=stream)
            except httpx.TransportError as e:
                err = f"{type(e).__name__}: {e}"
            else:
                if resp.status_code not in RETRY_STATUSES:
                    return resp
                err = f"HTTP {resp.status_code}"
                retry_after = resp.headers.get("Retry-After", "")
                resp.close()
                if retry_after.isdigit():
                    time.sleep(min(int(retry_after), 120))
            if attempt < self.retries:
                backoff = 2**attempt
                log.warning("%s on %s, retry %d/%d in %ds", err, url, attempt, self.retries - 1, backoff)
                time.sleep(backoff)
        raise FetchError(f"{err} after {self.retries} attempts: {url}")

    def get_text(self, url: str) -> str | None:
        """Page body, or None on 404 (a missing page is an answer, not a failure)."""
        resp = self._request(url)
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise FetchError(f"HTTP {resp.status_code}: {url}")
        return resp.text

    def download(self, url: str, dest: Path, max_bytes: int | None = None) -> tuple[int, str]:
        """Stream url to dest; returns (bytes, sha256). Writes to a .part file first so a crash never leaves a
        truncated file under the real name."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        resp = self._request(url, stream=True)
        try:
            if resp.status_code != 200:
                raise FetchError(f"HTTP {resp.status_code}: {url}")
            declared = int(resp.headers.get("Content-Length", 0) or 0)
            if max_bytes and declared > max_bytes:
                raise FetchError(f"{declared / 1e6:.0f} MB exceeds the {max_bytes / 1e6:.0f} MB cap: {url}")
            sha, size = hashlib.sha256(), 0
            with tmp.open("wb") as f:
                for chunk in resp.iter_bytes(1 << 20):
                    size += len(chunk)
                    if max_bytes and size > max_bytes:
                        raise FetchError(f"exceeded the {max_bytes / 1e6:.0f} MB cap mid-download: {url}")
                    sha.update(chunk)
                    f.write(chunk)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        finally:
            resp.close()
        tmp.replace(dest)
        return size, sha.hexdigest()

    def close(self) -> None:
        self.client.close()
