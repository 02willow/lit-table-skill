# runs/ — committed run records (small files only)

Per run: `<tag>/<condition>/<task>_r<rep>/run.json` (tokens, cost, turns, exit status, skill trigger, output hashes).
Per batch: `scores.jsonl` (tier-1 scorer output), `summary.json`, `index.jsonl`, `exp_id.txt` (experiment board id).
Full traces (`trace.jsonl`, `api.jsonl`, agent work dirs) stay on the Venus worker under
`<cwd>/a9/runs/<tag>/...` (key-redaction scan ran on every run dir; `key_hits_redacted` = 0 for all runs).

- `g0_smoke_oldtext_void/`: first hello run on D05 with the pre-cleaning paper text (ligatures/control chars); void, kept for cost accounting only.
- `g0_smoke/`: G0 (D01, hello skill + bare).
- `g1_fulltext/`: bare, full text provided, D01–D08 (D01–D03 = G1 gate; D04–D08 added as the bare dev reference).
- `g1_idonly/`: bare, arXiv IDs only, D01–D03 (informational; the gate did not require it).
- `dev_v1/`: skill v1 (hash 3226982d1c8a9025), D01–D08.
- `dev_bare60/`: bare, max_turns 60, D01–D08 (A1 check, decision D1). Earlier batches were re-scored with rubric v1.1 (round 1b).
- `abstention_check_dev.jsonl`: LLM check of all 11 abstained cells in dev batches (judge-v0.1, raw replies kept).
- Round 1c: `dev_v2/` (skill v2 frozen 85c82adfe84ef339, D01–D08 @60), `dev_v2_rc1/` (earlier v2 candidate, not frozen),
  `dev_inject_smoke/` (inject, D01+D06), `probe_turns3/`, `probe_turns5/`, `probe_proxy_v2/` (max_turns visibility and proxy
  turn-count probes), `judge/` (strict J1 / C6: `h4_precheck_dev.*` = bare@60 + v1, `h4_dev_v2_rc1.*`, `h4_dev_v2.*`).
  `dev_bare60/`, `dev_v1/`, `g1_fulltext/` run.json files re-parsed (first_table_turn estimates added).
- `user_trial/`: one outside user's installation and blind review, done by following the public README (single person,
  single session; not held-out).
- `human_calibration/`: the 100-cell human blind rating (two raters), the analysis script and `calibration.json`.
