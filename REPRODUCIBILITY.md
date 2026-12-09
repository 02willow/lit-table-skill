# What this release can reproduce

## Supported without an API

- Recompute main aggregates from committed scores and run metadata:
  `python3 analysis/scripts/analyze.py`.
- Recompute supplementary results: `python3 analysis_extra/reproduce.py`.
- Check frozen skill trees: `python3 eval/verify_frozen.py`.
- Check headline values against the committed main statistics:
  `python3 analysis/scripts/verify_key_numbers.py`.
- Run scorer unit tests: `cd eval/scorer && python3 -m pytest -q tests`.
- Rebuild plots: `python3 analysis/scripts/make_figures.py`.

The main environment is recorded in `requirements.txt` and `runs/MACHINES.md`.
Supplementary re-runs record their actual versions in
`analysis_extra/results/reproduction.json`. Original claim documents are in
`docs/preregistration/`; these are retained documents, not an independent timestamp service.
See `analysis/BACKGROUND_SKILLS.md` for the recorded skill-discovery environment.

## Required before historical re-scoring or trace auditing

The original generated `work/output/table.json`, `table.md` and `trace.jsonl` files
are absent from the supplied package. Output hashes in `run.json` do not replace
the missing bytes. LLM-judge records preserve some cells, but not complete original
tables. Do not treat unit tests or recomputed aggregates as historical re-scoring.

The project authors confirmed that the original tables and complete traces are no longer available. The stored scores support aggregate analysis. A fresh run produces new outputs and incurs API costs. See `harness/README.md` for instructions.

The completed 100-cell human calibration is in `runs/human_calibration/`.
