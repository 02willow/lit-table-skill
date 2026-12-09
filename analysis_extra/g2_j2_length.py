"""G2 — is the J2 drop (4.66 -> 4.21) an artefact of value length?

J2 (1-5 usefulness, one score per table) is judged on the whole table. Bare writes long values
(median 19 words), v2 is told to write short values (median 7 words). This script:
  (a) builds a per-run median value length from the per-cell judge records,
  (b) correlates it with the per-run J2 score (Pearson + Spearman, pooled and within condition),
  (c) re-estimates the condition gap adjusting for length in an OLS, with a task-cluster bootstrap,
  (d) repeats the contrast on the length-overlap subset where the two conditions are comparable.

Length per cell = number of whitespace-separated tokens of the `value` string that the J1 judge actually saw
(ho_strict_scr*.jsonl: cells whose quote passed quote_ok and that are not abstentions). A sensitivity variant
adds the abstained cells from ho_abstention_check.jsonl (their values are 1-2 words, so they pull medians down).

Run: python3 analysis_extra/g2_j2_length.py
"""
import json, math, re
import numpy as np
from scipy import stats
import a9stats as S

TAG2COND = {"ho_bare_t60": "B@60", "ho_skill_v2_t60": "S2@60", "ho_skill_v1_t60": "S1@60", "ho_inject_t60": "INJ@60"}


def load_cells(paths, keep_abst):
    out = {}
    for p, kind in paths:
        for l in open(p, encoding="utf-8"):
            x = json.loads(l)
            if kind == "abst" and not keep_abst:
                continue
            out.setdefault(x["run_id"], []).append(x["value"])
    return out


def lengths(cells):
    """{run_id: {'n_cells', 'med_words', 'mean_words', 'share_ge_12'}}"""
    d = {}
    for rid, vals in cells.items():
        w = [len(str(v).split()) for v in vals if v is not None]
        if not w:
            continue
        d[rid] = {"n_cells": len(w), "med_words": float(np.median(w)), "mean_words": float(np.mean(w)),
                  "share_ge_12": float(np.mean([x >= 12 for x in w]))}
    return d


# ---------- J2 (J2 recovered from raw when the reply was truncated, same as analyze.py) ----------
J2, J3 = {}, {}
jn = {"rows": 0, "J2_missing_after_recovery": 0, "J3_missing": 0}
for l in open(S.AD / "ho_j2j3.jsonl", encoding="utf-8"):
    x = json.loads(l)
    jn["rows"] += 1
    j2 = x["J2"]
    if j2 is None:
        m = re.search(r'"J2"\s*:\s*(\d)', x["raw"])
        j2 = int(m.group(1)) if m else None
    if j2 is None:
        jn["J2_missing_after_recovery"] += 1
    if x["J3"] is None:
        jn["J3_missing"] += 1
    J2[x["run_id"]] = j2
    J3[x["run_id"]] = x["J3"]

rows = S.per_run_table()
runs = {r["run_id"]: r for r in rows}

paths = [(S.HO / "ho_strict_scr.jsonl", "scr"), (S.AD / "ho_strict_scr_v1_inj.jsonl", "scr"),
         (S.AD / "ho_abstention_check.jsonl", "abst")]
res = {"judge_coverage": jn, "conditions": {}}

for variant, keep_abst in [("main_quote_ok_cells_only", False), ("sens_plus_abstained_cells", True)]:
    L = lengths(load_cells(paths, keep_abst))
    merged = []
    for rid, l in L.items():
        r = runs.get(rid)
        if r is None:
            continue
        merged.append(dict(cond=r["cond"], task=r["task"], rep=r["rep"], J2=J2.get(rid), **l))
    res[variant] = {"n_runs_with_length": len(merged),
                    "n_runs_joined_to_J2": int(sum(1 for m in merged if m["J2"] is not None))}
    if keep_abst:
        continue
    M = merged
    # ---- distribution per condition ----
    for c in ["B@60", "S2@60", "S1@60", "INJ@60"]:
        v = np.array([m["med_words"] for m in M if m["cond"] == c])
        j = np.array([m["J2"] for m in M if m["cond"] == c and m["J2"] is not None])
        res["conditions"][c] = {"n_runs_len": int(len(v)), "n_runs_J2": int(len(j)),
                                "med_words_mean": float(v.mean()), "med_words_median": float(np.median(v)),
                                "med_words_q25": float(np.quantile(v, .25)), "med_words_q75": float(np.quantile(v, .75)),
                                "med_words_min": float(v.min()), "med_words_max": float(v.max()),
                                "share_runs_med_ge_12": float(np.mean(v >= 12)),
                                "J2_mean": float(j.mean()) if len(j) else None}
    # ---- (a) correlation with J2 ----
    def corr(sub):
        x = np.array([m["med_words"] for m in sub]); y = np.array([m["J2"] for m in sub], float)
        pr = stats.pearsonr(x, y); sp = stats.spearmanr(x, y)
        lx = np.log(np.array([m["med_words"] for m in sub]) )
        pl = stats.pearsonr(lx, y)
        return {"n": len(sub), "pearson_r": float(pr[0]), "pearson_p": float(pr[1]),
                "spearman_rho": float(sp[0]), "spearman_p": float(sp[1]),
                "pearson_log_r": float(pl[0]), "pearson_log_p": float(pl[1])}
    both = [m for m in M if m["J2"] is not None and m["cond"] in ("B@60", "S2@60")]
    res["corr_med_words_vs_J2"] = {
        "pooled_B_and_S2": corr(both),
        "B@60": corr([m for m in both if m["cond"] == "B@60"]),
        "S2@60": corr([m for m in both if m["cond"] == "S2@60"])}

    # ---- (b) OLS J2 ~ cond + log(med_words), task-cluster bootstrap ----
    D = [m for m in both]
    X = np.column_stack([np.ones(len(D)), [1.0 if m["cond"] == "S2@60" else 0.0 for m in D],
                         np.log([m["med_words"] for m in D])])
    y = np.array([m["J2"] for m in D], float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = len(D) - X.shape[1]
    s2 = float(resid @ resid / dof)
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    # task-cluster bootstrap
    tasks = sorted(set(m["task"] for m in D))
    by_task = {t: [i for i, m in enumerate(D) if m["task"] == t] for t in tasks}
    rng = np.random.default_rng(S.SEED)
    boots = []
    for _ in range(S.NB):
        pick = rng.integers(0, len(tasks), len(tasks))
        idx = [i for k in pick for i in by_task[tasks[k]]]
        try:
            b, *_ = np.linalg.lstsq(X[idx], y[idx], rcond=None)
            boots.append(b)
        except np.linalg.LinAlgError:
            continue
    boots = np.array(boots)
    res["ols_J2"] = {
        "n_runs": len(D), "n_tasks": len(tasks), "columns": ["const", "cond_S2vsB", "log_med_words"],
        "beta": [float(b) for b in beta], "ols_se": [float(s) for s in se],
        "cluster_boot_ci95": [[float(np.quantile(boots[:, k], .025)), float(np.quantile(boots[:, k], .975))]
                              for k in range(3)],
        "cluster_boot_se": [float(boots[:, k].std(ddof=1)) for k in range(3)],
        "r2": float(1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean())))}
    # unadjusted run-level gap on the same sample, for reference
    a_ = np.array([m["J2"] for m in D if m["cond"] == "S2@60"], float)
    b_ = np.array([m["J2"] for m in D if m["cond"] == "B@60"], float)
    res["ols_J2"]["unadjusted_run_gap_S2_minus_B"] = float(a_.mean() - b_.mean())
    res["ols_J2"]["n_S2"] = int(len(a_)); res["ols_J2"]["n_B"] = int(len(b_))

    # ---- (b2) model family: cond coefficient under 0 / log / log+task-FE / linear+task-FE ----
    def fit(design, label):
        Xd, yy = design
        b, *_ = np.linalg.lstsq(Xd, yy, rcond=None)
        resid_ = yy - Xd @ b
        tasks_ = sorted(set(m["task"] for m in D))
        idx_task = {t: [i for i, mm in enumerate(D) if mm["task"] == t] for t in tasks_}
        rng_ = np.random.default_rng(S.SEED)
        bs_ = []
        for _ in range(S.NB):
            pick = rng_.integers(0, len(tasks_), len(tasks_))
            ii = [i for k in pick for i in idx_task[tasks_[k]]]
            try:
                bb, *_ = np.linalg.lstsq(Xd[ii], yy[ii], rcond=None)
                bs_.append(bb[1])
            except np.linalg.LinAlgError:
                continue
        bs_ = np.array(bs_)
        return {"model": label, "n_runs": int(len(yy)), "design_columns": int(Xd.shape[1]),
                "design_rank": int(np.linalg.matrix_rank(Xd)), "cond_coef": float(b[1]),
                "coefs_head": [float(x) for x in b[:3]],
                "ols_se_cond": float(np.sqrt(np.linalg.inv(Xd.T @ Xd)[1, 1] * (resid_ @ resid_) / (len(yy) - Xd.shape[1]))),
                "cluster_boot_ci95_cond": [float(np.quantile(bs_, .025)), float(np.quantile(bs_, .975))],
                "boot_p_two_sided": float(2 * min((bs_ >= 0).mean(), (bs_ <= 0).mean())),
                "r2": float(1 - (resid_ @ resid_) / ((yy - yy.mean()) @ (yy - yy.mean())))}
    lw = np.log([m["med_words"] for m in D]); w = np.array([m["med_words"] for m in D], float)
    cond = np.array([1.0 if m["cond"] == "S2@60" else 0.0 for m in D])
    tsk = sorted(set(m["task"] for m in D))
    FE = np.column_stack([[1.0 if m["task"] == t else 0.0 for m in D] for t in tsk[1:]]) if len(tsk) > 1 else np.zeros((len(D), 0))
    res["model_family"] = [
        fit((np.column_stack([np.ones(len(D)), cond]), y), "M0 cond only"),
        fit((np.column_stack([np.ones(len(D)), cond, lw]), y), "M1 cond + log(words)"),
        fit((np.column_stack([np.ones(len(D)), cond, lw, FE]), y), "M2 cond + log(words) + task FE"),
        fit((np.column_stack([np.ones(len(D)), cond, w, FE]), y), "M3 cond + words + task FE")]

    # ---- (c) length-overlap subset ----
    vb = np.array([m["med_words"] for m in D if m["cond"] == "B@60"])
    vs = np.array([m["med_words"] for m in D if m["cond"] == "S2@60"])
    lo = max(vb.min(), vs.min()); hi = min(vb.max(), vs.max())
    lo10 = max(np.quantile(vb, .10), np.quantile(vs, .10)); hi90 = min(np.quantile(vb, .90), np.quantile(vs, .90))
    def subset_delta(lo_, hi_, label):
        sub = [m for m in D if lo_ <= m["med_words"] <= hi_]
        A = {}; B = {}
        for m in sub:
            (A if m["cond"] == "S2@60" else B).setdefault(m["task"], []).append(m["J2"])
        A = {t: float(np.mean(v)) for t, v in A.items()}
        B = {t: float(np.mean(v)) for t, v in B.items()}
        ts = sorted(set(A) & set(B))
        if len(ts) < 3:
            return {"label": label, "range": [lo_, hi_], "n_tasks_paired": len(ts), "note": "too few paired tasks"}
        d = np.array([A[t] - B[t] for t in ts])
        ci, _ = S.boot_ci(d)
        nz = int((d != 0).sum())
        return {"label": label, "range": [lo_, hi_], "n_tasks_paired": len(ts),
                "n_runs_S2": sum(1 for m in sub if m["cond"] == "S2@60"),
                "n_runs_B": sum(1 for m in sub if m["cond"] == "B@60"),
                "mean_diff_S2_minus_B": float(d.mean()), "ci95": ci,
                "median_diff": float(np.median(d)), "n_nonzero": nz,
                "wilcoxon_p": float(stats.wilcoxon(d).pvalue) if nz else 1.0,
                "d_z": float(d.mean() / d.std(ddof=1)) if len(d) > 1 and d.std(ddof=1) > 0 else None}
    res["overlap_subset"] = {
        "minmax_overlap": [lo, hi],
        "runs_S2_in_overlap": int(sum(1 for m in D if m["cond"] == "S2@60" and lo <= m["med_words"] <= hi)),
        "runs_B_in_overlap": int(sum(1 for m in D if m["cond"] == "B@60" and lo <= m["med_words"] <= hi)),
        "full_sample_paired": subset_delta(-1e9, 1e9, "full"),
        "minmax": subset_delta(lo, hi, "minmax_overlap"),
        "p10_p90": subset_delta(lo10, hi90, "p10_p90_overlap")}

    # ---- (d) same-length-band contrast: B vs S2 within 12+ words, within <=11 words ----
    res["by_length_band"] = {}
    for lab, f in [("med_le_11_words", lambda w: w <= 11), ("med_ge_12_words", lambda w: w >= 12)]:
        sub = [m for m in D if f(m["med_words"])]
        a_ = [m["J2"] for m in sub if m["cond"] == "S2@60"]
        b_ = [m["J2"] for m in sub if m["cond"] == "B@60"]
        A = {}; B = {}
        for m in sub:
            (A if m["cond"] == "S2@60" else B).setdefault(m["task"], []).append(m["J2"])
        A = {t: float(np.mean(v)) for t, v in A.items()}
        B = {t: float(np.mean(v)) for t, v in B.items()}
        ts = sorted(set(A) & set(B))
        pd = S.paired_raw(A, B) if len(ts) >= 3 else {"n_tasks": len(ts), "note": "too few paired tasks"}
        res["by_length_band"][lab] = {"n_S2": len(a_), "n_B": len(b_),
                                      "J2_S2": float(np.mean(a_)) if a_ else None,
                                      "J2_B": float(np.mean(b_)) if b_ else None,
                                      "gap_runs": float(np.mean(a_) - np.mean(b_)) if a_ and b_ else None,
                                      "paired_task_level": {k: v for k, v in pd.items() if k != "per_task"}}

path = S.dump(res, "g2_j2_length.json")
print(json.dumps(res, indent=1))
print("->", path)
