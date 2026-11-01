import sys, json
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from trainer.render import render_model, ldraw_colors
KD = Path(sys.argv[1]); G = Path(sys.argv[2]); keys = sys.argv[3].split(',')
man = {json.loads(l)['key']: json.loads(l) for l in open(G.parent / 'manifest.jsonl')}
cols = ldraw_colors()
fig, axs = plt.subplots(2, 4, figsize=(20, 11))
for ax, k in zip(axs.ravel(), keys):
    mj = KD / 'work/outputs/gal' / k / 'model.json'
    render_model(mj, G / f'{k}.png', colors=cols)
    render_model(mj, None, ax=ax, colors=cols)
    m = man[k]; name = json.loads(mj.read_text()).get('name', k)
    ax.set_title(f"{name}\nscore {m['score']}, {m['pieces']} pcs, shape IoU {m['shape_iou']}, aspect {m['aspect_err']:+.1f}%", fontsize=10)
    ax.axis('off')
fig.suptitle('distill-r1: teacher programs on OSM footprints (compiled at --target 600)', fontsize=14)
fig.tight_layout(); fig.savefig(G / 'gallery.png', dpi=80)
print('ok')
