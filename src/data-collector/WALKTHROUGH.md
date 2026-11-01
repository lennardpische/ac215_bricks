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

## What we collected (snapshot `20261019-225024`, the current `raw/LATEST`)

| Source | What | Amount |
|---|---|---|
| Rebrickable CSV dumps | the whole LEGO catalogue: parts, colours, elements (part+colour actually produced), sets, inventories | 12 tables, 18 MB |
| Rebrickable extract | Architecture (theme 252 + subtheme 253 Skylines): every set 2008-2026 and its part list | 66 sets, 7,903 part rows |
| LDraw OMR | official LDraw models (`.mpd`, the format our compiler exports) | 15 sets, 14,078 placed parts |
| LEGO instructions | building-instruction PDFs | 15 booklets, ~2,400 pages, 392 MB |
| **Total** | | **44 files, 411 MB, scraped in 60 s** |

The 15 sets are the largest single-building Architecture sets (597-2,276 pieces) that have both an OMR model and
a manual: Robie House, Empire State Building, Statue of Liberty, Trafalgar Square, Imperial Hotel, US Capitol,
Fallingwater, Buckingham Palace, LEGO House, Guggenheim Museum, Trevi Fountain, Louvre, Villa Savoye, Marina Bay
Sands, UN Headquarters. They span towers, domes, palaces, houses and curved forms. **Each one has both its 3D
model and its manual**, so for every set we have the official step-by-step images *and* the exact position of
every part they describe.

Also built once and committed: `seeds/omr_index.csv`, a map of all 1,470 sets in the LDraw OMR to their 1,836
model files (47 of the 66 Architecture sets are in it).

### Why there are two snapshots (data versioning in practice)

The first real run (`20261019-215245`) used the default selection, "the newest sets that have an OMR model". We
then checked what that gave us: 6 of the 10 were **Skylines** sets (Tokyo, Dubai, Las Vegas, ...), micro-scale
city panoramas of 361-740 pieces where a whole skyscraper is a few bricks. Our product builds *one* building at
~1,500 pieces, so retrieval over those manuals would mostly return techniques at the wrong scale. We re-scraped
with an explicit list (`--sets`) of the 15 largest single-building sets, before anyone had embedded the first
snapshot, and changed the default selection to "root theme, largest first, subthemes last" (`fetch_order` in
`rebrickable.py`) with a default `--limit` of 15, so a plain `make scrape` / `make run` now picks exactly these 15
instead of drifting back to Skylines. The first snapshot is kept unchanged (in `data/raw/` and the bucket);
`raw/LATEST` moved to the new one, and `make pull-data` follows it. Any result can still say exactly which of the
two it came from.

## One run, end to end

`make scrape SCRAPE_ARGS=--upload-gcs` (snapshot `20261019-225024` was made with the same 15 sets listed explicitly
via `--sets`; the default selection now picks the same ones)

1. **Docker** starts the `data-collector` container with `./data` mounted at `/data` and `~/secrets` mounted
   read-only at `/secrets`. Settings (bucket name, project) come from `.env`.
2. **Snapshot** `raw/20261019-225024/` is created, named by UTC time. A log file `collect.log` starts.
3. **Rebrickable** (`rebrickable.py`): downloads the 12 dumps from `cdn.rebrickable.com`, finds theme 252 and its
   subthemes, writes the theme's sets and each set's newest part inventory as plain CSVs, and orders the sets
   for fetching: Architecture's own sets largest first, Skylines last.
4. **OMR** (`omr.py`): walks that order, looks each set up in `seeds/omr_index.csv`, and downloads the first 15
   matches' `.mpd` files from `library.ldraw.org`, counting part lines as a sanity check.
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
| Cost | bucket costs ~$0.02/GB/month (both snapshots, ~680 MB, ≈ 1-2 cents); VMs are what to stop when idle | |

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
  is worth more than either alone; in both runs every set was a pair).
- **Which sets, under `--limit`?** The root theme's largest sets first, subthemes last (see "Why there are two
  snapshots"). An explicit `--sets` list overrides it.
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
- **Tests run offline** (`tests/fakes.py` serves fixtures shaped like the real pages): 20 tests (38 with the M3 buildings tests) covering the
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
- **Gianfranco (existing model data)**: under `outputs/<run-id>/` in the bucket (e.g. `outputs/m1-baseline/`),
  the same layout as the compiler's `/data/outputs/`; `raw/` is the collector's.

## Evidence

`evidence/scrape-run-2.txt` (full log of the current snapshot's run), `evidence/scrape-run-1.txt` (the first,
superseded run), `evidence/pull-data-run.txt` (download of the current snapshot into an empty folder, all 44 data
files byte-identical), `evidence/manifest-sample.txt`. The snapshots themselves:
`gs://ac215-bricks-data/raw/20261019-225024/` (LATEST) and `raw/20261019-215245/`.

## Known limits (honest answers)

- **lego.com is the fragile source.** If LEGO changes the page, `manuals` finds no booklets; the run logs it and
  the other sources still land. Recent sets can have no instructions online yet (21065).
- **Copyright.** LEGO instructions are LEGO's: private bucket, course research only, never committed or shared.
- **The OMR index is a point-in-time crawl.** New OMR uploads appear only after re-running `omr-index`.
- **No caching between runs:** each `scrape` downloads everything again into a new folder (411 MB at
  `--limit 15`); old local snapshots can be deleted by hand. Teammates should `pull-data`, not scrape.
- **Only 15 of 66 Architecture sets so far**, by choice of `--limit` for M2 (each manual is ~150 pages for Josh
  to caption); 47 have OMR models, and `--limit 47` takes them all.
- **The bucket copy of `collect.log` lacks the upload lines** (written after it was sent); the local copy is
  complete.
- **Gap against our Milestone 1 plan:** the proposal also lists OpenStreetMap footprints, Wikimedia photos and a
  ~50-building benchmark for M2. Nobody's M2 task covers those yet; the collector is built so a `buildings`
  source can be added the same way (one module, one manifest entry per file).

## Milestone 3: the `buildings` source

**What and why.** The generator and the fine-tuning data need *real* numbers for a named building: how tall, what
footprint shape, which way it faces, what it is. `--sources buildings` reads `seeds/buildings.csv` (454 buildings,
a fixed 50-building benchmark, the 12 M1 landmarks, 70 university buildings) and writes
`raw/<id>/buildings/buildings.jsonl`, one record per building (contract in `docs/milestone3/PLAN.md`; layout and
fields in `README.md`). A committed copy of the benchmark run lives in `docs/milestone3/data/`.

**What we got (run live on 2026-11-01, `docs/milestone3/data/COVERAGE.md`)**: all 50 benchmark buildings, 0
failed; **50/50 with a footprint** (49 matched by Wikidata id, 1 by name), **44/50 with a height** (21 OSM
`height`, 18 tallest `building:part`, 4 levels x 3.5 m, 1 Wikipedia infobox). The 6 without a height (Robie House,
Colosseum, Harvard Stadium, Widener, Nassau Hall, Pat Neff Hall) have none in OSM or the infobox. Two first-run
problems were fixed and re-fetched with `--only`: Pat Neff Hall (no article; our hand-entered point was 800 m
off) and Christ the Redeemer (no outline in OSM, so it fell back to a 23 m2 shed 17 m away; now a bare "nearest"
match must be within 10 m, and Elizabeth Tower took its benchmark slot).

**Decisions (likely TF questions)**
- **Why Wikipedia + OSM?** Wikipedia gives a stable identity (title, Wikidata id), coordinates and a short
  description; OSM is the only open, global source of building outlines with `height` / `building:levels` /
  `roof:shape`. Both are free, no key, and licensed for reuse (CC BY-SA, ODbL), recorded on every record.
- **Why match by Wikidata id first?** Coordinates alone pick the wrong thing in dense cities and on campuses. Many
  OSM buildings carry `wikidata=Q...`, the same id the Wikipedia summary returns, so the match is exact. But the id
  is sometimes on the site, not the building (CCTV: a 17 ha landuse polygon *and* the building relation both carry
  it), so an id on a non-building only wins for campuses. Then `wikipedia=` tag, name, contains-the-point, nearest.
- **Heights**: towers often store height on `building:part`s (Willis Tower's outline has none; its tallest part
  says 527 m), so we take the tallest part inside the outline. Only if OSM has no height do we spend one more
  request on the infobox wikitext; levels x 3.5 m is the last resort. `height_source` says which, so consumers can
  filter estimates out.
- **Local metres, x east / z south, origin at the min corner**: directly usable by the compiler (y up,
  right-handed), no GIS library needed. Equirectangular projection around the centroid is accurate to well under
  a centimetre over a building's extent.
- **Raw responses kept** (`wikipedia/*.json`, `osm/*.json`, hashed in the manifest): the JSONL can be re-derived
  offline if the selection rules change, without hitting the APIs again.
- **Politeness**: sequential only; Overpass 1 request / 2 s and 5 retries with backoff. In practice the public
  Overpass server took ~30-40 s per query (server load), so the full 454 take ~4-5 hours; we ran the benchmark
  and documented `--subset rest` for the remainder. Wikimedia returns 403 to agents without a contact, so the
  User-Agent carries the repo URL.
- **Failure policy**: same as manuals: one bad building is logged, listed in the manifest and skipped.

## Next (Milestone 3)

Raise `--limit` to all Architecture sets (and Modular Buildings); add the `buildings` source (OSM footprint and
height, Wikimedia photos) for the benchmark (done for footprint/height, see above; photos not yet); enable `ldraw-parts` for the validator; mine OMR models for
recurring techniques the agent can retrieve.
