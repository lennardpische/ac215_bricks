"""Procedural half of the dataset: sample building programs from the parametric families in families.py.

    python -m data_builder.build_procedural --n 1500 --seed 215 --out DIR [--compile]

Each sample draws from its own ``random.Random(f"{seed}:{family}:{i}")``, so a seed reproduces every program
byte for byte, and adding a family does not change the samples of the others.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from .families import FAMILIES, Sample


def generate(n: int, seed: int = 215, families: list[str] | None = None) -> list[Sample]:
    fams = families or list(FAMILIES)
    out = []
    for k in range(n):
        fam = fams[k % len(fams)]
        i = k // len(fams)
        rng = random.Random(f"{seed}:{fam}:{i}")
        out.append(FAMILIES[fam](rng, i))
    return out


def write_samples(samples: list[Sample], out_dir: Path) -> list[Path]:
    """Write <key>.js for every sample plus samples.jsonl (key, family, prompt, params)."""
    prog_dir = out_dir / "programs"
    prog_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with (out_dir / "samples.jsonl").open("w") as f:
        for s in samples:
            p = prog_dir / f"{s.key}.js"
            p.write_text(s.program)
            paths.append(p)
            f.write(json.dumps({"key": s.key, "family": s.family, "prompt": s.prompt, "params": s.params}) + "\n")
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=215)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--compile", action="store_true", help="also compile-filter (see build_dataset for the full build)")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    samples = generate(a.n, a.seed)
    paths = write_samples(samples, a.out)
    print(f"wrote {len(paths)} programs to {a.out / 'programs'}")
    if a.compile:
        from .compile_filter import compile_many
        res = compile_many(paths, a.out / "compile", workers=a.workers)
        with (a.out / "compile.jsonl").open("w") as f:
            for r in res.values():
                f.write(json.dumps(r.to_dict()) + "\n")
        print(f"valid {sum(r.valid for r in res.values())}/{len(res)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
