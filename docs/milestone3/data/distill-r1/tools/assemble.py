import json, re, sys, glob, statistics as st
from pathlib import Path
from collections import Counter
KD = Path(__file__).parent
sys.path.insert(0, str(KD))
import gate
from prompts import prompts, SP
OUT = gate.WT / 'docs/milestone3/data/distill-r1'
(OUT / 'programs').mkdir(parents=True, exist_ok=True)
SKIPPED = {
    'guggenheim-bilbao': 'OSM height_m 10.5 m is the low wing, the titanium galleries reach ~50 m; a faithful program fails the aspect gate against this spec',
    'westminster': 'OSM height_m 78 m but Victoria Tower (98.5 m) and Elizabeth Tower (96 m) stand inside the outline (+26% aspect); also 526-point outline with 10 courts',
    'radcliffe-camera': 'OSM height_m 17.5 m is the drum; the dome and lantern reach ~40 m (+130% aspect)',
}
dev = [json.loads(l) for l in open(KD / 'logs/attempts-dev.jsonl')]
att = Counter(r['key'] for r in dev)
first = {}
for r in dev: first.setdefault(r['key'], r['pass'])
progs = sorted(glob.glob(str(KD / 'progs/*.js')))
# final verification of the exact files that go into the set
final = {}
from concurrent.futures import ThreadPoolExecutor
def one(p):
    p = Path(p); r = gate.gate(p, p.stem, run_id='verify'); r['pass'] = gate.passes(r); return r
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(one, progs): final[r['key']] = r
rows, man = [], []
for p in progs:
    key = Path(p).stem; src = open(p).read(); r = final[key]
    name = re.search(r'name: "([^"]+)"', src).group(1); city = re.search(r'city: "([^"]+)"', src).group(1)
    status = 'kept' if r['pass'] else 'rejected'
    man.append(dict(key=key, source='teacher', kind='teacher', status=status, attempts=att[key], first_try_pass=first.get(key),
                    valid=r['valid'], score=r['score'], pieces=r['pieces'], dropped_frac=r['dropped_frac'], shape_iou=r['shape_iou'],
                    aspect_err=r['aspect_err'], height_err=r['height_err'], meters_per_stud=r.get('mps'), errors=r['errors'], split='train'))
    if not r['pass']: continue
    (OUT / 'programs' / f'{key}.js').write_text(src)
    for i, pr in enumerate(prompts(key, src, name, city)):
        rows.append(dict(id=f'distill-{key}#p{i}', prompt=pr, completion=src,
                         meta=dict(source='teacher', teacher='claude (agent)', building_key=key, engine='massing', valid=r['valid'],
                                   score=r['score'], pieces=r['pieces'], dropped_frac=r['dropped_frac'], shape_iou=r['shape_iou'],
                                   aspect_err=r['aspect_err'], attempts=att[key], kind='teacher', split_reason='train')))
for k, why in SKIPPED.items():
    man.append(dict(key=k, source='teacher', kind='teacher', status='skipped_spec', reason=why, attempts=0, split=None))
# corrections (DAgger) appended by corrections.py if the student file exists
corr = KD / 'corrections.jsonl'
if corr.exists():
    for l in open(corr):
        c = json.loads(l); rows.append(c['row']); man.append(c['manifest'])
with open(OUT / 'train.jsonl', 'w') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open(OUT / 'manifest.jsonl', 'w') as f:
    for m in man: f.write(json.dumps(m, ensure_ascii=False) + '\n')
kept = [m for m in man if m['kind'] == 'teacher' and m['status'] == 'kept']
def s(v): return dict(mean=round(st.mean(v), 3), median=round(st.median(v), 3), min=round(min(v), 3), max=round(max(v), 3))
plen = [len(r['prompt']) / 4 for r in rows]; clen = [len(r['completion']) / 4 for r in rows]
stats = dict(
    version='distill-r1', teacher='claude (agent)', compiler_target=600,
    gate=dict(valid=True, min_score=85, max_dropped_frac=0.05, min_shape_iou=0.6, max_abs_aspect_err_pct=25),
    buildings=dict(in_specs=88, held_out_excluded=['brandenburg (= brandenburg-gate)', 'chrysler', 'flatiron', 'gherkin', 'hagia-sophia', 'pisa', 'taj-mahal', 'transamerica', 'washington', 'willis'], no_footprint_or_height=8, eligible=70, skipped_spec_error=len(SKIPPED),
                   written=len(progs), kept=len(kept), first_try_pass=sum(1 for m in kept if m['first_try_pass']),
                   attempts_total=sum(m['attempts'] for m in man if m['kind'] == 'teacher')),
    examples=dict(total=len(rows), teacher=sum(1 for r in rows if r['meta']['kind'] == 'teacher'),
                  correction=sum(1 for r in rows if r['meta']['kind'] == 'correction')),
    kept_metrics=dict(score=s([m['score'] for m in kept]), pieces=s([m['pieces'] for m in kept]), shape_iou=s([m['shape_iou'] for m in kept]),
                      abs_aspect_err_pct=s([abs(m['aspect_err']) for m in kept]), dropped_frac=s([m['dropped_frac'] for m in kept])),
    approx_tokens=dict(prompt=s(plen), completion=s(clen), total=s([a + b for a, b in zip(plen, clen)])),
)
json.dump(stats, open(OUT / 'stats.json', 'w'), indent=2)
print(json.dumps(stats, indent=1))
print('not passing in final verify:', [k for k, r in final.items() if not r['pass']])
