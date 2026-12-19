# Short names for the docker compose commands. `make build` once (installs), `make run` whenever you want outputs.
COMPOSE := docker compose
BUILDINGS ?= all
TARGET ?= 1500
RUN_ID ?= latest
LIMIT ?= 15

# The raw-data snapshot every container reads (data versioning): data-collector published it to
# gs://$GCS_BUCKET_DATA/raw/<id>/, pull-data copies exactly that one and points ./data/raw/LATEST at it, and
# data-processor stamps it on every chunk. Change it only when a new snapshot is published (`make scrape`).
DATA_VERSION ?= 20261019-225024

# What `make run` captions (the only step that costs money, ~2.4 cents a page): the Fallingwater booklet pages of
# the documented retrieval example. Captioning resumes, so pages already in processed/<DATA_VERSION>/ are free.
CAPTION_ARGS ?= --set 21005-1 --pages 1-17,20-25,52-53,85,93-95,99,104
# Widen with: make caption SETS="--set 21005-1 --set 21010-1" MAX_PAGES=100 (replaces CAPTION_ARGS).
# Another query: make query Q="spanning a gap".
QUERY ?= how do I support a slab that projects past its support

# Services that have a Dockerfile today. Add yours here when it builds.
SERVICES := compiler data-collector data-processor api-service frontend-app

.PHONY: build restore-corpus run scrape pull-data caption embed query compile validate export pipeline app up down test test-integration shell

build:
	$(COMPOSE) build $(SERVICES)

# The pipeline. Prerequisites run in this order; make stops at the first one that exits non-zero.
#   pull-data -> caption -> embed -> query          raw snapshot -> chunks -> ChromaDB -> one retrieval example
#   compile -> validate -> export                   massing programs -> LEGO models, scores, .ldr + parts lists
# Needs a GCS key (pull-data) and ANTHROPIC_API_KEY (caption) in .env; see src/deployment/README.md.
run: pull-data caption embed query compile validate export

scrape:                # Nate's container: new /data/raw/<snapshot-id>/, add SCRAPE_ARGS=--upload-gcs to push it
	$(COMPOSE) run --rm data-collector scrape --limit $(LIMIT) $(SCRAPE_ARGS)

# Get the team's raw data WITHOUT scraping: copies snapshot $(DATA_VERSION) from gs://$GCS_BUCKET_DATA/raw/ into
# ./data/raw/ and sets ./data/raw/LATEST. Run this before working on any container that reads /data/raw
# (data-processor, api-service). ONLY=manuals,omr limits which folders come down; DATA_VERSION= takes the newest.
pull-data:
	$(COMPOSE) run --rm data-collector download $(if $(DATA_VERSION),--snapshot-id $(DATA_VERSION)) $(if $(ONLY),--only $(ONLY))

caption:               # Josh's container: manual pages -> step captions (Claude) -> processed/<id>/chunks.jsonl
	$(COMPOSE) run --rm data-processor caption $(if $(SETS),$(SETS) --max-pages $(or $(MAX_PAGES),25),$(CAPTION_ARGS))

# The captioned corpus is the one artefact here that costs money to recreate (~$0.75 for
# these 31 pages, ~$57 for the full 2,376). data/ is gitignored, so a copy lives in
# src/data-processor/evidence/ and this puts it back: on a fresh clone, restore-corpus
# then embed works with no API key and no GCS credentials.
SNAPSHOT ?= 20261019-225024

restore-corpus:        # Josh's container: committed captions -> data/processed/<snapshot>/
	@mkdir -p data/processed/$(SNAPSHOT) data/raw
	@# LATEST too: config.snapshot_id() resolves the processed directory *through* the raw
	@# pointer, so restoring the captions without it writes data the next command cannot
	@# find. embed and query need only this line; caption and pages still need pull-data,
	@# because those read the manifest and the PDFs themselves.
	@test -f data/raw/LATEST || echo $(SNAPSHOT) > data/raw/LATEST
	cp src/data-processor/evidence/chunks-$(SNAPSHOT).jsonl data/processed/$(SNAPSHOT)/chunks.jsonl
	cp src/data-processor/evidence/pages-$(SNAPSHOT).jsonl  data/processed/$(SNAPSHOT)/pages.jsonl
	@echo "restored $$(wc -l < data/processed/$(SNAPSHOT)/chunks.jsonl | tr -d ' ') chunks"

embed:                 # Josh's container: chunks.jsonl -> ChromaDB collection manual_steps (no API calls). Q="..." overrides the query
	$(COMPOSE) run --rm data-processor embed

query:                 # Josh's container: one retrieval, query -> retrieved technique chunks (no API calls). Q="..." overrides the query
	$(COMPOSE) run --rm data-processor query "$(or $(Q),$(QUERY))" $(QUERY_ARGS)

compile:
	$(COMPOSE) run --rm compiler compile --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

validate:
	$(COMPOSE) run --rm compiler validate --buildings $(BUILDINGS) --run-id $(RUN_ID)

export:
	$(COMPOSE) run --rm compiler export --buildings $(BUILDINGS) --run-id $(RUN_ID)

pipeline:              # compile + validate + export in one go, compiler only
	$(COMPOSE) run --rm compiler pipeline --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

app:                   # the web app on http://localhost:3000 and its API on http://localhost:8000 (Elvin)
	$(COMPOSE) up api-service frontend-app

# Milestone 4: the whole app in one command from a fresh clone (no .env, no data pull, no keys).
# Builds, starts in the background and waits until every container is healthy. `make down` stops it.
up:
	@# api-service runs as uid 10001 and writes /data/outputs. On Linux a freshly made ./data belongs to you,
	@# so the container could not write there; Docker Desktop (macOS) maps ownership and does not need this.
	mkdir -p data/outputs && chmod a+rwx data/outputs
	$(COMPOSE) up --build --detach --wait api-service frontend-app
	@echo "App: http://localhost:$${FRONTEND_PORT:-3000}   API: http://localhost:$${API_PORT:-8000}/docs"

down:
	$(COMPOSE) down

test:                  # every container's tests, inside its own image (offline: no API calls, no GCS)
	$(COMPOSE) run --rm --entrypoint pytest compiler -q
	$(COMPOSE) run --rm --entrypoint pytest data-collector -q
	$(COMPOSE) run --rm --no-deps --entrypoint pytest data-processor -q
	$(COMPOSE) run --rm --no-deps --entrypoint pytest api-service -q
	$(COMPOSE) build frontend-app      # the frontend's 35 tests run inside its image build (npm test)

# Integration tests only: the suites that cross a component boundary rather than stubbing it.
# `-m "integration and not e2e"`, not plain `-m integration`: a command-line -m REPLACES the -m in a pyproject's
# addopts, so data-processor's `addopts = -m 'not e2e'` guard would not apply here. No test carries both markers
# today; this is what keeps it that way, because e2e calls the live Anthropic API and costs money.
# Offline, no API keys. See docs/milestone4/TESTING.md for what each one covers.
#   api-service     the API against the real compiler, and a job driving the real generator binary
#                   (--with-editable ../generator: the generator ships in that image but is not a dependency
#                   of this package, so on the host it has to be supplied the same way data_processor is)
#   data-processor  embed -> a real on-disk ChromaDB -> query, with the embedding model baked into the image
#   generator       retrieval through the real data_processor and Chroma, with the LLM faked
# Six of them cover store.client()'s HTTP branch (what compose uses) and skip unless a server answers:
#   cd src/data-processor && uv run chroma run --path /tmp/chroma --port 8111 &
#   CHROMA_HOST=localhost CHROMA_PORT=8111 make test-integration
# data_processor is deliberately NOT a dependency of the generator: its path source cannot resolve inside the
# generator build context, so declaring it breaks `uv sync --frozen` and the image stops building. It is brought
# in at run time with --with-editable instead. Without it the generator suite skips itself, which is also what
# happens in CI and in production -- the image has no data_processor, so techniques() degrades.
test-integration:
	cd src/api-service    && uv run --with-editable ../generator --with "tokenizers<1" pytest -q -m "integration and not e2e"
	cd src/data-processor && uv run pytest -q -m "integration and not e2e"
	cd src/generator      && uv run --with-editable ../data-processor --with "tokenizers<1" pytest -q -m "integration and not e2e"

shell:
	$(COMPOSE) run --rm --entrypoint bash compiler

# ---- ml-workflow (src/ml-workflow): the Vertex AI pipeline collect -> preprocess -> train -> evaluate -> gate ----
# pipeline-compile rewrites src/ml-workflow/pipeline.yaml (commit it). pipeline-local runs the same steps through
# docker compose in DAG order; PIPELINE_ARGS=--dry-run prints the commands only, e.g.
#   make pipeline-local PIPELINE_ARGS="--dry-run --param run_name=lora-v2"
# Submitting to Vertex: see src/ml-workflow/README.md (`ml-workflow run`, needs GCP credentials).
.PHONY: pipeline-compile pipeline-local
pipeline-compile:
	cd src/ml-workflow && uv run ml-workflow compile
pipeline-local:
	uv run --directory src/ml-workflow ml-workflow local --repo $(CURDIR) $(PIPELINE_ARGS)
# ---- end ml-workflow ----

# ---- Milestone 3 jobs (profile "jobs" in docker-compose.yml) ----
# make studio                          compile the Brick Studio programs (engine 2) into data/outputs/studio/
# make generate NAME="Lowell House"    the program-writing agent (needs ANTHROPIC_API_KEY in .env)
# make evaluate                        benchmark report for the 12 landmarks (model 0) into data/reports/model0/
ENGINE ?= studio
NAME ?= Lowell House
.PHONY: studio generate evaluate jobs-build
jobs-build:
	$(COMPOSE) --profile jobs build generator model-evaluation
studio:
	$(COMPOSE) run --rm compiler pipeline --engine studio --buildings all --run-id studio
generate:
	$(COMPOSE) --profile jobs run --rm generator generate --name "$(NAME)" --engine $(ENGINE) --out /data/programs/$(RUN_ID)
evaluate:
	$(COMPOSE) --profile jobs run --rm model-evaluation evaluate --buildings all --engine massing --spec specs/landmarks.jsonl --target $(TARGET) --out /data/reports/model0
# ---- end Milestone 3 jobs ----
