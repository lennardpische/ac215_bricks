"""SMOKE SAMPLE generator: a small, compiler-validated spec -> massing-program set for the local smoke run.

This is NOT the M3 training set. Workstream F builds the real one (src/model-training/data_builder/,
processed/train/<version>/). This module exists so the trainer can be exercised end to end before F's data
lands: it writes the same contract

    {id, prompt, completion, meta: {source, building_key, engine: "massing", valid, score, pieces, smoke: true}}

to $DATA_DIR/processed/train/smoke-g/{train,val,test}.jsonl. Every program follows the style of
src/compiler/js/examples/stepped-tower.js and is compiled and validated by the real compiler (node js/run.js
pipeline); invalid programs are dropped.

    uv run brickedup-smoke-data --data-dir ./data --n 60 --compiler-dir ../../compiler
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMES = [
    ("light grey walls, dark grey base", {"wall": 71, "trim": 72, "roof": 72, "base": 72, "glass": 41}),
    ("white walls, light grey base", {"wall": 15, "trim": 71, "roof": 71, "base": 71, "glass": 41}),
    ("tan walls, dark tan base", {"wall": 19, "trim": 28, "roof": 28, "base": 28, "glass": 41}),
    ("dark blue glass walls, black base", {"wall": 272, "trim": 0, "roof": 0, "base": 0, "glass": 41}),
    ("sand blue walls, dark grey base", {"wall": 379, "trim": 72, "roof": 72, "base": 72, "glass": 41}),
    ("red brick walls, dark grey base", {"wall": 4, "trim": 72, "roof": 72, "base": 72, "glass": 41}),
]


def _r(rng: random.Random, lo: int, hi: int, step: int = 2) -> int:
    return rng.randrange(lo, hi + 1, step)


def _header(name: str, scheme: dict, w: int, d: int, h: int, prims: str) -> str:
    sch = ", ".join(f"{k}: {v}" for k, v in scheme.items())
    return (
        "module.exports = (api) => {\n"
        f"  const {{ {prims} }} = api.primitives;\n"
        "  return {\n"
        f"    name: {json.dumps(name)}, city: \"Procedural\",\n"
        f"    scheme: {{ {sch} }},\n"
        f"    site: {{ width: {w}, depth: {d}, height: {h} }},\n"
        f"    facade(b, ctx) {{ return b.layer < 2 ? {scheme['base']} : {scheme['wall']}; }},\n"
        "    build() {\n"
    )


_FOOTER = "    }\n  };\n};\n"


def stepped(rng, i, sdesc, scheme):
    w = _r(rng, 24, 60); h1 = _r(rng, 10, 30); s2 = _r(rng, w // 2, w - 6); h2 = _r(rng, 20, 60)
    s3 = _r(rng, max(6, s2 // 3), s2 - 4); h3 = _r(rng, 8, 24)
    o2 = (w - s2) // 2; o3 = (w - s3) // 2; H = h1 + h2 + h3
    name = f"Stepped tower {i}"
    body = (
        "      return union(\n"
        f"        prism({{ footprint: rect(0, 0, {w}, {w}), y0: 0, height: {h1} }}),\n"
        f"        prism({{ footprint: rect({o2}, {o2}, {s2}, {s2}), y0: {h1}, height: {h2} }}),\n"
        f"        prism({{ footprint: rect({o3}, {o3}, {s3}, {s3}), y0: {h1 + h2}, height: {h3} }})\n"
        "      );\n"
    )
    prompt = (f"Three-tier stepped tower, {H} m tall on a {w} x {w} m square site. A {w} m square base {h1} m high, "
              f"a centred {s2} m square shaft to {h1 + h2} m, and a {s3} m square crown on top. {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, w, w, H, "prism, union, rect") + body + _FOOTER


def podium_cylinder(rng, i, sdesc, scheme):
    w = _r(rng, 30, 64); d = _r(rng, 30, 64); hp = _r(rng, 8, 24); r = _r(rng, 6, min(w, d) // 2 - 2, 1)
    ht = _r(rng, 30, 110); dome = rng.random() < 0.5
    cx, cz = w // 2, d // 2; H = hp + ht + (r if dome else 0)
    name = f"Round tower {i}"
    parts = [f"        prism({{ footprint: rect(0, 0, {w}, {d}), y0: 0, height: {hp} }})",
             f"        cylinder({{ cx: {cx}, cz: {cz}, r: {r}, y0: {hp}, height: {ht} }})"]
    if dome:
        parts.append(f"        dome({{ cx: {cx}, cz: {cz}, r: {r}, y0: {hp + ht} }})")
    body = "      return union(\n" + ",\n".join(parts) + "\n      );\n"
    prompt = (f"Cylindrical tower of radius {r} m rising {ht} m from the centre of a {w} x {d} m podium {hp} m high"
              + (f", capped by a hemispherical dome" if dome else ", flat roof") + f"; {H} m overall. {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, w, d, H, "prism, cylinder, dome, union, rect") + body + _FOOTER


def tapered(rng, i, sdesc, scheme):
    w = _r(rng, 30, 60); hb = _r(rng, 6, 20); w0 = _r(rng, w // 2, w - 4); w1 = _r(rng, 6, max(8, w0 // 2)); ht = _r(rng, 40, 140)
    H = hb + ht; c = w // 2
    name = f"Tapered tower {i}"
    body = (
        "      return union(\n"
        f"        prism({{ footprint: rect(0, 0, {w}, {w}), y0: 0, height: {hb} }}),\n"
        f"        frustum({{ cx: {c}, cz: {c}, w0: {w0}, w1: {w1}, y0: {hb}, height: {ht} }})\n"
        "      );\n"
    )
    prompt = (f"Tapering tower on a {w} x {w} m base {hb} m high: the shaft narrows from {w0} m square to {w1} m square "
              f"over {ht} m, {H} m overall. {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, w, w, H, "prism, frustum, union, rect") + body + _FOOTER


def l_block(rng, i, sdesc, scheme):
    a = _r(rng, 40, 80); t = _r(rng, 10, 20); b = _r(rng, 30, 70); h = _r(rng, 12, 36)
    tw = _r(rng, 8, t); th = _r(rng, 20, 70); H = h + th
    name = f"L-shaped block {i}"
    body = (
        "      return union(\n"
        f"        prism({{ footprint: rect(0, 0, {a}, {t}), y0: 0, height: {h} }}),\n"
        f"        prism({{ footprint: rect(0, 0, {t}, {b}), y0: 0, height: {h} }}),\n"
        f"        prism({{ footprint: rect(0, 0, {tw}, {tw}), y0: {h}, height: {th} }})\n"
        "      );\n"
    )
    prompt = (f"L-shaped block {h} m high: one wing {a} x {t} m along the south edge, another {t} x {b} m along the "
              f"west edge, with a {tw} m square corner tower rising {th} m above the roof at the south-west corner "
              f"({H} m overall). {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, a, b, H, "prism, union, rect") + body + _FOOTER


def twin(rng, i, sdesc, scheme):
    w = _r(rng, 50, 90); d = _r(rng, 24, 40); hp = _r(rng, 8, 20); s = _r(rng, 10, min(d, w // 3)); h1 = _r(rng, 40, 120)
    h2 = _r(rng, 40, 120); oz = (d - s) // 2; H = hp + max(h1, h2)
    name = f"Twin towers {i}"
    body = (
        "      return union(\n"
        f"        prism({{ footprint: rect(0, 0, {w}, {d}), y0: 0, height: {hp} }}),\n"
        f"        prism({{ footprint: rect(2, {oz}, {s}, {s}), y0: {hp}, height: {h1} }}),\n"
        f"        prism({{ footprint: rect({w - s - 2}, {oz}, {s}, {s}), y0: {hp}, height: {h2} }})\n"
        "      );\n"
    )
    prompt = (f"Two {s} m square towers on a shared {w} x {d} m podium {hp} m high, one at each end: the west tower "
              f"rises {h1} m and the east tower {h2} m above the podium. {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, w, d, H, "prism, union, rect") + body + _FOOTER


def courtyard(rng, i, sdesc, scheme):
    w = _r(rng, 40, 90); d = _r(rng, 40, 90); t = _r(rng, 8, 16); h = _r(rng, 12, 40)
    name = f"Courtyard block {i}"
    body = (
        "      return subtract(\n"
        f"        prism({{ footprint: rect(0, 0, {w}, {d}), y0: 0, height: {h} }}),\n"
        f"        prism({{ footprint: rect({t}, {t}, {w - 2 * t}, {d - 2 * t}), y0: 0, height: {h} }})\n"
        "      );\n"
    )
    prompt = (f"Perimeter courtyard block {w} x {d} m and {h} m high, with {t} m deep wings around an open central "
              f"courtyard of {w - 2 * t} x {d - 2 * t} m. {sdesc.capitalize()}.")
    return name, prompt, _header(name, scheme, w, d, h, "prism, subtract, rect") + body + _FOOTER


FAMILIES = [stepped, podium_cylinder, tapered, l_block, twin, courtyard]


def compile_and_validate(program: str, key: str, compiler_dir: Path, workdir: Path, target: int = 600) -> dict:
    """Run the real compiler (node js/run.js pipeline) on one program; return validation.json plus pieces."""
    prog = workdir / "programs" / f"{key}.js"
    prog.parent.mkdir(parents=True, exist_ok=True)
    prog.write_text(program)
    data = workdir / "data"
    cmd = ["node", str(compiler_dir / "js" / "run.js"), "pipeline", "--program", str(prog), "--run-id", "smoke",
           "--data-dir", str(data), "--target", str(target)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    vpath = data / "outputs" / "smoke" / key / "validation.json"
    if proc.returncode != 0 or not vpath.exists():
        return {"valid": False, "score": 0, "errors": [proc.stderr[-500:]], "pieces": 0}
    v = json.loads(vpath.read_text())
    pieces = 0
    mpath = data / "outputs" / "smoke" / "metrics.csv"
    if mpath.exists():
        for row in csv.DictReader(mpath.open()):
            if row.get("building") == key:
                pieces = int(row.get("pieces") or 0)
    v["pieces"] = pieces
    return v


def build(n: int, seed: int, compiler_dir: Path) -> list[dict]:
    rng = random.Random(seed)
    out = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            fam = FAMILIES[i % len(FAMILIES)]
            sdesc, scheme = rng.choice(SCHEMES)
            name, prompt, program = fam(rng, i, sdesc, scheme)
            key = f"smoke-{i:03d}"
            v = compile_and_validate(program, key, compiler_dir, Path(td))
            ok = bool(v.get("valid"))
            print(f"  {key} {fam.__name__:16s} valid={ok} score={v.get('score')} pieces={v.get('pieces')}", file=sys.stderr)
            if not ok:
                continue
            out.append({"id": key, "prompt": prompt, "completion": program,
                        "meta": {"source": "procedural", "building_key": key, "engine": "massing", "valid": True,
                                 "score": v.get("score"), "pieces": v.get("pieces"), "family": fam.__name__,
                                 "smoke": True}})
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="brickedup-smoke-data", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "./data"))
    p.add_argument("--version", default="smoke-g")
    p.add_argument("--n", type=int, default=60)
    p.add_argument("--seed", type=int, default=215)
    p.add_argument("--compiler-dir", default=str(Path(__file__).resolve().parents[2] / "compiler"))
    a = p.parse_args(argv)
    rows = build(a.n, a.seed, Path(a.compiler_dir))
    random.Random(a.seed).shuffle(rows)
    n_val = max(2, len(rows) // 10); n_test = max(2, len(rows) // 10)
    splits = {"val": rows[:n_val], "test": rows[n_val:n_val + n_test], "train": rows[n_val + n_test:]}
    outdir = Path(a.data_dir) / "processed" / "train" / a.version
    outdir.mkdir(parents=True, exist_ok=True)
    for name, rs in splits.items():
        with (outdir / f"{name}.jsonl").open("w") as f:
            for r in rs:
                f.write(json.dumps(r) + "\n")
    print(json.dumps({"out": str(outdir), **{k: len(v) for k, v in splits.items()}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
