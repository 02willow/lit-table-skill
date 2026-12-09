# analysis/ — round 1 (rsi/v1) held-out analysis (Felix, 2026-11-26)
- `FINDINGS.md` — per-claim D→O→I→P, verdicts (from `review-stage/result_to_claim.json`), failure types, when-not-to-use, evidence-standard checklist.
- `NARRATIVE_REPORT.md` — writer-facing narrative (draft, pending user review).
- `stats.json` — every reported number; `tables/per_task.csv`, `tables/per_run.csv` (failure labels per run).
- `figures/` — fig1 budget curve, fig2 efficiency, fig3 failure types, fig4 per-task (PNG; `scripts/make_figures.py`).
- `scripts/analyze.py` — deterministic stats (bootstrap seed 20261126). Rerun: `python3 analysis/scripts/analyze.py && python3 analysis/scripts/make_figures.py`.
- `data/` — new LLM-judge outputs (strict J1 for S1/INJ, J2/J3 for B/S2 @60, abstention check), read-only trace features and per-request cost
  extracted on Venus from Nova's run dirs (`scripts/trace_probe.py`, `scripts/cost_curve.py`, `scripts/j2j3_batch.py`), independent
  result-to-claim raw reply (`scripts/r2c_judge.py`, deepseek-v4-pro). Spend 0.61 CNY (runs/COST_LEDGER.md). `data/SHA256SUMS`.
- `sensitivity.json` + `scripts/sensitivity.py` — exploratory robustness (drop H29 / no-column-cap tasks), FINDINGS §6.3.
- `verify_numbers.log`, `verify_key_numbers.log` — number-traceability checks.
