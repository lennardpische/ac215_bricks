# Short names for the docker compose commands. `make build` once (installs), `make run` whenever you want outputs.
COMPOSE := docker compose
BUILDINGS ?= all
TARGET ?= 1500
RUN_ID ?= latest
LIMIT ?= 10

.PHONY: build run scrape embed compile validate export pipeline app test shell

build:
	$(COMPOSE) build

# The pipeline. Prerequisites run in this order; make stops at the first one that exits non-zero.
run: scrape embed compile validate export

scrape:                # Nate's container
	$(COMPOSE) run --rm ingest scrape --limit $(LIMIT)

embed:                 # Josh's container
	$(COMPOSE) run --rm rag embed

compile:
	$(COMPOSE) run --rm compiler compile --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

validate:
	$(COMPOSE) run --rm compiler validate --buildings $(BUILDINGS) --run-id $(RUN_ID)

export:
	$(COMPOSE) run --rm compiler export --buildings $(BUILDINGS) --run-id $(RUN_ID)

pipeline:              # compile + validate + export in one go, compiler only
	$(COMPOSE) run --rm compiler pipeline --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

app:                   # Elvin's container, the only one that keeps running: http://localhost:8000
	$(COMPOSE) --profile app up

test:
	$(COMPOSE) run --rm --entrypoint pytest compiler -q

shell:
	$(COMPOSE) run --rm --entrypoint bash compiler
