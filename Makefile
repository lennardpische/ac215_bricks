# Short names for the docker compose commands. `make build` once (installs), `make run` whenever you want outputs.
COMPOSE := docker compose
BUILDINGS ?= all
TARGET ?= 1500
RUN_ID ?= latest
LIMIT ?= 15

# Services that have a Dockerfile today. Add yours here when it builds.
SERVICES := compiler data-collector api-service

.PHONY: build run scrape pull-data embed compile validate export pipeline app test shell

build:
	$(COMPOSE) build $(SERVICES)

# The pipeline. Prerequisites run in this order; make stops at the first one that exits non-zero.
run: scrape embed compile validate export

scrape:                # Nate's container: new /data/raw/<snapshot-id>/, add SCRAPE_ARGS=--upload-gcs to push it
	$(COMPOSE) run --rm data-collector scrape --limit $(LIMIT) $(SCRAPE_ARGS)

# Get the team's raw data WITHOUT scraping: copies the newest snapshot from gs://$GCS_BUCKET_DATA/raw/ into
# ./data/raw/ and sets ./data/raw/LATEST. Run this before working on any container that reads /data/raw
# (data-processor, api-service). ONLY=manuals,omr limits which folders come down.
pull-data:
	$(COMPOSE) run --rm data-collector download $(if $(ONLY),--only $(ONLY))

embed:                 # Josh's container
	$(COMPOSE) run --rm data-processor embed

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
	$(COMPOSE) run --rm --no-deps --entrypoint pytest api-service -q

shell:
	$(COMPOSE) run --rm --entrypoint bash compiler
