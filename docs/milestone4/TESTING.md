# Testing

How BrickedUp is tested, what each layer is for, and how to run any of it by hand.

Counts and numbers in this document were measured on `m4/josh` at the time of writing; the commands that produced
them are given so they can be re-checked rather than taken on trust.

## The three layers

| layer | what it is here | where it lives | how many |
|---|---|---|---|
| **unit** | one function or one route, with everything it depends on stubbed | `src/<service>/tests/` | 403 Python + 35 Vitest |
| **integration** | two real components talking to each other, nothing stubbed between them | the same folders, marked `@pytest.mark.integration` | 43 |
| **system** | the whole app as a user gets it: `make up`, then requests against the running stack | `.github/workflows/ci.yml` (`system` job), Playwright in `src/frontend-app` | see *System tests* |

Unit tests are the bulk and should stay that way: they are fast, they pin behaviour precisely, and they fail with
a short diagnosis. The other two layers exist because of the specific things a stub cannot tell you, set out
below.

## Tools

| tool | used for | where |
|---|---|---|
| **pytest** | every Python suite | the seven Python services in CI (`model-training` has its own, run in its image) |
| **pytest-cov** | line coverage, XML for CI | installed in CI, not a project dependency |
| **Vitest** | frontend component and helper tests | `src/frontend-app` |
| **Playwright** | browser end-to-end tests (Elvin) | `src/frontend-app` |
| **ruff** | Python linting (Lenny) | `src/`, config in `ruff.toml` — *on `m4/lenny`, not yet merged* |
| **ESLint** | frontend linting (Elvin) | `src/frontend-app` — *on `m4/elvin`, not yet merged* |
| **GitHub Actions** | integration job (`integration.yml`); lint/test/build/system (`ci.yml`, *on `m4/lenny`*) | `.github/workflows/` |

## Where the tests are

| service | tests | notes |
|---|---|---|
| `api-service` | **104** (88 unit + 16 integration) | 95% line coverage; the only service with a CI coverage gate (50%) |
| `data-processor` | **104** (90 unit + 13 integration + 1 `e2e`) | `e2e` calls the live Anthropic API and is deselected by default |
| `compiler` | 61 | |
| `generator` | **63** (56 unit + 7 integration) | |
| `data-collector` | 39 | |
| `ml-workflow` | 35 | |
| `model-evaluation` | 34 | |
| `frontend-app` | 35 (Vitest) | run inside the image build, so a failing test fails the build |
| `model-training` | not run in CI | its suites need torch (multi-GB); they run in the model-training image |

**440 Python tests** across the seven services in CI at Milestone 4 — 403 unit, 36 integration, 1 `e2e` — plus 35 Vitest in the
frontend. Milestone 5 added seven integration tests (the visitor's photo, below), which makes 43.

Re-count any row with:

```bash
cd src/<service> && uv run pytest --collect-only -q | tail -1
```

## Integration tests

Five suites, 43 tests. No API keys and no GCS. No network either, except the very first run on a host: Chroma
downloads the embedding model (~90 MB) on demand, and only the images bake it in — which is why the CI job
caches it. Run them all with:

```bash
make test-integration
```

Each is marked `integration` and registered in its service's `pyproject.toml`, so either half can be selected:

```bash
cd src/api-service && uv run pytest -m integration        # just the integration tests
cd src/api-service && uv run pytest -m "not integration"  # everything else
```

**In `data-processor`, write `-m "not integration and not e2e"` instead.** A `-m` on the command line *replaces*
the one in `addopts`, it does not combine with it — so a bare `-m "not integration"` undoes that package's
`addopts = -m 'not e2e'` guard and re-collects the live-Anthropic test (91 collected instead of 90). It skips
without a key, but `.env` has one. `make test-integration` passes `-m "integration and not e2e"` for this reason.

They are collected by default, so a plain `uv run pytest` runs both halves.

### `api-service` × the real compiler — 12 tests

`tests/test_integration_compiler.py`. The API image ships Node and the compiler, and `/api/v1/predict` shells out
to `compiler pipeline`. The unit suite already drives that path, but it asserts only that a build *succeeded*:
200, `valid`, `pieces > 0`.

What these add is that the API **reports what the compiler actually produced**. `outputs.summary()` re-derives the
response by hand — `pieces` from `len(bricks)`, `colours` from the distinct `color` values, `dropped_cells` from
`droppedCells` — and every one of those can drift from its source without any existing test going red.

So the response is compared against five artefacts written by different code paths in the compiler: `model.json`,
`validation.json`, the `.ldr`, the parts CSV and the run's `metrics.csv`. For `giza` at a 100-piece target **four
of them independently say 101 pieces** — `model.json`'s brick list, the `.ldr`'s part lines, the parts CSV's
quantities and the `metrics.csv` row. `validation.json` carries no piece count on the massing path (its `pieces`
is the studio engine's fallback in `outputs.py`), so it corroborates `valid`, `score` and the error list instead. They also check that every URL in `files` is served and parses, that a
cache hit does not rewrite the folder it already handed out, and that a second target is an independent run.

### `api-service` × the real generator binary — 4 tests

`tests/test_integration_generate.py`. Every other test of `mode=generate` replaces the generator with a small
Python stub through `GENERATOR_CMD` — including `test_jobs.py::test_generator_fake_script_runs_the_generator_without_the_llm`,
which despite its name runs the stub and only checks that `--fake-script` was passed along. So the stub is well
covered and `brickedup-generator` itself had never been executed through the API, although the image installs it
and the frontend's generate button is what runs it.

```
POST /api/v1/jobs
  -> api-service spawns `brickedup-generator` as a subprocess
       -> the agent's own draft/compile/fix loop, with only the LLM scripted
  -> api-service compiles the program it wrote, with the real compiler
  -> GET /api/v1/jobs/{id} returns the finished build
```

Only the LLM is faked, through `GENERATOR_FAKE_SCRIPT`, so this needs no API key and costs nothing. The tests
poll the job the way the frontend does, check the finished build is as real as a catalogue one (four artefacts,
all fetchable, numbers matching the compiler's own), and read the agent's trace for `llm_request` / `llm_reply` /
compile events — a stub writes a file and stops, so the trace is what distinguishes "the generator ran" from
"something wrote a program". `/predict` is covered alongside `/jobs`, since both entry points must agree.

A side effect worth having: it proves the image carries what the generator needs to run at all — Node, the
compiler, `js/ENCODING.md`, the massing examples — which no stub-based test can show.


### `api-service` × the real generator × a visitor's photo — 7 tests (Milestone 5)

`tests/test_integration_photo.py`. The photo upload crosses the same two process boundaries, and its unit tests
stop at each one: `test_v1.py` checks the API half with a stub for the generator, `test_designer.py` calls the
designer in-process with a file path. Nothing ran the two together, so a mismatch in the hand-over (the flag, the
photo being deleted before the agent read it) would have passed both. They do not show that the picture arrives
intact: the generator only looks at the first bytes.

```
POST /api/v1/jobs {"name", "engine": "studio", "photo": "data:image/jpeg;base64,..."}
  -> api-service writes the photo into the run folder, spawns `generator generate ... --photo <file>`
       -> the designer agent loads the file as an image (its trace records `user_photos: 1`)
  -> api-service deletes the photo, compiles the program with the studio engine
  -> the photo is in neither the job the browser polls nor the record the API keeps
```

The seven tests: the photo is loaded by the real designer and the build succeeds; the same run without a photo tells
the designer to find its own (the control); afterwards no file under `DATA_DIR` holds the picture under any name,
and neither does the stored job record; it is also gone when the generator exits non-zero, and when it is killed
on a timeout, which is the path the `finally` exists for; the generator itself refuses bytes that are not an image
(exit 2, a 502 job); and the API refuses a PNG declared as a JPEG with 422 before anything is written or spawned.
Each was checked against a broken feature: dropping `--photo` from the command, removing the delete, taking the
delete out of the `finally`, and keeping the photo in the job record each fail the tests meant to catch them.
An independent review found the first version of two of these weaker than their names; they were rewritten.

### `data-processor` × a real ChromaDB — 13 tests

`tests/test_integration_chroma.py`. Eight chunks over two sets and two booklets are embedded through the
production path and queried back, with Chroma computing the vectors (all-MiniLM-L6-v2, baked into the image).

Covers dense retrieval from a paraphrase with no shared rare token; BM25 on an exact part number — the half dense
retrieval is worst at; metadata surviving Chroma's str/int/float/bool coercion; `expand_to_page`'s `$and` filter
keeping to one booklet while sorting step 10 after step 2; and `upsert` replacing rather than duplicating.

The corpus size is deliberate. Retrieval into a collection of one is vacuous — everything matches — and
`rank_bm25` scores a term appearing in most of a tiny corpus at or below zero, so below about four documents the
lexical half returns nothing and hybrid quietly degrades to dense. Two decoys share page 12 with the target so
that a missing booklet filter would pull them in.

### `generator` × a real ChromaDB, LLM faked — 7 tests

`tests/test_integration_retrieval.py`. The generator asks `data_processor` for manual-step chunks and puts them
in the prompt. The existing unit test builds a fake `data_processor` out of `types.ModuleType` — so the fake *is*
the contract, and the contract cannot break (see *Why integration tests* below).

These run the real package against a real index, then follow the text one step further than anything else does:
into `FakeClient.seen[0]`, the prompt a real model would have received, and into the trace event that records
which chunks a generated building was shown. Retrieval that never reaches the LLM is retrieval that does nothing.

One test covers the **production** path instead: `data_processor` is not a dependency of the generator at all,
so it is absent from that image and `techniques()` must degrade to a `skipped` reason rather than fail. That
test does not skip when the package is missing — the no-package path is the one CI runs, so it is the one most
worth asserting.

`data_processor` cannot be *declared* as a dependency, even a dev one: its path source (`../data-processor`)
does not exist inside the generator build context, so `uv sync --frozen` in the Dockerfile cannot resolve it and
the image stops building. It is brought in at run time instead, which is what `make test-integration` does:

```bash
cd src/generator && uv run --with-editable ../data-processor pytest -m integration
```

Without it the suite skips itself, which is also the production behaviour.

### Both Chroma transports

`store.client()` has two branches, and they are different clients against different Chroma implementations:

```python
CHROMA_HOST set  ->  chromadb.HttpClient(...)        # every deployed service: compose sets it
otherwise        ->  chromadb.PersistentClient(...)  # a folder under DATA_DIR
```

Exercising one says nothing about the other, so **both are covered**: 6 of the 20 Chroma tests re-run the corpus,
the searches and the `$and` page filter over HTTP, and check that `store.client()` really does prefer the host
even when `DATA_DIR` is perfectly writable. The generator pair goes further and proves `techniques()` reaches a
server with no local index anywhere — the exact path `docker compose` takes.

They **skip when nothing is listening**, so they run in a compose-backed CI job and stay quiet on a laptop. To
run them by hand without Docker, Chroma's own CLI is enough:

```bash
cd src/data-processor && uv run chroma run --path /tmp/chroma --port 8111 &
CHROMA_HOST=localhost CHROMA_PORT=8111 make test-integration
```

A fixture note worth keeping in mind if you add to these files: a module-scoped fixture that holds a
`MonkeyPatch.context()` open across its `yield` keeps that patched environment for the whole module. Both
on-disk fixtures delete `CHROMA_HOST`, so holding the context silently skipped every HTTP test below them. They
now release it before handing the value back, and the on-disk tests set their own environment.

## System tests

Owned by Lenny (`system` job) and Elvin (Playwright); on `m4/lenny` and `m4/elvin` pending merge into
`milestone4`. The job runs `make up` from a clean checkout with no `.env` and no data pull, then:

- `GET /health` and `GET /api/v1/models`;
- the frontend served at `:3000`;
- a real `POST /api/v1/predict` sent with the frontend's `Origin`, checking the CORS header comes back and that
  the artefact URL in the response is fetchable;
- Playwright against the running stack, when `npm run test:e2e` is defined.

Milestone 5 added three Playwright specs for the features that shipped with unit tests only: `gallery.spec.js`,
`photo.spec.js` and `mybuilds.spec.js` (19 tests; 41 in all). `src/frontend-app/README.md` lists what each checks.

Run the same thing locally:

```bash
make up                                   # frontend :3000, API :8000   (on m4/lenny)
curl -fsS http://localhost:8000/health
make down
```

On this branch the equivalent is `make app`, which starts the same two services; `make up`/`make down` arrive
with Lenny's one-command-startup work.

## Running everything by hand

```bash
# four Python suites (compiler, data-collector, data-processor, api-service) inside their own images,
# plus the frontend's Vitest via its image build. generator, ml-workflow and model-evaluation are not in
# this target; CI's matrix covers all seven.
make test

# integration only, across the three services that have them
make test-integration

# the same, including the HTTP-transport tests (needs a Chroma server; skipped without one)
cd src/data-processor && uv run chroma run --path /tmp/chroma --port 8111 &
CHROMA_HOST=localhost CHROMA_PORT=8111 make test-integration

# one service, on the host
cd src/api-service && uv run pytest -q
cd src/api-service && uv run pytest -q -m integration
cd src/api-service && uv run pytest tests/test_integration_compiler.py -q -k cache

# with coverage, as CI measures it (pytest-cov is not a project dependency)
cd src/api-service && uv run --with pytest-cov pytest -q --cov=api_service --cov-report=term

# one service's suite inside its image, with the coverage gate CI applies
# (scripts/test-in-docker.sh lives on m4/lenny with ci.yml; it is not on this branch yet)
scripts/test-in-docker.sh api-service api_service 50

# frontend
cd src/frontend-app && npm ci && npm test

# the live-API test, which is skipped by default (costs money)
cd src/data-processor && DATA_DIR=./data ANTHROPIC_API_KEY=sk-... uv run pytest -m e2e -s
```

Integration tests **skip themselves** rather than fail when their dependency is missing: no Node for the
compiler, no Chroma or embedding model for the retrieval suites, no `data_processor` or generator CLI where
those are not installed. A machine without them still gets a green run; add `-rs` to print the reasons.

That is a hazard as well as a convenience — a suite that skips proves nothing, and a green tick looks the same
either way. It is why `.github/workflows/integration.yml` supplies every dependency and then **fails if any test
skipped, or if the total is not 43**.

## A hazard worth knowing about

The HTTP tests write into whatever Chroma `CHROMA_HOST` points at. They originally used `store.collection()`'s
default name, `manual_steps` — the production collection — seeding it and dropping it. Pointed at the compose
stack, that destroyed the 19-chunk corpus `make embed` builds, and `make query` then answered from test
fixtures with nothing looking wrong.

They now take a disposable collection per run through `CHROMA_COLLECTION` (`store.collection_name()`), assert
the override took, and drop it afterwards. If you add a test that writes to Chroma, do the same: never write to
the default collection name on a server you did not start yourself.

If a run ever does clobber the index, `make restore-corpus && make embed` puts it back from the committed
captions — no API key needed.

## Coverage

CI runs one job per service and writes `coverage.xml` plus a markdown table into the job summary. Only
`api-service` is gated — the backend the spec counts — and it fails under **50%**. It currently sits at **95%**.
The rest are reported, not enforced.

### Coverage is not the point, and here is the measurement that shows it

Running the api-service suite with and without the 16 integration tests gives the **same 95%**, and
`outputs.py` sits at 98% either way. The integration tests add **zero lines of coverage**.

They execute the same lines. They assert different things about them.

So the suites were checked by mutation instead — break the code on purpose, see which tests notice:

| mutation | existing unit tests | integration tests |
|---|---|---|
| `outputs.summary()` reports `len(bricks) + 1` | **88 pass** | **5 fail** |
| `data_processor.query.search` renames `mode` → `strategy` | 15 pass, **1 fails** (the contract test added after) | **4 fail** |
| `chunks.document()` drops the parts tail | 3 fail | 3 fail |
| `expand_to_page` loses its booklet filter | 1 fail | 1 fail |
| `chunks.metadata()` leaves `parts` as a list | 1 fail | 1 fail |

The bottom three rows are the honest half of the result: the `data-processor` unit suite is thorough, and the
integration tests mostly confirm what it already catches. Their value there is running against the real
dependency, not finding what unit tests miss.

The top two rows are why the layer exists. In both, a real bug reaches production while a green suite says
nothing — the first because the API's own arithmetic is never compared to its source, the second because the
test's fake *was* the contract it claimed to verify.

Row 2 is deliberately in the past tense. Finding it is what prompted
`test_the_mocked_index_is_held_to_the_real_data_processor_api`, a four-second unit test that binds the calls
`techniques()` makes against the real signatures — so that rename now fails the fast suite too, which is where
it should have failed all along. The integration test found the gap; the cheaper test keeps it closed. It uses
`importorskip`, so it guards dev machines and `make test-integration`, not CI's matrix.

## Why integration tests, in one line each

- A **stub returns what you told it to.** `test_techniques_with_a_mocked_index` hands `techniques()` a fake
  `search` that takes `mode=`. Rename that parameter in the real `data_processor` and generator retrieval dies
  silently — and that test still passes, because it was never talking to the real thing. A signature-contract
  test now catches it as well, but only because running against the real package revealed it first.
- A **round trip through a dict is not a round trip through Chroma.** Chroma accepts only str/int/float/bool;
  a fake accepts anything.
- **Agreement between components is nobody's unit test.** The compiler is right, the API is right, and the API
  can still report the wrong number, because no single unit owns the comparison.
