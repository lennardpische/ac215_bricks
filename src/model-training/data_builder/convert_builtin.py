"""Convert the hand-written BUILDINGS entries in src/compiler/js/massing.js into standalone program files.

    python -m data_builder.convert_builtin [--massing src/compiler/js/massing.js] [--out data_builder/curated]

The entry's object literal is copied verbatim; self references (``BUILDINGS.lowell``) become ``B``, and the
module-private helpers an entry uses (``DEG``, ``lerp``, ``inPoly``, ``inAny``) are defined inline, so the file
compiles through ``compiler pipeline --program`` exactly like the built-in key. Output is committed under curated/.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

# massing.js key -> curated program key (file name)
BUILTIN_KEYS = {
    "cctv": "cctv", "citic": "citic", "willis": "willis", "esb": "empire-state", "burj": "burj-khalifa",
    "petronas": "petronas", "shanghai": "shanghai-tower", "taipei": "taipei-101", "washington": "washington",
    "giza": "giza", "arc": "arc-de-triomphe", "lowell": "lowell-house", "patneff": "pat-neff-hall",
}
PRIMITIVES = ["prism", "profiledTower", "twistedTower", "frustum", "stages", "sweep", "union", "subtract", "cylinder",
              "dome", "rect", "chamferedSquare", "roundedTriangle", "polygonOf", "starPlan", "profile"]
HELPERS = {
    "DEG": "  const DEG = Math.PI / 180;",
    "lerp": "  const lerp = (a, b, t) => a + (b - a) * t;",
    "inPoly": """  function inPoly(px, pz, poly) {   // even-odd point-in-polygon test in plan
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }""",
    "inAny": "  const inAny = (x, z, polys) => polys.some(p => inPoly(x, z, p));",
}


def extract_entry(src: str, key: str) -> str:
    m = re.search(rf"^    {key}: \{{", src, re.M)
    if not m:
        raise KeyError(key)
    i = src.index("{", m.start())
    depth = 0
    for j in range(i, len(src)):
        c = src[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    raise ValueError(f"unbalanced entry {key}")


def to_program(src: str, key: str) -> str:
    body = extract_entry(src, key).replace(f"BUILDINGS.{key}", "B")
    body = re.sub(r"\n    ", "\n  ", body)  # dedent one level (entry was at 4 spaces, now at 2)
    used = [p for p in PRIMITIVES if re.search(rf"\b{p}\s*\(", body)]
    helpers = [h for h in HELPERS if re.search(rf"\b{h}\b", body)]
    if "inAny" in helpers and "inPoly" not in helpers:
        helpers.insert(0, "inPoly")
    helpers = [h for h in HELPERS if h in helpers]
    lines = ["module.exports = (api) => {", f"  const {{ {', '.join(used)} }} = api.primitives;"]
    lines += [HELPERS[h] for h in helpers]
    lines.append(f"  const B = {body};")
    lines += ["  return B;", "};", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--massing", type=Path, default=here.parents[1] / "compiler" / "js" / "massing.js")
    ap.add_argument("--out", type=Path, default=here / "curated")
    a = ap.parse_args(argv)
    src = a.massing.read_text()
    for k, name in BUILTIN_KEYS.items():
        (a.out / f"{name}.js").write_text(to_program(src, k))
        print(f"wrote {a.out / (name + '.js')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
