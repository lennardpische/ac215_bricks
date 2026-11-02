"""Write BrickSpec input files {name, city, height_m, footprint_m, spec} for the studio-conv review.

python3 make_inputs.py OUT_DIR
  OUT_DIR/teacher/<key>.json : the 10 held-out landmarks' teacher specs (spec-v5 heldout-real.jsonl, #p0 rows),
                              Eiffel (structured/eiffel-fixed.spec.json) and 6 gallery buildings (spec-v5 teacher-specs.jsonl
                              + buildings.jsonl footprints)
  OUT_DIR/student/<key>.json : round-4 student completions (best-of-8, held-out #p0 prompts), same footprint / height
"""
import json, sys
from pathlib import Path

M3 = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]); (out / "teacher").mkdir(parents=True, exist_ok=True); (out / "student").mkdir(parents=True, exist_ok=True)
rows = [json.loads(l) for l in open(M3 / "data/spec-v5/heldout-real.jsonl")]
p0 = {r["meta"]["building_key"]: r for r in rows if r["id"].endswith("#p0")}
for k, r in p0.items():
    m = r["meta"]
    (out / "teacher" / f"{k}.json").write_text(json.dumps({"name": m["name"], "city": m.get("city", ""), "height_m": m["height_m"], "footprint_m": m["footprint_m"], "spec": json.loads(r["completion"])}))
(out / "teacher" / "eiffel.json").write_text((M3 / "structured/eiffel-fixed.spec.json").read_text())
B = {json.loads(l)["key"]: json.loads(l) for l in open(M3 / "data/buildings.jsonl")}
T = {json.loads(l)["key"]: json.loads(l) for l in open(M3 / "data/spec-v5/teacher-specs.jsonl")}
for k in ["esb", "petronas", "taipei", "burj", "arc", "cctv"]:
    b = B[k]
    (out / "teacher" / f"{k}.json").write_text(json.dumps({"name": b["name"], "city": b.get("city", ""), "height_m": T[k]["height_m"], "footprint_m": b["footprint_m"], "spec": T[k]["spec"]}))
pred = {json.loads(l)["id"]: json.loads(l) for l in open(M3 / "training/brickspec-r4/predictions/qwen05-spec-v5-r4-bo8-heldout-real.jsonl")}
for k, r in p0.items():
    c = pred.get(r["id"])
    if not c: continue
    m = r["meta"]
    (out / "student" / f"{k}.json").write_text(json.dumps({"name": m["name"], "city": m.get("city", ""), "height_m": m["height_m"], "footprint_m": m["footprint_m"], "spec": c["completion"]}))
print("wrote", len(list((out / "teacher").iterdir())), "teacher,", len(list((out / "student").iterdir())), "student inputs to", out)
