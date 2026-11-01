# Buildings benchmark: coverage

The 50 `benchmark=1` rows of `src/data-collector/seeds/buildings.csv`, fetched live from the Wikipedia REST API
and overpass-api.de on 2026-11-01 (sequential, Overpass 1 request / 2 s; ~35 s per building, server-bound).
48 records come from snapshot `20261101-buildings-benchmark` (50 requested, 0 failed); `patneff` and `big-ben`
from `20261101-buildings-fix` (Pat Neff Hall's hand-entered coordinates were 800 m off; Elizabeth Tower replaced
Christ the Redeemer in the benchmark, which has no building outline in OSM). Each record names its `snapshot`.
Raw responses and manifests (sha256 per file) are under `data/raw/<snapshot>/buildings/` (git-ignored).

| | count |
|---|---|
| records | 50 |
| with footprint | 50 |
| with height | 44 |
| with both | 44 |

Height source: `none` 6, `osm_building_part` 18, `osm_height` 21, `osm_levels` 4, `wikipedia_infobox` 1.
OSM outline matched by: `wikidata` 49, `name` 1.

No height (no OSM `height`/levels and no height in the infobox): `patneff`, `robie`, `colosseum`, `harvard-stadium`, `widener`, `nassau-hall`.
Heights from `osm_levels` are estimates (levels x 3.5 m).

| key | type | height m (source) | levels | footprint m2 | size m (x by z) | orientation deg | OSM |
|---|---|---|---|---|---|---|---|
| cctv | tower | 245.0 (osm_height) | - | 24265 | 158 x 168 | 0.0 | relation/7820447 (wikidata) |
| citic | tower | 528.0 (osm_height) | 108 | 6165 | 81 x 77 | 89.8 | way/599547918 (wikidata) |
| willis | tower | 527.0 (osm_building_part) | 108 | 10527 | 94 x 121 | 179.4 | way/380868216 (wikidata) |
| esb | tower | 443.2 (osm_height) | 102 | 7693 | 142 x 115 | 119.1 | way/34633854 (wikidata) |
| burj | tower | 828.0 (osm_building_part) | 163 | 7610 | 158 x 148 | 3.4 | way/446646206 (wikidata) |
| petronas | tower | 452.0 (osm_building_part) | 83 | 6119 | 146 x 138 | 49.4 | way/279944536 (wikidata) |
| shanghai | tower | 632.0 (osm_height) | 128 | 6535 | 103 x 96 | 88.8 | way/165792123 (wikidata) |
| taipei | tower | 508.0 (osm_height) | 101 | 15500 | 139 x 148 | 142.2 | way/1159328965 (wikidata) |
| washington | monument | 169.3 (osm_height) | - | 290 | 17 x 17 | 145.1 | way/766761337 (wikidata) |
| giza | monument | 138.8 (osm_height) | 40 | 51521 | 225 x 232 | 4.6 | way/4420397 (wikidata) |
| arc | monument | 50.0 (osm_height) | 13 | 1385 | 46 x 57 | 24.9 | way/226413508 (wikidata) |
| patneff | campus | - (-) | - | 1089 | 55 x 55 | 45.2 | way/30655426 (name) |
| chrysler | tower | 319.0 (osm_building_part) | - | 3639 | 86 x 80 | 58.4 | way/42500770 (wikidata) |
| one-wtc | tower | 541.0 (osm_building_part) | 94 | 4241 | 88 x 88 | 117.0 | way/713565776 (wikidata) |
| shard | tower | 310.0 (osm_height) | 95 | 3715 | 74 x 94 | 150.6 | way/31110737 (wikidata) |
| cn-tower | tower | 553.0 (osm_height) | 147 | 1786 | 52 x 51 | 72.3 | way/32742038 (wikidata) |
| notre-dame | church | 96.0 (osm_building_part) | - | 6862 | 133 x 114 | 120.4 | way/201611261 (wikidata) |
| sagrada | church | 185.0 (osm_building_part) | - | 6102 | 119 x 103 | 120.2 | relation/9194723 (wikidata) |
| st-peters | church | 136.5 (osm_height) | 5 | 22154 | 217 x 157 | 91.4 | way/244159210 (wikidata) |
| hagia-sophia | church | 72.0 (osm_building_part) | - | 11676 | 154 x 149 | 105.8 | way/109862851 (wikidata) |
| cologne | church | 157.4 (osm_height) | - | 7941 | 146 x 87 | 88.8 | way/4532022 (wikidata) |
| taj-mahal | monument | 68.0 (osm_building_part) | - | 9577 | 105 x 105 | 0.1 | way/375257537 (wikidata) |
| guggenheim-bilbao | museum | 10.5 (osm_levels) | 3 | 12437 | 219 x 146 | 83.2 | way/118499485 (wikidata) |
| guggenheim-ny | museum | 41.6 (osm_building_part) | 6 | 2028 | 55 x 70 | 25.3 | way/170149134 (wikidata) |
| pompidou | museum | 42.0 (osm_height) | - | 10286 | 114 x 177 | 19.6 | way/55503397 (wikidata) |
| sydney-opera | civic | 65.0 (wikipedia_infobox:height) | 5 | 15892 | 135 x 181 | 11.1 | relation/9596872 (wikidata) |
| fallingwater | house | 14.0 (osm_levels) | 4 | 414 | 34 x 28 | 64.9 | way/354728127 (wikidata) |
| villa-savoye | house | 10.5 (osm_levels) | 3 | 399 | 28 x 28 | 145.0 | way/38327851 (wikidata) |
| robie | house | - (-) | - | 450 | 41 x 16 | 77.9 | way/125667497 (wikidata) |
| colosseum | stadium | - (-) | - | 19268 | 178 x 145 | 109.1 | relation/1834818 (wikidata) |
| birds-nest | stadium | 68.5 (osm_building_part) | - | 80032 | 303 x 331 | 178.4 | way/152301551 (wikidata) |
| harvard-stadium | stadium | - (-) | - | 21957 | 188 x 201 | 35.2 | way/228770377 (wikidata) |
| us-capitol | civic | 87.6 (osm_height) | 3 | 16306 | 108 x 229 | 0.1 | way/66418809 (wikidata) |
| westminster | civic | 78.0 (osm_building_part) | 4 | 16107 | 126 x 279 | 9.7 | relation/1567699 (wikidata) |
| reichstag | civic | 48.0 (osm_height) | - | 11297 | 104 x 138 | 0.4 | relation/2201742 (wikidata) |
| grand-central | station | 45.8 (osm_height) | - | 12368 | 154 x 148 | 118.5 | way/265947358 (wikidata) |
| st-pancras | station | 30.5 (osm_height) | - | 45346 | 275 x 444 | 156.6 | way/4256246 (wikidata) |
| radcliffe-camera | campus | 17.5 (osm_levels) | 5 | 796 | 32 x 34 | 159.6 | way/4884600 (wikidata) |
| kings-chapel | church | 46.0 (osm_building_part) | - | 2106 | 100 x 31 | 83.8 | way/164848633 (wikidata) |
| memorial-hall | campus | 59.4 (osm_building_part) | - | 3172 | 96 x 63 | 109.1 | way/29530473 (wikidata) |
| widener | campus | - (-) | - | 5026 | 80 x 90 | 12.5 | way/29725638 (wikidata) |
| stata | campus | 43.1 (osm_height) | 9 | 9821 | 135 x 131 | 69.3 | way/27078002 (wikidata) |
| sather | campus | 93.6 (osm_height) | - | 108 | 13 x 13 | 74.7 | way/24024507 (wikidata) |
| nassau-hall | campus | - (-) | - | 1330 | 62 x 45 | 69.1 | way/27341267 (wikidata) |
| cathedral-of-learning | campus | 163.0 (osm_building_part) | 42 | 5252 | 112 x 114 | 159.6 | way/30678664 (wikidata) |
| parthenon | monument | 20.0 (osm_building_part) | - | 2454 | 78 x 49 | 77.0 | way/910010406 (wikidata) |
| big-ben | tower | 96.0 (osm_height) | - | 179 | 15 x 15 | 78.4 | way/123557148 (wikidata) |
| pisa | tower | 56.0 (osm_height) | - | 209 | 17 x 17 | 110.9 | relation/12982355 (wikidata) |
| brasilia-cathedral | church | 33.0 (osm_building_part) | - | 2630 | 58 x 58 | 118.9 | way/66379902 (wikidata) |
| hassan-ii | church | 210.0 (osm_building_part) | - | 28309 | 270 x 182 | 85.4 | relation/12679400 (wikidata) |

## Beyond the benchmark: first 40 non-benchmark rows (`--subset rest --limit 40`)

Snapshot `20261101-buildings-rest40`, also live on 2026-11-01: requested 40, **38 records**, 2 failed; 37 with footprint, 37 with height, 36 with both. Committed as `buildings-rest40.jsonl` (same schema).
Height source: `none` 1, `osm_building_part` 18, `osm_height` 18, `wikipedia_infobox` 1. OSM match: `wikidata` 34, `wikipedia` 1, `name` 2, `none` 1.

Failures (seed rows fixed afterwards, not re-fetched): `turning-torso`: ValueError: no coordinates (Wikipedia found for 'Turning Torso'; add lat/lon to the list); `aqua-chicago`: ValueError: wiki_title 'Aqua (skyscraper)' is a disambiguation page.
The remaining 364 rows were not run (about 3.5 hours at the public Overpass server's current ~35 s per query):
`data-collector scrape --sources buildings --subset rest`.
