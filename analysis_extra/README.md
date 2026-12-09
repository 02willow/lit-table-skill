# Supplementary analyses used in the revised report

From the repository root, after installing `requirements.txt`:

```bash
python3 analysis_extra/reproduce.py
```

This recomputes abstention sensitivity (G1), value-length analyses and task-weighting
checks (G2/G2b/G2c/G2d), comparable skill-text payloads (G3), behavioural probe counts
(G4/G4b), and the reachability of the original UCR margin (G5). No model API is called.
Paths resolve from this repository, independently of the working directory.
Results are in `results/`; `reproduction.json` records package versions and exit codes.

The original analyses used seed 20261126 and 10,000 task-cluster bootstrap draws.
The committed main `analysis/stats.json` is retained as the historical result; use the
original SciPy 1.10.1 environment for exact historical Wilcoxon behaviour. More recent
SciPy versions can change tie/zero handling slightly. Effects and intervals should
agree; see the reproduction record for the environment actually checked.

Changes from the earlier revision scripts:

- Paths now use `analysis/` and `runs/` in the actual release layout.
- G4 reports task-cluster intervals, not independent-run Fisher tests or Wilson
  intervals across repeated runs. The report keeps these probes descriptive.
- G2 records the design rank. A non-significant length coefficient is imprecise,
  not proof that the coefficient is unidentifiable or that length causes the gap.
- Payload tokens are distinct from billed input tokens. The 174-token inject
  figure averages over all 60 runs, not only the eight runs that read skill files.
- Generated original tables/transcripts remain unavailable; these scripts do not
  recreate or replace those experimental artifacts.

The earlier memos and script copies under the delivery's internal-reference folder
are historical records, not the current executable entry point.
