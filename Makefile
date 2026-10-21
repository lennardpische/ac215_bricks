# Short names for the docker compose commands. `make build` once (installs), `make run` whenever you want outputs.
COMPOSE := docker compose
BUILDINGS ?= all
TARGET ?= 1500
RUN_ID ?= latest
LIMIT ?= 15
# `make run` captions this much by default. Captioning is the only step that costs money
# (~$0.024/page), so the default is one booklet's opening pages rather than all 2,376.
# Widen with: make caption SETS="--set 21005-1 --set 21010-1" MAX_PAGES=100
SETS ?= --set 21005-1
MAX_PAGES ?= 25
Q ?= cantilever over a support

# Services that have a Dockerfile today. Add yours here when it builds.
SERVICES := compiler data-collector data-processor

.PHONY: build run scrape pull-data caption embed compile validate export pipeline app query test shell

build:
	$(COMPOSE) build $(SERVICES)

# The pipeline. Prerequisites run in this order; make stops at the first one that exits non-zero.
run: scrape caption embed compile validate export

scrape:                # Nate's container: new /data/raw/<snapshot-id>/, add SCRAPE_ARGS=--upload-gcs to push it
	$(COMPOSE) run --rm data-collector scrape --limit $(LIMIT) $(SCRAPE_ARGS)

# Get the team's raw data WITHOUT scraping: copies the newest snapshot from gs://$GCS_BUCKET_DATA/raw/ into
# ./data/raw/ and sets ./data/raw/LATEST. Run this before working on any container that reads /data/raw
# (data-processor, api-service). ONLY=manuals,omr limits which folders come down.
pull-data:
	$(COMPOSE) run --rm data-collector download $(if $(ONLY),--only $(ONLY))

caption:               # Josh's container: manual pages -> chunks.jsonl. COSTS MONEY (~$$0.024/page).
	$(COMPOSE) run --rm data-processor caption $(SETS) --max-pages $(MAX_PAGES)

embed:                 # Josh's container: chunks.jsonl -> ChromaDB. No API calls.
	$(COMPOSE) run --rm data-processor embed

query:                 # Josh's container: search the index. No API calls. Q="..." to set the query.
	$(COMPOSE) run --rm data-processor query "$(Q)" $(QUERY_ARGS)

compile:
	$(COMPOSE) run --rm compiler compile --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

validate:
	$(COMPOSE) run --rm compiler validate --buildings $(BUILDINGS) --run-id $(RUN_ID)

export:
	$(COMPOSE) run --rm compiler export --buildings $(BUILDINGS) --run-id $(RUN_ID)

pipeline:              # compile + validate + export in one go, compiler only
	$(COMPOSE) run --rm compiler pipeline --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

app:                   # Elvin's container, the only one that keeps running: http://localhost:8000
	$(COMPOSE) up api-service

test:
	$(COMPOSE) run --rm --entrypoint pytest compiler -q
	$(COMPOSE) run --rm --entrypoint pytest data-collector -q
	$(COMPOSE) run --rm --no-deps --entrypoint pytest data-processor -q

shell:
	$(COMPOSE) run --rm --entrypoint bash compiler
