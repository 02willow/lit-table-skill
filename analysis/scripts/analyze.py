"""A9 round-1 (rsi/v1) held-out analysis — Felix. Deterministic; reads only committed files.
Inputs : runs/heldout/<tag>/scores.jsonl, runs/heldout/<tag>/*/*/run.json, runs/heldout/ho_strict_scr.summary.json,
         analysis/data/{ho_strict_scr_v1_inj.summary.json, ho_strict_scr_v1_inj.jsonl, ho_j2j3.jsonl,
         ho_abstention_check.jsonl, trace_probe.jsonl, cost_curve.jsonl}, eval/tasks/index.csv
Output : analysis/stats.json (every number quoted in FINDINGS.md / NARRATIVE_REPORT.md), analysis/tables/*.csv
Method : VALIDATION_PLAN §6 + v1.1 §E. Unit = task (mean over reps first), 30 pairs. Paired bootstrap over tasks,
         10,000 resamples, seed 20261126. Wilcoxon signed-rank (scipy default zero_method='wilcox', zeros dropped; n_nonzero
         reported). Holm within pre-registered families. Exploratory analyses are labelled 'exploratory'.
python analysis/scripts/analyze.py   (from a9_skill/)"""
import json, glob, csv, math, pathlib, collections, re
import numpy as np
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[2]
HO = ROOT / "runs/heldout"; AD = ROOT / "analysis/data"; OUT = ROOT / "analysis"
SEED, NB = 20261126, 10000
TAGS = {"B@60": "ho_bare_t60", "S2@60": "ho_skill_v2_t60", "S1@60": "ho_skill_v1_t60", "INJ@60": "ho_inject_t60",
        "B@30": "ho_bare_t30", "S2@30": "ho_skill_v2_t30", "B@15": "ho_bare_t15", "S2@15": "ho_skill_v2_t15"}
EXP = {k: (HO / v / "exp_id.txt").read_text().strip() for k, v in TAGS.items()}
TASKS = {}
for r in csv.DictReader(open(ROOT / "eval/tasks/index.csv")):
    if r["split"] == "heldout": TASKS[r["task_id"]] = r
TIDS = sorted(TASKS)

# ---------------- per-run records ----------------
strict = json.load(open(HO / "ho_strict_scr.summary.json"))["per_run"]
strict.update(json.load(open(AD / "ho_strict_scr_v1_inj.summary.json"))["per_run"])
j23 = {}
for l in open(AD / "ho_j2j3.jsonl"):
    x = json.loads(l)
    # 10 replies were truncated after J2 (no J3 key); recover J2 by regex, J3 stays missing
    if x["J2"] is None:
        m = re.search(r'"J2"\s*:\s*(\d)', x["raw"]); x["J2"] = int(m.group(1)) if m else None
    j23[x["run_id"]] = x
probe = {}
for l in open(AD / "trace_probe.jsonl"):
    x = json.loads(l); probe[(x["tag"], x["run"])] = x
RUNS = []
for cond, tag in TAGS.items():
    sc = {json.loads(l)["run_id"]: json.loads(l) for l in open(HO / tag / "scores.jsonl")}
    for f in sorted(glob.glob(str(HO / tag / "*/*/run.json"))):
        rj = json.load(open(f)); s = sc[rj["run_id"]]
        r = {"cond": cond, "tag": tag, "run_id": rj["run_id"], "task": rj["task_id"], "rep": rj["rep"],
             "delivered": int(s["delivered"]), "valid": int(s["valid"]), "UCR": s["UCR"], "MER": s["MER"],
             "abst": s["abstention_rate"], "cap_no_table": int(s["turn_cap_no_table"]),
             "turns": rj["num_turns"], "cost": rj["cost_cny"], "in_tok": rj["input_tokens_cache_hit"] + rj["input_tokens_cache_miss"],
             "out_tok": rj["output_tokens"], "sec": rj["wall_clock_s"], "skill": bool(rj["skill_triggered"]),
             "skill_load_tok": rj.get("skill_load_tokens") or 0, "exit": rj["exit_status"], "quotes": s["quotes"], "quotes_ok": s["quotes_ok"],
             "fab_author": s.get("fab_author_rate"), "tte": rj.get("table_turn_exact"), "n_cols": s["C"], "cells": s["cells"],
             "R": s["R"], "missing": s["missing"]}
        if rj["run_id"] in strict:
            p = strict[rj["run_id"]]; r.update(sSCR=p["strict_SCR"], lSCR=p["lenient_SCR"], j1_no=p["no"], j1_yes=p["yes"], j1_partial=p["partial"])
        if rj["run_id"] in j23: r.update(J2=j23[rj["run_id"]]["J2"], J3=j23[rj["run_id"]]["J3"])
        pr = probe.get((tag, rj["condition"] + "/" + rj["task_id"] + "_r" + str(rj["rep"])))
        if pr: r.update(selfcheck=pr["selfcheck_msgs"], bash=pr["bash"], read_papers=pr["read_papers"], tool_calls=pr["n_tools"])
        RUNS.append(r)
assert len(RUNS) == 420, len(RUNS)

def task_means(cond, key, only=None):
    """{task: mean over reps}; only = filter on runs (e.g. delivered); tasks with no eligible run are absent."""
    d = collections.defaultdict(list)
    for r in RUNS:
        if r["cond"] == cond and key in r and r[key] is not None and (only is None or only(r)): d[r["task"]].append(r[key])
    return {t: float(np.mean(v)) for t, v in d.items()}

BOOT_IDX = np.random.default_rng(SEED).integers(0, 30, size=(NB, 30))

def boot_ci(vals, alpha=0.05, stat=np.mean, idx=None):
    v = np.asarray(vals, float); n = len(v)
    I = idx if (idx is not None and n == 30) else np.random.default_rng(SEED).integers(0, n, size=(NB, n))
    bs = np.array([stat(v[i]) for i in I])
    return [float(np.quantile(bs, alpha / 2)), float(np.quantile(bs, 1 - alpha / 2))], bs

def paired(a_cond, b_cond, key, only=None, log=False, alt="two-sided"):
    """Δ = a − b per task (or log(a/b)). Returns mean, 95% CI, one-sided 90% bounds, Wilcoxon p, median, d_z, n."""
    A = task_means(a_cond, key, only); B = task_means(b_cond, key, only)
    ts = sorted(set(A) & set(B))
    d = np.array([math.log(A[t] / B[t]) if log else A[t] - B[t] for t in ts])
    ci, bs = boot_ci(d, idx=BOOT_IDX)
    nz = int(np.sum(d != 0))
    p = float(stats.wilcoxon(d, alternative=alt).pvalue) if nz > 0 else 1.0
    sd = float(np.std(d, ddof=1)) if len(d) > 1 else float("nan")
    out = {"a": a_cond, "b": b_cond, "metric": key, "n_tasks": len(ts), "n_nonzero": nz, "mean_a": float(np.mean([A[t] for t in ts])),
           "mean_b": float(np.mean([B[t] for t in ts])), "mean_diff": float(d.mean()), "ci95": ci, "median_diff": float(np.median(d)),
           "d_z": float(d.mean() / sd) if sd and sd > 0 else None, "wilcoxon_p": p, "alternative": alt, "log_ratio": log,
           "one_sided_95": [float(np.quantile(bs, 0.05)), float(np.quantile(bs, 0.95))]}
    if log:
        out.update(geo_mean_ratio=float(math.exp(d.mean())), ratio_ci95=[math.exp(ci[0]), math.exp(ci[1])])
    return out

def holm(ps):
    m = len(ps); order = np.argsort(ps); adj = [0.0] * m; run = 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * ps[i])); adj[i] = run
    return adj

def wilson(k, n, z=1.959964):
    if n == 0: return [None, None]
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]

S = {"meta": {"seed": SEED, "n_boot": NB, "exp_id": EXP, "n_runs": len(RUNS), "unit": "task (30), reps averaged first"}}

# ---------------- condition table (cluster bootstrap over tasks) ----------------
METRICS = ["delivered", "valid", "UCR", "MER", "abst", "cap_no_table", "turns", "cost", "in_tok", "out_tok", "sec", "skill_load_tok"]
cond_tab = {}
for c in TAGS:
    row = {"n_runs": sum(r["cond"] == c for r in RUNS), "exp_id": EXP[c],
           "trigger_rate": float(np.mean([r["skill"] for r in RUNS if r["cond"] == c]))}
    for k in METRICS + ["sSCR", "lSCR", "J2", "J3"]:
        tm = task_means(c, k)
        if len(tm) < 30: continue
        v = [tm[t] for t in TIDS]; ci, _ = boot_ci(v, idx=BOOT_IDX)
        row[k] = {"mean": float(np.mean(v)), "ci95": ci}
    for k in ["UCR", "MER", "J2", "J3", "sSCR"]:
        tm = task_means(c, k, only=lambda r: r["delivered"] == 1)
        if not tm: continue
        v = list(tm.values()); ci, _ = boot_ci(v)
        row[k + "_delivered"] = {"mean": float(np.mean(v)), "ci95": ci, "n_tasks": len(v)}
    for k in ["UCR", "turns", "cost"]:
        g = collections.defaultdict(list)
        for r in RUNS:
            if r["cond"] == c: g[r["task"]].append(r[k])
        sds = [np.std(v, ddof=1) for v in g.values() if len(v) > 1]
        if sds: row[k + "_within_task_sd_median"] = float(np.median(sds))
    n = row["n_runs"]; kdel = sum(r["delivered"] for r in RUNS if r["cond"] == c)
    row["delivered_runs"] = [kdel, n]; row["delivered_wilson95_runs"] = wilson(kdel, n)
    cond_tab[c] = row
S["conditions"] = cond_tab

# ---------------- C1 ----------------
c1 = {"dUCR": paired("S2@60", "B@60", "UCR"), "dSCR_lenient": paired("S2@60", "B@60", "lSCR"),
      "dJ2_delivered": paired("S2@60", "B@60", "J2", only=lambda r: r["delivered"] == 1),
      "dMER": paired("S2@60", "B@60", "MER")}
for r in RUNS:   # J2 sensitivity: undelivered tables scored 1 (RUBRIC J2 '1 = unusable')
    if r["cond"] in ("B@60", "S2@60"): r["J2_fill1"] = r.get("J2") if r["delivered"] else 1
c1["dJ2_fill1"] = paired("S2@60", "B@60", "J2_fill1")
d = c1["dUCR"]; c1["relative_reduction"] = -d["mean_diff"] / d["mean_b"]
c1["criteria"] = {"abs_drop_ge_0.15": d["mean_diff"] <= -0.15, "rel_drop_ge_40pct": c1["relative_reduction"] >= 0.40,
                  "wilcoxon_p_lt_0.05": d["wilcoxon_p"] < 0.05, "ci_upper_lt_0": d["ci95"][1] < 0,
                  "dSCR_ge_0.10": c1["dSCR_lenient"]["mean_diff"] >= 0.10, "dJ2_ge_-0.3": c1["dJ2_delivered"]["mean_diff"] >= -0.3}
c1["fab_author_rate_delivered"] = {c: float(np.mean([r["fab_author"] for r in RUNS if r["cond"] == c and r["fab_author"] is not None]))
                                   for c in ("B@60", "S2@60", "S1@60", "INJ@60")}
S["C1"] = c1

# ---------------- secondary family (Holm): C2, dSCR, dMER, dJ2, C6 ----------------
c2 = paired("S2@60", "S1@60", "UCR", alt="less")
c6 = paired("S2@60", "B@60", "sSCR")
c6_deliv = paired("S2@60", "B@60", "sSCR", only=lambda r: r["delivered"] == 1)
fam = {"C2_dUCR_v2_minus_v1_onesided": c2, "dSCR_lenient_S2_B": c1["dSCR_lenient"], "dMER_S2_B": c1["dMER"],
       "dJ2_S2_B_delivered": c1["dJ2_delivered"], "C6_dStrictSCR_S2_B": c6}
adj = holm([v["wilcoxon_p"] for v in fam.values()])
S["secondary_family_holm"] = {k: {"mean_diff": v["mean_diff"], "ci95": v["ci95"], "p_raw": v["wilcoxon_p"], "p_holm": a, "n_nonzero": v["n_nonzero"]}
                              for (k, v), a in zip(fam.items(), adj)}
S["C6"] = {"all_runs": c6, "delivered_only_exploratory": c6_deliv, "criterion_ge_0.10": c6["mean_diff"] >= 0.10,
           "cell_counts": {}}
for fpath in (HO / "ho_strict_scr.summary.json", AD / "ho_strict_scr_v1_inj.summary.json"):
    for k, v in json.load(open(fpath))["per_condition"].items(): S["C6"]["cell_counts"][k] = v

# C2 targeted failure types (registered in skill/CHANGELOG_v1_to_v2.md before v2 validation)
j1c = collections.Counter(); j1y = collections.Counter()
for p in (HO / "ho_strict_scr.jsonl", AD / "ho_strict_scr_v1_inj.jsonl"):
    for l in open(p):
        x = json.loads(l); cd = x["run_id"].split("__")[1]
        j1c[(cd, x["verdict"])] += 1
        if x["column"].strip().lower() == "year": j1y[(cd, x["verdict"])] += 1
def frac(cn, cd, bad=("partial", "no")):
    n = sum(v for (c, _), v in cn.items() if c == cd); k = sum(cn[(cd, b)] for b in bad); return [k, n, k / n if n else None]
abst = collections.Counter()
for l in open(AD / "ho_abstention_check.jsonl"):
    x = json.loads(l); abst[(x["run_id"].split("__")[1], x["verdict"])] += 1
def abst_frac(cd):
    n = sum(v for (c, _), v in abst.items() if c == cd); return [abst[(cd, "incorrect")], n, abst[(cd, "incorrect")] / n if n else None]
caps = {c: [sum(r["cap_no_table"] for r in RUNS if r["cond"] == c), sum(r["cond"] == c for r in RUNS)] for c in ("S1@60", "S2@60")}
t = {"T1_weak_support_partial_or_no_share": {"v1": frac(j1c, "skill_v1"), "v2": frac(j1c, "skill_v2"), "bare": frac(j1c, "bare"), "inject": frac(j1c, "inject")},
     "T2_wrong_abstention_share_of_abstained_cells": {"v1": abst_frac("skill_v1"), "v2": abst_frac("skill_v2"), "bare": abst_frac("bare"), "inject": abst_frac("inject")},
     "T3_year_cell_judged_no_share": {"v1": frac(j1y, "skill_v1", ("no",)), "v2": frac(j1y, "skill_v2", ("no",)), "bare": frac(j1y, "bare", ("no",)), "inject": frac(j1y, "inject", ("no",))},
     "T4_turn_cap_no_table": {"v1": caps["S1@60"] + [caps["S1@60"][0] / caps["S1@60"][1]], "v2": caps["S2@60"] + [caps["S2@60"][0] / caps["S2@60"][1]]}}
for k, v in t.items():
    a, b = v["v1"][-1], v["v2"][-1]; v["relative_change_v2_vs_v1"] = (b - a) / a if a else None
    v["drop_ge_50pct"] = bool(a and a > 0 and (b - a) / a <= -0.5)
t["note"] = "T1/T3 from J1 over every quote_ok cell (cell-level pooled counts, LLM judge, uncalibrated); T2 = abstention_check over all 122 abstained cells of the four @60 conditions (retrieval-limited LLM check)."
S["C2"] = {"dUCR_v2_minus_v1": c2, "dStrictSCR_v2_minus_v1_exploratory": paired("S2@60", "S1@60", "sSCR"),
           "dDelivered_v2_minus_v1_exploratory": paired("S2@60", "S1@60", "delivered"),
           "dTurns_log_v2_v1_exploratory": paired("S2@60", "S1@60", "turns", log=True),
           "dCost_log_v2_v1_exploratory": paired("S2@60", "S1@60", "cost", log=True), "targeted_failure_types": t}

# ---------------- C3 ----------------
trig = {c: [sum(r["skill"] for r in RUNS if r["cond"] == c), sum(r["cond"] == c for r in RUNS)] for c in ("S2@60", "S2@30", "S2@15", "S1@60")}
inj = paired("INJ@60", "S2@60", "UCR")
A = task_means("INJ@60", "UCR"); B = task_means("S2@60", "UCR"); dd = np.array([A[x] - B[x] for x in TIDS])
se = dd.std(ddof=1) / math.sqrt(30); df = 29
p_lo = 1 - stats.t.cdf((dd.mean() + 0.05) / se, df); p_hi = stats.t.cdf((dd.mean() - 0.05) / se, df)
ci90, _ = boot_ci(dd, alpha=0.10, idx=BOOT_IDX)
S["C3"] = {"trigger": trig, "3b_untriggered_runs": sum(1 for r in RUNS if r["cond"].startswith("S") and not r["skill"]),
           "3c_dUCR_INJ_minus_S2": inj, "3c_TOST_paired_t": {"margin": 0.05, "p_lower": float(p_lo), "p_upper": float(p_hi),
           "p_tost": float(max(p_lo, p_hi)), "equivalent": bool(max(p_lo, p_hi) < 0.05), "boot_90ci": ci90, "boot_90ci_within_margin": bool(ci90[0] > -0.05 and ci90[1] < 0.05)},
           "exploratory_INJ_vs_S2": {k: paired("INJ@60", "S2@60", k, log=k in ("turns", "cost", "in_tok")) for k in ("sSCR", "turns", "cost", "in_tok", "delivered")},
           "skill_load_tokens_mean": {c: cond_tab[c]["skill_load_tok"]["mean"] for c in ("S2@60", "S1@60", "INJ@60")}}

# ---------------- E1 ----------------
e1 = {k: paired("S2@60", "B@60", k, log=True) for k in ("turns", "cost", "in_tok")}
adj = holm([e1[k]["wilcoxon_p"] for k in e1])
for (k, v), a in zip(e1.items(), adj): v["p_holm"] = a
thr = {"turns": 0.80, "cost": 0.80, "in_tok": 0.60}
deliv = paired("S2@60", "B@60", "delivered")
ucr_d = paired("S2@60", "B@60", "UCR", only=lambda r: r["delivered"] == 1)
e1_crit = {**{f"{k}_geo_ratio_le_{thr[k]}": e1[k]["geo_mean_ratio"] <= thr[k] for k in thr},
           **{f"{k}_ratio_ci_upper_le_threshold": e1[k]["ratio_ci95"][1] <= thr[k] for k in thr},
           **{f"{k}_p_holm_lt_0.05": e1[k]["p_holm"] < 0.05 for k in thr},
           "delivery_S2_ge_B_minus_0.05_point": deliv["mean_diff"] >= -0.05,
           "delivery_onesided95_lower_gt_-0.05": deliv["one_sided_95"][0] > -0.05,
           "UCR_delivered_onesided95_upper_lt_0.03": ucr_d["one_sided_95"][1] < 0.03}
Bc = task_means("B@60", "cost"); Sc = task_means("S2@60", "cost"); Bt = task_means("B@60", "turns"); St = task_means("S2@60", "turns")
S["E1"] = {"efficiency": e1, "noninf_delivery": deliv, "noninf_UCR_delivered": ucr_d, "criteria": e1_crit,
           "exploratory_wallclock": paired("S2@60", "B@60", "sec", log=True), "exploratory_out_tok": paired("S2@60", "B@60", "out_tok", log=True),
           "tasks_S2_cost_gt_B": sorted([t for t in TIDS if Sc[t] > Bc[t]]), "tasks_S2_turns_gt_B": sorted([t for t in TIDS if St[t] > Bt[t]]),
           "per_task_cost_ratio": {t: Sc[t] / Bc[t] for t in TIDS}, "per_task_turn_ratio": {t: St[t] / Bt[t] for t in TIDS}}

# ---------------- E2 ----------------
def deliv_map(c): return {r["task"]: r["delivered"] for r in RUNS if r["cond"] == c}
e2 = {}
for T in (15, 30, 60):
    bc, sc_ = f"B@{T}", f"S2@{T}"
    row = {}
    for c in (bc, sc_):
        k, n = cond_tab[c]["delivered_runs"]; row[c] = {"delivery": k / n, "k": k, "n": n, "wilson95": wilson(k, n),
            "UCR_all": cond_tab[c]["UCR"], "UCR_delivered": cond_tab[c].get("UCR_delivered"), "cost": cond_tab[c]["cost"], "turns": cond_tab[c]["turns"]}
    if T != 60:
        b, s_ = deliv_map(bc), deliv_map(sc_)
        n01 = sum(1 for t in TIDS if b[t] == 0 and s_[t] == 1); n10 = sum(1 for t in TIDS if b[t] == 1 and s_[t] == 0)
        row["mcnemar"] = {"S2_only": n01, "B_only": n10, "both": sum(1 for t in TIDS if b[t] == 1 and s_[t] == 1),
                          "neither": sum(1 for t in TIDS if b[t] == 0 and s_[t] == 0),
                          "p_exact_two_sided": float(stats.binomtest(n01, n01 + n10, 0.5).pvalue) if n01 + n10 else 1.0,
                          "diff": (sum(s_.values()) - sum(b.values())) / 30,
                          "B_only_tasks": sorted(t for t in TIDS if b[t] == 1 and s_[t] == 0),
                          "neither_tasks": sorted(t for t in TIDS if b[t] == 0 and s_[t] == 0)}
        row["dUCR_all"] = paired(sc_, bc, "UCR"); row["dcost_log"] = paired(sc_, bc, "cost", log=True)
    e2[str(T)] = row
e2["criteria_T30"] = {"diff_ge_0.20": e2["30"]["mcnemar"]["diff"] >= 0.20, "p_lt_0.05": e2["30"]["mcnemar"]["p_exact_two_sided"] < 0.05}
e2["min_T_delivery_ge_0.90"] = {c: next((T for T in (15, 30, 60) if e2[str(T)][f"{c}@{T}"]["delivery"] >= 0.90), None) for c in ("B", "S2")}
pseudo = {}
for c in ("B@60", "S2@60"):
    xs = [r for r in RUNS if r["cond"] == c]
    pseudo[c] = {f"tte_le_{T}": sum(1 for r in xs if r["tte"] is not None and r["tte"] <= T) / len(xs) for T in (15, 30)}
e2["A10_pseudo_curve_from_60"] = pseudo
S["E2"] = e2

# ---------------- failure types (RUBRIC §5) ----------------
def labels(r):
    L = []
    if r["cond"].startswith("S") and not r["skill"]: L.append("F0")
    if r["delivered"] and not r["valid"]: L.append("F1")
    if r["delivered"]:
        ids = collections.Counter(a for a, _, st in r["cells"]); miss = collections.Counter(a for a, _, st in r["cells"] if st == "missing")
        if any(miss[a] == ids[a] for a in ids): L.append("F2")
        if r["MER"] > 0: L.append("F3")
        if r["quotes"] > r["quotes_ok"]: L.append("F4")
        if r.get("j1_no", 0) > 0: L.append("F5")
    if r["exit"] == "error_max_turns": L.append("F6")
    if not r["delivered"] and r["exit"] == "ok": L.append("Fx_clarify_stop")
    if not r["delivered"]: L.append("no_table")
    return L
def primary(r):
    L = labels(r)
    if not r["delivered"]: return "F6_no_table" if "F6" in L else "Fx_clarify_stop"
    for k in ("F1", "F2", "F3", "F5", "F4"):
        if k in L: return k
    return "F6_cap_after_table" if "F6" in L else "none"
fail = {}
for c in TAGS:
    xs = [r for r in RUNS if r["cond"] == c]; cnt = collections.Counter(l for r in xs for l in labels(r))
    fail[c] = {k: [cnt[k], len(xs)] for k in ["F0", "F1", "F2", "F3", "F4", "F5", "F6", "Fx_clarify_stop", "no_table"]}
prim = {c: dict(collections.Counter(primary(r) for r in RUNS if r["cond"] == c)) for c in TAGS}
f7 = {}
for sc_, bc in (("S2@60", "B@60"), ("S1@60", "B@60"), ("INJ@60", "B@60"), ("S2@30", "B@30"), ("S2@15", "B@15")):
    Bm = task_means(bc, "UCR"); Sm = task_means(sc_, "UCR")
    f7[sc_ + "_vs_" + bc] = sorted([t for t in TIDS if Bm[t] <= 0.1 and Sm[t] >= 0.3])
S["failures"] = {"multilabel_counts": fail, "primary": prim, "F7_regression_tasks": f7,
                 "note": "F5 only for conditions with J1 over all cells (B/S2/S1/INJ @60). F4 = at least one quote failing quote_ok (the cell may still be supported by another quote). Fx_clarify_stop is outside the RUBRIC F0-F7 taxonomy: run ended normally without table.json. Primary precedence: no-table cause > F1 > F2 > F3 > F5 > F4 > F6 (cap hit after a table was saved) > none."}
S["invalid_tables"] = [{"cond": r["cond"], "run": r["run_id"], "task": r["task"], "UCR": r["UCR"],
                        "n_cols_in_table": probe[(r["tag"], r["run_id"].split("__")[1] + "/" + r["task"] + "_r" + str(r["rep"]))]["n_cols"]}
                       for r in RUNS if r["delivered"] and not r["valid"]]
oc = collections.defaultdict(collections.Counter)
for (tag, run), x in probe.items():
    tid = run.split("/")[1][:3]
    if TASKS[tid]["aspect_mode"] == "open" and x["n_cols"] is not None:
        c = [k for k, v in TAGS.items() if v == tag][0]; oc[c]["gt6" if x["n_cols"] > 6 else "le6"] += 1
S["open_task_column_count"] = {c: dict(v) for c, v in oc.items()}

# ---------------- exploratory: strata, A1, A9 ----------------
Bu, Su = task_means("B@60", "UCR"), task_means("S2@60", "UCR"); Bs, Ss = task_means("B@60", "sSCR"), task_means("S2@60", "sSCR")
Bd = task_means("B@60", "delivered")
strata = {}
for key in ("aspect_mode", "n_papers", "stratum_domain"):
    g = collections.defaultdict(list)
    for t in TIDS: g[TASKS[t][key]].append(t)
    strata[key] = {k: {"n_tasks": len(ts), "dUCR": float(np.mean([Su[t] - Bu[t] for t in ts])), "dStrictSCR": float(np.mean([Ss[t] - Bs[t] for t in ts])),
                       "geo_cost_ratio": float(math.exp(np.mean([math.log(Sc[t] / Bc[t]) for t in ts]))),
                       "B_delivery": float(np.mean([Bd[t] for t in ts]))} for k, ts in sorted(g.items())}
S["exploratory_strata"] = strata
Bi, Si = task_means("B@60", "in_tok"), task_means("S2@60", "in_tok")
x = [math.log(Si[t] / Bi[t]) for t in TIDS]; y = [Su[t] - Bu[t] for t in TIDS]
rho = stats.spearmanr(x, y)
S["exploratory_A1"] = {"spearman_rho": float(rho[0]), "spearman_p": float(rho[1])}
a9 = {}
for c in TAGS:
    xs = [r for r in RUNS if r["cond"] == c and "selfcheck" in r]
    a9[c] = {"runs_with_selfwritten_checker": [sum(r["selfcheck"] > 0 for r in xs), len(xs)], "bash_calls_mean": float(np.mean([r["bash"] for r in xs])),
             "paper_Read_calls_mean": float(np.mean([r["read_papers"] for r in xs]))}
S["exploratory_A9_trace"] = {"per_condition": a9, "note": "self-written checker = Bash/Write/Edit call whose input matches a regex for quote-matching code (verbatim/quote + find/rapidfuzz/difflib/normalize, or def verify*/check*), excluding calls to verify_table.py. Heuristic, not hand-validated."}

# ---------------- cost anomaly B@15 vs B@30 ----------------
cc = collections.defaultdict(dict)
for l in open(AD / "cost_curve.jsonl"):
    x = json.loads(l); cc[x["tag"]][x["run"]] = x
def cum_at(tag, k): return float(np.mean([v["cum_cost"][min(k, len(v["cum_cost"])) - 1] for v in cc[tag].values()]))
b15, b30 = cc["ho_bare_t15"], cc["ho_bare_t30"]
def k15(r): return min(15, len(b15[r]["cum_cost"]), len(b30[r]["cum_cost"]))
pd_ = [b15[r]["cum_cost"][k15(r) - 1] - b30[r]["cum_cost"][k15(r) - 1] for r in b15]
tot = [b15[r]["total"] - b30[r]["total"] for r in b15]
miss = {t: float(np.mean([v["miss"] for v in cc[t].values()])) for t in ("ho_bare_t15", "ho_bare_t30", "ho_bare_t60")}
hit = {t: float(np.mean([v["hit"] for v in cc[t].values()])) for t in ("ho_bare_t15", "ho_bare_t30", "ho_bare_t60")}
outk = {t: float(np.mean([v["out"] for v in cc[t].values()])) for t in ("ho_bare_t15", "ho_bare_t30", "ho_bare_t60")}
h12 = b15.get("bare/H12_r1")
S["cost_anomaly_B15_vs_B30"] = {"mean_total": {"B@15": cond_tab["B@15"]["cost"]["mean"], "B@30": cond_tab["B@30"]["cost"]["mean"]},
    "paired_total_diff_mean": float(np.mean(tot)), "paired_total_diff_wilcoxon_p": float(stats.wilcoxon(tot).pvalue), "tasks_B15_costlier": int(sum(v > 0 for v in tot)),
    "cum_cost_first15_requests": {"B@15": cum_at("ho_bare_t15", 15), "B@30": cum_at("ho_bare_t30", 15), "B@60": cum_at("ho_bare_t60", 15)},
    "paired_first15_diff_mean": float(np.mean(pd_)), "paired_first15_wilcoxon_p": float(stats.wilcoxon(pd_).pvalue), "tasks_B15_costlier_first15": int(sum(v > 0 for v in pd_)),
    "mean_tokens": {"cache_miss": miss, "cache_hit": hit, "output": outk},
    "miss_share_of_input": {t: miss[t] / (miss[t] + hit[t]) for t in miss},
    "B15_H12_r1_subagents": {"main_requests": h12["n_main"], "cost": h12["total"]} if h12 else None,
    "B15_without_H12_mean": float(np.mean([v["total"] for k, v in b15.items() if k != "bare/H12_r1"]))}
S["batch_order_note"] = "Execution order (HELDOUT_RESULTS §5): B@60 -> S2@60 -> C6 -> B@30 -> S2@30 -> S1@60 -> INJ@60 -> B@15 -> S2@15; prompt-cache state differs by batch."
S["J2J3_meta"] = {"judged_tables": len(j23), "J3_missing_truncated_reply": sum(1 for x in j23.values() if x["J3"] is None)}


# ---------------- exploratory: C6 length confound (value word count) ----------------
def lbin(n): return "1-5" if n <= 5 else "6-11" if n <= 11 else "12-19" if n <= 19 else "20+"
LB = collections.defaultdict(collections.Counter); VL = collections.defaultdict(list)
for p in (HO / "ho_strict_scr.jsonl", AD / "ho_strict_scr_v1_inj.jsonl"):
    for l in open(p):
        x = json.loads(l); cd = x["run_id"].split("__")[1]; n = len(x["value"].split())
        LB[(cd, lbin(n))][x["verdict"]] += 1; VL[cd].append(n)
bins = ["1-5", "6-11", "12-19", "20+"]
def yes_rate(cd, b): n = sum(LB[(cd, b)].values()); return (LB[(cd, b)]["yes"] / n if n else None, n)
lc = {cd: {"value_words_mean": float(np.mean(VL[cd])), "value_words_median": float(np.median(VL[cd])), "share_ge_12_words": float(np.mean([v >= 12 for v in VL[cd]])),
           "yes_rate_by_len": {b: yes_rate(cd, b) for b in bins}} for cd in ("bare", "skill_v1", "skill_v2", "inject")}
wb = {b: sum(LB[("bare", b)].values()) for b in bins}; W = sum(wb.values())
for cd in ("skill_v1", "skill_v2", "inject"):
    lc[cd]["yes_rate_standardised_to_bare_length_mix"] = sum(wb[b] / W * (yes_rate(cd, b)[0] if yes_rate(cd, b)[0] is not None else 0) for b in bins)
lc["bare"]["yes_rate_crude"] = sum(LB[("bare", b)]["yes"] for b in bins) / W
lc["note"] = "Cell-level pooled (judged quote_ok cells only), exploratory, not pre-registered; standardisation reweights per-bin yes rates to the bare@60 value-length distribution. Bins with few cells (S2 20+: 13, INJ 12-19: 18, 20+: 4) are noisy."
S["exploratory_C6_value_length"] = lc

(OUT / "stats.json").write_text(json.dumps(S, indent=1, default=float))
(OUT / "tables").mkdir(exist_ok=True)
with open(OUT / "tables/per_task.csv", "w", newline="") as f:
    keys = ["UCR", "delivered", "sSCR", "turns", "cost", "in_tok"]; w = csv.writer(f)
    w.writerow(["task", "aspect_mode", "n_papers", "domain"] + [f"{k}|{c}" for k in keys for c in TAGS])
    tm = {(k, c): task_means(c, k) for k in keys for c in TAGS}
    for t in TIDS:
        w.writerow([t, TASKS[t]["aspect_mode"], TASKS[t]["n_papers"], TASKS[t]["stratum_domain"]] + ["" if t not in tm[(k, c)] else round(tm[(k, c)][t], 5) for k in keys for c in TAGS])
with open(OUT / "tables/per_run.csv", "w", newline="") as f:
    cols = ["cond", "run_id", "task", "rep", "delivered", "valid", "UCR", "MER", "abst", "exit", "turns", "cost", "in_tok", "out_tok", "sec", "skill", "skill_load_tok", "tte", "sSCR", "lSCR", "J2", "J3", "selfcheck"]
    w = csv.writer(f); w.writerow(cols + ["failure_labels", "primary_failure"])
    for r in RUNS: w.writerow([r.get(k) for k in cols] + [";".join(labels(r)), primary(r)])
print("ok", len(RUNS))
