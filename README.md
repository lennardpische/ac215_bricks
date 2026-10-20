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
`compiler/` and `api-service/` are filled in today; the other folders are template placeholders until their owner builds them.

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
    ├── api-service/          # FastAPI + page: pick a building, Generate, 3D view, score, .ldr  (Elvin)   BUILT
    ├── frontend-app/         # empty until M4: the M2 page is served by api-service              (Elvin)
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
make build                      # builds every service listed in SERVICES in the Makefile (compiler, api-service)
make pipeline                   # 12 buildings at 1500 pieces -> data/outputs/latest/
cat data/outputs/latest/metrics.csv
make test                       # the compiler's and api-service's tests, inside their containers
make app                        # the app on http://localhost:8000 (details: src/api-service/README.md)
```

**Need the raw data (manuals, LDraw models, Rebrickable tables) for your container?** Run `make pull-data`: it
copies the team's published snapshot from `gs://ac215-bricks-data/raw/` into `./data/raw/` (= `/data/raw/` in
every container) and sets `./data/raw/LATEST`. Don't re-scrape and don't write another downloader; see
[src/data-collector/README.md](src/data-collector/README.md) for the layout and a 5-line loading snippet.

When the other services land: `make run` (scrape, embed, compile, validate, export). ChromaDB on its own: `docker compose up -d chromadb`.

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

## Configuration

All configuration comes from environment variables. Copy `.env.example` to `.env`; Compose loads it into the
app containers. Never commit `.env` or service account keys. Keep GCP keys outside the repository.
