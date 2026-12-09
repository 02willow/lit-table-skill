# -*- coding: utf-8 -*-
"""C4 (Codex second harness) analysis. Deterministic; inputs are the raw batch files only."""
import json, itertools
import numpy as np
from scipy import stats

BASE = "/mnt/project/a9_skill/runs/codex/cx_ho"
SEED, NB = 20261126, 10000
rows = [json.loads(l) for l in open(f"{BASE}/scores.jsonl") if l.strip()]
summ = json.load(open(f"{BASE}/summary.json"))
SROWS = {r["run"]: r for r in summ["rows"]}
CONDS = ["cx_bare", "cx_skill_v2"]
TASKS = sorted({r["task_id"] for r in rows})
assert len(TASKS) == 30

# per task single value
D = {c: {} for c in CONDS}
for r in rows:
    D[r["condition"]][r["task_id"]] = r

def vec(cond, key, tasks=None):
    tasks = tasks or TASKS
    return np.array([D[cond][t][key] for t in tasks], float)

def boot_ci_paired(diffs):
    n = len(diffs); rng = np.random.default_rng(SEED)
    I = rng.integers(0, n, size=(NB, n))
    bs = np.array([diffs[i].mean() for i in I])
    return float(np.quantile(bs, .025)), float(np.quantile(bs, .975))

def wilcoxon(diffs):
    nz = diffs[diffs != 0]
    if len(nz) == 0: return float("nan"), 0
    try: p = stats.wilcoxon(nz, alternative="two-sided").pvalue
    except Exception: p = float("nan")
    return float(p), int(len(nz))

def geo_ratio(a, b):
    """geometric mean ratio a/b with task-cluster bootstrap CI"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    lr = np.log(np.maximum(a, 1e-12) / np.maximum(b, 1e-12))
    n = len(lr); rng = np.random.default_rng(SEED)
    I = rng.integers(0, n, size=(NB, n))
    bs = np.array([np.exp(lr[i].mean()) for i in I])
    return float(np.exp(lr.mean())), float(np.quantile(bs, .025)), float(np.quantile(bs, .975))

def block(tasks=None, label=""):
    tasks = tasks or TASKS
    out = {"label": label, "n_tasks": len(tasks)}
    for key in ["UCR", "MER", "UCR_v1", "abstention_rate", "delivered", "valid", "num_turns", "quotes"]:
        b, s = vec("cx_bare", key, tasks), vec("cx_skill_v2", key, tasks)
        d = s - b
        lo, hi = boot_ci_paired(d)
        p, nnz = wilcoxon(d)
        out[key] = {"bare_mean": float(b.mean()), "s2_mean": float(s.mean()),
                    "diff": float(d.mean()), "ci95": [lo, hi], "p_wilcoxon": p, "n_nonzero": nnz,
                    "n_neg": int((d < 0).sum()), "n_zero": int((d == 0).sum()), "n_pos": int((d > 0).sum())}
    return out

res = {"meta": {"seed": SEED, "n_boot": NB, "exp_id": open(f"{BASE}/exp_id.txt").read().strip(),
                "n_runs": len(rows), "unit": "task (30), 1 rep/task -> task mean == run value"}}

# ---- main
res["main"] = block(label="all 30 tasks")
# per-task deltas
res["per_task_delta_UCR"] = {t: {"bare": D["cx_bare"][t]["UCR"], "s2": D["cx_skill_v2"][t]["UCR"],
                                 "diff": D["cx_skill_v2"][t]["UCR"] - D["cx_bare"][t]["UCR"]} for t in TASKS}

# ---- delivered-only (paired on tasks where BOTH delivered)
common = [t for t in TASKS if D["cx_bare"][t]["delivered"] == 1 and D["cx_skill_v2"][t]["delivered"] == 1]
res["delivered_only"] = block(common, label=f"both delivered (n={len(common)})")
# separately per condition
res["delivered_only_cond_means"] = {
    c: {"n": int(sum(D[c][t]["delivered"] == 1 for t in TASKS)),
        "UCR": float(np.mean([D[c][t]["UCR"] for t in TASKS if D[c][t]["delivered"] == 1])),
        "MER": float(np.mean([D[c][t]["MER"] for t in TASKS if D[c][t]["delivered"] == 1]))}
    for c in CONDS}

# ---- delivery / valid binary
deliv = np.array([D["cx_skill_v2"][t]["delivered"] - D["cx_bare"][t]["delivered"] for t in TASKS], float)
res["delivery"] = {"bare": float(vec("cx_bare", "delivered").mean()), "s2": float(vec("cx_skill_v2", "delivered").mean()),
                   "diff": float(deliv.mean()), "ci95": boot_ci_paired(deliv),
                   "discordant_s2only": int(((D["cx_skill_v2"][t]["delivered"] == 1) and (D["cx_bare"][t]["delivered"] == 0)) for t in TASKS) if False else int(sum(1 for t in TASKS if D["cx_skill_v2"][t]["delivered"] == 1 and D["cx_bare"][t]["delivered"] == 0)),
                   "discordant_bonly": int(sum(1 for t in TASKS if D["cx_bare"][t]["delivered"] == 1 and D["cx_skill_v2"][t]["delivered"] == 0)),
                   "mcnemar_exact_p": None}
nd = res["delivery"]["discordant_s2only"]; nb_ = res["delivery"]["discordant_bonly"]
res["delivery"]["mcnemar_exact_p"] = float(stats.binomtest(nd, nd + nb_, 0.5).pvalue) if nd + nb_ > 0 else 1.0

# ---- sensitivity sets
sets = {}
sets["drop_H30"] = [t for t in TASKS if t != "H30"]
usage_bad = {"H10"}  # bare H10 + s2 H10 usage_complete=false ; H30 also
sets["drop_usage_incomplete"] = [t for t in TASKS if t not in {"H10", "H30"}]
sets["drop_both"] = sets["drop_usage_incomplete"]
res["sensitivity"] = {k: block(v, label=k + f" (n={len(v)})") for k, v in sets.items()}

# ---- efficiency: full 30 vs usage-complete subset (cost/tokens)
def eff(tasks, label):
    o = {"label": label, "n_tasks": len(tasks)}
    for key in ["turns", "in_hit", "in_miss", "out", "sec"]:
        b = np.array([SROWS[f"cx_ho_b__cx_bare__{t}__r1"][key] for t in tasks], float)
        s = np.array([SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"][key] for t in tasks], float)
        r, lo, hi = geo_ratio(s, b)
        o[key] = {"bare_mean": float(b.mean()), "s2_mean": float(s.mean()), "geo_ratio": r, "ci95": [lo, hi]}
        if key == "in_hit":
            o["in_tokens"] = {"bare_mean": float((b + np.array([SROWS[f"cx_ho_b__cx_bare__{t}__r1"]["in_miss"] for t in tasks], float)).mean()),
                              "s2_mean": float((s + np.array([SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"]["in_miss"] for t in tasks], float)).mean())}
    # total input tokens (hit+miss) ratio
    bh = np.array([SROWS[f"cx_ho_b__cx_bare__{t}__r1"]["in_hit"] + SROWS[f"cx_ho_b__cx_bare__{t}__r1"]["in_miss"] for t in tasks], float)
    sh = np.array([SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"]["in_hit"] + SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"]["in_miss"] for t in tasks], float)
    o["in_total"] = {"bare_mean": float(bh.mean()), "s2_mean": float(sh.mean()),
                     "geo_ratio": geo_ratio(sh, bh)[0], "ci95": list(geo_ratio(sh, bh)[1:])}
    # cost: arithmetic mean + ratio
    cb = np.array([SROWS[f"cx_ho_b__cx_bare__{t}__r1"]["cny"] for t in tasks], float)
    cs = np.array([SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"]["cny"] for t in tasks], float)
    o["cny"] = {"bare_mean": float(cb.mean()), "s2_mean": float(cs.mean()), "bare_total": float(cb.sum()), "s2_total": float(cs.sum()),
                "geo_ratio": geo_ratio(cs, cb)[0], "ci95": list(geo_ratio(cs, cb)[1:]),
                "n_zero_bare": int((cb == 0).sum()), "n_zero_s2": int((cs == 0).sum())}
    # sec mean median
    sb = np.array([SROWS[f"cx_ho_b__cx_bare__{t}__r1"]["sec"] for t in tasks], float)
    ss = np.array([SROWS[f"cx_ho_s2__cx_skill_v2__{t}__r1"]["sec"] for t in tasks], float)
    o["sec"]["bare_median"] = float(np.median(sb)); o["sec"]["s2_median"] = float(np.median(ss))
    return o

res["efficiency_all30"] = eff(TASKS, "all 30")
res["efficiency_usage_complete"] = eff(sets["drop_usage_incomplete"], "usage-complete only (drop H10 x2, H30)")
# H30 excluded only for wall clock
res["efficiency_drop_H30"] = eff(sets["drop_H30"], "drop H30 (clock only relevant)")

# ---- quotes / failure-type raw counts
def qsum(cond, tasks=None):
    tasks = tasks or TASKS
    q = sum(D[cond][t]["quotes"] for t in tasks); qo = sum(D[cond][t]["quotes_ok"] for t in tasks)
    return {"quotes": q, "quotes_ok": qo, "fail_quotes": q - qo, "fail_rate": (q - qo) / q if q else None,
            "runs_with_any_bad_quote": int(sum(1 for t in tasks if D[cond][t]["quotes"] - D[cond][t]["quotes_ok"] > 0))}
res["quotes"] = {c: qsum(c) for c in CONDS}
res["failure_counts"] = {
    c: {"valid0": int(sum(1 for t in TASKS if D[c][t]["valid"] == 0)),
        "no_table": int(sum(1 for t in TASKS if D[c][t]["delivered"] == 0)),
        "MER_gt0": int(sum(1 for t in TASKS if D[c][t]["MER"] > 0)),
        "abst_gt0": int(sum(1 for t in TASKS if D[c][t]["abstention_rate"] > 0)),
        "cap_no_table": int(sum(1 for t in TASKS if D[c][t]["turn_cap_no_table"] == 1)),
        "error_max_turns": int(sum(1 for t in TASKS if SROWS[f"cx_ho_b__cx_bare__{t}__r1" if c == "cx_bare" else f"cx_ho_s2__cx_skill_v2__{t}__r1"]["status"] == "error_max_turns")),
        "valid0_tasks": [t for t in TASKS if D[c][t]["valid"] == 0],
        "abst_gt0_tasks": [t for t in TASKS if D[c][t]["abstention_rate"] > 0]}
    for c in CONDS
}
# valid rate
res["valid_rate"] = {c: float(vec(c, "valid").mean()) for c in CONDS}
vres = vec("cx_skill_v2", "valid") - vec("cx_bare", "valid")
res["valid_rate"]["diff"] = float(vres.mean()); res["valid_rate"]["ci95"] = boot_ci_paired(vres)

# ---- H30 single-run detail
res["H30"] = {k: D["cx_skill_v2"]["H30"][k] for k in ["UCR", "MER", "delivered", "parse", "valid", "num_turns", "abstention_rate"]}
res["H30"]["run_json"] = {k: SROWS["cx_ho_s2__cx_skill_v2__H30__r1"][k] for k in ["status", "turns", "sec", "cny", "in_hit", "in_miss", "out"]}

json.dump(res, open("/mnt/project/a9_skill/analysis/c4_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ["main", "delivered_only", "delivered_only_cond_means", "delivery", "valid_rate"]}, ensure_ascii=False, indent=1))
