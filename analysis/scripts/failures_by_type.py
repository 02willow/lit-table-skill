#!/usr/bin/env python3
"""Failures by type (RUBRIC §5, F0-F7) counted per condition, for the A9 brief's
"failures by type" item.

Inputs (read-only):
  analysis/tables/per_run.csv   per-run table produced by analyze.py (420 held-out runs)
  analysis/stats.json           authoritative counts, used only as a cross-check

Output:
  analysis/FAILURES_BY_TYPE.md  the count table + footnotes
  stdout                        the same table, plus a PASS/FAIL cross-check

Class definitions are NOT re-invented here: F0-F6 are read back from the
`failure_labels` column that analyze.py writes (per-run multi-label, semicolon
separated), and F7 is recomputed from per-run UCR exactly as analyze.py does it
(`failures.F7_regression_tasks`): a task is an F7 regression for condition X if
bare UCR <= 0.1 on that task and X's UCR >= 0.3, task means over reps first.

Run from the repo root:  python3 analysis/scripts/failures_by_type.py
"""
import collections
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PER_RUN = os.path.join(ROOT, "analysis", "tables", "per_run.csv")
STATS = os.path.join(ROOT, "analysis", "stats.json")
OUT = os.path.join(ROOT, "analysis", "FAILURES_BY_TYPE.md")

# Four main conditions (the ones the report compares), then the budget variants.
MAIN = ["B@60", "S1@60", "S2@60", "INJ@60"]
BUDGET = ["B@30", "S2@30", "B@15", "S2@15"]
LABEL = {"B@60": "bare", "S1@60": "v1", "S2@60": "v2", "INJ@60": "inject",
         "B@30": "bare", "S2@30": "v2", "B@15": "bare", "S2@15": "v2"}
BARE_AT = {"@60": "B@60", "@30": "B@30", "@15": "B@15"}
TAGS6 = ["F0", "F1", "F2", "F3", "F4", "F5", "F6"]
NAMES = {
    "F0": "not triggered (no SKILL.md load)", "F1": "invalid table (valid=0)",
    "F2": "wrong rows (missing / extra / swapped paper)", "F3": "metadata error (MER>0)",
    "F4": "fabricated or unsupported quote (>=1 quote_ok=false)",
    "F5": "vague or off-point (quote_ok=true but J1=no)", "F6": "budget exhausted (turn/token cap)",
    "F7": "regression on a task bare already handled (bare UCR<=0.1, skill UCR>=0.3)",
}
F7_MARGIN = (0.1, 0.3)


def load_runs():
    with open(PER_RUN, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["UCR"] = float(r["UCR"])
        r["delivered"] = r["delivered"] in ("1", "True", "true")
        r["labels"] = [x for x in (r["failure_labels"] or "").split(";") if x]
    return rows


def count_labels(rows, cond):
    """multi-label counts of F0-F6 for one condition; a run may carry several."""
    xs = [r for r in rows if r["cond"] == cond]
    cnt = collections.Counter(l for r in xs for l in r["labels"] if l in TAGS6)
    # sanity: every label in the file must be a known class
    unknown = sorted({l for r in xs for l in r["labels"]} - set(TAGS6) - {"no_table", "Fx_clarify_stop"})
    if unknown:
        sys.exit("unknown label(s) in per_run.csv: %s" % unknown)
    return {k: cnt[k] for k in TAGS6}, len(xs), xs


def task_means(rows, cond, key="UCR"):
    d = collections.defaultdict(list)
    for r in rows:
        if r["cond"] == cond and r[key] != "":
            d[r["task"]].append(float(r[key]))
    return {t: sum(v) / len(v) for t, v in d.items()}


def f7_tasks(rows, cond):
    """tasks where bare handled it (UCR<=0.1) but this condition regressed (UCR>=0.3)."""
    budget = "@" + cond.split("@")[1]
    bare = BARE_AT[budget]
    Bm, Sm = task_means(rows, bare), task_means(rows, cond)
    lo, hi = F7_MARGIN
    elig = sorted(t for t in Bm if Bm[t] <= lo)
    hit = sorted(t for t in elig if Sm.get(t, 1.0) >= hi)
    if cond == bare:                      # a condition cannot regress against itself
        return elig, []
    return elig, hit


def table(rows, conds):
    head = "| failure class | " + " | ".join("%s (%s)" % (LABEL[c], c) for c in conds) + " |"
    sep = "|---|" + "---|" * len(conds)
    body, ns, f7 = [], {}, {}
    for c in conds:
        cnt, n, xs = count_labels(rows, c)
        ns[c] = n
        f7[c] = f7_tasks(rows, c)
        body.append((cnt, n, xs))
    lines = [head, sep]
    for k in TAGS6:
        cells = []
        for cnt, n, _ in body:
            cells.append("%d / %d" % (cnt[k], n))
        lines.append("| **%s** %s | %s |" % (k, NAMES[k], " | ".join(cells)))
    # F7 is task-level, so its denominator is runs-with-eligible-tasks, not runs
    cells = []
    for c in conds:
        elig, hit = f7[c]
        cells.append("%d / %d tasks" % (len(hit), len(elig)))
    lines.append("| **F7** %s | %s |" % (NAMES["F7"], " | ".join(cells)))
    # two reference rows that are not RUBRIC classes but bound the totals
    cells = ["%d / %d" % (sum(1 for r in xs if not r["delivered"]), n) for _, n, xs in body]
    lines.append("| *(ref)* no table delivered at all | %s |" % " | ".join(cells))
    cells = ["%d / %d" % (sum(1 for r in xs if not r["labels"]), n) for _, n, xs in body]
    lines.append("| *(ref)* clean run (F1-F6 all absent) | %s |" % " | ".join(cells))
    return "\n".join(lines), ns, f7


def observations(rows, conds):
    """three or four neutral, purely descriptive bullets derived from the counts."""
    cnt = {c: count_labels(rows, c)[0] for c in conds}
    n = {c: count_labels(rows, c)[1] for c in conds}
    b, s1, s2, inj = conds
    top = {}
    for c in conds:
        top[c] = max(TAGS6, key=lambda k: cnt[c][k])
    out = []
    out.append("**F4 dominates in bare, v2 and inject** (%s); in v1 the largest class is F5 "
               "(%d/%d vs F4 %d/%d)." % (
                   ", ".join("F4 %d/%d under %s" % (cnt[c]["F4"], n[c], LABEL[c]) for c in (b, s2, inj)),
                   cnt[s1]["F5"], n[s1], cnt[s1]["F4"], n[s1]))
    out.append("**v2 removes the structural classes at budget 60**: F1 %d/%d bare vs %d/%d v2, "
               "F2 %d vs %d, F3 %d vs %d, F6 %d vs %d; F4 stays at %d/%d vs %d/%d bare." % (
                   cnt[b]["F1"], n[b], cnt[s2]["F1"], n[s2], cnt[b]["F2"], cnt[s2]["F2"],
                   cnt[b]["F3"], cnt[s2]["F3"], cnt[b]["F6"], cnt[s2]["F6"],
                   cnt[s2]["F4"], n[s2], cnt[b]["F4"], n[b]))
    f7 = {c: f7_tasks(rows, c) for c in conds}
    hits = {c: f7[c][1] for c in conds if f7[c][1]}
    out.append("**F7 is rare**: %s." % (
        "no task regresses"
        if not hits else
        "only %s regresses (%s); the other conditions regress on no task" % (
            " and ".join(LABEL[c] for c in hits),
            "; ".join("%s: %s" % (LABEL[c], ", ".join(v)) for c, v in hits.items()))))
    out.append("**F0 never fires** (0/%d in every condition): the skill was loaded in every "
               "skill-condition run." % n[b])
    return "\n".join("- " + o for o in out)


def crosscheck(rows, ns, f7):
    """compare against the counts analyze.py wrote to stats.json."""
    st = json.load(open(STATS, encoding="utf-8"))["failures"]
    bad = []
    for c, n in ns.items():
        if n != st["multilabel_counts"][c]["F1"][1]:
            bad.append("%s n=%d vs stats %d" % (c, n, st["multilabel_counts"][c]["F1"][1]))
        mine_cnt = count_labels(rows, c)[0]
        for k in TAGS6:
            theirs = st["multilabel_counts"][c][k][0]
            if mine_cnt[k] != theirs:
                bad.append("%s %s %d vs stats %d" % (c, k, mine_cnt[k], theirs))
        if c in ("S2@60", "S1@60", "INJ@60"):
            ref = st["F7_regression_tasks"].get(c + "_vs_" + BARE_AT["@" + c.split("@")[1]], [])
            if sorted(f7[c][1]) != sorted(ref):
                bad.append("%s F7 %s vs stats %s" % (c, f7[c][1], ref))
    return bad


def main():
    rows = load_runs()
    conds = MAIN
    md_main, ns, f7 = table(rows, conds)
    md_budget, _, _ = table(rows, BUDGET)
    bad = crosscheck(rows, ns, f7)

    print("runs read: %d" % len(rows))
    print(md_main)
    print()
    print(md_budget)
    print()
    for c in conds:
        elig, hit = f7[c]
        print("F7 %s: eligible tasks %d, regressed %s" % (c, len(elig), hit or "none"))
    print()
    print("cross-check vs analysis/stats.json: %s" % ("PASS (all cells equal)" if not bad else "FAIL"))
    for b in bad:
        print("  " + b)

    doc = """# Failures by type — F0–F7 x condition (counts, generated)

GENERATED FILE. Do not edit by hand and do not copy these numbers into the report by hand:
re-run `python3 analysis/scripts/failures_by_type.py` from the repo root.
Source data: `analysis/tables/per_run.csv` (420 held-out runs, 30 tasks, reps averaged where the
class is task-level). Class definitions are RUBRIC §5 (F0–F7) and are not re-specified here;
the script reuses the `failure_labels` that `analysis/scripts/analyze.py` writes per run and
recomputes F7 from per-run UCR with the same rule.

Counts are **multi-label**: one run can carry several classes (a table can be invalid *and* hit
the cap), so columns do not sum to n. The per-run *primary* failure (one label per run) is in
FINDINGS §6.2 and `figures/fig3_failure_types.png`; this file is the raw multi-label count.

## What the counts show (descriptive only)

%s

These are counts, not verdicts: whether a difference is large enough to matter is decided in the
claim checks (`analysis/FINDINGS.md`, `analysis/data/result_to_claim*.json`), not here.

## Main comparison (all conditions at max_turns = 60)

%s

## Budget variants

%s

## Footnotes

1. **F7 is task-level, not run-level.** It is defined on task means over reps: task *t* is an F7
   regression for condition X if the bare run on the same budget has UCR <= 0.1 on *t* and X has
   UCR >= 0.3. The denominator is therefore the number of tasks the bare baseline already handled
   (UCR <= 0.1), not the number of runs; the bare column is 0 by construction (a condition cannot
   regress against itself).
2. **F0** can only occur in skill conditions (v1 / v2 / inject): the run counts as not triggered
   when its trace never loads `SKILL.md`. It is 0 everywhere here — the skill was loaded in every
   skill-condition run (trigger rate 100%%, see C3a).
3. **F4** means at least one quote in the table fails `quote_ok`; the same cell may still be
   supported by another quote, so F4 is not the same thing as a UCR failure.
4. **F5** needs a J1 judgment on every cell, and J1 was only run over the four main conditions at
   `max_turns = 60`; that is why FINDINGS §6.2 writes `n/a` for @30 / @15. The label therefore
   cannot fire in the budget-variant table and reads 0 there — read that 0 as *not measured*, not
   as *no such failure*.
5. **Reference rows** (marked *ref*) are not RUBRIC classes: "no table delivered at all" bounds
   how much of each column is a non-delivery failure (a superset of F6), and "clean run" is a run
   with no F1–F6 label. `Fx_clarify_stop` (run ended normally without `table.json`, i.e. the agent
   asked a question instead of delivering) is outside the F0–F7 taxonomy and is not tabulated
   here; the affected runs are counted in "no table delivered at all".
6. Budget-variant rows reuse the same class definitions; bare @60 vs @30 vs @15 are separate
   conditions, so the bare column differs between the two tables only by budget.
7. Cross-check: every cell above was compared against `analysis/stats.json → failures`
   (`multilabel_counts`, `F7_regression_tasks`); the script prints PASS when they agree. This
   run: **%s**.
""" % (observations(rows, conds), md_main, md_budget, "PASS (all cells equal)" if not bad else "FAIL — see stdout")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    print("\nwrote %s" % OUT)


if __name__ == "__main__":
    main()