# BrickedUp: Agentic Brick Building (AC215 Milestone 2)

A user names a building. An LLM writes a short *massing program* (the building's shape in metres). A
deterministic **compiler** turns that into a LEGO model: picks a scale to hit a piece budget, tiles the shape
with real bricks, checks it (collisions, floating parts, weak joints, score out of 100) and exports an `.ldr`
file plus a parts list. Milestone 1 proved the compiler on twelve landmarks. Milestone 2 turns it into
infrastructure: one container per service, a shared `/data` folder, one command to run it. The one-page
version is [M2_BRIEF.md](M2_BRIEF.md).

![system](M2_SYSTEM_DIAGRAM.svg)

## Project structure

The layout follows the course template ([dlops-io/project-setup-template, milestone2](https://github.com/dlops-io/project-setup-template/tree/milestone2)).
Only `compiler/` is filled in today; the other folders are template placeholders until their owner builds them.

```
.
├── docker-compose.yml        # Local stack: ChromaDB and our services. All share ./data at /data
├── Makefile                  # build · run · scrape · embed · compile · validate · export · pipeline · app · test · shell
├── .env.example              # Environment variables template; copy to .env (never commit .env)
├── data/                     # Shared folder, git-ignored: raw/ processed/ outputs/ programs/
├── milestone1/               # Milestone 1 baseline: the benchmark we compare against
└── src/
    ├── compiler/             # compile -> validate -> export (Gianfranco's JS, Lenny's container)   BUILT
    ├── data-collector/       # scrape manuals, Rebrickable tables, LDraw models -> /data/raw/   (Nate)
    ├── data-processor/       # chunk, caption, embed -> /data/processed/ + ChromaDB              (Josh)
    ├── api-service/          # FastAPI: pick a building, Generate, score, download .ldr          (Elvin)
    ├── frontend-app/         # Web UI, only if it is separate from api-service                   (Elvin)
    ├── mcp-service/          # template placeholder, not used in Milestone 2
    ├── model-training/       # template placeholder, not used in Milestone 2
    ├── model-deploy/         # template placeholder, not used in Milestone 2
    ├── ml-workflow/          # template placeholder, not used in Milestone 2
    └── deployment/           # template placeholder; GCP VM / bucket notes go here later (Lenny)
```

Every service is self-contained and follows the template layout:

```
src/<service-name>/
├── Dockerfile
├── pyproject.toml            # dependencies, managed with uv (commit uv.lock too)
├── README.md                 # what it reads, what it writes, how to run it
├── <source code>
└── tests/
```

Services never call each other. They read and write agreed folders under `/data` (on a laptop the repo's
`./data`; on the VM a GCS bucket mounted at the same path). `data-processor` and `api-service` also talk to
the `chromadb` container that `docker-compose.yml` starts for them.

## Quick start

Prerequisites: Docker with Compose v2.

```bash
git clone <repo> && cd ac215_bricks && git switch milestone2
cp .env.example .env            # edit values if you need any; the compiler needs none
make build                      # builds every service listed in SERVICES in the Makefile (compiler today)
make pipeline                   # 12 buildings at 1500 pieces -> data/outputs/latest/
cat data/outputs/latest/metrics.csv
make test                       # 6 tests inside the compiler container
```

When the other services land: `make run` (scrape, embed, compile, validate, export) and `make app`
(http://localhost:8000). ChromaDB on its own: `docker compose up -d chromadb`.

| Service    | Address               |
|------------|-----------------------|
| ChromaDB   | http://localhost:8001 |
| API        | http://localhost:8000 |

Useful: `docker compose logs -f <service>`, `docker compose down` (stop), `docker compose down -v` (stop and
delete database volumes).

## Lenny's part: the glue

Everything that is not inside one service box: the `/data` layout, `docker-compose.yml`, the `Makefile`,
`.env.example` and secrets handling, the compiler's container shell, the VM and bucket, setup docs, and the
final integration.

**Done**

- `src/compiler/`: Python 3.12 + uv + Node image. `compiler/cli.py` parses arguments and runs `node js/run.js`,
  which calls Gianfranco's `core.js` and `massing.js`. Four files per building under
  `/data/outputs/<run-id>/<building>/` (`model.json`, `validation.json`, `<b>.ldr`, `<b>-parts.csv`) plus
  `metrics.csv` per run. `make build && make pipeline` reproduces all twelve Milestone 1 buildings with the
  same piece counts and scores as `milestone1/baseline/metrics.csv`. Details in [src/compiler/README.md](src/compiler/README.md).
- `docker-compose.yml`: the template's chromadb plus one entry per service, all with
  `./data` mounted at `/data`. Placeholder services build as soon as their folder has a Dockerfile.
- `Makefile`: one target per pipeline step, `make run` chains them and stops at the first failure.
- Template layout, `.env.example`, `.gitignore`, `.dockerignore`. The template's PostgreSQL service is dropped:
  nothing in the pipeline needs a relational database; ChromaDB is our only store.

**Still to do (Lenny)**

- `/secrets` read-only mount for the containers that need the GCP key (data-collector, maybe api-service).
  Keys live outside the repo; `GOOGLE_APPLICATION_CREDENTIALS` in `.env` points at them.
- VM with the bucket mounted at `/data`, screenshot for the evidence section. Notes in `src/deployment/`.
- Sat 10/18: docs and evidence. Sun 10/19: fresh-clone run of `make build && make run && make app`, merge.

## What each teammate needs to do

The compiler container is the pattern to copy: look at `src/compiler/Dockerfile` and `pyproject.toml`, keep
the same shape. Each service needs a `Dockerfile`, a `pyproject.toml` managed with `uv` (commit `uv.lock`),
a `README.md` saying what it reads and writes, and a `tests/` folder with at least a smoke test. Work on a
branch, open a PR into `milestone2`. Ping Lenny when `docker compose build <your-service>` succeeds so the
Makefile and the evidence section get updated.

### Gianfranco: the compiler code

- Folder: `src/compiler/js/`. Replace `core.js` and `massing.js` with your current version; `run.js` and
  `cli.py` stay as they are.
- `make test` must pass unchanged afterwards (one building end to end, bad input fails clearly).
- The JS still says `ConstructAI` (the `root.ConstructAI` namespace, the `0 ConstructAI generated model` header
  in exported `.ldr` files, `ENCODING.md`). The project is **BrickedUp** now; rename when you drop in your
  current version.
- Decide with Elvin what a **program file** looks like (the thing the LLM writes in Milestone 3). Today
  `compiler compile --program <file>` loads a file that exports a `BUILDINGS`-style entry or a function
  `(api) => entry`; format in `src/compiler/js/ENCODING.md`. If that changes, update `ENCODING.md` and the
  `--program` smoke test.
- By: how the compiler is called and the program format Thu 10/16, current JS in the repo Sat 10/18.

### Nate: `src/data-collector/` (scrape)

- Scrapes LEGO instruction PDFs, Rebrickable part tables and LDraw models into `/data/raw/`.
- Entry command: `scrape --limit N`. The Makefile calls `docker compose run --rm data-collector scrape --limit 10`,
  so a default run takes minutes, not hours. Write a manifest (what was fetched, from where, when) next to
  the files so the data version is traceable.
- Credentials (Rebrickable API key, GCP key for the bucket) come from `.env` / `/secrets`, never from the repo.
  Add any new variable to `.env.example` with a placeholder value.
- By: Fri 10/17, builds and runs with `--limit`.

### Josh: `src/data-processor/` (embed)

- Reads `/data/raw/`, cuts manuals into build steps, captions the pictures, embeds the text. Writes chunks and
  captions to `/data/processed/` and the vectors into ChromaDB. The container is already in
  `docker-compose.yml` with `CHROMA_HOST=chromadb`, `CHROMA_PORT=8000`, and it waits for chromadb to be healthy.
- Entry command: `embed`. The Makefile calls `docker compose run --rm data-processor embed`.
- Also a `query "<text>"` command that prints the top matches: the retrieval example is a required Milestone 2
  deliverable, and it is what api-service will call in Milestone 3.
- By: Fri 10/17 it builds; Sun 10/19 one retrieval example in the README.

### Elvin: `src/api-service/` (the app)

- FastAPI on port 8000: a dropdown of buildings, a Generate button, the score, and a download link for the
  `.ldr`. The compose entry already exists (port 8000, `./data` at `/data`, chromadb on the
  network). Expose `/health` because compose's healthcheck polls it.
- Generate runs the compiler on the building and reads the results from `/data/outputs/<run-id>/<building>/`.
  Simplest for Milestone 2: shell out to `node` the same way `src/compiler/compiler/cli.py` does, or read the
  files `make pipeline` already produced. Milestone 3 adds the LLM-written program under `/data/programs/`.
- Use `src/frontend-app/` only if the UI becomes a separate build; a FastAPI page with templates is fine in
  `api-service` alone.
- Agree the program-file format with Gianfranco this week.
- By: Fri 10/17 it serves a page; Sun 10/19 the dropdown + Generate skeleton (required deliverable).

## Configuration

All configuration comes from environment variables. Copy `.env.example` to `.env`; Compose loads it into the
app containers. Never commit `.env` or service account keys. Keep GCP keys outside the repository.
