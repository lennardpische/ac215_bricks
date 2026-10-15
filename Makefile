# Short names for the docker compose commands. `make build` once (installs), then run steps as often as you like.
COMPOSE := docker compose
BUILDINGS ?= all
TARGET ?= 1500
RUN_ID ?= latest

.PHONY: build pipeline compile validate export test shell

build:
	$(COMPOSE) build

pipeline:              # compile + validate + export, writes data/outputs/$(RUN_ID)/
	$(COMPOSE) run --rm compiler pipeline --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

compile:
	$(COMPOSE) run --rm compiler compile --buildings $(BUILDINGS) --target $(TARGET) --run-id $(RUN_ID)

validate:
	$(COMPOSE) run --rm compiler validate --buildings $(BUILDINGS) --run-id $(RUN_ID)

export:
	$(COMPOSE) run --rm compiler export --buildings $(BUILDINGS) --run-id $(RUN_ID)

test:
	$(COMPOSE) run --rm --entrypoint pytest compiler -q

shell:
	$(COMPOSE) run --rm --entrypoint bash compiler
