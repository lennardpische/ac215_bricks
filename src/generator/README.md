# generator container

The **program-writing agent** (Milestone 3, workstream D). Given a building (a name, or a spec sheet), an LLM
writes a program in one of the compiler's languages: a **massing** program (`src/compiler/js/ENCODING.md`) or a
**Brick Studio** design program (`src/compiler/studio/LANGUAGE.md`, from workstream A). The compiler checks
each version. The best one is kept, with a full trace of how it got there.

```
spec -> retrieve -> draft -> [compile -> fix]* -> [critique -> revise -> compile -> fix]* -> keep best -> write
```

How it works and why: [WALKTHROUGH.md](WALKTHROUGH.md).

## Run

```
cd src/generator && uv sync

# Claude on Vertex AI: export ANTHROPIC_VERTEX_PROJECT_ID=ac215-bricks, then `gcloud auth application-default login`
# (no API key). With
# ANTHROPIC_VERTEX_PROJECT_ID unset, --client defaults to anthropic (ANTHROPIC_API_KEY) instead
uv run generator generate --name "Washington Monument" --spec SPEC.json --engine massing --max-fix 5 --max-critique 3 --out out/
uv run generator generate --name "Lowell House" --engine studio --model claude-opus-5-5 --out out/   # needs workstream A

# Offline: a scripted fake model, with the real compiler (this was run; output below)
uv run generator generate --name "Washington Monument" --spec tests/fixtures/obelisk/spec.json --engine massing \
    --client fake --fake-script tests/fixtures/obelisk/script.json --max-fix 3 --max-critique 2 --out /tmp/gen

# A fine-tuned open model behind an OpenAI-compatible server, e.g. vLLM (workstream G). UNTESTED: no server was run.
uv run generator generate --name "Washington Monument" --engine massing --client openai-compat \
    --base-url http://localhost:8000/v1 --model brickedup --out out/
```

The fake run above prints:

```json
{
  "key": "obelisk",
  "program": "/tmp/gen/obelisk.js",
  "best_version": 3,
  "versions": 3,
  "critique_rounds": 1,
  "compiled": true,
  "valid": true,
  "score": 95.0,
  "pieces": 400,
  "quality": 91.61,
  "stop_reason": "no_defects",
  "human_review": false
}
```

The script has three turns:
1. v1 has a typo (`prsm`). The compiler crashes, and the model gets back `ReferenceError: prsm is not defined at
   Object.build (obelisk.js:10:7)`.
2. v2 compiles (96/100, 393 pieces), but it is 116.6 m tall against the spec's 169.3 m. The metrics critic says so.
3. v3 is 169.4 m tall with 400 pieces, quality 91.6. Nothing is left to fix, so the loop stops and v3 is kept.

The whole run takes 1.2 s.

Docker (from the repo root): `docker build --build-context compiler=src/compiler -t generator src/generator`, then
`docker run --rm -e ANTHROPIC_API_KEY -v $PWD/data:/data generator generate --name ... --out /data/programs/gen`.
A compose service would look like the api-service one: `additional_contexts: {compiler: ./src/compiler}`, the `./data`
volume, and `env_file: .env`. It is not added to `docker-compose.yml` here, because that file belongs to another
workstream. Docker was not run.

## Designer agent (`--engine studio`, the default agent there)

The M5 upgrade of the program-writing agent, so it works the way a person at a workbench does: look the building up,
write a first version, compile it, **look at renders of it**, fix what is wrong with small edits, and stop when it
matches the photos and builds cleanly (generator/designer.py; the M3/M4 submit-only loop is still there as
`--agent classic`).

| Tool | What it does |
|---|---|
| `find_photos(query, count)` | Wikimedia Commons search; the photos come back as images (generator/photos.py) |
| `web_search` | Claude's server-side web search, for facts (Claude API: `web_search_20260318`; Vertex: `web_search_20250305`) |
| `write_program(program, notes)` | the whole file; compiled at once (generator/workbench.py) |
| `edit_program(old_string, new_string, replace_all)` | an exact-text edit, then compile |
| `read_program(start_line, end_line)` | the file with line numbers |
| `render(views, highlight)` | PNG renders of the last compiled model as images: `node src/compiler/js/render_png.js` (a software rasteriser, no browser) |
| `inspect(what, group)` | sub-builds, bill of materials, every warning located by sub-build and cell |
| `finish(summary)` | refused unless the current version compiles and is valid |

Every compile report names errors with the program's line numbers and lists weak joints and floating parts by
sub-build with their cells, so the model fixes the right spot. Budgets (`--max-turns 40`, `--max-renders 16`,
`--max-wall 840` s, 10 photos) end the run with the best valid version kept; the last turns carry a budget note.

Claude (generator/claude_client.py): `claude-opus-5-5`, adaptive thinking, effort high, streaming, prompt caching on
the system prompt (role + the full LANGUAGE.md), context editing (`clear_tool_uses_20250919`) so old renders and photos
are cleared server-side in long runs, `pause_turn` continued. Provider from the environment: `CLAUDE_PROVIDER`
(anthropic | vertex), else anthropic when `ANTHROPIC_API_KEY` is set, else Vertex (`AnthropicVertex`, project from
`VERTEX_PROJECT_ID` or `GOOGLE_CLOUD_PROJECT`, `VERTEX_REGION` default `global`, auth from the service account). Refusal
fallback: server-side `fallbacks="default"` on the Claude API, the SDK's `BetaRefusalFallbackMiddleware` on Vertex.

```bash
# Claude API key or Vertex (see above)
uv run generator generate --name "Memorial Hall" --engine studio --out /tmp/g
# offline: a scripted model calling the tools, with the real compiler and renderer
uv run generator generate --name Tower --engine studio --client fake --fake-script script.json --no-photos --out /tmp/g
```

Outputs are the classic agent's (`<key>.js`, `<key>.summary.json`, `<key>.trace.jsonl`, `<key>.versions/`), plus
`<key>.renders/` with every image the agent looked at. The api-service needs no change: same files, same exit codes,
and `submit_program` is accepted as an alias of `write_program`, so `GENERATOR_FAKE_SCRIPT` scripts still run.

## Student agent (`--engine brickspec`)

The fine-tuned student (Qwen2.5-Coder-0.5B + LoRA) used single-shot writes poor BrickSpec. `generator/brickspec_agent.py`
wraps it in a loop where the compiler and shape metrics decide (docs/milestone3/structured/SPEC.md):

```
spec (name, height_m, footprint_m) -> student prompt (SPEC.md "Student input")
  -> round 0: N samples -> expand + compile each (--spec-input) -> shape-first score (trainer.best_of_n) -> best
  -> while best below the bar and rounds left: prompt + best attempt + its defects -> N samples -> best over all
  -> --fallback teacher and still below: teacher (Claude) gets prompt + student's best + defects, fixes up to
     --teacher-rounds times; if it wins: escalated, appended to $DATA_DIR/distill/escalations.jsonl
  -> write <key>.spec.json (winner, compiler input), <key>.trace.jsonl, <key>.summary.json
```

**The bar** (below it = repair, then escalate): the candidate does not build (schema error, compile failure,
invalid, empty), or best-of-N score < `--min-score` 0.6, or aspect error > `--max-aspect` 0.3, or silhouette error
> `--max-silhouette` 0.4. The silhouette needs a reference: `--reference-spec FILE` (a gold BrickSpec, compiled once),
or `reference_spec` / `reference_profile` in the spec. **Without one, a plain extrusion of the footprint to the right
height passes the bar** (score ~0.98: shape IoU and aspect are both fine), so give a reference whenever there is one.

**Defects** the student / teacher get back are concrete: `schema error: not valid JSON (Expecting ',' delimiter at
line 1 column 40)`, `schema error: spec: unknown field "spire_m"; allowed: ...` (the expander's own messages),
`empty model (0 pieces)`, `height 68% too short (model 140 m vs 443 m): the last tier's top_m plus the roof height_m
should be about 443`, `plan: footprint shape IoU 0.55 ...`, `silhouette: top 30% far too wide (0.73 of the widest band
vs 0.05 in the reference): use a smaller scale or a larger inset_m there`.

**Budgets**: `--n` (1..16) per round, `--repair-rounds` (0..5), `--max-samples` total (default n x (rounds + 1)),
`--teacher-rounds` (default 2). The answer is the best over every round and both models, never the last.

**Why in-process, not `brickedup-best-of-n` as a subprocess:** the student is loaded once and kept across repair
rounds (a subprocess would reload the 0.5B model per round), and the repair prompt is built per round, which the
best-of-N CLI (a split file in, results out) cannot take. Sampling, compiling and scoring are the trainer's own
functions (`trainer.infer.load_model`, `trainer.best_of_n.sample_completions / compile_candidate / score_candidate /
best_of_n_for_row`), imported from an installed `brickedup-model-training` or the sibling `src/model-training`
(`$BRICKEDUP_MODEL_TRAINING` overrides). It is not a path-dependency extra: model-training pins Python < 3.13 and pulls
torch into the lockfile and every image. Scoring needs only numpy + matplotlib (the `brickspec` extra, also in dev);
the real student needs `uv pip install -e ../model-training` (torch, transformers, peft).

```
# offline: scripted student rounds (bad JSON, unknown field, squat; then a good spec), real compiler and scoring
uv run generator generate --name "Empire State Building" --spec tests/fixtures/esb/spec.json --engine brickspec \
    --client fake --fake-script tests/fixtures/esb/rounds.json --reference-spec tests/fixtures/esb/reference.json \
    --n 3 --repair-rounds 2 --out /tmp/sa

# the real student (needs torch: uv pip install -e ../model-training), with the teacher cascade (needs ANTHROPIC_API_KEY)
STUDENT_ADAPTER=$DATA_DIR/models/<run>/adapter uv run generator generate --name "Empire State Building" \
    --engine brickspec --client student --n 8 --repair-rounds 2 --fallback teacher --out out/
```

The fake run prints (7 s; round 0: broken JSON, unknown field, a squat 140 m block scoring 0.35; round 1 after the
repair prompt: the setback spec, 0.96):

```json
{
  "key": "esb",
  "spec_input": "/tmp/sa/esb.spec.json",
  "winner": "student",
  "best_score": 0.9601911788188461,
  "shape_iou": 0.9655172413793104,
  "silhouette_error": 0.007039999999999993,
  "rounds": 2,
  "student_samples": 6,
  "candidates_tried": 5,
  "usable": 3,
  "escalated": false,
  "escalation_accepted": false,
  "valid": true,
  "pieces": 632,
  "stop_reason": "repaired",
  "defects": [],
  "human_review": false
}
```

**Real smoke check (2026-11-01, no BrickSpec-trained adapter existed yet):** the JS-trained `qwen05-v2-r1` adapter
(Qwen2.5-Coder-0.5B, MPS) through `HFStudent`, `--n 2 --repair-rounds 1 --max-new-tokens 384`, 4 min: loading and
sampling work, and the student writes **massing JS, not BrickSpec**, even when the repair prompt asks for JSON (it
was never trained on BrickSpec). That run exposed a bug, now fixed: `trainer.best_of_n.compile_candidate`
auto-detects the kind and compiled the JS with `--program`, so a JS program "won" (score 0.78). The agent now
treats any JS completion as `schema error: the reply is a JavaScript massing program, not BrickSpec ...`; replaying
the same 4 real completions gives 0 usable, `stop_reason: repair_budget_exhausted`. The real test of the loop's value
waits for a BrickSpec-trained adapter.

`--student-fake FILE` / `$STUDENT_FAKE` (FakeStudent rounds) and `--teacher-fake FILE` / `$TEACHER_FAKE` (FakeClient
script; `{"program": "<BrickSpec JSON>"}` items) run the whole agent without weights or keys; the api-service uses
them in its demo. Escalation rows are training-contract rows (`{id, prompt, completion, meta}`, `meta.source:
"escalation"`, `meta.kind: "brickspec"`, `meta.engine: "massing"`, footprint/height in meta) with the plain student
prompt, so they can be mixed into the next student training set.

## CLI

| flag | default | meaning |
|---|---|---|
| `--name` | (required) | building name; the output key is the spec's `key`, or the name slugged (`Lowell House` -> `lowell-house`) |
| `--spec FILE` | | spec JSON in the buildings-dataset row shape (PLAN.md); `target_pieces` in it overrides `--target` |
| `--lookup dataset\|online\|none` | `dataset` | without `--spec`: a row of `$DATA_DIR/raw/<LATEST>/buildings/buildings.jsonl` (workstream E); `online` adds Wikipedia + OSM (untested); otherwise the name alone |
| `--engine massing\|studio\|brickspec` | `massing` | which language and compiler engine; `brickspec` = the student agent above |
| `--client vertex\|anthropic\|fake\|openai-compat\|student` | `vertex` if `ANTHROPIC_VERTEX_PROJECT_ID` is set, else `anthropic` (`student` for brickspec) | the LLM |
| `--model` | `claude-opus-5-5` | model id |
| `--effort`, `--no-fallbacks` | `high`, on | Anthropic only: effort level; turn off server-side refusal fallback (it exists only on the Claude API) |
| `--max-fix N` | 5 | inner loop: fix attempts per draft and per revision |
| `--max-critique 0..6` | 0 | outer loop: critique/revise rounds |
| `--target N` | 1500 (brickspec 600) | piece budget passed to the compiler |
| `--compile-dir` | `OUT/<key>.compile` | the compiler's `--data-dir` for the candidate builds |
| `--language-ref FILE` | engine default | override the language reference |
| `--no-techniques` | | skip ChromaDB technique retrieval |

Exit code: 0 if the best program compiles and validates, 1 if not, 2 for bad arguments or a missing language reference.

## Files

| Path under `--out` | What |
|---|---|
| `<key>.js` | the best program (pass it to `compiler pipeline --program`) |
| `<key>.trace.jsonl` | one event per line: `start`, `spec`, `retrieve`, `llm_request`, `llm_reply`, `tool_call` (with the full program), `compile`, `score`, `critique`, `best`, `end`; each has `t`, the seconds since the start |
| `<key>.summary.json` | outcome: best version, compiled/valid/score/pieces/size, quality, history of every version, stop reason, token usage, `human_review` |
| `<key>.versions/vNN/<key>.js` | every version the model submitted |
| `<key>.compile/outputs/vNN/<key>/` | the compiler's outputs for each version that built (model.json, validation.json, .ldr, parts.csv) |

Environment: `ANTHROPIC_VERTEX_PROJECT_ID` (Claude on Vertex; region `CLOUD_ML_REGION`, default `global`) or `ANTHROPIC_API_KEY`; `DATA_DIR` (default `./data`); `GENERATOR_STUDIO_DIR` (the folder holding
`LANGUAGE.md` and `programs/`; default is the `studio/` folder next to the installed compiler's `js/`);
`OPENAI_COMPAT_BASE_URL` / `OPENAI_COMPAT_API_KEY`; `CHROMA_HOST` / `CHROMA_PORT` for technique retrieval.

## Dependencies on other workstreams

- **Compiler `--engine studio` and `studio/LANGUAGE.md` (A)**: neither is in this branch. The generator passes
  `--engine` only for studio, so it runs against today's compiler for massing. For studio it fails early, with a
  clear message, until `LANGUAGE.md` exists. The studio path is tested with a mocked compiler.
- **Studio programs (B)**: `src/compiler/studio/programs/*.js` become few-shot examples when the folder exists.
- **Buildings dataset (E)**: read as spec rows when it exists.
- **Technique retrieval (data-processor)**: optional. It is enabled when `data_processor` is importable
  (`uv pip install -e ../data-processor`) and a Chroma index is reachable. Otherwise it is skipped, and the trace
  records why.

## Test

```
cd src/generator && uv run pytest -q        # offline: Node 18+ for the real compiler; no API key, no network
```

55 tests (17 for the student agent, `tests/test_brickspec_agent.py`: best-of-N picks the right candidate; a JS program is a schema error, not a winner; the repair
loop triggers on a defect, sends the best + defects and improves; height and schema-error feedback reach the student;
the cascade escalates only below the bar, feeds the teacher its defects and writes escalations.jsonl; fallback none
never escalates; sample/round/teacher budgets; the CLI; HFStudent against a stubbed trainer). The 38 before:
- the whole loop end to end with the real massing compiler and a scripted FakeClient: broken then fixed, the
  critique loop, keep-best-not-last, fix budget exhausted, a text reply with no tool call, no program at all, and the CLI;
- every few-shot example compiles;
- the Anthropic request shape against a recording stub SDK;
- the OpenAI-compatible client against `httpx.MockTransport`;
- the studio path against a mocked compiler;
- spec resolution, retrieval ranking, the critic and the quality score.

## Not run / untested

- **AnthropicClient against the real API**: there is no key on this machine. Every parameter was checked against
  the installed `anthropic` 2.3.0 types: `beta.messages.create` with `betas`, `fallbacks="default"`,
  `thinking={"type": "adaptive"}`, `output_config.effort`, tools with `strict`, and `tool_choice` `auto`. Claude
  Opus 5.5 rejects forced tool choice, so the prompt asks for the tool call instead.
- **OpenAICompatClient against a live vLLM server.**
- **OnlineSpecSource** (Wikipedia, Nominatim, Overpass).
- **The studio engine**: it waits on workstream A.
- **Render-based critique**: `RenderCritic` is a stub.
- **The Docker build.**
