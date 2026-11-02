# Dataset card: BrickedUp spec-v5 (building info + real footprint -> BrickSpec v2 JSON)

spec-v5 is spec-v4 (`../spec-v4/DATASET.md`) plus two additions, both aimed at the round-3 failure: the student
collapsed to one setback-tower recipe because only 30 of 1,880 train rows used any v2 feature, and `ogive` was in 0.

1. **Teacher specs for 225 new real buildings** from `../buildings-rest.jsonl`, written by the teacher (claude (agent),
   workstream D5) from each building's OSM footprint and height and what the teacher knows about the building. They use
   v2 where the real building needs it: twin towers as `masses` (+ `bridges`), domes as dome / `ogive` roofs,
   gates as `openings`, Capital Gate as `lean_deg`, plus spires, setbacks, courtyards and colours.
2. **Feature-balanced v2 augmentation**: 1,050 rows of sampled v2 designs on real train footprints
   (`tools/v2aug.py`). Every description names its features in words.

Built 2026-11-01, seeds 215 (the v4 part, which is byte-identical) and 2155 (the additions). **val, test and
heldout-real are unchanged from v4** (47 / 53 / 30 rows, same keys).

Galleries (600-piece renders):
- `teacher-new-gallery.png`: 15 of the new teacher specs, with v2 features first.
- `aug-gallery.png`: 12 sampled v2 augmentation rows, one per feature first.

## Counts

| split | teacher, v4 real (76 buildings) | teacher, v5 new real (225 buildings) | augmented (v4 sampler) | augmented v2 (new) | procedural | total |
|---|---|---|---|---|---|---|
| train | 456 | 1,350 (225 x 3 phrasings x 2 copies) | 1,080 | 1,050 | 344 (8.0%) | **4,280** |
| val | 12 | 0 | 0 | 0 | 35 | 47 |
| test | 18 | 0 | 0 | 0 | 35 | 53 |
| heldout-real | 30 | | | | | 30 |

Train shares:

| source | share |
|---|---|
| teacher | 42% |
| augmented_real_footprint | 25% |
| augmented_v2 | 25% |
| procedural | 8% |

- The procedural cap is now 15%; at 8% it does not bind.
- Hand-written real teacher rows are upweighted x2, as in v4: each of the 3 phrasings appears twice.

### Tokens and max length

Tokens are counted with the Qwen2.5-Coder-0.5B tokenizer.

| row type | longest completion | longest prompt + completion |
|---|---|---|
| train teacher | 474 | 661 |
| train v2 augmentation | 523 | 735 |

With the ~170-token system prompt the longest row is about 905 tokens, so **train with `max_length` >= 912**.
At 800, some masses rows would be dropped.

## Feature coverage (train rows per feature), v4 vs v5

Counted on the completions by `tools/coverage.py`:
- A row counts once per feature.
- Tower dome and spire roofs count under `roof_dome` and `roof_spire`.
- `openings_ns` / `openings_ew` / `openings_diag` group the faces: n/s, e/w, and ne/nw/se/sw.

| feature | v4 train (1,880) | **v5 train (4,280)** |
|---|---|---|
| masses = 2 | 12 | **151** |
| masses = 3 | 6 | **124** |
| masses >= 4 | 0 | **111** |
| bridges | 18 | **231** |
| lean_deg | 6 | **106** |
| openings (any) | 12 | **442** |
| openings, arch | 12 | **288** |
| openings, rect | 0 | **154** |
| openings, n/s faces | 6 | **205** |
| openings, e/w faces | 6 | **203** |
| openings, diagonal faces | 6 | **119** |
| roof ogive | 0 | **173** |
| roof shell | 0 | **116** |
| roof dome (incl. towers) | 289 | 605 |
| roof spire (incl. towers) | 499 | 882 |
| towers | 417 | 819 |
| twist_deg | 57 | **118** |
| courtyard_inset_m | 95 | 215 |
| taper_top | 177 | 288 |
| **any v2 feature** | **30 (1.6%)** | **1,217 (28%)** |

Every v2 feature is now at or above 80 train rows. The words match the features:
- **Augmentation rows** say "twin towers ... joined by a skybridge at 112 m", "a leaning tower that tilts 11.3 degrees
  toward the southwest", "an arched gateway with five passages running north-south", "a colonnade of twelve
  rectangular openings between piers", "two diagonal arches ... leaving four legs", "a bullet-shaped tower ... rounded
  ogive top", "egg-shaped", "three overlapping sail-like shell roofs", "four towers at the corners of a podium",
  "three slab towers in a row ... joined at the top by a long roof deck".
- **New teacher rows** carry the building's visual features (`teacher_new.K`) in all 3 phrasings:
  - p0: the Wikipedia summary (<= 40 words), then "Massing: <features>."
  - p1: the teacher's description, or "<name> in <city>: <features>, about H m tall."
  - p2: just the features.

Checked with the new `trainer.best_of_n.keyword_bonus` (the description-keyword reranker) on every train row. The
remaining mismatches are words in Wikipedia text or building names, such as "gateway to the city" or
"Northgate". The "Gate" name suffix was removed from the v2 sampler for this reason.

## Visual review (judged by looking at renders, not by the score)

### New teacher specs

- **56 unique specs rendered** at 600 pieces and looked at one by one: 5 contact sheets of 8-16, then 8 re-renders
  after fixes and the 15-panel gallery. All v2 ones were rendered first.
- **10 dropped** after one fix attempt (`teacher_new.DROPPED`): azadi, masp, esplanade, dancing-house, gateway-arch,
  petra-treasury, disney-hall, heydar-aliyev, oculus, tokyo-tower.
- **12 failed the gate:** burj-al-arab, cayan, oriental-pearl, skytree, kenyatta, berlin-cathedral, salt-cathedral,
  st-pauls-melbourne, kunsthaus-graz, soumaya, louvre-abu-dhabi, jefferson-memorial.

| building | v2 feature | verdict |
|---|---|---|
| kingdom-centre | horn `masses` + top `bridge` | good: the void and skybridge read |
| umeda-sky | 2 `masses` + sky-garden `bridges` | good: twin towers joined at the top |
| capital-gate | `lean_deg` 18 | good: an unmistakable lean |
| torre-agbar (Glories) | `ogive` | good: a red and blue bullet |
| mode-gakuen | `ogive` | good: a cocoon |
| tocho | podium + 2 `masses` | good: splits into twin towers |
| federation-tower | 2 `masses` of unequal height | good |
| kuwait-towers | 3 circle `masses` with sphere tiers | good: three needles with blue spheres, on a plaza disc |
| florence-cathedral | `ogive` dome mass + campanile | ok: the dome is lumpy but reads |
| charminar | `openings` n + e + 4 minarets | good |
| india-gate | 1 arch `opening` | good |
| unite-marseille | 8 rect `openings` (pilotis) | good: a slab on legs |
| national-congress-brazil | 2 slab `masses` + `bridge` + dome / bowl | ok after one fix (the slabs were merged) |
| grande-arche | rect `opening` | ok: the outline is already U-shaped |
| swfc | tapered body + 2 `masses` + top `bridge` | so-so: the bottle-opener hole is too small to see at 492 m; kept |
| atomium | 5 circle `masses` (spheres on stalks) | so-so: lumpy spheres, but reads as a sphere cluster; kept |
| toronto-city-hall | 2 tower `masses` + saucer dome | ok: the towers are not curved |
| altes-museum / lincoln-memorial / doges-palace | colonnade `openings` | partly: the piers show on one side only |
| elbphilharmonie | `shell` wave roof on a block | partly: the wave roof shows, the brick base is thin |
| oslo-opera | `shell` count 1 (ramp) | ok: the sloping roof reads |
| shwedagon | terraces + `ogive` stupa | good |
| st-marks / dome-of-rock / berlin-cathedral | domes on towers or roof | good (berlin later failed the gate at IoU 0.845) |
| salisbury / ulm / westminster / chartres / st-stephens | towers and spires | good |
| milan-cathedral | pinnacles (thicker after a fix) | ok |
| sheikh-zayed / christ-saviour / neuschwanstein | domes and minarets on large sites | partly: the features are small on a big outline |
| tokyo-tower | openings under a tapered lattice | **dropped**: a needle on a tiny base, aspect error +114% |
| azadi, masp, gateway-arch, petra-treasury | openings on odd outlines | **dropped**: messy or illegible |
| esplanade, dancing-house | 2 masses | **dropped**: they merge into a heap or blob |
| disney-hall, heydar-aliyev, oculus | `shell` roofs | **dropped**: grey heaps (the known shell limit) |

### v2 augmentation

There were two gallery passes: `aug-gallery.png` is the second. The first pass found two bad recipes:
- A squat `ogive` on a 10 m real height was a heap labelled "bullet-shaped tower".
- A wide `lean` tower barely showed its lean.

Both were fixed in the sampler, and the gate re-ran:
- `ogive` towers are now at least 1.5x the plot's short side tall.
- Leaning towers are at least 3x the short side tall.
- `quad` needs a plot at least 40 m across.

Second pass, 12 rows:
- **The feature reads on 10 of 12:** colonnade piers, two leaning towers, three slabs with a roof deck, the twist, a
  pointed egg / ogive, four legs from diagonal arches, four corner towers with spires, and twin towers with a
  skybridge. The 4.4 degree lean is subtle.
- **The arched gateway reads weakly:** the passages show as slits.
- **`shell` still renders as a sloping heap at 600 pieces.** It was kept, so `shell` has training rows, but it is
  the weakest feature. Do not judge a student by it.

## Gate (tools/gate.py, tools/finalize.py)

These rules are as in v4:
- **pass:** valid, non-empty, shape IoU >= 0.85, and |aspect error| <= 20%.
- **pass_relative:** for footprints whose plain prism cannot reach 0.85.
- **pass_visual:** for the v4 v2 rewrites.

New in v5:

| verdict | applies to | rule |
|---|---|---|
| pass_visual | new teacher specs with a v2 feature or a courtyard | compiles valid and non-empty (each was rendered and looked at; masses, lean and courtyards legitimately leave part of the outline) |
| pass_v2aug | v2 augmentations | valid, non-empty, shape IoU >= 0.6 and |aspect error| <= 40% |

Other changes:
- **Compile timeout:** `gate.py --timeout 60`. A hanging compile is killed and counted as failed. One v2 augmentation
  (diagonal arches on Nelson's Column's star outline) hung the compiler indefinitely; it is the reason for this fix
  and for the new `model-evaluation --compile-timeout`.
- **Held-out guard:** `finalize.py` asserts that no train row's `building_key` or `footprint_from` is one of these.
  It passed with 0 in train.
  - A v1, v3 or v4 val/test building.
  - One of the 10 held-out landmarks.
  - The same building under a new key: `pantheon-rome` = pantheon, `bank-of-china-hk` = bank-of-china, plus
    `turning-torso` and `jin-mao`. These buildings were not written.

Gate verdicts for train rows:

| source | pass | pass_relative | pass_visual | pass_v2aug | fail (dropped) |
|---|---|---|---|---|---|
| v4 teacher | as v4 | | 24 | | 6 (432-park) |
| v5 new teacher | 1,230 | 24 | 96 | | 72 (12 buildings) |
| augmented_v2 | 652 | 17 | | 381 | 180 |

## Not written

These buildings are logged in `teacher_new.SKIPPED` / `HELD_SAME_BUILDING`:
- **Bad OSM matches or outlines:** two-ifc, kinkaku-ji, wat-arun, angkor-wat, gem, parliament-canberra, habitat-67,
  milano-centrale, blenheim, university-college-toronto.
- **Not expressible:** stonehenge, rom, national-assembly-dhaka, milwaukee-art, african-renaissance, retiro-mitre.
- **Held-out buildings under another key:** pantheon-rome, bank-of-china-hk, turning-torso, jin-mao.

## Rebuild

```
cd docs/milestone3/data/spec-v5/tools
python3 build_v5.py --extra-buildings ../../spec-v4/work/extra-v3-keys.jsonl
python3 gate.py --jobs 3                       # cached in ../work/gate.jsonl (seeded from spec-v4)
uv run --project <repo>/src/model-training python finalize.py
python3 coverage.py ../../spec-v4/train.jsonl ../train.jsonl
python3 tryspec.py KEY --render                # compile + render one teacher spec for review
python3 gallery.py --rows ../train.jsonl --sample-source augmented_v2 --per-feature --n 12 --seed 11 --out ../aug-gallery.png
```

Files:
- `tools/teacher_new.py`: the new specs, keyword phrases, drops and skips.
- `tools/v2aug.py`: the v2 sampler.
- `tools/build_v5.py`, `tools/gate.py`, `tools/finalize.py`: build, gate and write-out.
- `tools/coverage.py`: the feature coverage table.
- `teacher-specs.jsonl`: 324 teacher specs in canonical form: 87 from v4, and 237 new before the gate (225 kept).
- `stats.json`: counts, gate results and tokens.
- `work/gate.jsonl`, `work/failures.json`: gate results and failures.
