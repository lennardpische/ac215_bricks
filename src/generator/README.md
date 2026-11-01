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

# Claude (needs ANTHROPIC_API_KEY; not run in this repo, because no key exists here)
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

## CLI

| flag | default | meaning |
|---|---|---|
| `--name` | (required) | building name; the output key is the spec's `key`, or the name slugged (`Lowell House` -> `lowell-house`) |
| `--spec FILE` | | spec JSON in the buildings-dataset row shape (PLAN.md); `target_pieces` in it overrides `--target` |
| `--lookup dataset\|online\|none` | `dataset` | without `--spec`: a row of `$DATA_DIR/raw/<LATEST>/buildings/buildings.jsonl` (workstream E); `online` adds Wikipedia + OSM (untested); otherwise the name alone |
| `--engine massing\|studio` | `massing` | which language and compiler engine |
| `--client anthropic\|fake\|openai-compat` | `anthropic` | the LLM |
| `--model` | `claude-opus-5-5` | model id |
| `--effort`, `--no-fallbacks` | `high`, on | Anthropic only: effort level; turn off server-side refusal fallback (it exists only on the Claude API) |
| `--max-fix N` | 5 | inner loop: fix attempts per draft and per revision |
| `--max-critique 0..6` | 0 | outer loop: critique/revise rounds |
| `--target N` | 1500 | piece budget passed to the compiler |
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

Environment: `ANTHROPIC_API_KEY`; `DATA_DIR` (default `./data`); `GENERATOR_STUDIO_DIR` (the folder holding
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

38 tests:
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
