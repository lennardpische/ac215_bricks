"""Teacher's critic: compile each program, then score validity + geometry vs the OSM spec."""
import json, sys, subprocess, shutil, csv, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
WT = Path('/private/tmp/claude-501/-Users-gianfrancorandazzo-Library-CloudStorage-OneDrive-Personal-Desktop-Harvard-ConstructAI/cbea107d-0987-474e-8686-2286c8ba990d/scratchpad/m3wt/distill')
sys.path.insert(0, str(WT / 'src/model-evaluation'))
from model_evaluation import geometry
KD = Path(__file__).parent
WORK = KD / 'work'
SPECS = {}
for f in ['buildings.jsonl', 'buildings-rest40.jsonl']:
    for l in open(WT / 'docs/milestone3/data' / f):
        b = json.loads(l); SPECS[b['key']] = b
JS = WT / 'src/compiler/js/run.js'

def gate(prog: Path, spec_key: str, run_id: str = 'distill'):
    key = prog.stem
    rid = f'{run_id}-{key}'
    t0 = time.time()
    p = subprocess.run(['node', str(JS), 'pipeline', '--program', str(prog.resolve()), '--target', '600', '--run-id', rid,
                        '--data-dir', str(WORK)], capture_output=True, text=True, timeout=300)
    out = WORK / 'outputs' / rid
    vf = out / key / 'validation.json'
    r = dict(key=key, spec_key=spec_key, ok=False, valid=False, score=0, pieces=0, dropped_frac=1.0, shape_iou=None,
             aspect_err=None, height_err=None, errors=[], secs=0)
    if p.returncode != 0 or not vf.exists():
        err = (p.stderr or p.stdout or '').strip().splitlines()
        r['errors'] = [next((x for x in err if 'rror' in x), err[-1] if err else 'compiler failed')[:300]]
        shutil.rmtree(out, ignore_errors=True); r['secs'] = round(time.time() - t0, 1); return r
    v = json.loads(vf.read_text())
    model = json.loads((out / key / 'model.json').read_text())
    for row in csv.DictReader((out / 'metrics.csv').open()):
        if row['building'] == key: r['pieces'] = int(row['pieces'])
    dropped = int(model.get('droppedCells') or 0)
    built = sum(int(b.get('w', 0)) * int(b.get('d', 0)) * int(b.get('h', 0)) for b in model.get('bricks', []))
    r.update(ok=True, valid=bool(v['valid']), score=int(v['score']), errors=list(v.get('errors', []))[:3],
             dropped_frac=round(dropped / (dropped + built), 4) if dropped + built else 1.0)
    spec = SPECS[spec_key]
    g = geometry.model_geometry(model)
    sa = geometry.spec_aspect(spec['height_m'], spec['footprint_m'])
    if g['aspect'] and sa: r['aspect_err'] = round((g['aspect'] - sa) / sa * 100, 1)
    si = geometry.shape_iou(g['building_cells'], spec['footprint_m'])
    r['shape_iou'] = None if si['iou'] is None else round(si['iou'], 3)
    if g['height_m']: r['height_err'] = round((g['height_m'] - spec['height_m']) / spec['height_m'] * 100, 1)
    r['mps'] = round(g['meters_per_stud'] or 0, 3)
    shutil.rmtree(out, ignore_errors=True)
    r['secs'] = round(time.time() - t0, 1)
    return r

def passes(r):
    return (r['ok'] and r['valid'] and r['score'] >= 85 and r['dropped_frac'] <= 0.05 and r['shape_iou'] is not None
            and r['shape_iou'] >= 0.6 and r['aspect_err'] is not None and abs(r['aspect_err']) <= 25)

if __name__ == '__main__':
    progs = [Path(a) for a in sys.argv[1:]]
    def one(p):
        sk = p.stem.split('__')[0]
        r = gate(p, sk); r['pass'] = passes(r)
        return r
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(one, progs):
            print(json.dumps(r), flush=True)
            with open(KD / 'logs' / 'attempts.jsonl', 'a') as f: f.write(json.dumps(dict(r, t=time.time())) + '\n')
