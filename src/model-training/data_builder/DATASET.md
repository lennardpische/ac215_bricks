# Dataset card: BrickedUp train-v1 (building spec -> massing program)

**Task.** Given a short building spec in words and numbers, write a complete massing program file for the
BrickedUp compiler (`engine: massing`; format in `src/compiler/js/ENCODING.md`, "Program files").
**Built by** `data-builder --data-dir data build --version v1` (workstream F, Milestone 3), 2026-11-01.
**Location.** `data/processed/train/v1/{train,val,test}.jsonl` (gitignored) and a committed copy in
`docs/milestone3/data/train-v1/` (full splits, 2.7 MB, plus `manifest.jsonl` and `stats.json`).

## Record format

```json
{"id": "proc-setback-0000",
 "prompt": "Spec: height 98.6 m; footprint 24.7 x 24.7 m; setbacks 45.5/67.5/75.4 m. Harbour Centre, a 98.6 m residential tower in Delhi, India, with a square 24.7 x 24.7 m footprint and three setbacks at 45.5, 67.5 and 75.4 m; pale limestone with dark tan string courses, banded at each setback, with a contrasting crown.",
 "completion": "module.exports = (api) => {\n  const { stages } = api.primitives;\n  return {\n    name: \"Harbour Centre\", city: \"Delhi\", ... build() { return stages([...], 12.3, 12.3); } };\n};\n",
 "meta": {"source": "procedural", "building_key": "proc-setback-0000", "engine": "massing", "valid": true, "score": 97,
          "pieces": 599, "dropped_frac": 0.0, "family": "setback_tower", "split_reason": "train"}}
```

Curated rows also carry `meta.teacher`. Curated buildings have 3 prompts each (prose, terse spec line, short request);
their ids are `<key>#p0..p2` and all three share one split.

## Sources

| source | buildings | examples | how |
|---|---|---|---|
| procedural | 1,500 | 1,500 | 12 parametric families x 125, `families.py`, seed 215. Real-world-plausible dimensions in metres, 50 cities, 17 material palettes (LDraw colours), horizontal facade patterns (bands, setback bands, crowns, colour zones). |
| curated, agent-written | 44 | 132 | Real landmarks written as massing programs by an LLM teacher, `teacher = "claude-opus-5-5 (agent)"` (distillation set): Chrysler, Gherkin, Turning Torso, Bank of China, Taj Mahal, Pantheon, Pisa, Brandenburg Gate, Transamerica, Jin Mao, Hagia Sophia, Flatiron, Seagram, One WTC, Eiffel, Space Needle, Big Ben, Marina Bay Sands, Gateway Arch, Grande Arche, Colosseum, Parthenon, Lincoln Memorial, US Capitol, St Peter's, Notre-Dame, White Tower, Guggenheim NY, Lotte World Tower, Tokyo Skytree, CN Tower, Torre Agbar, Leadenhall, Walkie-Talkie, John Hancock, 432 Park Ave, The Shard, Pentagon, Widener Library, MIT Great Dome, El Castillo, Ziggurat of Ur, Louvre Pyramid, Gate of Europe. |
| curated, human | 13 | 39 | The 13 hand-written `BUILDINGS` entries of `src/compiler/js/massing.js` (Milestone 1), converted verbatim to program files by `convert_builtin.py`; `teacher = "human (massing.js, Milestone 1)"`. |

Procedural families: setback_tower, twin_towers (skybridge by `sweep`), obelisk, pyramid, courtyard_block (L / U /
perimeter, `subtract` courts), ziggurat, domed_rotunda (drum, dome, lantern, portico), leaning_prism (`shear`, single
or a leaning pair), arch_gate (round-headed vaults by `subtract`, triple arches, hollow cube), profiled_tower
(`profiledTower` + `profile`, bulging / waisted / tapering / flared), twisted_tower (`twistedTower`), campus_quad
(ranges with hipped roofs, clock tower).

Curated dimensions come from the agent's knowledge of published figures (heights, footprints, setback levels) and are
approximate; each program states its figures in a comment. The 13 converted entries cite their sources in
`docs/buildings/` and `massing.js` comments. Prompts never contain code; tests assert no code markers appear in them.

## Filter (every example compiled)

Each candidate was compiled with the real compiler, `node src/compiler/js/run.js pipeline --program F --target 600`
(identical to `compiler pipeline --program F --target 600`), and kept only if: it compiled, `validation.json` says
`valid`, `score >= 80`, and the tiler dropped at most 5% of the envelope cells (`droppedCells / (dropped + built
plate cells)`; the compiler silently drops unsupportable cells, e.g. a floating block, and still reports valid, so
validity alone does not guarantee the bricks match the program).

| source | generated | compile errors | invalid | score < 80 | dropped > 5% | kept | keep rate |
|---|---|---|---|---|---|---|---|
| procedural | 1,500 | 0 | 0 | 0 | 0 | 1,500 | 100% |
| curated | 57 | 0 | 0 | 0 | 0 | 57 | 100% |

Per procedural family: 125 generated / 125 valid / 125 kept for each of the 12 families; mean kept score 91.2
(domed_rotunda) to 96.3 (courtyard_block). Scores of all kept examples range 85-99; pieces 417-739 (median 600,
target 600). Max dropped fraction 4.5% (CCTV's cantilever), 140 of 1,557 programs drop any cells at all.

The 100% keep rate is because the families were written and tuned against the compiler before the full run
(a first 36-program smoke run caught a JS syntax bug in the rotunda family, fixed before generation; five curated
programs that exceeded their `site` box were fixed before inclusion). The filter is still enforced on every build and
is what will gate future families and model-generated programs; `tests/test_data_builder.py` shows it rejecting a
syntax error and a floating block.

## Splits (by building key, no leakage)

| split | examples | buildings | procedural | curated | composition |
|---|---|---|---|---|---|
| train | 1,337 | 1,251 | 1,208 | 129 (43 buildings x 3) | |
| val | 95 | 85 | 80 | 15 (5 buildings) | ~6% of procedural keys by hash; held-out real: transamerica, jin-mao, hagia-sophia, flatiron, washington |
| test | 239 | 221 | 212 | 27 (9 buildings) | **held-out family** `arch_gate` (all 125); ~6% of other procedural keys by hash (87); held-out real: chrysler, gherkin, turning-torso, pantheon, pisa, bank-of-china, taj-mahal, brandenburg-gate, willis |

`meta.split_reason` is `train`, `heldout_building`, `heldout_family` or `heldout_real_building`, so evaluation can
report in-distribution, unseen-family and real-landmark scores separately. `split.check_no_leakage` fails the build if
a building key or an identical completion appears in two splits.

## Length (approx tokens = chars / 4)

| | min | median | mean | p95 | max |
|---|---|---|---|---|---|
| prompt | 17 | 63 | 62 | 87 | 108 |
| completion | 141 | 243 | 269 | 386 | 2,783 |
| prompt + completion | 168 | 308 | 331 | 461 | 2,870 |

A 1,024-token context covers all but the two longest curated programs (Lowell House, Pat Neff Hall, ~2.5-2.8k);
use 3,072 to keep everything. Sizes: train 2.1 MB, val 0.15 MB, test 0.41 MB.

## Licence and provenance

- Procedural programs and prompts: generated by code in this repo; same licence as the repo (course project, non-commercial).
- Curated agent-written programs: written for this project by an LLM agent; no third-party text or drawings are
  copied. Building names and published dimensions are facts; buildings and their names may be trademarks of their
  owners and are used descriptively only. Not affiliated with or endorsed by any building owner or LEGO.
- Converted `massing.js` entries: the team's own Milestone 1 code.
- No OpenStreetMap or Wikipedia text is included in v1 (`--snapshot-id` is recorded but v1 does not read raw/);
  if a later version uses the buildings dataset (workstream E), OSM data is ODbL and Wikipedia text CC BY-SA, and the
  card must say so.

## Known limits

- Procedural prompts come from one sentence template per family with optional clauses, in three orderings (prose only, prose + spec line, spec line + prose); a model may
  learn the template. Real-building prompts are hand-written and more varied.
- Facades are horizontal patterns only (vertical stripes fragment the brick tiling) except the diagonal grids of
  CCTV, the Gherkin and John Hancock.
- Engine is `massing` only; studio-engine programs are out of scope for v1.
- Curated dimensions are approximate and not individually source-checked.

## Reproduce

    cd src/model-training
    uv run data-builder --data-dir ../../data build --version v1 --copy-to ../../docs/milestone3/data/train-v1
    uv run pytest -q

Deterministic for a given seed and compiler version (programs, prompts and splits are byte-identical; build time
~11 min cold on a laptop with 4 compiler processes, seconds when the compile cache is warm).
