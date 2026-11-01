# Dataset card: BrickedUp spec-v4 (building info + real footprint -> BrickSpec v2 JSON)

spec-v4 = spec-v3 (see `../spec-v3/DATASET.md` for the record format, sources, prompts and gate) with the teacher
specs of the landmarks that v1 could not draw recognisably **rewritten in BrickSpec v2**
(`docs/milestone3/structured/SPEC.md`: `masses`, `bridges`, `lean_deg`/`lean_dir_deg`, `openings`, `ogive` and
`shell` roofs). Quality was judged **by looking at 600-piece renders, not by the validator score** (which is ~92/100
for good and bad builds alike). Built 2026-11-01 by workstream V, seed 215, same splits and held-out keys as spec-v3.

Galleries: `docs/milestone3/structured/teacher-v2-gallery.png` (v1 vs v2 for every changed building, with the
verdict) and `teacher-v2-all.png` (the 10 held-out + 20 iconic train buildings, as in this dataset).

## Visual review (teacher specs)

v1 verdicts are from the review of the 16-building render plus a render of all 87 v1 teacher specs; "tries" =
write -> compile -> render -> look iterations.

| building | split | v1 | v2 change | v2 verdict |
|---|---|---|---|---|
| petronas | train | bad: one block | podium + 2 `masses` (`part` strips of the real plan) with 5 setbacks and spires, skybridge `bridges` at 170 m | good |
| marina-bay-sands | train | bad: one block | 3 slab `masses` (`part` 0-.22/.39-.61/.78-1) + SkyPark deck `bridge` with `extend_m` 25 | good |
| brandenburg (gate) | test (held-out) | bad: a block | `openings` e x5 rect passages 4.5 x 13 m, attic tier | good |
| eiffel | train | bad: lump | same tapered tiers + 2 diagonal arches (`openings` ne + nw, 70 x 50 m) leave 4 legs | good |
| pisa | test (held-out) | bad: no lean | `lean_deg` 5.5 toward 180 (south; real 4 deg, exaggerated so it shows at 600 pieces), plain white | ok (lean reads, steps are coarse) |
| gherkin | test (held-out) | so-so: stacked drums | 3 swelling tiers + `ogive` roof 120 m | good (bullet) |
| big-ben | train | so-so: too fat | plinth + 0.8 shaft, wider clock stage, belfry, spire | ok (slimmer; small change) |
| st-basils | train | so-so | low tent tower + 8 domed chapels (4 large axial, 4 small diagonal) | ok |
| flatiron | val (held-out) | so-so: plain | base, cornice and attic tiers | ok (still plain: the plan is the identity) |
| arc | train | weak: a wall | main arch (`openings` e) + side arch (n) | ok |
| cctv | train | weak: hollow box | 2 leaning tower `masses` + base and top `bridges` (a loop) | ok |
| sydney-opera | train | bad: blob | podium + 2 hall `masses` with `shell` roofs (3 shells); 4 tries (profiles, directions, colours) | **still bad: dropped** |
| parthenon | train | ok | tried colonnade `openings` (n x12, e x6): columns appear but the cut stylobate leaves floating debris | kept v1 |
| sagrada | train | so-so | not changed (time) | so-so (kept) |

All other teacher specs were rendered (v1) and judged acceptable for their footprint; recognisable as before:
chrysler, space-needle, transamerica, willis, taj-mahal, esb, burj, taipei, cn-tower, washington, giza, petronas (now).

**Dropped** (logged in `tools/teacher_specs.py: DROPPED`): `sydney-opera` (shells still read as a white heap at
600 pieces in v1 and v2). It is in neither the teacher rows nor `teacher-specs.jsonl`; its footprint still gets
augmented designs.

## Gate change

Unchanged rule (`tools/gate.py`), plus one verdict in `tools/finalize.py`: **pass_visual** = a v2-rewritten teacher
spec (`tools/teacher_v2.json`) that compiles valid and non-empty is kept even when its shape IoU vs the OSM outline is
low, because masses / bridges / lean legitimately leave the outline (Petronas 0.65, Marina Bay 0.61, CCTV 0.61,
St Basil's 0.83). Held-out v2 rows passed the normal gate (brandenburg 0.98, gherkin 0.95, pisa 0.92, flatiron 0.88).

## Counts

| split | teacher (real) | augmented real footprint | procedural | total |
|---|---|---|---|---|
| train | 456 (76 buildings x 3 phrasings x 2 copies) | 1,080 | 344 | 1,880 |
| val | 12 (flatiron, hagia-sophia, transamerica, washington x 3) | 0 | 35 | 47 |
| test | 18 (chrysler, gherkin, pisa, taj-mahal, willis, brandenburg x 3) | 0 | 35 | 53 |
| heldout-real | 30 (val + test real) | | | 30 |

Train teacher gate: 390 pass, 42 pass_relative, 24 pass_visual (4 buildings x 6 rows), 6 fail (432-park, as in v3).
v2 teacher rows in train: 7 buildings (petronas, marina-bay-sands, eiffel, big-ben, st-basils, arc, cctv) x 6 = 42.
Augmentations and procedural rows use the v3 sampler (v1 features only; v2 augmentation was not added in this pass).
Extra OSM buildings are restricted to the 8 used by v3 (`work/extra-v3-keys.jsonl`) so train composition matches v3.

Tokens (Qwen2.5-Coder-0.5B): teacher completion median 124, p95 272, **max 426** (Petronas with two 5-tier masses),
prompt + completion max 611 (v3: 513) -> train with max length >= 640.

## Rebuild

```
cd docs/milestone3/data/spec-v4/tools
python3 build_v4.py --extra-buildings ../work/extra-v3-keys.jsonl
python3 gate.py --jobs 2                       # cached in work/gate.jsonl (seeded from spec-v3)
uv run --project <repo>/src/model-training python finalize.py
```
