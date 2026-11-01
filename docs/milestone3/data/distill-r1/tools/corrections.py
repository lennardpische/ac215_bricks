"""DAgger-style corrections: gate every student program; where it failed or was unfaithful (shape IoU < 0.6),
pair the student's prompt with the teacher's corrected program for that building."""
import json, sys, tempfile
from pathlib import Path
KD = Path(__file__).parent
sys.path.insert(0, str(KD))
import gate
STUDENT = Path(sys.argv[1])
teacher = {p.stem: p.read_text() for p in (KD / 'progs').glob('*.js')}
man_kept = {json.loads(l)['key'] for l in open(gate.WT / 'docs/milestone3/data/distill-r1/manifest.jsonl')
            if json.loads(l).get('status') == 'kept' and json.loads(l)['kind'] == 'teacher'}
out = open(KD / 'corrections.jsonl', 'w'); n = dict(rows=0, gated=0, bad=0, corrected=0, no_teacher=0)
for i, l in enumerate(open(STUDENT)):
    s = json.loads(l); n['rows'] += 1
    meta = s.get('meta') or {}
    key = meta.get('building_key') or str(s.get('id', '')).split('#')[0].replace('distill-', '')
    prog = next((s[k] for k in ('completion_student', 'student', 'output', 'prediction', 'generated', 'completion') if isinstance(s.get(k), str)), None)
    if key not in gate.SPECS or prog is None: continue
    tmp = KD / 'work' / 'student' / f'{key}__s{i}.js'; tmp.parent.mkdir(parents=True, exist_ok=True); tmp.write_text(prog)
    r = gate.gate(tmp, key, run_id='student'); n['gated'] += 1
    bad = not (r['ok'] and r['valid'] and r['score'] >= 85 and r['dropped_frac'] <= 0.05) or (r['shape_iou'] or 0) < 0.6
    if not bad: continue
    n['bad'] += 1
    if key not in teacher or key not in man_kept: n['no_teacher'] += 1; continue
    t = gate.gate(KD / 'progs' / f'{key}.js', key, run_id='corr')
    row = dict(id=f'distill-corr-{key}#s{i}', prompt=s['prompt'], completion=teacher[key],
               meta=dict(source='teacher', teacher='claude (agent)', building_key=key, engine='massing', valid=t['valid'], score=t['score'],
                         pieces=t['pieces'], dropped_frac=t['dropped_frac'], shape_iou=t['shape_iou'], aspect_err=t['aspect_err'],
                         attempts=1, kind='correction', split_reason='train',
                         student=dict(id=s.get('id'), ok=r['ok'], valid=r['valid'], score=r['score'], dropped_frac=r['dropped_frac'],
                                      shape_iou=r['shape_iou'], aspect_err=r['aspect_err'], errors=r['errors'])))
    out.write(json.dumps(dict(row=row, manifest=dict(key=f'{key}#s{i}', source='teacher', kind='correction', status='kept', attempts=1,
                                                     student=row['meta']['student'], shape_iou=t['shape_iou'], split='train'))) + '\n')
    n['corrected'] += 1
print(n)
