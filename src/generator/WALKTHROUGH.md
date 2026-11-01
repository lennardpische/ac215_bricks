# generator walkthrough

What happens in one `generator generate` run, and why it is built this way. Commands are in [README.md](README.md).
The design follows `docs/agent-design` ("Proposed agent design"). The LLM proposes a program. Deterministic tools
(the compiler, the validator, the metrics) decide what is true. There are two bounded loops, and the best version
is kept, not the last.

## One run, end to end

`generator generate --name "Washington Monument" --spec spec.json --engine massing --max-fix 3 --max-critique 2 --out OUT`

1. **Spec (`spec.py`).** A spec sheet comes from `--spec`, a row of workstream E's `buildings.jsonl`, an optional
   online lookup (Wikipedia + OSM), or just the name. Its fields are height, footprint polygon in local metres,
   storeys, type and summary. `describe()` turns it into the text the model sees, numbers first.
2. **Retrieve (`retrieve.py`).**
   - The language reference goes into the system prompt: `ENCODING.md` for massing, `studio/LANGUAGE.md` for
     studio. The system prompt is stable, so it is prompt-cached.
   - The user turn gets the 4 most similar working programs: the top 2 in full, the others as headers.
   - For massing, the examples are the compiler's own `massing.js` buildings. `js/massing_examples.js` turns them
     into program files.
   - Only the 8 that compile standalone are used. The others call private helpers (`inPoly`, `lerp`), and a test
     compiles all 8.
   - Similarity is type words ("obelisk" -> washington), shared words and closeness in height.
   - For studio, the examples are the files in `studio/programs/`.
   - Technique chunks come from data-processor's Chroma index when it is reachable, and are skipped otherwise.
3. **Draft (`agent.py`, `llm.py`).** The model has one tool, `submit_program(program, notes)`. Compiling happens
   when it is called, and the compiler's verdict is that tool call's result. So the inner loop is just the
   conversation: submit, read the errors, submit again.
4. **Verify (`compile.py`).**
   - Each version is written to `OUT/<key>.versions/vNN/<key>.js`. The file name is the building key the compiler
     uses.
   - It runs `python -m compiler.cli --data-dir OUT/<key>.compile pipeline --program ... --run-id vNN`. This is the
     api-service's command, from the same path-installed compiler, and `--engine studio` is added for studio.
   - It reads `validation.json` and `model.json`. Height and plan size in metres are measured on the bricks
     themselves, because `model.bounds` is the padded grid.
   - Crash logs are cleaned before the model sees them. Node-internal stack frames are dropped and the long
     temporary path becomes `obelisk.js:10`.
5. **Inner loop.** A crash or an invalid model goes back as the tool result (`is_error` for a crash), up to
   `--max-fix` times. A reply with no tool call is nudged, and that counts against the same budget. A fenced
   ```js block in plain text is accepted too: small fine-tuned models often cannot call tools.
6. **Critique (`critique.py`).** Once a version builds, `MetricsCritic` lists defects:
   - the model is invalid, or has floating, disconnected or colliding parts;
   - the score is below 90;
   - the piece count is more than 15% off target;
   - the height or plan extent is more than 15% off the spec.

   The list goes back with the tool result as a revision request, for up to `--max-critique` rounds. Each round
   gets a fresh fix budget. The loop stops early when there are no defects, or when quality has not improved for
   2 rounds.
7. **Keep best.** `quality` (0-100) is the validator score, reduced by the piece-count error and the worst size
   error, and halved if the model is invalid. The highest-quality version wins (on a tie, the earliest), and it is
   written to `OUT/<key>.js`. `summary.json` records every version, and sets `human_review` if the best does not
   build or the loop stalled.

## Decisions and why

- **Why one tool, rather than separate `compile_check` and `save` tools?** Every submission must be compiled
  anyway, and making compiling the effect of submitting means the model cannot skip it. It also keeps the
  conversation append-only. Claude Opus 5.5 ties thinking blocks to the conversation, so the history must never
  be edited. `AnthropicSession` resends each reply exactly as it arrived.
- **Why not force the tool call?** Claude Opus 5.5 rejects `tool_choice` `any` and `tool` with a 400. The tool is
  `strict` (schema-valid input), `tool_choice` is `auto`, and the prompt says the tool is the only way a program
  gets compiled. The loop nudges if the model forgets.
- **Why a subprocess compiler, not an import?** The compiler is JavaScript, and a program is untrusted code: it runs
  in its own process with a timeout (180 s). This is the same path-dependency pattern as api-service, so there is
  one copy of the compiler in git.
- **Why a metrics critic now?** The design note's critic is a separate VLM call comparing renders with photos.
  Renders need the render queue (workstream C), which this container does not have. The numbers it can check
  (piece count, validity, height and footprint against the spec) are real defects, and cheap. `Critic` is a
  protocol: a `RenderCritic` drops in without touching the loop.
- **Why keep-best and not keep-last?** Revisions can make things worse. `test_keep_best_not_last` checks that a
  later, worse version does not replace an earlier good one.
- **Why a FakeClient?** No key exists here, and tests must run offline. The fake replays a script (programs or
  plain text) through the same `Session` interface. So the end-to-end tests exercise the real loop and the real
  compiler, and only the model is replaced.
- **The OpenAI-compatible client** is there for workstream G's fine-tuned massing model, served by vLLM. It is
  plain httpx, with tools sent in the OpenAI function format and replies parsed back into the same `Reply`. It is
  untested against a live server.
