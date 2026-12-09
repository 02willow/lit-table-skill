"""G2d — cluster-bootstrap CI for the length coefficient in M1/M2 (G2 main length definition:
per-run median words over quote_ok, non-abstained cells). Also re-prints the cond coefficient so
the run can be checked against g2_j2_length.json (-0.0733 / -0.3309)."""
import json, re
import numpy as np
from scipy import stats
import a9stats as S

cells = {}
for p in [S.HO / "ho_strict_scr.jsonl", S.AD / "ho_strict_scr_v1_inj.jsonl"]:
    for l in open(p, encoding="utf-8"):
        x = json.loads(l)
        cells.setdefault(x["run_id"], []).append(x["value"])
L = {rid: float(np.median([len(str(v).split()) for v in vals if v is not None]))
     for rid, vals in cells.items() if any(v is not None for v in vals)}
J2 = {}
for l in open(S.AD / "ho_j2j3.jsonl", encoding="utf-8"):
    x = json.loads(l)
    j2 = x["J2"]
    if j2 is None:
        m = re.search(r'"J2"\s*:\s*(\d)', x["raw"]); j2 = int(m.group(1)) if m else None
    J2[x["run_id"]] = j2
D = [dict(cond=r["cond"], task=r["task"], med=L[r["run_id"]], J2=J2[r["run_id"]])
     for r in S.per_run_table()
     if r["run_id"] in L and J2.get(r["run_id"]) is not None and r["cond"] in ("B@60", "S2@60")]
y = np.array([m["J2"] for m in D], float)
cond = np.array([1.0 if m["cond"] == "S2@60" else 0.0 for m in D])
lw = np.log([m["med"] for m in D])
tasks = sorted(set(m["task"] for m in D))
by_task = {t: [i for i, m in enumerate(D) if m["task"] == t] for t in tasks}
FE = np.column_stack([[1.0 if m["task"] == t else 0.0 for m in D] for t in tasks[1:]])

def fit(X, label):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    rng = np.random.default_rng(S.SEED); bs = []
    for _ in range(S.NB):
        pick = rng.integers(0, len(tasks), len(tasks))
        ii = [i for k in pick for i in by_task[tasks[k]]]
        bs.append(np.linalg.lstsq(X[ii], y[ii], rcond=None)[0])
    bs = np.array(bs)
    out = {"model": label, "n_runs": len(D)}
    for k, nm in enumerate(["const", "cond_S2vsB", "log_med_words"][:X.shape[1]]):
        out[nm] = {"coef": float(b[k]),
                   "ci95": [float(np.quantile(bs[:, k], .025)), float(np.quantile(bs[:, k], .975))],
                   "p": float(2 * min((bs[:, k] >= 0).mean(), (bs[:, k] <= 0).mean()))}
    return out

res = {"M1": fit(np.column_stack([np.ones(len(D)), cond, lw]), "M1 cond + log(words)"),
       "M2": fit(np.column_stack([np.ones(len(D)), cond, lw, FE]), "M2 cond + log(words) + task FE")}
S.dump(res, "g2d_length_coef_ci.json")
print(json.dumps(res, ensure_ascii=False, indent=1))
