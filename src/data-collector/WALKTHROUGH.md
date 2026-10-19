# Data-collector walkthrough (read this before the TF meeting)

What the data-collector does, what it collected, how the cloud side is set up, and the "why" behind every
choice. Commands and folder layout are in `README.md`; this file is the reasoning.

## In one paragraph

Every later part of BrickedUp learns from real LEGO designs: Josh's RAG retrieves building techniques from
official instruction manuals, the Milestone 3 validator needs to know which part/colour combinations exist,
and official sets in LDraw format show how professional designers place parts. The data-collector pulls those
three things from public sources into one **versioned snapshot** (`/data/raw/<snapshot-id>/`, with a manifest
of every file's origin and hash), and publishes it to the team bucket `gs://ac215-bricks-data` so every
teammate and the VM use the exact same data with one command (`make pull-data`).

## What we collected (snapshot `20261019-215245`)

| Source | What | Amount |
|---|---|---|
| Rebrickable CSV dumps | the whole LEGO catalogue: parts, colours, elements (part+colour actually produced), sets, inventories | 12 tables, 18 MB |
| Rebrickable extract | Architecture (theme 252 + subtheme 253 Skylines): every set 2008-2026 and its part list | 66 sets, 7,903 part rows |
| LDraw OMR | official LDraw models (`.mpd`, the format our compiler exports) | 10 sets, 7,583 placed parts |
| LEGO instructions | building-instruction PDFs | 10 booklets, 249 MB |
| **Total** | | **34 files, 270 MB, scraped in 49 s** |

The 10 sets: Tokyo, Dubai, San Francisco, Trafalgar Square, Empire State Building, Shanghai, Great Wall of
China, Statue of Liberty, Las Vegas, Sydney. **Each one has both its 3D model and its manual**, so for every set
we have the official step-by-step images *and* the exact position of every part they describe.

Also built once and committed: `seeds/omr_index.csv`, a map of all 1,470 sets in the LDraw OMR to their 1,836
model files (47 of the 66 Architecture sets are in it). `--limit` raises the 10 at any time; the limit keeps
runs fast and the bucket small for Milestone 2.

## One run, end to end

`make scrape LIMIT=10 SCRAPE_ARGS=--upload-gcs`

1. **Docker** starts the `data-collector` container with `./data` mounted at `/data` and `~/secrets` mounted
   read-only at `/secrets`. Settings (bucket name, project) come from `.env`.
2. **Snapshot** `raw/20261019-215245/` is created, named by UTC time. A log file `collect.log` starts.
3. **Rebrickable** (`rebrickable.py`): downloads the 12 dumps from `cdn.rebrickable.com`, finds theme 252 and its
   subthemes, writes the theme's sets (newest first) and each set's newest part inventory as plain CSVs.
4. **OMR** (`omr.py`): joins those set numbers with `seeds/omr_index.csv` and downloads the first 10 matches'
   `.mpd` files from `library.ldraw.org`, counting part lines as a sanity check.
5. **Manuals** (`manuals.py`): for the same sets (those with an OMR model first) reads the lego.com
   instructions page, extracts the PDF links from the JSON embedded in it, downloads each booklet.
6. **Manifest**: `manifest.json` lists every file's path, source URL, size, sha256, licence, set number and the
   arguments of the run.
7. **LATEST**: only if every source succeeded, `raw/LATEST` is set to this snapshot's id.
8. **Upload** (`gcs.py`, only with `--upload-gcs`): copies the snapshot to `gs://ac215-bricks-data/raw/<id>/`,
   skipping files already there with the same md5, and writes `raw/LATEST` in the bucket **last**.
9. Exit code 0 (or 1 if a source failed), so `make run` continues to Josh's `embed` only on good data.

A teammate then runs `make pull-data` (`download`): it reads the bucket's `raw/LATEST` and copies that snapshot
into their `./data/raw/`. Their container reads `/data/raw/LATEST` exactly as if they had scraped it.

## Cloud setup (GCP) and why

| Setting | Choice | Why |
|---|---|---|
| Project | `ac215-bricks` (Nate's, on course credits); teammates get Editor | one shared project so the VM, bucket and keys live together |
| Bucket | `ac215-bricks-data`, region `us-central1` | same region as the planned VM (no cross-region cost, lower latency); matches `.env.example` |
| Storage class | Standard | the data is read often during development; Nearline/Coldline charge per read |
| Access control | Uniform, public access prevention **on** | permissions only via IAM (no per-file ACLs to get wrong); LEGO PDFs are copyrighted and must never be public |
| Object versioning | **on** | if a file or `raw/LATEST` is overwritten or deleted by mistake, the old version is still recoverable. A second safety net on top of our immutable snapshots, almost free because snapshots are never overwritten |
| Identity | service account `data-pipeline`, role *Storage Object Admin* **on this bucket only** | least privilege: a leaked key can touch this bucket's objects and nothing else in the project |
| Key (laptops) | JSON key at `~/secrets/brickedup-sa.json`, outside the repo, `chmod 600`; each teammate makes their own | mounted read-only at runtime, never in the image or git; per-person keys can be revoked individually |
| Credentials (VM) | VM runs as `data-pipeline`; no key file | Google's client reads credentials from the VM metadata server: nothing to leak |
| Cost | bucket costs ~$0.02/GB/month (270 MB ≈ cents); VMs are what to stop when idle | |

**How do containers get credentials without exposing secrets?** `.env` sets
`GOOGLE_APPLICATION_CREDENTIALS=/secrets/brickedup-sa.json`; compose mounts the host's `~/secrets` read-only at
`/secrets`; Google's library reads the file that variable names. The key never enters the image, the repo or a
log. `.gitignore` blocks `.env`, `*.json` and `secrets/` as a second line of defence. Scraping itself needs no
secret at all; only upload/download do.

## Decisions and why (likely TF questions)

**Sources**
- **Why Architecture (theme 252)?** Our product is buildings. Architecture sets are professional designers
  solving exactly our problem (a famous building at a few hundred to ~2,000 pieces), so their techniques are what
  the RAG should retrieve. `--theme` switches to any theme (e.g. Modular Buildings) without code changes.
- **Why Rebrickable's CSV dumps, not its API?** The dumps are the whole catalogue in 12 files, rebuilt daily,
  no key. The API is limited to ~1 request/s, bans IPs that ignore 429s, and its own docs point bulk users to the
  dumps. Our Rebrickable API key is therefore not needed.
- **Why the LDraw OMR?** It is the only public source of official sets in LDraw, the format our compiler writes,
  so a real model and ours can be compared part by part (Milestone 3 evaluation, technique mining).
- **Why not Rebrickable MOCs (in the original plan)?** The Rebrickable API removed MOC support ("no longer any
  support for MOCs") and MOC files are behind login or purchase. The OMR replaces them with official designs in
  the same format.
- **Why manuals at all, when we have the 3D models?** The RAG needs *how a human builds it*: steps, sub-assemblies,
  techniques shown in pictures. The model file only says where parts end up.

**How the scraping works**
- **The OMR has no API, no bulk download, and its search box only works through JavaScript.** We found that each
  set has a plain page `/omr/sets/<id>` linking its `.mpd`. `omr-index` crawls ids 1..4,800 once (~1 hour, rate
  limited) into `seeds/omr_index.csv`, which is committed, so normal runs need no crawl. The index matched the
  site's own count (1,470 sets) exactly.
- **OMR pages show no theme**, so we join on set number through Rebrickable's `sets.csv`, which has the theme.
- **lego.com**: the instructions page is a Next.js app whose embedded JSON lists every booklet's `pdfUrl`; we read
  that rather than the rendered HTML because it is what the page itself is built from. We skip "additional info"
  leaflets, cap PDFs at 150 MB, and fetch sets that also have an OMR model first (a manual paired with its 3D model
  is worth more than either alone; in our run all 10 were pairs).
- **Failure policy:** one set with no instructions online (e.g. 21065 Sagrada Família, a 2026 set) or one failed
  PDF is logged and skipped; a whole source failing makes the run exit 1 and leaves `raw/LATEST` untouched. A
  half-broken snapshot can never become the one teammates read.
- **Politeness and robustness** (`fetch.py`): one HTTP client for all sources, a global 1 s gap between requests,
  retries with exponential backoff on 429/5xx honouring `Retry-After`, downloads streamed to `<file>.part` and
  renamed only when complete (a crash never leaves a truncated file under the real name), robots.txt allows
  these paths on both sites.
- **LDraw parts library** (150 MB `complete.zip`, CC BY 2.0) is supported but opt-in: nothing reads it in M2;
  the Milestone 3 validator will.

**Data versioning**
- **Why snapshots + manifest instead of DVC?** Our sources are public and re-downloadable; what we need is to know
  exactly which files a result came from. Each run is a new folder that is never modified; `manifest.json` records
  sha256, size, URL, licence and run arguments; `raw/LATEST` names the current one. Any two snapshots can be
  compared file by file; rolling back is rewriting one line. The bucket mirrors the same layout, and object
  versioning protects it. DVC would add a tool every teammate must learn for the same guarantee; it can sit on
  top later if we start editing data by hand.
- **Why a `LATEST` text file, not a symlink?** Symlinks do not survive a GCS bucket or a fuse mount.
- **Why is `LATEST` written last on upload?** A teammate downloading mid-upload would otherwise get a snapshot
  with missing files.
- **Why do downstream containers record the snapshot id?** So every embedding (Josh) or generated model (Elvin)
  traces back to an exact data version: the "document which data version each container uses" requirement.

**Container and code**
- **Layout `src/data-collector/`** (not `src/ingest/` from the first task split): Lenny moved the repo to the
  course template, whose name for this service is `data-collector`.
- **Python, uv, pinned uv 0.12.10 image, same Dockerfile shape as the compiler**: dependencies installed in a
  cached layer before the code, `uv.lock` committed, `--frozen` so the image matches the lock exactly.
- **Only two dependencies**: `httpx` (HTTP with streaming and timeouts) and `google-cloud-storage` (imported only
  when uploading/downloading, so scraping works with no GCP setup).
- **`upload`/`download` skip unchanged files** (md5 compare with what GCS reports), so re-running is cheap.
- **Tests run offline** (`tests/fakes.py` serves fixtures shaped like the real pages): 20 tests covering the
  parsers, theme filtering, a full scrape, failure handling, argument errors and an upload->download round trip
  through an in-memory bucket. Offline means `make test` is fast, deterministic, and never hits lego.com.

## How it fits the rest of the repo

- **Lenny's files** (`docker-compose.yml`, `Makefile`, `.env.example`, root README), changed minimally in a
  separate commit: collector gets the read-only `/secrets` mount; `data-collector` added to `SERVICES` and
  `make test`; `make scrape` accepts `SCRAPE_ARGS`; new `make pull-data`; real project/bucket names; a pointer
  to `make pull-data` in the root README.
- **Checked together with Gianfranco's PR #1**: merging `milestone2` + `m2/gianfranco` + this branch has no
  conflicts (no shared files); both images build; `make test` passes 7 compiler + 20 collector tests; a
  fresh-clone `make pull-data` and `make pipeline` work; `make run` completes `scrape` and stops at `embed` until
  Josh's container exists (expected).
- **Josh (data-processor)**: `make pull-data ONLY=manuals`, read `raw/LATEST`, use `manifest.json` (it gives
  `set_num` and `booklet` per PDF). Snippet at the top of `README.md`.
- **Lenny (VM)**: attach the `data-pipeline` service account to the VM (no key file). If the bucket is
  fuse-mounted at `/data`, `scrape` writes straight into it, so run it without `--upload-gcs`.
- **Gianfranco (existing model data)**: under `models/` or `outputs/` in the bucket, not `raw/`.

## Evidence

`evidence/scrape-run.txt` (full log of the real run), `evidence/pull-data-run.txt` (download into an empty
folder, all 34 data files byte-identical), `evidence/manifest-sample.txt`. The snapshot itself:
`gs://ac215-bricks-data/raw/20261019-215245/`.

## Known limits (honest answers)

- **lego.com is the fragile source.** If LEGO changes the page, `manuals` finds no booklets; the run logs it and
  the other sources still land. Recent sets can have no instructions online yet (21065).
- **Copyright.** LEGO instructions are LEGO's: private bucket, course research only, never committed or shared.
- **The OMR index is a point-in-time crawl.** New OMR uploads appear only after re-running `omr-index`.
- **No caching between runs:** each `scrape` downloads everything again into a new folder (270 MB at
  `--limit 10`); old local snapshots can be deleted by hand. Teammates should `pull-data`, not scrape.
- **Only 10 of 66 Architecture sets so far**, by choice of `--limit` for M2; 47 have OMR models.
- **The bucket copy of `collect.log` lacks the upload lines** (written after it was sent); the local copy is
  complete.
- **Gap against our Milestone 1 plan:** the proposal also lists OpenStreetMap footprints, Wikimedia photos and a
  ~50-building benchmark for M2. Nobody's M2 task covers those yet; the collector is built so a `buildings`
  source can be added the same way (one module, one manifest entry per file).

## Next (Milestone 3)

Raise `--limit` to all Architecture sets (and Modular Buildings); add the `buildings` source (OSM footprint and
height, Wikimedia photos) for the benchmark; enable `ldraw-parts` for the validator; mine OMR models for
recurring techniques the agent can retrieve.
