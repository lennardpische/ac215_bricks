# data-collector container

> **Building another container and need the raw data? (teammates and AI assistants: read this first)**
>
> Do **not** call `scrape` and do **not** write your own downloader for Rebrickable, LDraw or lego.com.
> Run **`make pull-data`** (= `docker compose run --rm data-collector download`). It copies the snapshot the
> team already published at `gs://ac215-bricks-data/raw/<snapshot-id>/` into `./data/raw/<snapshot-id>/` and
> writes `./data/raw/LATEST`. Inside your container that is `/data/raw/`. Then:
>
> ```python
> raw = Path(os.environ.get("DATA_DIR", "/data")) / "raw"
> snapshot_id = (raw / "LATEST").read_text().strip()
> snap = raw / snapshot_id
> manifest = json.loads((snap / "manifest.json").read_text())   # every file: path, source, set_num, booklet, sha256
> pdfs = [snap / f["path"] for f in manifest["files"] if f["source"] == "manuals"]
> ```
>
> Record `snapshot_id` in your own outputs so results trace back to an exact data version.
> `make pull-data ONLY=manuals` fetches just the PDFs (+ manifest). Needs the GCS key set up as in
> [Credentials](#credentials). Layout of the snapshot: [Output](#output).

Step 1 of the pipeline. The reasoning behind every choice, and likely TF questions: [WALKTHROUGH.md](WALKTHROUGH.md). Pulls the raw material every later step learns from into one **versioned snapshot**,
`/data/raw/<snapshot-id>/`, and optionally copies it to `gs://ac215-bricks-data/raw/<snapshot-id>/`.

| Source | What | Why we need it | Access |
|---|---|---|---|
| `rebrickable` | 12 catalogue CSV dumps (parts, colours, elements, sets, inventories, ...) plus a per-theme extract | which part/colour combinations exist and can be ordered; what each official set contains | `cdn.rebrickable.com`, daily, no login |
| `omr` | LDraw models (`.mpd`) of official sets from the LDraw Official Model Repository | how professional designers actually place parts: same format our compiler exports | `library.ldraw.org`, no login |
| `manuals` | LEGO building-instruction PDFs | the step images `data-processor` chunks, captions and embeds for retrieval | `lego.com`, no login, 30-90 MB each |
| `ldraw-parts` | LDraw parts library `complete.zip` (opt-in) | real part geometry for the Milestone 3 validator | `library.ldraw.org`, ~150 MB |

Default theme is Rebrickable **252 Architecture** (66 sets including subthemes). `--limit` caps how many sets
`omr` and `manuals` fetch; Rebrickable is always fetched whole because it is small.

Rebrickable MOCs, in the original plan, are out: the Rebrickable API dropped MOC support and MOC files sit
behind login or purchase. The OMR gives us official sets in the same LDraw format instead.

## Run

From the repo root, after `make build` and `cp .env.example .env`:

```
make scrape                                     # theme 252, 15 largest sets -> data/raw/<snapshot-id>/
make scrape LIMIT=3 SCRAPE_ARGS=--upload-gcs    # 3 sets, then copy to gs://$GCS_BUCKET_DATA/raw/
docker compose run --rm data-collector scrape --sources rebrickable                 # catalogue only, ~20 s
docker compose run --rm data-collector scrape --sets 21058-1,31153-1 --sources omr,manuals
docker compose run --rm data-collector upload                                       # push raw/LATEST to GCS
make pull-data                                  # the reverse: newest snapshot from GCS -> data/raw/ (teammates)
make pull-data ONLY=manuals,omr                 # just those folders (+ manifest.json, collect.log)
docker compose run --rm data-collector --help
```

`make run` calls `make scrape` first and stops if it exits non-zero.

## Output

```
data/raw/
├── LATEST                              # id of the newest complete snapshot (plain text)
└── <snapshot-id>/                      # e.g. 20261019-213000, never modified after the run
    ├── manifest.json                   # every file: path, source, url, bytes, sha256 (+ set_num, booklet ...)
    ├── collect.log                     # the run's log
    ├── rebrickable/<table>.csv.gz      # unchanged dumps
    ├── rebrickable/theme-252/sets.csv              # set_num,name,year,theme_id,num_parts,img_url (newest first)
    ├── rebrickable/theme-252/inventory_parts.csv   # set_num,part_num,color_id,quantity,is_spare
    ├── omr/<set_num>/<set_num>.mpd     # LDraw model
    ├── manuals/<set_num>/booklet-<n>.pdf
    └── ldraw-parts/complete.zip        # only with --sources ...,ldraw-parts
```

**For data-processor (Josh):** read `raw/LATEST`, then `raw/<id>/manuals/*/booklet-*.pdf` (and `omr/` for the
matching 3D model of the same set). Write the snapshot id you read into your own outputs so every embedding
traces back to an exact input. `manifest.json` lists `set_num` and `booklet` per PDF, so you don't need to
parse paths.

## Data versioning

Every scrape is a new immutable folder named by a UTC timestamp (or `--snapshot-id`). `manifest.json` records
the sha256, size, source URL and license of every file plus the arguments used, so two snapshots can be compared
file by file and a later run can prove it used the same data. `raw/LATEST` only moves after a run in which every
requested source succeeded; a failed run leaves its folder for debugging but never becomes LATEST. The same
layout is mirrored in the bucket (`gs://ac215-bricks-data/raw/<id>/`, LATEST written last), and the bucket has
object versioning on. We chose this over DVC for Milestone 2: the sources are re-downloadable public data, so
a hash manifest gives the reproducibility we need without a second tool to learn; DVC can sit on top later.

## How it works

- `fetch.py`: one HTTP client for every source. Global rate limit (`--delay`, default 1 s between requests),
  retries with exponential backoff on 429/5xx (honouring `Retry-After`), streamed downloads hashed as they are
  written to `<file>.part` and renamed only when complete.
- `rebrickable.py`: downloads the dumps, finds the theme and its subthemes in `themes.csv.gz`, writes the theme's
  sets and each set's newest part inventory, then orders them for fetching: largest first, subthemes (Skylines) last.
- `omr.py`: the OMR has no API or bulk download, and its search only works through JavaScript. Each set has a
  plain page `/omr/sets/<id>` linking its `.mpd`, so `data-collector omr-index` crawls ids 1..4800 once (~1 hour, politely rate limited)
  into `seeds/omr_index.csv` (committed). `scrape` joins that index to the theme's set numbers. The OMR pages show
  no theme, hence the join through Rebrickable.
- `manuals.py`: the lego.com instructions page embeds JSON listing each booklet's `pdfUrl`; we read that, skip
  "additional info" leaflets, cap size (`--max-pdf-mb 150`), and try sets with an OMR model first (a manual
  paired with its 3D model is worth more). A set with no instructions, or a failed download, is logged and
  skipped; it does not fail the run.
- `gcs.py`: `upload` sends files missing or changed in the bucket (md5 compare), then `raw/LATEST`; `download`
  is the mirror image, so a teammate's `./data/raw/` ends up identical to the publisher's.
- `cli.py`: arguments, logging to stdout and `collect.log`, manifest, exit code (non-zero if any requested
  source failed outright).

## Credentials

No secrets are needed to scrape. Only `--upload-gcs`, `upload` and `download` touch GCP:

- **Laptop:** create a JSON key for the `data-pipeline` service account (GCP console → IAM → Service
  Accounts → Keys), save it **outside the repo** as `~/secrets/brickedup-sa.json`. `docker-compose.yml` mounts
  `~/secrets` read-only at `/secrets`, and `.env` sets `GOOGLE_APPLICATION_CREDENTIALS=/secrets/brickedup-sa.json`.
  The key is never copied into the image or committed (`.gitignore` blocks `*.json` and `secrets/`).
- **VM:** the VM runs as the `data-pipeline` service account, so the Google client gets credentials from the
  metadata server and no key file exists. Leave `GOOGLE_APPLICATION_CREDENTIALS` unset there. If the bucket is
  fuse-mounted at `/data` on the VM, `scrape` already writes straight into `gs://ac215-bricks-data/raw/`, so run it
  **without** `--upload-gcs` there (the layout is identical either way: `raw/<id>/` and `raw/LATEST`).

The service account has *Storage Object Admin* on `ac215-bricks-data` only, nothing project-wide.

## Licences and etiquette

Rebrickable data credited to rebrickable.com (terms: rebrickable.com/terms). LDraw parts library CC BY 2.0 ("The LDraw Parts Library").
OMR model files credit their authors in their headers. LEGO instructions are © The LEGO Group: kept in `/data`
and our private bucket for course research, never committed or redistributed. Requests are rate limited and
identify the project in the User-Agent; robots.txt of both lego.com and library.ldraw.org allow these paths.

## Test

```
make test                                          # compiler + data-collector, inside the containers
cd src/data-collector && uv run pytest -q          # on a laptop
```

20 offline tests (`tests/fakes.py` serves fixtures shaped like the real pages, no network): parsers for the
LEGO JSON and OMR pages, theme/subtheme filtering, an end-to-end scrape checking layout, manifest hashes and
LATEST, a failed source keeping LATEST unchanged, a bad PDF being skipped, argument errors, and an
upload -> download round trip through an in-memory bucket (`tests/test_gcs.py`).

## Evidence

Current snapshot `20261019-225024` (`raw/LATEST`): the 15 largest single-building Architecture sets, each with
both an OMR model and an instruction booklet, 44 files / 411 MB, in `gs://ac215-bricks-data/raw/20261019-225024/`.
The earlier snapshot `20261019-215245` (10 newest sets, mostly micro-scale Skylines) is kept; why it was
superseded is in [WALKTHROUGH.md](WALKTHROUGH.md#why-there-are-two-snapshots-data-versioning-in-practice).

- [evidence/scrape-run-2.txt](evidence/scrape-run-2.txt): full log of the current snapshot's run, with upload
- [evidence/scrape-run-1.txt](evidence/scrape-run-1.txt): the first run
- [evidence/pull-data-run.txt](evidence/pull-data-run.txt): `download` into an empty folder, byte-identical to the original
- [evidence/manifest-sample.txt](evidence/manifest-sample.txt): the start of the current snapshot's `manifest.json`
