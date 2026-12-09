#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G2 补：把 J2 分析对齐到正文口径（task 级加权），并给出两种加权下的对照。

正文/stats.json 的 J2 条件均值 = 先按 task 求均值、再对 30 个任务求平均（analyze.py L110-113），
且 J2_delivered 只计 delivered==1 的 run（L114-116）。G2 主脚本的 4.7317 / 4.2135 是 run 级算术均值，
口径不同不可直接与正文 4.66 / 4.21 对比。本补算给出两者对照，只读不写。
输出 analysis_extra/results/g2b_j2_weighting.json
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from a9stats import BOOT_IDX, boot_ci, paired, per_run_table, task_means  # noqa: E402

OUT = os.path.join(HERE, "results", "g2b_j2_weighting.json")
RUNS = per_run_table()
S = json.load(open(os.path.join(ROOT, "analysis", "stats.json"), encoding="utf-8"))


def main():
    res = {"definitions": {
        "run_level": "对全部有 J2 记录的 run 取算术均值（G2 主脚本口径，n=82/89）",
        "task_level": "先按 task 求均值、再对 30 个 task 求均值（analyze.py L110-113，正文口径）",
        "task_level_delivered": "同上但只计 delivered==1 的 run（analyze.py L114-116）",
    }}
    for c in ("B@60", "S2@60"):
        tm = task_means(RUNS, c, "J2")
        tmd = task_means(RUNS, c, "J2", only=lambda r: r["delivered"] == 1)
        runs = [r["J2"] for r in RUNS if r["cond"] == c and r["J2"] is not None]
        res[c] = {
            "n_runs_with_J2": len(runs),
            "run_level_mean": float(np.mean(runs)),
            "run_level_sd": float(np.std(runs, ddof=1)),
            "task_level_mean": float(np.mean(list(tm.values()))),
            "task_level_ci95": boot_ci([tm[t] for t in sorted(tm)], idx=BOOT_IDX)[0],
            "task_level_n_tasks": len(tm),
            "task_level_delivered_mean": float(np.mean(list(tmd.values()))),
            "task_level_delivered_n_tasks": len(tmd),
            "stats_json_J2_mean": S["conditions"][c]["J2"]["mean"],
            "stats_json_J2_delivered_mean": S["conditions"][c]["J2_delivered"]["mean"],
        }
    d_run = res["S2@60"]["run_level_mean"] - res["B@60"]["run_level_mean"]
    d_task = res["S2@60"]["task_level_mean"] - res["B@60"]["task_level_mean"]
    p = paired(RUNS, "S2@60", "B@60", "J2", only=lambda r: r["delivered"] == 1)
    res["gap"] = {
        "run_level_gap": float(d_run),
        "task_level_gap": float(d_task),
        "task_level_paired_delivered": {
            "mean_diff": float(p["mean_diff"]),
            "ci95": [float(x) for x in p["ci95"]],
            "wilcoxon_p": float(p["wilcoxon_p"]),
            "n_nonzero": int(p["n_nonzero"]),
            "d_z": float(p["d_z"]),
            "n_tasks": int(p["n_tasks"]),
        },
        "stats_json_dJ2_delivered": {
            "mean_diff": float(S["C1"]["dJ2_delivered"]["mean_diff"]),
            "ci95": [float(x) for x in S["C1"]["dJ2_delivered"]["ci95"]],
            "wilcoxon_p": float(S["C1"]["dJ2_delivered"]["wilcoxon_p"]),
        },
        "max_abs_reproduction_error": float(max(
            abs(res[c]["task_level_delivered_mean"] - S["conditions"][c]["J2_delivered"]["mean"])
            for c in ("B@60", "S2@60"))),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()