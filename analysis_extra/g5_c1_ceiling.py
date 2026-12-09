#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G5：C1 绝对降幅阈值（ΔUCR ≤ -0.15）的可达性核算。

口径与 analysis/scripts/analyze.py 完全一致：
  - 分析单位 = task（30 条 held-out），先在重复内取均值
  - task-cluster bootstrap 10,000 次，seed 20261126
  - 配对差 Δ = a - b，Wilcoxon 符号秩（scipy 默认 zero_method='wilcox'）
本脚本只读，不改动任何已有文件。输出 analysis_extra/results/g5_c1_ceiling.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from a9stats import task_means, per_run_table  # noqa: E402

OUT = os.path.join(HERE, "results", "g5_c1_ceiling.json")
S = json.load(open(os.path.join(ROOT, "analysis", "stats.json"), encoding="utf-8"))
PER_RUN = per_run_table()

CONDS = {"B@60": "B@60", "S2@60": "S2@60"}


def main():
    res = {}

    # ---------- 1. 天花板：per-task 上 S2 全部做到 0 才可能的最大降幅 ----------
    tm = {c: pd.Series(task_means(PER_RUN, c, "UCR")) for c in CONDS}
    tm["S2@60"] = tm["S2@60"].reindex(tm["B@60"].index)
    ceil_per_task = -tm["B@60"]                     # S2 完美 = 0 时的 Δ
    res["ceiling"] = {
        "max_achievable_dUCR_if_S2_zero": float(ceil_per_task.mean()),
        "note": "= -(B@60 的 task 均值 UCR 全样本均值)；S2 全零时的理论最大降幅",
        "n_tasks": int(len(ceil_per_task)),
        "tasks_ceiling_zero": int((tm["B@60"] == 0).sum()),
        "tasks_ceiling_lt_015": int((tm["B@60"] < 0.15).sum()),
        "ceiling_per_task_quantiles": {
            "min": float(ceil_per_task.min()),
            "q25": float(np.percentile(ceil_per_task, 25)),
            "median": float(np.median(ceil_per_task)),
            "q75": float(np.percentile(ceil_per_task, 75)),
            "max": float(ceil_per_task.max()),
        },
        "baseline_UCR_task_mean_mean": float(tm["B@60"].mean()),
        "baseline_UCR_task_mean_median": float(np.median(tm["B@60"])),
    }

    # ---------- 2. 实测 Δ 与天花板的比值 ----------
    c1 = S["C1"]
    d_ucr = c1["dUCR"]["mean_diff"]
    d_ucr_ci = c1["dUCR"]["ci95"]
    p_ucr = c1["dUCR"]["wilcoxon_p"]
    b_mean = tm["B@60"].mean()
    a_mean = tm["S2@60"].mean()
    res["observed"] = {
        "UCR_B60_mean": float(b_mean),
        "UCR_S2_60_mean": float(a_mean),
        "dUCR": float(d_ucr),
        "dUCR_ci95": list(map(float, d_ucr_ci)),
        "dUCR_wilcoxon_p": float(p_ucr),
        "dUCR_d_z": float(c1["dUCR"]["d_z"]),
        "dUCR_n_nonzero": int(c1["dUCR"]["n_nonzero"]),
        "relative_reduction_of_means": float(1 - a_mean / b_mean),
        "fraction_of_ceiling_achieved": float(d_ucr / ceil_per_task.mean()),
        "one_sided_95_upper": float(c1["dUCR"]["one_sided_95"][1]),
    }

    # ---------- 3. 判据逐条核对（CLAIMS.md §1 C1 的四条量化阈值） ----------
    d_scr = c1.get("dSCR_strict", c1.get("dSCR"))
    res["criteria"] = {
        "abs_dUCR_le_minus_0.15": {
            "threshold": -0.15,
            "observed": float(d_ucr),
            "met": bool(d_ucr <= -0.15),
            "note": "天花板 %.4f < |阈值|，故本条在任何情况下都不可能满足" % ceil_per_task.mean(),
        },
        "relative_reduction_ge_40pct": {
            "threshold": 0.40,
            "observed": float(1 - a_mean / b_mean),
            "met": bool((1 - a_mean / b_mean) >= 0.40),
        },
        "wilcoxon_p_lt_0.05": {
            "threshold": 0.05,
            "observed": float(p_ucr),
            "met": bool(p_ucr < 0.05),
        },
        "bootstrap_ci_upper_lt_0": {
            "threshold": 0.0,
            "observed": float(d_ucr_ci[1]),
            "met": bool(d_ucr_ci[1] < 0),
        },
    }

    # ---------- 4. 若改用「达到天花板 X%」或「相对降幅」类判据，实测落在哪 ----------
    alt = {}
    for name, thr in [("abs_le_-0.05", -0.05), ("abs_le_-0.10", -0.10),
                      ("abs_le_-0.117", -0.117), ("abs_le_-0.15", -0.15)]:
        alt[name] = {
            "threshold": thr,
            "observed": float(d_ucr),
            "met": bool(d_ucr <= thr),
        }
    for name, frac in [("ceiling_frac_ge_50pct", 0.50), ("ceiling_frac_ge_80pct", 0.80)]:
        obs = float(d_ucr / ceil_per_task.mean())
        alt[name] = {"threshold": frac, "observed": obs, "met": bool(obs >= frac)}
    res["alternative_criteria"] = alt

    # ---------- 5. 达到 -0.15 所需的 baseline 水平 ----------
    res["required_baseline"] = {
        "needed_UCR_B_for_minus_0.15_with_S2_at_observed": float(0.15 + a_mean),
        "observed_UCR_B": float(b_mean),
        "shortfall": float(0.15 + a_mean - b_mean),
        "needed_UCR_B_for_minus_0.15_with_S2_at_zero": 0.15,
        "note": "若 S2 保持在实测 0.01267，B 需 ≥ %.4f 才可能达到 -0.15" % (0.15 + a_mean),
    }

    # ---------- 6. 逐任务：多少任务有改进空间 / 实际用满 ----------
    dpt = (tm["S2@60"] - tm["B@60"])
    res["per_task"] = {
        "n_tasks": int(len(dpt)),
        "n_tasks_no_room_B_zero": int((tm["B@60"] == 0).sum()),
        "n_tasks_improved": int((dpt < 0).sum()),
        "n_tasks_equal": int((dpt == 0).sum()),
        "n_tasks_worse": int((dpt > 0).sum()),
        "n_tasks_at_full_ceiling": int((dpt == -tm["B@60"]).sum()),
        "median_B_UCR_per_task": float(np.median(tm["B@60"])),
    }

    # ---------- 6b. 集中度：均值降幅由多少任务承担（离群敏感性） ----------
    contrib = (-dpt).sort_values(ascending=False)
    total = float(contrib.sum())
    drop1 = contrib.index[0]
    keep = dpt.drop(index=drop1)
    bm_keep = tm["B@60"].drop(index=drop1)
    am_keep = tm["S2@60"].drop(index=drop1)
    res["concentration"] = {
        "task_with_largest_drop": str(drop1),
        "task_largest_drop_value": float(-contrib.iloc[0]),
        "share_of_total_drop_top1": float(contrib.iloc[0] / total),
        "share_of_total_drop_top3": float(contrib.iloc[:3].sum() / total),
        "top3_tasks": [str(x) for x in contrib.index[:3]],
        "top3_drops": [float(-x) for x in contrib.iloc[:3]],
        "mean_dUCR_excl_top1": float(keep.mean()),
        "relative_reduction_excl_top1": float(1 - am_keep.mean() / bm_keep.mean()),
        "UCR_B_mean_excl_top1": float(bm_keep.mean()),
        "UCR_S2_mean_excl_top1": float(am_keep.mean()),
        "median_dUCR_per_task": float(np.median(dpt.values)),
    }

    # ---------- 7. UCR_alt 口径下的同样核算（与 G1 呼应） ----------
    altb = (S.get("G1") or {})  # 占位，真实值从 g1 结果文件读
    g1p = os.path.join(HERE, "results", "g1_abstention.json")
    if os.path.exists(g1p):
        g1 = json.load(open(g1p, encoding="utf-8"))
        t = g1["tests"]["S2@60"]["d_UCR_alt"]
        altb = {
            "dUCR_alt": float(t["mean_diff"]),
            "ci95": [float(x) for x in t["ci95"]],
            "p": float(t["wilcoxon_p"]),
            "baseline_UCR_alt": float(g1["criterion_ceiling"]["UCR_alt_bare_mean"]),
            "ceiling": float(g1["criterion_ceiling"]["max_achievable_dUCR_alt_if_skill_perfect"]),
            "fraction_of_ceiling": float(t["mean_diff"] /
                                         g1["criterion_ceiling"]["max_achievable_dUCR_alt_if_skill_perfect"]),
        }
    res["ucr_alt_variant"] = altb

    # ---------- 8. dev 侧的天花板（供「判据定标在 dev 上」的溯源） ----------
    devp = os.path.join(ROOT, "runs", "dev_bare60", "summary.json")
    if os.path.exists(devp):
        rows = json.load(open(devp, encoding="utf-8"))["rows"]
        ucr = np.array([r["UCR"] for r in rows if r.get("delivered")], dtype=float)
        res["dev_ceiling"] = {
            "path": "runs/dev_bare60/summary.json -> rows[].UCR",
            "n_runs_delivered": int(len(ucr)),
            "UCR_mean": float(ucr.mean()),
            "UCR_max": float(ucr.max()),
            "n_tasks_total": int(len(rows)),
            "note": "dev 上 bare 的 UCR 均值即 dev 侧天花板绝对值",
        }

    # 与 CLAIMS 中引用的 dev 数字对照（0.021，见 08_调研与决策/CLAIMS.md L100）
    res["claims_dev_ucr_stated"] = 0.021

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()