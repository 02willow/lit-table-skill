"""G1 — abstention rates and the UCR_alt sensitivity test.

Question answered: does the skill buy its lower UCR by abstaining more?
UCR excludes abstained cells from the denominator; UCR_alt = UCR*(1-abst) + abst puts them back as
unsupported. UCR_alt is identical to the `UCR_v1` field that eval/scorer/score.py already writes, so it is
cross-checked against scores.jsonl rather than only recomputed.

Run: python3 analysis_extra/g1_abstention.py
"""
import json, math, sys
import numpy as np
import a9stats as S

rows = S.per_run_table()
stats_json = json.load(open(S.ROOT / "analysis/stats.json", encoding="utf-8"))
CONDS = ["B@60", "S1@60", "S2@60", "INJ@60"]

# ---- per-run UCR_v1 from scores.jsonl (ground truth for the cross-check) ----
v1 = {}
n_cells = {}
abst_cells = {}
for cond, tag in S.TAGS.items():
    for rid, sc in S.scores(tag).items():
        v1[rid] = sc["UCR_v1"]
        n_cells[rid] = sc["n_cells"]
        abst_cells[rid] = sc["abstained"]

for r in rows:
    r["UCR_alt"] = r["UCR"] * (1.0 - r["abst"]) + r["abst"]

# ---- 1. reproduce stats.json abstention rates from per_run.csv ----
repro, max_dev = {}, {}
for c in CONDS:
    tm = S.task_means(rows, c, "abst")
    v = [tm[t] for t in sorted(tm)]
    ci, _ = S.boot_ci(v, idx=S.BOOT_IDX)
    n = sum(1 for r in rows if r["cond"] == c)
    k = sum(abst_cells[r["run_id"]] for r in rows if r["cond"] == c)
    cells = sum(n_cells[r["run_id"]] for r in rows if r["cond"] == c)
    st = stats_json["conditions"][c]["abst"]
    repro[c] = {"n_runs": n, "abst_mean": float(np.mean(v)), "ci95": ci, "stats_json_mean": st["mean"],
                "stats_json_ci95": st["ci95"], "dev_mean": abs(float(np.mean(v)) - st["mean"]),
                "dev_ci": [abs(ci[0] - st["ci95"][0]), abs(ci[1] - st["ci95"][1])],
                "abstained_cells": int(k), "expected_cells": int(cells),
                "pooled_rate": k / cells, "pooled_wilson95": S.wilson(k, cells),
                "tasks_with_zero_abst": int(sum(1 for t in v if t == 0))}
    max_dev[c] = repro[c]["dev_mean"]

# ---- 2. formula identity check: UCR_v1 == UCR*(1-abst)+abst ----
dev = [abs(r["UCR_alt"] - v1[r["run_id"]]) for r in rows]
ident = {"n_runs": len(dev), "max_abs_dev": max(dev), "n_exact_within_1e-12": int(sum(d < 1e-12 for d in dev))}

# ---- 3. paired tests: does abstention rise while UCR falls? ----
res = {"abst_by_condition": repro, "identity_check": ident, "tests": {}}
for c in ["S2@60", "S1@60", "INJ@60"]:
    res["tests"][c] = {
        "d_abst": {k: v for k, v in S.paired(rows, c, "B@60", "abst").items() if k != "per_task"},
        "d_UCR": {k: v for k, v in S.paired(rows, c, "B@60", "UCR").items() if k != "per_task"},
        "d_UCR_alt": {k: v for k, v in S.paired(rows, c, "B@60", "UCR_alt").items() if k != "per_task"},
    }
    t = res["tests"][c]
    # how much of the UCR drop could be explained by the extra abstention
    t["abst_share_of_UCR_drop"] = (t["d_abst"]["mean_diff"] / -t["d_UCR"]["mean_diff"]
                                   if t["d_UCR"]["mean_diff"] < 0 else None)

# Holm inside the exploratory family {S2,S1,INJ} x {UCR_alt}
fam = [res["tests"][c]["d_UCR_alt"]["wilcoxon_p"] for c in res["tests"]]
adj = S.holm(fam)
for (c, p_adj) in zip(res["tests"], adj):
    res["tests"][c]["d_UCR_alt"]["holm_p_exploratory_family"] = float(p_adj)

# ---- 4. per-task direction count for the headline contrast ----
s2 = S.task_means(rows, "S2@60", "UCR_alt")
bb = S.task_means(rows, "B@60", "UCR_alt")
res["per_task_direction_UCR_alt"] = {
    "n_tasks": len(s2), "n_lower": int(sum(s2[t] < bb[t] for t in s2)),
    "n_equal": int(sum(s2[t] == bb[t] for t in s2)), "n_higher": int(sum(s2[t] > bb[t] for t in s2))}

# ---- 5. ceiling of the absolute criterion (what a perfect skill could achieve) ----
res["criterion_ceiling"] = {
    "UCR_bare_mean": res["tests"]["S2@60"]["d_UCR"]["mean_b"],
    "UCR_alt_bare_mean": res["tests"]["S2@60"]["d_UCR_alt"]["mean_b"],
    "max_achievable_dUCR_if_skill_perfect": -res["tests"]["S2@60"]["d_UCR"]["mean_b"],
    "max_achievable_dUCR_alt_if_skill_perfect": -res["tests"]["S2@60"]["d_UCR_alt"]["mean_b"]}

path = S.dump(res, "g1_abstention.json")
print(json.dumps({k: res[k] for k in ["abst_by_condition", "identity_check", "per_task_direction_UCR_alt", "criterion_ceiling"]}, indent=1)[:4000])
for c, t in res["tests"].items():
    print(c, "d_abst", round(t["d_abst"]["mean_diff"], 4), t["d_abst"]["ci95"], "p=%.4g" % t["d_abst"]["wilcoxon_p"])
    print("  d_UCR     ", round(t["d_UCR"]["mean_diff"], 4), t["d_UCR"]["ci95"], "p=%.4g" % t["d_UCR"]["wilcoxon_p"])
    print("  d_UCR_alt ", round(t["d_UCR_alt"]["mean_diff"], 4), t["d_UCR_alt"]["ci95"], "p=%.4g" % t["d_UCR_alt"]["wilcoxon_p"],
          "holm=%.4g" % t["d_UCR_alt"]["holm_p_exploratory_family"], "abst_share=%.3f" % t["abst_share_of_UCR_drop"])
print("->", path)