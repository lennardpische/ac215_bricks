# data_builder (workstream F): fine-tuning data for "building spec -> massing program"

Builds `processed/train/<version>/{train,val,test}.jsonl` (contract in `docs/milestone3/PLAN.md`):

    {"id", "prompt", "completion", "meta": {"source": "procedural"|"curated", "building_key", "engine": "massing",
                                            "valid", "score", "pieces", "dropped_frac", "family", "split_reason",
                                            "teacher" (curated only)}}

`prompt` is a building spec in words and numbers; `completion` is a complete massing program file
(`src/compiler/js/ENCODING.md`, "Program files"). Every example was compiled by the real compiler and kept only if
valid, score >= 80, and at most 5% of the envelope cells were dropped by the tiler. The dataset card is
[DATASET.md](DATASET.md).

## Run

From `src/model-training/` (needs `uv` and Node 18+; no network, no keys):

    uv run data-builder --data-dir ../../data build --version v1 \
        --copy-to ../../docs/milestone3/data/train-v1          # ~11 min on a laptop, 4 compiler processes
    uv run pytest -q                                           # offline tests

The Vertex pipeline (workstream H) runs the same console script: `data-builder --data-dir D build --snapshot-id S --version V`.
Options: `--n 1500` procedural programs, `--seed 215`, `--target 600` piece budget, `--min-score 80`,
`--max-dropped 0.05`, `--workers 4` (capped at 4). Compile results are cached by program hash under
`work/compile-cache.jsonl`, so a re-run only compiles programs (or a compiler) that changed.

The compiler is found at `../compiler/js/run.js` (repo layout), `/app/compiler/js/run.js` (container), or
`$BRICKEDUP_COMPILER_JS`. It is called as `node run.js pipeline --program F --target 600 --run-id R --data-dir D`,
which is exactly what `compiler pipeline --program F` executes.

## Files

| file | what |
|---|---|
| `families.py` | 12 parametric building families: setback towers, twin towers + skybridge, obelisks, pyramids, L/U/courtyard blocks, ziggurats, domed rotundas, leaning prisms, arches (vaults by `subtract`), profiled towers, twisted towers, campus quads. Each returns program + prompt. |
| `build_procedural.py` | samples N programs round-robin over the families; `random.Random(f"{seed}:{family}:{i}")` per sample |
| `curated/` | 57 real buildings: 44 written for this dataset by the agent (teacher `claude-opus-5-5 (agent)`) and the 13 `massing.js` BUILDINGS converted to program files (`convert_builtin.py`); `specs.jsonl` holds 3 prompts per building |
| `compile_filter.py` | compile + validate + fidelity rule, max 4 parallel node processes, hash cache |
| `split.py` | split by building key; held-out family and held-out real buildings in test; leakage check |
| `build_dataset.py`, `cli.py` | orchestration and the `data-builder` command |
