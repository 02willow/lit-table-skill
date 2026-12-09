"""G2c — J2-length sensitivity: length built on quote_ok cells *plus* abstained cells.

G2 main variant uses only cells whose quote passed quote_ok (the cells J1 actually saw).
Abstained cells ("Not reported", 1-2 words) are excluded there. They are few (10-51 per
condition) but could pull the per-run median down for conditions that abstain more.
This script rebuilds the per-run median length including abstained cells and repeats the
two key numbers: pooled correlation with J2, and the M1/M2 condition coefficient.
"""
import json, re
import numpy as np
from scipy import stats
import a9stats as S

TAG = {"ho_bare_t60": "B@60", "ho_skill_v2_t60": "S2@60", "ho_skill_v1_t60": "S1@60", "ho_inject_t60": "INJ@60"}

cells = {}
for p in [S.HO / "ho_strict_scr.jsonl", S.AD / "ho_strict_scr_v1_inj.jsonl", S.AD / "ho_abstention_check.jsonl"]:
    for l in open(p, encoding="utf-8"):
        x = json.loads(l)
        cells.setdefault(x["run_id"], []).append(x["value"])

L = {}
for rid, vals in cells.items():
    w = [len(str(v).split()) for v in vals if v is not None]
    if w:
        L[rid] = float(np.median(w))

J2 = {}
for l in open(S.AD / "ho_j2j3.jsonl", encoding="utf-8"):
    x = json.loads(l)
    j2 = x["J2"]
    if j2 is None:
        m = re.search(r'"J2"\s*:\s*(\d)', x["raw"])
        j2 = int(m.group(1)) if m else None
    J2[x["run_id"]] = j2

D = []
for r in S.per_run_table():
    rid = r["run_id"]
    if rid in L and J2.get(rid) is not None and r["cond"] in ("B@60", "S2@60"):
        D.append(dict(cond=r["cond"], task=r["task"], med=L[rid], J2=J2[rid]))

x = np.array([m["med"] for m in D]); y = np.array([m["J2"] for m in D], float)
cond = np.array([1.0 if m["cond"] == "S2@60" else 0.0 for m in D])
lw = np.log(x); w = x
tasks = sorted(set(m["task"] for m in D))
by_task = {t: [i for i, m in enumerate(D) if m["task"] == t] for t in tasks}

def fit(X, y, label):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    rng = np.random.default_rng(S.SEED); bs = []
    for _ in range(S.NB):
        pick = rng.integers(0, len(tasks), len(tasks))
        ii = [i for k in pick for i in by_task[tasks[k]]]
        bs.append(np.linalg.lstsq(X[ii], y[ii], rcond=None)[0][1])
    bs = np.array(bs)
    return {"model": label, "cond_coef": float(b[1]),
            "cluster_boot_ci95_cond": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
            "boot_p_two_sided": float(2 * min((bs >= 0).mean(), (bs <= 0).mean()))}

FE = np.column_stack([[1.0 if m["task"] == t else 0.0 for m in D] for t in tasks[1:]])
res = {
    "variant": "length = per-run median words over ALL judged cells incl. abstained",
    "n_runs": len(D),
    "cond_med_words": {c: {"mean": float(np.mean([m["med"] for m in D if m["cond"] == c])),
                           "median": float(np.median([m["med"] for m in D if m["cond"] == c]))}
                       for c in ("B@60", "S2@60")},
    "corr": {"pearson_r": float(stats.pearsonr(x, y)[0]), "pearson_p": float(stats.pearsonr(x, y)[1]),
             "spearman_rho": float(stats.spearmanr(x, y)[0])},
    "M0": fit(np.column_stack([np.ones(len(D)), cond]), y, "M0 cond only"),
    "M1": fit(np.column_stack([np.ones(len(D)), cond, lw]), y, "M1 cond + log(words)"),
    "M2": fit(np.column_stack([np.ones(len(D)), cond, lw, FE]), y, "M2 cond + log(words) + task FE"),
}
S.dump(res, "g2c_length_sensitivity.json")
print(json.dumps(res, ensure_ascii=False, indent=1))
