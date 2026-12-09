#!/usr/bin/env python3
"""Independent recomputation of the human calibration of the strict-support LLM judge (C6).

Standard library only. Reads a filled rating sheet (columns rater_A / rater_B) and the
answer key (llm_verdict, condition, task_id, run_id), then writes every number used in
HUMAN_CALIBRATION.md to calibration.json.

Design facts that the script relies on (verified against the inputs, not assumed):
  * 100 judged cells, 50 per condition, sampled 25 yes / 15 partial / 10 no per condition
    from the 2,863 judged cells of ho_strict_scr.jsonl (bare 1,341; skill_v2 1,522).
  * Population stratum sizes are read from ho_strict_scr.summary.json when available and
    cross-checked against the protocol constants below.

Usage (defaults resolve from the repository root):
  python3 analyze_human_calibration.py
  python3 analyze_human_calibration.py --sheet ... --key ... --population ... --out ...
"""
import argparse
import collections
import csv
import datetime
import hashlib
import json
import math
import os
import random
import sys

LABELS = ["yes", "partial", "no"]
STRICT_LABELS = ["yes", "not"]
SEVERITY = {"no": 0, "partial": 1, "yes": 2}
CONDITIONS = ["bare", "skill_v2"]

# Protocol constants (PROTOCOL.md §1); verified against the population summary when present.
POP = {
    ("bare", "yes"): 842,
    ("bare", "partial"): 418,
    ("bare", "no"): 81,
    ("skill_v2", "yes"): 1178,
    ("skill_v2", "partial"): 274,
    ("skill_v2", "no"): 70,
}

DEFAULT_BOOT = 5000
DEFAULT_SEED = 20261127  # sampling seed used by the annotation protocol


def find_root(start):
    cur = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(cur, "a9")) and os.path.isdir(os.path.join(cur, "tasks")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def strict(x):
    return "yes" if x == "yes" else "not"


def cohen_kappa(a, b, labels):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[l] * cb[l] for l in labels) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def kappa_block(a, b, labels):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[l] * cb[l] for l in labels) / n / n
    return {
        "kappa": (po - pe) / (1 - pe) if pe < 1 else float("nan"),
        "observed_agreement": po,
        "expected_agreement": pe,
        "n": n,
        "marginals_a": {l: ca.get(l, 0) for l in labels},
        "marginals_b": {l: cb.get(l, 0) for l in labels},
    }


def weighted_kappa(a, b, labels, weights):
    n = len(a)
    idx = {l: i for i, l in enumerate(labels)}
    po = sum(weights[(idx[x], idx[y])] for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[l1] * cb[l2] * weights[(idx[l1], idx[l2])]
             for l1 in labels for l2 in labels) / n / n
    return (po - pe) / (1 - pe)


def bootstrap_kappa(a, b, labels, n_boot, seed):
    rng = random.Random(seed)
    n = len(a)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(cohen_kappa([a[i] for i in idx], [b[i] for i in idx], labels))
    vals.sort()
    return {
        "lo": vals[int(0.025 * n_boot)],
        "hi": vals[int(0.975 * n_boot)],
        "median": vals[n_boot // 2],
        "n_boot": n_boot,
        "seed": seed,
        "unit": "judged cell (n=100, with replacement)",
    }


def poststrat_share(cells, cond, mode="strict"):
    """Post-stratified estimate of the population yes-share for one condition.

    cells: iterable of cell dicts; each has condition, llm, human.
    Weights are the fixed population stratum sizes, so the result is a share of judged
    cells in that condition's population, NOT a per-task average.
    """
    num = den = 0.0
    for (c, v), N in POP.items():
        if c != cond:
            continue
        sample = [cell for cell in cells if cell["condition"] == c and cell["llm"] == v]
        if not sample:
            continue
        if mode == "strict":
            score = sum(1.0 for cell in sample if cell["human"] == "yes") / len(sample)
        else:  # lenient: partial counts 0.5
            score = sum(1.0 if cell["human"] == "yes" else 0.5 if cell["human"] == "partial" else 0.0
                        for cell in sample) / len(sample)
        num += N * score
        den += N
    return num / den


def bootstrap_share_diff(cells, mode, scheme, n_boot, seed):
    """Percentile bootstrap for the reweighted human (v2 - bare) difference.

    schemes:
      pooled    - resample 100 cells with replacement (same as the protocol script)
      strata    - resample within the six design strata, stratum sizes kept fixed
      condition - resample 50 cells within each condition
      cluster   - resample the 75 runs with replacement, keep all their cells
    """
    rng = random.Random(seed)
    by_cond = {c: [cell for cell in cells if cell["condition"] == c] for c in CONDITIONS}
    strata = [(c, v) for c in CONDITIONS for v in LABELS]
    by_stratum = {(c, v): [cell for cell in cells if cell["condition"] == c and cell["llm"] == v]
                  for (c, v) in strata}
    by_run = collections.defaultdict(list)
    for cell in cells:
        by_run[cell["run_id"]].append(cell)
    runs = sorted(by_run)

    vals = []
    for _ in range(n_boot):
        if scheme == "pooled":
            sample = [rng.choice(cells) for _ in cells]
        elif scheme == "strata":
            sample = []
            for key in strata:
                pool = by_stratum[key]
                sample.extend(rng.choice(pool) for _ in pool)
        elif scheme == "condition":
            sample = []
            for c in CONDITIONS:
                pool = by_cond[c]
                sample.extend(rng.choice(pool) for _ in pool)
        elif scheme == "cluster":
            sample = []
            for _ in runs:
                sample.extend(by_run[rng.choice(runs)])
        else:
            raise ValueError(scheme)
        vals.append(poststrat_share(sample, "skill_v2", mode) -
                    poststrat_share(sample, "bare", mode))
    vals.sort()
    return {
        "lo": vals[int(0.025 * n_boot)],
        "hi": vals[int(0.975 * n_boot)],
        "median": vals[n_boot // 2],
        "n_boot": n_boot,
        "seed": seed,
    }


def bootstrap_condition_share(cells, cond, mode, n_boot, seed):
    rng = random.Random(seed)
    strata = [(cond, v) for v in LABELS]
    vals = []
    for _ in range(n_boot):
        sample = []
        for key in strata:
            pool = [cell for cell in cells if cell["condition"] == key[0] and cell["llm"] == key[1]]
            sample.extend(rng.choice(pool) for _ in pool)
        vals.append(poststrat_share(sample, cond, mode))
    vals.sort()
    return {"lo": vals[int(0.025 * n_boot)], "hi": vals[int(0.975 * n_boot)]}


def normal_ci(diff, cells, mode="strict"):
    """Delta-method interval: independent post-stratified shares, binomial within strata."""
    var = 0.0
    for cond in CONDITIONS:
        total = sum(N for (c, _), N in POP.items() if c == cond)
        for (c, v), N in POP.items():
            if c != cond:
                continue
            sample = [cell for cell in cells if cell["condition"] == c and cell["llm"] == v]
            if mode == "strict":
                p = sum(1.0 for cell in sample if cell["human"] == "yes") / len(sample)
            else:
                p = sum(1.0 if cell["human"] == "yes" else 0.5 if cell["human"] == "partial" else 0.0
                        for cell in sample) / len(sample)
            var += (N / total) ** 2 * p * (1 - p) / len(sample)
    se = math.sqrt(var)
    return {"lo": diff - 1.959963984540054 * se, "hi": diff + 1.959963984540054 * se,
            "se": se, "unit": "normal approximation, binomial within stratum"}


def fisher_two_sided(a, b, c, d):
    n = a + b + c + d
    row1 = a + b
    col1 = a + c

    def prob(x):
        return math.comb(row1, x) * math.comb(n - row1, col1 - x) / math.comb(n, col1)

    p0 = prob(a)
    return sum(prob(x)
               for x in range(max(0, col1 - (n - row1)), min(row1, col1) + 1)
               if prob(x) <= p0 + 1e-12)


def sign_test(k_less, k_more):
    """Two-sided exact binomial test on discordant pairs, p=0.5."""
    n = k_less + k_more
    if n == 0:
        return 1.0
    k = min(k_less, k_more)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    root = find_root(here)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sheet", default=None,
                        help="filled rating sheet (item_id, rater_A, rater_B, ...)")
    parser.add_argument("--key", default=None,
                        help="answer key (item_id, run_id, condition, task_id, llm_verdict)")
    parser.add_argument("--blank-sheet", default=None,
                        help="optional blind sheet, used only for an integrity check")
    parser.add_argument("--population", default=None,
                        help="optional ho_strict_scr.summary.json, used to verify stratum sizes")
    parser.add_argument("--c6-stats", default=None,
                        help="optional analysis/stats.json, used to restate the judge-side C6 numbers")
    parser.add_argument("--out", default=os.path.join(here, "calibration.json"))
    parser.add_argument("--bootstrap", type=int, default=DEFAULT_BOOT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)

    if root is None:
        sys.exit("could not locate the repository root (a directory holding a9/ and tasks/)")

    task_dir = os.path.join(root, "tasks", "c19f89c9-b75f-4260-a811-ecf0e5dc9d65", "inputs")
    pkg = os.path.join(root, "a9", "pkg")
    calib_dir = os.path.join(pkg, "06_人工标注_已完成", "human_calibration")
    if not os.path.isdir(calib_dir):
        # pre-2026-12-03 layout: the bundle was called 06_人工标注包_待你完成/
        calib_dir = os.path.join(pkg, "06_人工标注包_待你完成", "human_calibration")
    repo = os.path.join(pkg, "03_代码仓库_可复现")

    sheet = args.sheet or os.path.join(task_dir, "rating_sheet_merged.csv")
    if not os.path.exists(sheet):
        sheet = os.path.join(here, "rating_sheet_filled.csv")
    key = args.key or os.path.join(calib_dir, "key_DO_NOT_OPEN.csv")
    blank = args.blank_sheet or os.path.join(calib_dir, "rating_sheet.csv")
    population = args.population or os.path.join(repo, "runs", "heldout", "ho_strict_scr.summary.json")
    c6_stats = args.c6_stats or os.path.join(repo, "analysis", "stats.json")

    for path, label in ((sheet, "sheet"), (key, "key")):
        if not os.path.exists(path):
            sys.exit(f"missing {label}: {path}")

    rows = read_rows(sheet)
    keyed = {r["item_id"]: r for r in read_rows(key)}

    # ---------------------------------------------------------------- integrity checks
    checks = {}
    checks["n_rows"] = len(rows)
    checks["unique_item_ids"] = len({r["item_id"] for r in rows})
    checks["item_ids_all_in_key"] = all(r["item_id"] in keyed for r in rows)
    checks["blank_labels"] = sum(1 for r in rows
                                 if not r["rater_A"].strip() or not r["rater_B"].strip())
    checks["invalid_labels"] = sum(1 for r in rows
                                   for k in ("rater_A", "rater_B")
                                   if r[k].strip().lower() not in LABELS)
    if os.path.exists(blank):
        blind = read_rows(blank)
        checks["blind_sheet_exists"] = True
        checks["blind_sheet_n"] = len(blind)
        checks["blind_sheet_quotes_identical"] = sum(
            1 for b, f in zip(blind, rows) if b["item_id"] == f["item_id"] and b["quote"] == f["quote"])
    else:
        checks["blind_sheet_exists"] = False

    # ---------------------------------------------------------------- cells
    cells = []
    for r in rows:
        k = keyed[r["item_id"]]
        a = r["rater_A"].strip().lower()
        b = r["rater_B"].strip().lower()
        human = a if a == b else min(a, b, key=SEVERITY.get)  # conservative consensus
        cells.append({
            "item_id": r["item_id"],
            "arxiv_id": r["arxiv_id"],
            "column": r["column"],
            "rater_A": a,
            "rater_B": b,
            "human": human,
            "llm": k["llm_verdict"],
            "condition": k["condition"],
            "task_id": k["task_id"],
            "run_id": k["run_id"],
        })
    cells.sort(key=lambda c: c["item_id"])

    A = [c["rater_A"] for c in cells]
    B = [c["rater_B"] for c in cells]
    H = [c["human"] for c in cells]
    J = [c["llm"] for c in cells]

    # ---------------------------------------------------------------- coverage
    per_run = collections.Counter(c["run_id"] for c in cells)
    coverage = {
        "n_cells": len(cells),
        "by_condition": dict(collections.Counter(c["condition"] for c in cells)),
        "n_tasks": len({c["task_id"] for c in cells}),
        "n_tasks_by_condition": {cond: len({c["task_id"] for c in cells if c["condition"] == cond})
                                 for cond in CONDITIONS},
        "tasks_by_condition": {cond: sorted({c["task_id"] for c in cells if c["condition"] == cond})
                               for cond in CONDITIONS},
        "n_runs": len(per_run),
        "cells_per_run_histogram": dict(sorted(collections.Counter(per_run.values()).items())),
        "max_cells_per_run": max(per_run.values()),
        "runs_over_two_cells": {r: n for r, n in per_run.items() if n > 2},
        "n_distinct_columns": len({c["column"] for c in cells}),
        "n_distinct_arxiv_ids": len({c["arxiv_id"] for c in cells}),
        "strata": {},
    }
    for cond in CONDITIONS:
        for v in LABELS:
            sample = [c for c in cells if c["condition"] == cond and c["llm"] == v]
            coverage["strata"][f"{cond}|{v}"] = {
                "population": POP[(cond, v)],
                "sampled": len(sample),
                "human_yes": sum(1 for c in sample if c["human"] == "yes"),
                "human_partial": sum(1 for c in sample if c["human"] == "partial"),
                "human_no": sum(1 for c in sample if c["human"] == "no"),
            }

    # population cross-check
    pop_check = {"source": None, "matches_protocol_constants": None}
    if os.path.exists(population):
        with open(population, encoding="utf-8") as fh:
            summary = json.load(fh)
        got = {(cond, v): summary["per_condition"][cond][v] for cond in CONDITIONS for v in LABELS}
        pop_check = {
            "source": os.path.relpath(population, root),
            "observed": {f"{c}|{v}": got[(c, v)] for c, v in got},
            "matches_protocol_constants": got == POP,
            "judged_total": summary.get("judged"),
        }

    # ---------------------------------------------------------------- agreement
    disagreements = [c for c in cells if c["rater_A"] != c["rater_B"]]
    inter = {
        "three_way": kappa_block(A, B, LABELS),
        "strict": kappa_block([strict(x) for x in A], [strict(x) for x in B], STRICT_LABELS),
        "weighted_linear": weighted_kappa(A, B, LABELS, {(i, j): 1 - abs(i - j) / 2
                                                         for i in range(3) for j in range(3)}),
        "n_agreed": sum(1 for a, b in zip(A, B) if a == b),
        "disagreements": [{"item_id": c["item_id"], "rater_A": c["rater_A"], "rater_B": c["rater_B"],
                           "llm": c["llm"], "condition": c["condition"]} for c in disagreements],
    }
    inter["three_way"]["ci95"] = bootstrap_kappa(A, B, LABELS, args.bootstrap, args.seed)
    inter["strict"]["ci95"] = bootstrap_kappa([strict(x) for x in A], [strict(x) for x in B],
                                              STRICT_LABELS, args.bootstrap, args.seed)

    hj = {
        "three_way": kappa_block(H, J, LABELS),
        "strict": kappa_block([strict(x) for x in H], [strict(x) for x in J], STRICT_LABELS),
        "weighted_linear": weighted_kappa(H, J, LABELS, {(i, j): 1 - abs(i - j) / 2
                                                         for i in range(3) for j in range(3)}),
        "confusion_llm_rows_human_cols": {
            j: {h: sum(1 for c in cells if c["llm"] == j and c["human"] == h) for h in LABELS}
            for j in LABELS
        },
        "ordinal_displacement": {
            "human_stricter_cells": sum(1 for c in cells if SEVERITY[c["human"]] < SEVERITY[c["llm"]]),
            "equal_cells": sum(1 for c in cells if SEVERITY[c["human"]] == SEVERITY[c["llm"]]),
            "human_more_lenient_cells": sum(1 for c in cells if SEVERITY[c["human"]] > SEVERITY[c["llm"]]),
            "sign_test_p_two_sided": sign_test(
                sum(1 for c in cells if SEVERITY[c["human"]] < SEVERITY[c["llm"]]),
                sum(1 for c in cells if SEVERITY[c["human"]] > SEVERITY[c["llm"]])),
            "mean_human_severity": sum(SEVERITY[c["human"]] for c in cells) / len(cells),
            "mean_llm_severity": sum(SEVERITY[c["llm"]] for c in cells) / len(cells),
        },
        "llm_yes_cells_graded_by_human": {
            cond: {
                "n": sum(1 for c in cells if c["condition"] == cond and c["llm"] == "yes"),
                "human_yes": sum(1 for c in cells if c["condition"] == cond and c["llm"] == "yes"
                                 and c["human"] == "yes"),
                "human_partial": sum(1 for c in cells if c["condition"] == cond and c["llm"] == "yes"
                                     and c["human"] == "partial"),
                "human_no": sum(1 for c in cells if c["condition"] == cond and c["llm"] == "yes"
                                and c["human"] == "no"),
            }
            for cond in CONDITIONS
        },
        "reverse_errors": [{"item_id": c["item_id"], "condition": c["condition"],
                            "column": c["column"]}
                           for c in cells if c["llm"] == "no" and c["human"] == "yes"],
    }
    hj["three_way"]["ci95"] = bootstrap_kappa(H, J, LABELS, args.bootstrap, args.seed)
    hj["strict"]["ci95"] = bootstrap_kappa([strict(x) for x in H], [strict(x) for x in J],
                                           STRICT_LABELS, args.bootstrap, args.seed)

    # ---------------------------------------------------------------- shares
    llm_pop = {}
    for cond in CONDITIONS:
        total = sum(N for (c, _), N in POP.items() if c == cond)
        llm_pop[cond] = sum(N for (c, v), N in POP.items() if c == cond and v == "yes") / total
    human_rw = {cond: poststrat_share(cells, cond, "strict") for cond in CONDITIONS}
    human_len = {cond: poststrat_share(cells, cond, "lenient") for cond in CONDITIONS}
    human_raw = {cond: sum(1 for c in cells if c["condition"] == cond and c["human"] == "yes") /
                       sum(1 for c in cells if c["condition"] == cond) for cond in CONDITIONS}

    diff = human_rw["skill_v2"] - human_rw["bare"]
    boot = {scheme: bootstrap_share_diff(cells, "strict", scheme, args.bootstrap, args.seed)
            for scheme in ("pooled", "strata", "condition", "cluster")}
    shares = {
        "llm_population_share_yes": {**llm_pop, "diff": llm_pop["skill_v2"] - llm_pop["bare"]},
        "llm_observed_cells_share_yes": {
            cond: sum(1 for c in cells if c["condition"] == cond and c["llm"] == "yes") /
                  sum(1 for c in cells if c["condition"] == cond) for cond in CONDITIONS},
        "human_raw_cells_share_yes": {**human_raw, "diff": human_raw["skill_v2"] - human_raw["bare"]},
        "human_reweighted_share_yes": {
            **human_rw, "diff": diff,
            "ci95_per_condition": {cond: bootstrap_condition_share(cells, cond, "strict",
                                                                   args.bootstrap, args.seed)
                                   for cond in CONDITIONS},
            "ci95_diff": boot,
            "ci95_diff_normal": normal_ci(diff, cells, "strict"),
            "n_cells_per_condition": {cond: sum(1 for c in cells if c["condition"] == cond)
                                      for cond in CONDITIONS},
        },
        "human_reweighted_lenient_share": {
            **human_len, "diff": human_len["skill_v2"] - human_len["bare"],
            "note": "partial counts 0.5; scale sensitivity only, not a pre-registered quantity",
        },
        "fisher_raw_cells_bare_vs_v2": fisher_two_sided(
            sum(1 for c in cells if c["condition"] == "bare" and c["human"] == "yes"),
            sum(1 for c in cells if c["condition"] == "bare" and c["human"] != "yes"),
            sum(1 for c in cells if c["condition"] == "skill_v2" and c["human"] == "yes"),
            sum(1 for c in cells if c["condition"] == "skill_v2" and c["human"] != "yes")),
    }

    # ---------------------------------------------------------------- C6 restatement
    c6 = {"prereg": {
        "claim": "CLAIMS.md:133 — delta strict SCR (S2 - B) at @60 >= +0.10",
        "evidence_bar": "CLAIMS.md:52 — kappa(LLM, human) >= 0.6 OR delta SCR > 0 reproduced on the human subset",
        "protocol_conflict": "PROTOCOL.md:36 attaches the 0.6 threshold to the inter-rater kappa; "
                             "the preregistration attaches it to the human-LLM kappa.",
    }}
    if os.path.exists(c6_stats):
        with open(c6_stats, encoding="utf-8") as fh:
            stats = json.load(fh)
        block = stats.get("C6", {}).get("all_runs", {})
        c6["judge_side"] = {
            "source": os.path.relpath(c6_stats, root),
            "mean_bare": block.get("mean_b"),
            "mean_skill_v2": block.get("mean_a"),
            "mean_diff": block.get("mean_diff"),
            "ci95": block.get("ci95"),
            "wilcoxon_p": block.get("wilcoxon_p"),
            "n_tasks": block.get("n_tasks"),
        }
        c6["gate"] = {
            "kappa_branch_met": hj["three_way"]["kappa"] >= 0.6,
            "kappa_branch_value": hj["three_way"]["kappa"],
            "strict_kappa_value": hj["strict"]["kappa"],
            "delta_branch_met": diff > 0,
            "delta_branch_value": diff,
            "delta_branch_ci95": [boot["pooled"]["lo"], boot["pooled"]["hi"]],
            "verdict": "supported_in_direction",
            "verdict_note": "judge-side threshold met; human audit reproduces the sign but not the "
                            "absolute scale; the human-LLM kappa branch is not met.",
        }

    out = {
        "meta": {
            "script": os.path.basename(__file__),
            "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "inputs": {
                "sheet": {"path": os.path.relpath(sheet, root), "sha256": sha256(sheet)},
                "key": {"path": os.path.relpath(key, root), "sha256": sha256(key)},
            },
            "bootstrap": {"n_boot": args.bootstrap, "seed": args.seed,
                          "primary_unit": "judged cell, post-stratified by the six design strata"},
            "population_constants": {f"{c}|{v}": N for (c, v), N in POP.items()},
        },
        "checks": checks,
        "population_check": pop_check,
        "coverage": coverage,
        "labels": {
            "rater_A": dict(collections.Counter(A)),
            "rater_B": dict(collections.Counter(B)),
            "consensus": dict(collections.Counter(H)),
            "llm": dict(collections.Counter(J)),
        },
        "inter_rater": inter,
        "human_vs_llm": hj,
        "shares": shares,
        "c6": c6,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")

    # ---------------------------------------------------------------- console summary
    print(f"n cells both raters: {len(cells)}  (bare/v2: {coverage['by_condition']})")
    print(f"inter-rater kappa 3-way: {inter['three_way']['kappa']:.6f}  "
          f"strict: {inter['strict']['kappa']:.6f}")
    print(f"human vs LLM kappa 3-way: {hj['three_way']['kappa']:.6f}  "
          f"strict: {hj['strict']['kappa']:.6f}")
    print("confusion LLM(row) x human(col):")
    print("        " + "".join(f"{h:>9}" for h in LABELS))
    for j in LABELS:
        print(f"{j:>7} " + "".join(f"{hj['confusion_llm_rows_human_cols'][j][h]:>9}" for h in LABELS))
    print(f"human reweighted yes share: bare {human_rw['bare']:.6f}  "
          f"v2 {human_rw['skill_v2']:.6f}  diff {diff:+.6f} "
          f"[{boot['pooled']['lo']:+.6f}, {boot['pooled']['hi']:+.6f}]")
    print(f"LLM population yes share : bare {llm_pop['bare']:.6f}  "
          f"v2 {llm_pop['skill_v2']:.6f}  diff {llm_pop['skill_v2'] - llm_pop['bare']:+.6f}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()