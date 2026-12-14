"""CPU load on the API for the autoscaling demo: catalogue models recompiled with force=true (a cached answer would cost
the pod nothing), from N concurrent workers, for a fixed time. Standard library only, so it runs anywhere:

    python3 src/deployment/gke/loadtest.py https://34-120-1-2.sslip.io --workers 16 --seconds 300

Prints one line every 10 s (requests, errors, p50/p95 latency) and a summary at the end. Catalogue builds only:
it never calls the paid generator.
"""

import argparse
import json
import statistics
import threading
import time
import urllib.error
import urllib.request

BUILDINGS = ["giza", "washington"]


def one(base: str, building: str, target: int, timeout: float) -> tuple[bool, float]:
    body = json.dumps({"building": building, "target": target, "force": True}).encode()
    req = urllib.request.Request(f"{base}/api/v1/predict", data=body, headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            ok = r.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        ok = False
    return ok, time.monotonic() - t0


def run(base: str, workers: int, seconds: float, target: int, timeout: float) -> dict:
    stop = time.monotonic() + seconds
    lock = threading.Lock()
    lat: list[float] = []
    errors = 0

    def worker(i: int) -> None:
        nonlocal errors
        n = 0
        while time.monotonic() < stop:
            # target + i: each worker its own run id, so workers never queue on the API's per-run compile lock.
            ok, dt = one(base, BUILDINGS[(i + n) % len(BUILDINGS)], target + i, timeout)
            n += 1
            with lock:
                if ok:
                    lat.append(dt)
                else:
                    errors += 1

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(workers)]
    for t in threads:
        t.start()
    while (left := stop - time.monotonic()) > 0:
        time.sleep(min(10, left))
        with lock:
            print(summary(lat, errors), flush=True)
    for t in threads:
        t.join()    # requests in flight at the deadline finish (and count)
    return {"ok": len(lat), "errors": errors, **percentiles(lat)}


def percentiles(lat: list[float]) -> dict:
    if len(lat) < 2:
        return {"p50_s": lat[0] if lat else None, "p95_s": lat[0] if lat else None}
    q = statistics.quantiles(lat, n=20)
    return {"p50_s": round(statistics.median(lat), 2), "p95_s": round(q[18], 2)}


def summary(lat: list[float], errors: int) -> str:
    p = percentiles(lat)
    return f"{time.strftime('%H:%M:%S')}  ok={len(lat)}  errors={errors}  p50={p['p50_s']}s  p95={p['p95_s']}s"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", help="the app's URL, e.g. https://<host> (or http://localhost:8000 against a local API)")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--seconds", type=float, default=300)
    ap.add_argument("--target", type=int, default=1500, help="piece budget per model (bigger = more CPU per request)")
    ap.add_argument("--timeout", type=float, default=120)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.base.rstrip("/"), a.workers, a.seconds, a.target, a.timeout)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
