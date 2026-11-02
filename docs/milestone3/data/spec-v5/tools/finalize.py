"""Apply the gate to the candidates and write ../{train,val,test,heldout-real}.jsonl, ../gate-summary.json, ../stats.json.

Run with a python that has `transformers` (token counts use the student's tokenizer, Qwen2.5-Coder-0.5B-Instruct).
Gate (gate.py): valid + non-empty + shape IoU >= 0.85 + |aspect err| <= 20%. Footprints whose plain full-footprint
prism (the baseline) cannot reach 0.85 at the compiler's 600-piece resolution use a relative IoU bar instead:
IoU >= baseline IoU - 0.05 (the spec is as faithful to the plan as the footprint allows). Both rates are reported.
"""
import collections
import json
from pathlib import Path

import numpy as np

import gate as G

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
WORK = OUT / "work"
REL_MARGIN = 0.05
PROC_MAX_SHARE = 0.15
V2_KEYS = set(json.load(open(HERE / "teacher_v2.json"))) | {"brandenburg-gate"}
V2AUG_MIN_IOU = 0.6       # v2 augmentations: masses / lean / openings legitimately leave part of the outline empty
V2AUG_MAX_ASPECT = 40
import coverage as COV  # noqa: E402


def main():
    gates = {}
    for l in open(WORK / "gate.jsonl"):
        g = json.loads(l)
        gates[g["ukey"]] = g
    cand = {s: [json.loads(l) for l in open(WORK / f"candidates-{s}.jsonl")] for s in ("baseline", "train", "val", "test")}
    ceiling = {}
    for r in cand["baseline"]:
        g = gates.get(G.ukey(r))
        ceiling[r["meta"]["building_key"]] = g["shape_iou"] if g and g.get("shape_iou") is not None else None

    def verdict(r):
        g = gates.get(G.ukey(r))
        if g is None:
            return "ungated", g
        if g["pass"]:
            return "pass", g
        fk = r["meta"].get("footprint_from") or r["meta"]["building_key"]
        fk = {"brandenburg-gate": "brandenburg"}.get(fk, fk)
        c = ceiling.get(fk)
        if (g.get("ok") and g.get("valid") and g.get("pieces", 0) > 0 and g.get("shape_iou") is not None
                and c is not None and c < 0.85 + REL_MARGIN and g["shape_iou"] >= min(0.85, c - REL_MARGIN)
                and g.get("aspect_err") is not None and abs(g["aspect_err"]) <= 20):
            return "pass_relative", g
        # v2 teacher rewrites were judged on renders (DATASET.md): masses / lean / openings legitimately leave the
        # OSM outline (e.g. three towers + deck on one plot), so they need only to compile valid and non-empty
        if (r["meta"]["source"] == "teacher" and r["meta"]["building_key"] in V2_KEYS
                and g.get("ok") and g.get("valid") and g.get("pieces", 0) > 0):
            return "pass_visual", g
        # spec-v5 new teacher specs with v2 features or a courtyard: each was rendered and judged by eye (DATASET.md)
        if (r["meta"].get("teacher_set") == "v5-new" and g.get("ok") and g.get("valid") and g.get("pieces", 0) > 0
                and COV.features(json.loads(r["completion"])) & {"any_v2", "courtyard"}):
            return "pass_visual", g
        if (r["meta"]["source"] == "augmented_v2" and g.get("ok") and g.get("valid") and g.get("pieces", 0) > 0
                and (g.get("shape_iou") or 0) >= V2AUG_MIN_IOU and g.get("aspect_err") is not None
                and abs(g["aspect_err"]) <= V2AUG_MAX_ASPECT):
            return "pass_v2aug", g
        return "fail", g

    out = {"train": [], "val": [], "test": []}
    summary = collections.defaultdict(collections.Counter)
    failures = []
    for s in ("train", "val", "test"):
        for r in cand[s]:
            v, g = verdict(r)
            src = r["meta"]["source"]
            summary[f"{s}/{src}"][v] += 1
            r["meta"]["gate"] = {"verdict": v, "shape_iou": g and g.get("shape_iou"), "aspect_err": g and g.get("aspect_err"),
                                 "pieces": g and g.get("pieces")}
            keep = v in ("pass", "pass_relative", "pass_visual", "pass_v2aug") or (s != "train" and src == "teacher")
            if v == "fail" and ("#p0" in r["id"] and "r1" not in r["id"] or src != "teacher"):
                failures.append({"id": r["id"], "split": s, "shape_iou": g and g.get("shape_iou"),
                                 "aspect_err": g and g.get("aspect_err"), "errors": g and g.get("errors")})
            if keep:
                out[s].append(r)
    # held-out guard: no v1/v3/v4 val/test/held-out building (or the same building under another key) in train
    import teacher_new as TN
    held = {ALIAS for ALIAS in TN.HELD_SAME_BUILDING} | set(TN.HELD_SAME_BUILDING.values())
    for s_ in ("val", "test"):
        for p_ in [HERE.parents[1] / "train-v1" / f"{s_}.jsonl", OUT.parent / "spec-v4" / f"{s_}.jsonl", OUT.parent / "spec-v3" / f"{s_}.jsonl"]:
            if p_.exists():
                for l in open(p_):
                    m_ = json.loads(l)["meta"]
                    if m_.get("source") != "procedural" and m_.get("building_key"):
                        held.add(m_["building_key"])
    held |= {"brandenburg", "flatiron", "hagia-sophia", "transamerica", "washington", "chrysler", "gherkin", "pisa", "taj-mahal", "willis"}
    for r in out["train"]:
        m_ = r["meta"]
        assert m_["building_key"] not in held and m_.get("footprint_from") not in held, r["id"]
    vt_ids = {r["meta"]["building_key"] for s_ in ("val", "test") for r in out[s_]}
    print("held-out guard ok:", len(held), "held keys, 0 in train; val/test keys", len(vt_ids))
    # procedural share cap in train
    tr = out["train"]
    proc = [r for r in tr if r["meta"]["source"] == "procedural"]
    other = [r for r in tr if r["meta"]["source"] != "procedural"]
    cap = int(PROC_MAX_SHARE / (1 - PROC_MAX_SHARE) * len(other))
    out["train"] = other + proc[:cap]

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-Coder-0.5B-Instruct")
    stats = {"counts": {}, "tokens": {}, "gate": {k: dict(v) for k, v in summary.items()},
             "gate_rule": "valid & pieces>0 & shape_iou>=0.85 & |aspect_err|<=20 (pass); or, on footprints whose "
                          f"plain-prism baseline IoU < {0.85 + REL_MARGIN}, shape_iou >= baseline-{REL_MARGIN} (pass_relative)",
             "baseline_iou": ceiling}
    for s, rows in out.items():
        with open(OUT / f"{s}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        c = collections.Counter(r["meta"]["source"] for r in rows)
        stats["counts"][s] = dict(c, total=len(rows), buildings=len({r["meta"].get("footprint_from") or r["meta"]["building_key"] for r in rows}))
        for src in c:
            pl = [len(tok(r["prompt"])["input_ids"]) for r in rows if r["meta"]["source"] == src]
            cl = [len(tok(r["completion"])["input_ids"]) for r in rows if r["meta"]["source"] == src]
            tl = [a + b for a, b in zip(pl, cl)]
            q = lambda x: {"min": int(np.min(x)), "median": int(np.median(x)), "p95": int(np.percentile(x, 95)), "max": int(np.max(x)), "mean": round(float(np.mean(x)), 1)}
            stats["tokens"][f"{s}/{src}"] = {"prompt": q(pl), "completion": q(cl), "total": q(tl)}
    held = [r for s in ("val", "test") for r in out[s] if r["meta"]["source"] == "teacher"]
    with open(OUT / "heldout-real.jsonl", "w") as f:
        for r in held:
            f.write(json.dumps(r) + "\n")
    stats["counts"]["heldout-real"] = len(held)
    tr = out["train"]
    stats["train_share"] = {k: round(v / len(tr), 3) for k, v in collections.Counter(r["meta"]["source"] for r in tr).items()}
    stats["test_composition"] = collections.Counter(
        (r["meta"]["source"] + ":" + (r["meta"]["building_key"] if r["meta"]["source"] == "teacher" else r["meta"].get("archetype", "")))
        for r in out["test"])
    (OUT / "stats.json").write_text(json.dumps(stats, indent=1))
    (WORK / "failures.json").write_text(json.dumps(failures, indent=1))
    print(json.dumps({"counts": stats["counts"], "share": stats["train_share"], "gate": stats["gate"]}, indent=1))


if __name__ == "__main__":
    main()
