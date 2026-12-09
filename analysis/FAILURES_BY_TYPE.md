# Failures by type — F0–F7 x condition (counts, generated)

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

- **F4 dominates in bare, v2 and inject** (F4 62/90 under bare, F4 52/90 under v2, F4 26/60 under inject); in v1 the largest class is F5 (30/60 vs F4 16/60).
- **v2 removes the structural classes at budget 60**: F1 11/90 bare vs 0/90 v2, F2 1 vs 0, F3 7 vs 0, F6 10 vs 0; F4 stays at 52/90 vs 62/90 bare.
- **F7 is rare**: only v1 regresses (v1: H17); the other conditions regress on no task.
- **F0 never fires** (0/90 in every condition): the skill was loaded in every skill-condition run.

These are counts, not verdicts: whether a difference is large enough to matter is decided in the
claim checks (`analysis/FINDINGS.md`, `analysis/data/result_to_claim*.json`), not here.

## Main comparison (all conditions at max_turns = 60)

| failure class | bare (B@60) | v1 (S1@60) | v2 (S2@60) | inject (INJ@60) |
|---|---|---|---|---|
| **F0** not triggered (no SKILL.md load) | 0 / 90 | 0 / 60 | 0 / 90 | 0 / 60 |
| **F1** invalid table (valid=0) | 11 / 90 | 2 / 60 | 0 / 90 | 1 / 60 |
| **F2** wrong rows (missing / extra / swapped paper) | 1 / 90 | 0 / 60 | 0 / 90 | 1 / 60 |
| **F3** metadata error (MER>0) | 7 / 90 | 0 / 60 | 0 / 90 | 1 / 60 |
| **F4** fabricated or unsupported quote (>=1 quote_ok=false) | 62 / 90 | 16 / 60 | 52 / 90 | 26 / 60 |
| **F5** vague or off-point (quote_ok=true but J1=no) | 42 / 90 | 30 / 60 | 42 / 90 | 21 / 60 |
| **F6** budget exhausted (turn/token cap) | 10 / 90 | 1 / 60 | 0 / 90 | 1 / 60 |
| **F7** regression on a task bare already handled (bare UCR<=0.1, skill UCR>=0.3) | 0 / 23 tasks | 1 / 23 tasks | 0 / 23 tasks | 0 / 23 tasks |
| *(ref)* no table delivered at all | 7 / 90 | 2 / 60 | 1 / 90 | 0 / 60 |
| *(ref)* clean run (F1-F6 all absent) | 12 / 90 | 17 / 60 | 22 / 90 | 22 / 60 |

## Budget variants

| failure class | bare (B@30) | v2 (S2@30) | bare (B@15) | v2 (S2@15) |
|---|---|---|---|---|
| **F0** not triggered (no SKILL.md load) | 0 / 30 | 0 / 30 | 0 / 30 | 0 / 30 |
| **F1** invalid table (valid=0) | 4 / 30 | 1 / 30 | 1 / 30 | 0 / 30 |
| **F2** wrong rows (missing / extra / swapped paper) | 0 / 30 | 0 / 30 | 0 / 30 | 0 / 30 |
| **F3** metadata error (MER>0) | 1 / 30 | 0 / 30 | 1 / 30 | 0 / 30 |
| **F4** fabricated or unsupported quote (>=1 quote_ok=false) | 12 / 30 | 14 / 30 | 5 / 30 | 16 / 30 |
| **F5** vague or off-point (quote_ok=true but J1=no) | 0 / 30 | 0 / 30 | 0 / 30 | 0 / 30 |
| **F6** budget exhausted (turn/token cap) | 14 / 30 | 0 / 30 | 22 / 30 | 17 / 30 |
| **F7** regression on a task bare already handled (bare UCR<=0.1, skill UCR>=0.3) | 0 / 18 tasks | 0 / 18 tasks | 0 / 7 tasks | 1 / 7 tasks |
| *(ref)* no table delivered at all | 9 / 30 | 0 / 30 | 21 / 30 | 5 / 30 |
| *(ref)* clean run (F1-F6 all absent) | 6 / 30 | 15 / 30 | 2 / 30 | 5 / 30 |

## Footnotes

1. **F7 is task-level, not run-level.** It is defined on task means over reps: task *t* is an F7
   regression for condition X if the bare run on the same budget has UCR <= 0.1 on *t* and X has
   UCR >= 0.3. The denominator is therefore the number of tasks the bare baseline already handled
   (UCR <= 0.1), not the number of runs; the bare column is 0 by construction (a condition cannot
   regress against itself).
2. **F0** can only occur in skill conditions (v1 / v2 / inject): the run counts as not triggered
   when its trace never loads `SKILL.md`. It is 0 everywhere here — the skill was loaded in every
   skill-condition run (trigger rate 100%, see C3a).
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
   run: **PASS (all cells equal)**.
