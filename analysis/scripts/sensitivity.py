"""Exploratory (NOT pre-registered) sensitivity: re-run key paired comparisons
excluding (a) H29 (ambiguous 'WSI' abbreviation) and (b) H07/H17/H21/H27 (request lacks 3-6 column limit).
Same method as analyze.py: task means, paired bootstrap over tasks (10k, seed 20261126), two-sided Wilcoxon."""
import csv, json, numpy as np
from scipy import stats
rows = list(csv.DictReader(open("analysis/tables/per_task.csv")))
runs = list(csv.DictReader(open("analysis/tables/per_run.csv")))
def vec(key, cond, keep):
    return np.array([float(r[f"{key}|{cond}"]) for r in rows if r["task"] in keep])
def boot(d, f=np.mean):
    rng = np.random.default_rng(20261126); n = len(d)
    bs = [f(d[rng.integers(0, n, n)]) for _ in range(10000)]
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def paired(key, a, b, keep, log=False):
    x, y = vec(key, a, keep), vec(key, b, keep)
    d = np.log(y) - np.log(x) if log else y - x
    p = float(stats.wilcoxon(d).pvalue) if np.any(d != 0) else 1.0
    if log: return {"geo_ratio": float(np.exp(d.mean())), "ci95": [float(np.exp(v)) for v in boot(d)], "p": p, "n": len(d)}
    return {"mean_diff": float(d.mean()), "ci95": boot(d), "p": p, "n_nonzero": int((d != 0).sum()), "n": len(d)}
def valid_rate(cond, keep):
    v = {}
    for r in runs:
        if r["cond"] == cond and r["task"] in keep: v.setdefault(r["task"], []).append(float(r["valid"]))
    return float(np.mean([np.mean(x) for x in v.values()]))
ALL = {r["task"] for r in rows}
sets = {"all30": ALL, "drop_H29": ALL - {"H29"}, "drop_nocolcap4": ALL - {"H07", "H17", "H21", "H27"},
        "drop_H29_and_nocolcap4": ALL - {"H29", "H07", "H17", "H21", "H27"}}
out = {}
for name, keep in sets.items():
    o = {"n_tasks": len(keep)}
    o["C1_dUCR_S2-B@60"] = paired("UCR", "B@60", "S2@60", keep)
    o["C6_dsSCR_S2-B@60"] = paired("sSCR", "B@60", "S2@60", keep)
    o["E1_turns_ratio"] = paired("turns", "B@60", "S2@60", keep, log=True)
    o["E1_cost_ratio"] = paired("cost", "B@60", "S2@60", keep, log=True)
    o["delivery_diff_S2-B@60"] = paired("delivered", "B@60", "S2@60", keep)
    o["C2_dUCR_S2-S1@60"] = paired("UCR", "S1@60", "S2@60", keep)
    b30, s30 = vec("delivered", "B@30", keep), vec("delivered", "S2@30", keep)
    bo, so = int(((s30 == 1) & (b30 == 0)).sum()), int(((s30 == 0) & (b30 == 1)).sum())
    o["E2_T30"] = {"B": float(b30.mean()), "S2": float(s30.mean()), "discordant_S2only:Bonly": [bo, so],
                   "exact_mcnemar_p": float(stats.binomtest(bo, bo + so, 0.5).pvalue) if bo + so else 1.0}
    o["valid_rate"] = {c: valid_rate(c, keep) for c in ["B@60", "S2@60"]}
    out[name] = o
json.dump(out, open("analysis/sensitivity.json", "w"), indent=1)
for k, o in out.items():
    print(k, o["n_tasks"], "dUCR %.3f %s p=%.2g" % (o["C1_dUCR_S2-B@60"]["mean_diff"], np.round(o["C1_dUCR_S2-B@60"]["ci95"], 3), o["C1_dUCR_S2-B@60"]["p"]),
          "| dsSCR %.3f p=%.2g" % (o["C6_dsSCR_S2-B@60"]["mean_diff"], o["C6_dsSCR_S2-B@60"]["p"]),
          "| turns %.3f cost %.3f" % (o["E1_turns_ratio"]["geo_ratio"], o["E1_cost_ratio"]["geo_ratio"]),
          "| E2 %.3f->%.3f %s p=%.3g" % (o["E2_T30"]["B"], o["E2_T30"]["S2"], o["E2_T30"]["discordant_S2only:Bonly"], o["E2_T30"]["exact_mcnemar_p"]),
          "| valid B %.3f S2 %.3f" % (o["valid_rate"]["B@60"], o["valid_rate"]["S2@60"]),
          "| C2 %.3f p=%.2g" % (o["C2_dUCR_S2-S1@60"]["mean_diff"], o["C2_dUCR_S2-S1@60"]["p"]))
