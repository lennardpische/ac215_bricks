# Evidence

Logs and sample artifacts showing that each container, and the pipeline, work.

| Where | What it shows |
|---|---|
| [src/data-collector/evidence/](../../src/data-collector/evidence/) | two real scrapes (snapshots `20261019-213000` and `20261019-225024`), a manifest excerpt, and a pull from the bucket that came back byte-identical |
| [src/data-processor/evidence/](../../src/data-processor/evidence/) | captioning 29 Fallingwater pages into 19 chunks, embedding them, and the retrieval example (the query and the retrieved chunks, under three retrieval modes) |
| [src/api-service/evidence/](../../src/api-service/evidence/) | the app's API from a fresh `make app`, its server log, and a screenshot |
| [milestone1/baseline/metrics.csv](../../milestone1/baseline/metrics.csv) | the benchmark the compiler reproduces exactly inside its container (`make pipeline`) |

A full fresh-clone run (`make build && make run && make app && make test`) is recorded here once it has run
with the team's credentials.
