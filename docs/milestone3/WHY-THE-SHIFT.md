# Why Milestone 3 shifts from model 0 to model 1

## Where we were (Milestones 1 and 2): model 0, the massing compiler

An LLM writes a short **massing program**: the building as solids in metres (`prism`, `frustum`, `sweep`, `union`,
`subtract`). A deterministic compiler samples that shape on the stud grid, searches for the scale that hits a piece
budget, fills the cells with bricks, validates the result and exports LDraw plus a parts list.

It does what it was built to prove. All 12 benchmark landmarks are valid (scores 90-95, no collisions) and
recognisable in silhouette. But it is **massing only**:

- 2-6 colours per model, no windows, no facade depth, no roofs as roofs;
- no setting: no ground, trees, people or streets;
- overhangs the tiler cannot support are dropped (CCTV 221 cells, Taipei 101 426);
- interior fill inflates the piece count.

You could not sell or proudly build any of them. The pipeline around it (M2: scraper, RAG over LEGO manuals,
containers, app) was sound; the model in the middle was the weak link.

## What we already had: Brick Studio

Alongside the course repo we built Brick Studio (`../studio/`): a design language for brick buildings with about 60
builders (walls, gables, hips, domes, windows, mullions, ribs, bands, ledges, terrain, water, trees, figures,
sub-builds, exact parts), an engine that turns a design into about 120 real elements with stud-level connectivity
checks and repair, liveliness metrics measured from real commercial sets, a 3D viewer, a building manual, and supplier
exports. Its 371 gallery models were written by an agent loop: research the building (dimensions, OpenStreetMap
footprint, aerial and street photos), write the design, compile and measure, **render and compare with the photos**,
fix, repeat.

## The shift

| | Model 0 (massing) | Model 1 (Brick Studio engine + agent) |
|---|---|---|
| What the LLM writes | ~10 lines of solids in metres | a design program: massing **and** facade, roof, setting |
| Detail | silhouette only | windows, bands, ribs, roofs, landscape, people |
| Validity | guaranteed by the voxel tiler | guaranteed by the engine's checker + repair |
| Quality signal | validator score | validator + liveliness metrics + renders vs reference photos |
| Feedback loop | none (one shot) | compile errors (inner loop) + visual critique (outer loop), bounded, keep-best |
| Outputs | `.ldr`, parts list | `.ldr`, parts list, building manual, supplier lists |

**Why now.** M3 asks for a model behind a deployed API, a training workflow and a pipeline. Deploying model 0 would
deploy something we already know is not good enough. Model 1 already exists, already produces the results we would
show an investor, and the M2 infrastructure (containers, `/data` contract, compiler CLI, app) takes it with one new
flag: `compiler pipeline --engine studio`.

**What we keep.** Model 0 stays as the baseline (`--engine massing`, byte-identical outputs) and as the target language
for the fine-tuned small model: its programs are short enough for a 1.5B model to learn, and the compiler can verify
every training example. The richer studio language is the frontier-model (Claude) path.

**Why two paths.** The investor-pitch question is cost: a frontier model writing a studio program with renders in
the loop costs dollars per building; a small fine-tuned model writing massing programs costs fractions of a cent and
can be hosted by us. The evaluation harness measures both on the same benchmark, so the trade-off is a number, not a
guess.

## What changed in the repo (Milestone 3)

| Component | Change |
|---|---|
| `src/compiler` | `--engine studio`: vendored Brick Studio engine, studio program files, scores + liveliness in `validation.json` |
| `src/generator` (new) | the program-writing agent: spec -> retrieve -> draft -> compile/fix loop -> critique -> keep-best |
| `src/data-collector` | `buildings` source: ~300 real buildings from Wikipedia + OpenStreetMap (footprint, height) |
| `src/model-training` (new) | dataset builder (procedural + Claude-written programs, compiler-filtered) and LoRA fine-tuning with W&B; Vertex AI job |
| `src/model-evaluation` (new) | benchmark harness: validity, score, height error, footprint IoU; before/after reports |
| `src/ml-workflow` | Vertex AI pipeline: buildings -> dataset -> train -> evaluate -> deploy gate |
| `src/api-service` | `/api/v1/predict`, structured logging, `/metrics`, Cloud Run deployment |
| `../studio` | the app's own design loop now sees renders and a critic (the agent design in practice) |

See `docs/milestone3/compare/` for before/after renders of the 12 benchmark landmarks.
