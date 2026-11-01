# Evaluation walkthrough

What happens when the harness scores one set of programs, and why each metric is there.

## One run, end to end

`model-evaluation evaluate --programs programs/model0 --spec specs/landmarks.jsonl --target 1500 --out eval/model0`

1. **Programs.** Each `*.js` file is one building; its file name is the key (the compiler's `--program` rule).
   `programs/model0/` re-exports the 13 hand-written entries in `src/compiler/js/massing.js`, so model 0 is
   evaluated exactly the way an LLM-written program will be.
2. **Compile.** `compiler pipeline --program F --target 1500 --run-id R` per file (subprocess). A non-zero exit or a
   missing `model.json` is a failed compile: counted, never skipped, and the row keeps the compiler's last error line.
3. **Validity.** `validation.json` gives `valid`, `score`, collisions, floating, disconnected, weak joints. Validity
   rate is over *all* programs, so a model that writes uncompilable programs is penalised.
4. **Budget and colour.** pieces vs `--target` (the compiler searches scales to hit it, so large errors mean the
   program's shape fights the tiler), and the number of distinct colours (model 0's known weakness: 2-6).
5. **Geometry vs the real building.** This is what a validator cannot see: a valid model of the wrong building.
   - *Height*: top plate minus any ground slab, x 0.4 stud per plate x metres per stud (`options.metersPerStud`).
   - *Footprint IoU*: the model's lowest building plate as stud cells vs the spec footprint polygon rasterised on the
     same grid (cell centre inside). Both are centred on their centroids (site position is arbitrary) and the best of
     four 90-degree rotations is kept (building orientation in the program is arbitrary too).
6. **Report.** `metrics.json` (everything), `per_building.csv`, `report.md` with tables, charts and the method,
   optional W&B logging.

## Why these choices

- **Ground plate, not roof projection.** A program that gets the plan right at the ground and wrong above still
  scores well on IoU, but height and the validator catch the rest; the projection would hide cantilevers (CCTV) and
  tapering, which is what models get wrong. The cost: buildings on piers (Arc de Triomphe) score low even when right.
- **Centroid + 4 rotations, no scaling.** Scale is fixed by the compiler's budget search and the spec is in metres,
  so a wrong-size plan must lose IoU; only the arbitrary placement and orientation are factored out.
- **Median height error.** One wild program (or a bad spec entry) should not dominate the headline.

## In the pipeline

The Vertex pipeline's evaluate step runs `model-evaluation --data-dir /data evaluate --dataset V --run-name R --split
test`: the model's `predictions/test.jsonl` becomes program files, the same steps run, and `models/R/eval.json`
(`validity_rate`, `n`, `valid`, ...) feeds the deploy gate.

## Across engines

Studio models store no metres per stud and are not built to a piece budget, so the cross-engine metrics are the
scale-invariant ones: shape IoU (the plan scaled bbox-to-bbox onto the model before IoU) and aspect-ratio error
(height over footprint long side). Validator scores differ by engine and are never compared across engines.

## Numbers (target 1500 for massing)

| | model 0 (massing, 13) | model 1 (studio, 12) |
|---|---|---|
| validity rate | 1.0 | 1.0 |
| mean shape IoU | 0.877 | 0.775 |
| median abs aspect error | 4.4% | 7.4% |
| weak joints per 1000 pieces | 1.8 | 7.9 |
| mean colours | 2.9 | 20.8 |
| mean pieces | 1486 | 5890 |

Full tables: `docs/milestone3/eval/model0/report.md`, `studio/report.md`, `compare-model0-studio/compare.md`.
