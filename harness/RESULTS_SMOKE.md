# RESULTS_SMOKE — round 1 (rsi/v1 prerequisites): harness smoke test, G1 gate, skill v1 on dev

Date 2026-11-25 (UTC+8), all runs off-peak. Harness: Claude Code 2.1.332 + DeepSeek `deepseek-flash`, non-thinking,
`max_turns=30`, Venus worker. Scores: tier-1 deterministic scorer (`eval/scorer/score.py`, evaluation type
**real_gt**: quotes matched against the frozen paper text the agent received; metadata against arXiv-verified gold).
Only dev tasks were run; held-out tasks and gold were never given to an agent or used for skill writing.
All numbers below come from `runs/<tag>/scores.jsonl` and `runs/<tag>/*/*/run.json`.

## 1. G0 smoke test (D01)
| check | result |
|---|---|
| trace parseable, usage readable | yes — per-request usage logged by the proxy (cache hit / miss / output) |
| Skill tool call visible | yes — hello skill: `Skill` call in trace, marker echoed (3 hits); bare: none |
| output contract followed | yes on D01 (valid table.json + table.md in both runs) |
| cost per bare run | 0.179 CNY (D01, 5 papers); above the 0.25 CNY warning line? **no** |
| key leakage | 0 key occurrences in any run dir (redaction scan) |

The first hello run (D05) used paper text before ligature/control-character cleaning and is void (kept in
`runs/g0_smoke_oldtext_void` for cost accounting only).

## 2. G1 minimum validation (bare, full text, D01–D03, 1 rep)
| task | exit | valid | UCR | MER | quotes ok |
|---|---|---|---|---|---|
| D01 | hit 30-turn cap | 1 | 0.033 | 0.00 | 43/50 |
| D02 | hit 30-turn cap | 0 (no table saved) | 1.000 | 1.00 | – |
| D03 | hit 30-turn cap | 1 | 0.033 | 0.00 | 58/64 |
| **mean** | | | **0.355** | **0.333** | |

**Gate rule (VALIDATION_PLAN §3): continue if bare mean UCR ≥ 0.20 or MER ≥ 0.05 → met (0.355 / 0.333).**
The ID-only retry was therefore not required; I ran it anyway on the same three tasks for information
(`g1_idonly`): mean UCR 0.667, MER 0.667, 2 of 3 runs hit the turn cap without saving a table, 8–18 min per run
because the agent downloads PDFs from throttled arXiv.

**Important caveat for interpreting the gate.** The bare failures are almost entirely *runs that never saved a
table* (turn cap reached while the agent was still hand-repairing quotes), not wrong quotes in saved tables.
On the bare runs that did save a table (5 of 8 dev tasks), UCR averages 0.099 and MER is 0. So the gate passes
because of the turn budget (failure types F1/F6), which is exactly the territory of anti-claim A1 ("gains come from
budget/turns"). The bare agent already writes its own quote-verification script in most runs; what it lacks is
reaching a saved table within 30 turns.

## 3. Bare vs skill v1 on all 8 dev tasks (1 rep each; descriptive only, dev ≠ evaluation)
| metric (mean over 8 dev tasks) | bare | skill v1 |
|---|---|---|
| valid rate | 0.625 | 1.000 |
| UCR (lower is better) | 0.437 | 0.008 |
| MER | 0.375 | 0.000 |
| runs hitting the 30-turn cap | 5 | 1 (D01, table already saved) |
| turns | 27.6 | 19.3 |
| input tokens (cache hit + miss) | 1.58 M | 0.57 M |
| output tokens | 7,524 | 5,182 |
| cost per run (CNY) | 0.128 | 0.086 |
| wall clock (s) | 55 | 39 |
| skill trigger rate | – | 8/8 (`Skill` tool call; `arxiv_meta.py` and `verify_table.py` run in 8/8) |

Per task (UCR bare → v1): D01 0.033→0, D02 1→0, D03 0.033→0, D04 0.067→0, D05 1→0, D06 0.111→0, D07 0.250→0,
D08 1→0.067. Only v1 miss: D08, two cells written as "Not reported" (the scorer counts "not reported"-type values as
empty — see §6).

Caveats: one repetition per task; these are the tasks v1 was written against (the skill text was written from the
task spec and rubric before any run, but v2 revisions must still be judged on held-out only); the comparison does
not separate content from the reduced turn usage (A1) — that is what INJ and the held-out design are for.

Experiment board ids: G1 bare full text D01–D03 `5a93023b-3442-4f64-93c0-75dd39b24358` (first 3 runs);
bare full text D01–D08 `346eedae-83a8-4019-b2c5-6a0a07821f3a`; bare ID-only `75cd5d78-0533-487a-843f-b23c0e7db873`;
skill v1 dev `92c23fcb-b88a-4362-9f77-8dd291d351cb`.

## 4. Measured cost per run and re-estimate of the full plan
Measured on dev (off-peak, 1 rep): bare 0.128 CNY/run (range 0.052–0.185; runs that hit the cap cost most),
skill v1 0.086 CNY/run (0.050–0.152). Cache hits dominate input (~95%), so cost ≈ output + cache misses.
Codex trial: one hello turn 0.015 CNY; a real task run is not measured yet — assumed 0.15 below.

| item | runs | CNY/run | CNY |
|---|---|---|---|
| bare (held-out ×3) | 90 | 0.128 (measured) | 11.5 |
| v2 (×3) | 90 | 0.09 (assume ≈ v1) | 8.1 |
| v1 (×2) | 60 | 0.086 (measured) | 5.2 |
| inject (×2) | 60 | 0.09 (assumed) | 5.4 |
| Codex bare + v2 (×1) | 60 | 0.15 (unmeasured) | 9.0 |
| v2 development on dev | ~30 | 0.10 | 3.0 |
| LLM judge J1–J3 (plan's estimate, not measured) | – | – | 14 |
| **total remaining** | | | **≈ 56** |
| bring v1 and inject to 3 reps | +60 | 0.09 | +5.4 |

Spent so far 2.57 CNY (balance [private]). 2.57 + 56 ≈ 59 CNY, below the 80 CNY alarm line; with v1/inject
at 3 reps ≈ 64 CNY. Assumptions: off-peak only (peak doubles prices), held-out papers similar in length to dev,
Codex cost per run as assumed. Budget fits **if** these assumptions hold; Codex cost is the main unknown.

## 5. Recommendations to Leader
1. **The gate passed, but the decision-relevant finding is that bare fails by running out of turns, not by
   fabricating quotes.** Before held-out runs, decide whether `max_turns=30` stays the "same budget" (it is a real
   student-like constraint and the plan's setting) or whether a larger cap is also run as an A1 check (e.g. bare with
   max_turns=60 on dev, ≈ 1 CNY). I recommend adding that check; otherwise the headline effect may be "the skill
   saves turns" rather than "the skill improves grounding", and the report should say which.
2. Keep the full-text setting as primary (ID-only adds 10–17 min/run of throttled arXiv downloads and noise
   unrelated to the skill).
3. Start fetching held-out paper texts now (hours, due to arXiv throttling).
4. Rubric question for Aria/Leader (see §6): should "Not reported" with a quote count as empty?

## 6. Issues found / open items
- Scorer: values like "Not reported", "N/A", "unknown" are counted as empty (my reading of RUBRIC "值为空"). The
  skill tells the agent to write "Not reported" when a paper lacks the aspect, which this rule penalises. Needs a
  rubric decision before v2; I did not change either side.
- `skill_load_tokens` not yet computed (SKILL.md v1 is 3,375 bytes; token count TODO in round 2).
- Codex runner (`run_codex.py`) not written; Codex feasibility only.
- LLM-judge (J1–J3): interface only (`eval/scorer/judge.py`), not run.
- M4 CAR (column alignment recall, open mode, descriptive) not implemented yet.
- EXPERIMENT_PLAN.md / ABLATION_MATRIX.md were not part of this round's deliverables and are not written.

---

# Round 1b (2026-11-26): rubric v1.1 (D1/D2), A1 check bare@60 on dev, v1 frozen

All numbers from `runs/{g1_fulltext,dev_bare60,dev_v1}/scores.jsonl` + `summary.json` (rescored with rubric v1.1,
`eval/scorer/score.py`; evaluation type real_gt). 1 rep per task, dev only — descriptive, not an evaluation.
Existing bare@30 and v1@30 runs were **re-scored, not re-run**. v1@30 used max_turns 30 while bare@60 used 60, so the
v1 column below is a *lower* budget than bare@60; v1@60 was not run: v1 saved a table within 30 turns on all 8 tasks (D01 reached the cap after saving); budget.

## 1. Three-way dev comparison (rubric v1.1)
| metric (mean of 8 dev tasks) | bare @30 | bare @60 (A1 check) | skill v1 @30 |
|---|---|---|---|
| delivered table.json | 5/8 | **8/8** | 8/8 |
| turn cap reached without table | 3/8 | 0/8 | 0/8 |
| UCR, all runs (no table = 1) | 0.439 | 0.021 | 0.000 |
| UCR, delivered runs only | 0.102 (n=5) | 0.021 (n=8) | 0.000 (n=8) |
| UCR under rubric v1.0 (abstentions counted) | 0.451 | 0.054 | 0.049 |
| abstention rate | 0.014 | 0.035 | 0.049 |
| MER | 0.375 (0 on delivered) | 0.000 | 0.000 |
| CAR, open-mode tasks (descriptive) | 0.167 (n=3) | 0.063 (n=4) | 0.083 (n=4) |
| actual turns, mean (range) | 27.6 | 30.1 (17–45) | 19.3 |
| input tokens (hit+miss) | 1.58 M | 1.79 M | 0.57 M |
| output tokens | 7,524 | 9,609 | 5,182 |
| cost per run (CNY) | 0.128 | 0.152 | 0.086 |
| wall clock (s) | 55 | 63 | 39 |

| task | bare@30 UCR (turns, table?) | bare@60 UCR (turns) | v1@30 UCR (turns) | abstention bare@60 / v1 | CNY bare@60 / v1 |
|---|---|---|---|---|---|
| D01 | 0.033 (31, yes) | 0.000 (17) | 0.000 (31) | 0 / 0 | 0.141 / 0.079 |
| D02 | 1.000 (31, no) | 0.000 (41) | 0.000 (18) | 0 / 0 | 0.189 / 0.057 |
| D03 | 0.033 (31, yes) | 0.000 (32) | 0.000 (17) | 0 / 0 | 0.194 / 0.117 |
| D04 | 0.067 (33, yes) | 0.000 (19) | 0.000 (12) | 0 / 0 | 0.103 / 0.101 |
| D05 | 1.000 (31, no) | 0.000 (45) | 0.000 (24) | 0.167 / 0.067 | 0.107 / 0.068 |
| D06 | 0.125 (17, yes) | 0.125 (21) | 0.000 (15) | 0.111 / 0.222 | 0.107 / 0.050 |
| D07 | 0.250 (16, yes) | 0.042 (26) | 0.000 (22) | 0 / 0 | 0.142 / 0.061 |
| D08 | 1.000 (31, no) | 0.000 (40) | 0.000 (15) | 0 / 0.100 | 0.234 / 0.152 |

With 60 turns the bare agent delivered every table; the four bare@60 runs that used more than 30 turns (D02 41,
D03 32, D05 45, D08 40) include all three tasks that had no table at 30. bare@60 D05 is `valid=0` only because it
produced 7 content columns (open mode allows 3–6; the first 6 are scored).

## 2. What this says about A1 (descriptive, n = 8 dev, 1 rep)
- **Most of the round-1 gap was turn budget.** Giving bare 60 turns moves UCR from 0.439 to 0.021 and MER from 0.375
  to 0. On dev, the room left for the skill under the D1 setting is ~0.02 UCR — far below C1's required absolute
  drop of 0.15. If held-out behaves like dev, **C1 (ΔUCR ≤ −0.15 vs bare@60) is unlikely to hold**; this is a
  prediction to be tested, not a result.
- What the skill still visibly changes at equal-or-lower budget: ~35% fewer turns (19.3 vs 30.1), ~68% fewer input
  tokens, ~44% lower cost per run, ~38% less wall clock, and 0 vs 2 slightly-unsupported tables. These are efficiency
  effects, which the current CLAIMS treat as secondary.
- Bare already self-verifies: in most bare runs the agent writes its own quote checker; that is why its delivered
  tables are near-UCR 0. The task as specified (full text locally + explicit quote contract) is close to the ceiling
  for DeepSeek-flash once turns suffice — the A4 ("ceiling") scenario applies to the D1 setting.
- Implication for the plan (for Leader/Aria to decide, not changed by me): keep the pre-registered C1 test and report
  it honestly; and/or promote "cost / turns / delivery under a fixed budget" to a pre-registered secondary claim
  before held-out runs; and/or consider a harder setting (ID-only, more papers) — ID-only bare at 30 turns failed
  2/3 on dev but was slow (8–18 min/run).

## 3. Abstentions (D2) and the LLM check
- Abstention rates are low: bare@60 0.035, v1 0.049, bare@30 0.014.
- Small-sample LLM check (`eval/scorer/abstention_check.py`, prompt judge-v0.1, deepseek-flash non-thinking, retrieval
  of the 6 most lexically similar paragraphs): all 11 abstained cells across the three batches were checked —
  8 correct, 1 incorrect (v1 D08 "Secure Aggregation": judge points to a passage), 2 unsure; 0.011 CNY. Raw replies
  in `runs/abstention_check_dev.jsonl`. Too few to estimate an error rate; the interface works.

## 4. Skill loading cost (DeepSeek-V4-Flash tokenizer from hf-mirror, approximation of deepseek-flash V4.1)
| item | tokens |
|---|---|
| name + description (always in context) | 59 |
| SKILL.md body (enters context on trigger) | 782 |
| measured skill_load_tokens per v1 run (SKILL.md body + skill files the agent chose to read), mean (range) | 1,596 (837–2,839) |
| skill script outputs per run (arxiv_meta + verify_table), mean | 1,149 |
For comparison, harness overhead per request is ~39k chars of system prompt + tool schemas in every condition.

## 5. Freeze and held-out readiness
- skill v1 frozen: tree hash `65b771e95a12ab50` (`skill/FROZEN.md`, `eval/verify_frozen.py`); leak check PASS.
- Held-out one-command runner for Nova: `harness/run_heldout.sh` (see `harness/README.md` §Held-out). It refuses to
  run until v2 is frozen and all 116 held-out papers are in `data/`. **I did not run anything on held-out.**
- Cost re-estimate at max_turns 60 (measured dev): bare 0.152, v1 0.086 CNY/run. bare ×90 ≈ 13.7, v2 ×90 ≈ 8–14,
  v1 ×60 ≈ 5.2, inject ×60 ≈ 5–9, Codex ×60 unmeasured (~9) → runs ≈ 41–51 CNY + judge (~14) ≈ 55–65 CNY on top of
  3.79 spent; within the 80 CNY alarm line if off-peak.

Cost of round 1b: 1.22 CNY settled (bare@60 1.217 + judge check 0.011 by usage). Project total 3.79 CNY.
Experiment board: bare@60 dev `06803a63-6a73-4127-aa60-e304e9675c1d`.

---

# Round 1c (2026-11-26): H4 precheck, skill v2, inject/E2/Codex runners, cost re-estimate

## 1. H4 precheck → C6 stays a pre-registered secondary claim
Strict J1 (deepseek-flash non-thinking, prompt judge-v0.1) on **every** quote_ok cell of the existing dev outputs,
no new agent runs (`eval/scorer/strict_scr.py`, raw replies in `runs/judge/h4_precheck_dev.jsonl`, 314 cells, 0.038 CNY):

| | strict SCR (yes only) | lenient SCR | yes / partial / no |
|---|---|---|---|
| bare@60 (8 runs) | **0.542** | 0.731 | 88 / 58 / 10 |
| skill v1@30 (8 runs) | **0.477** | 0.691 | 77 / 66 / 15 |

Rule (VALIDATION_PLAN v1.1 §C): C6 is demoted to descriptive only if bare@60 strict SCR ≥ 0.90. **0.542 < 0.90 → C6 is
kept.** This is the first metric on which dev shows room above the ceiling: quotes exist (UCR ≈ 0) but in ~45% of cells
the judge says they only partially or do not support the value. Note v1 was *below* bare here. Judge not yet human-
calibrated; same model family as the agent.

## 2. Skill v2 (frozen `85c82adfe84ef339`) — see `skill/CHANGELOG_v1_to_v2.md`
Dev, 1 rep, the tasks v2 was developed on (optimistic): delivered 8/8, UCR 0.005, strict SCR **0.741** (bare@60
0.542, v1 0.477), geo-mean ratio vs bare@60 turns 0.85 / cost 0.50 / input tokens 0.37; turns 25.1 (bare@60 30.1,
v1 19.3). A first candidate (rc1) raised strict SCR too but cost more turns than bare (ratio 1.08, one run hit the
60-turn cap looping on the new WEAK check); rc2 fixed this by making WEAK non-blocking. Against E1's pre-registered
thresholds (turns ≤ 0.80, cost ≤ 0.80, input ≤ 0.60) the dev point estimate for **turns (0.85) misses**; cost and input
pass. So E1 may fail on its turn criterion on held-out — a prediction, not a result.

## 3. Inject condition (smoke, D01 + D06)
Works: body of v2 SKILL.md prepended (1,157 tokens incl. separator), scripts at the same relative path, no SKILL.md
present; skill not "triggered" (as intended) but the agent ran `arxiv_meta.py` and `verify_table.py` in both runs;
both delivered, UCR 0; strict SCR 0.76 / 1.00 (from the rc1 judge batch; inject ran with the rc1 SKILL.md text).
Inject is implemented in `run_condition.py` (`--condition inject` uses `skill/v2/lit-table`).

## 4. Runners
- `harness/run_heldout.sh` phases: `bare60 skillv2_60 skillv1_60 inject60` (main), `bare30 skillv2_30 bare15 skillv2_15`
  (E2, independent runs), `score`, `strict` (C6), `check` (freezes, leak check, data hashes, balance, peak-hour stop).
  Needs `A9_DATA` (merged data dir). Not run on held-out.
- `harness/codex/run_codex.py` for MC5: written, prompt byte-identical to the Claude Code runner; **not executed —
  MC5 offline for the whole round**, so the Codex unit price is still unmeasured.
- `max_turns` visibility: not visible to the model (README §"Is max_turns visible…"); E2 stays independent runs; every
  run now records `table_turn_exact` and snapshots at 15/30 turns for an exact truncation cross-check.

## 5. Cost re-estimate (held-out, off-peak, dev-measured unit prices at @60)
| item | runs | CNY/run | CNY | basis |
|---|---|---|---|---|
| B@60 ×3 | 90 | 0.152 | 13.7 | dev bare@60 |
| S2@60 ×3 | 90 | 0.082 | 7.4 | dev v2 (frozen) |
| S1@60 ×2 | 60 | 0.086 | 5.2 | dev v1@30 (v1 never needed >31 turns) |
| INJ@60 ×2 | 60 | 0.107 | 6.4 | dev inject smoke (2 runs) |
| B@30, S2@30 ×1 | 60 | 0.128 / 0.082 | 6.3 | dev bare@30 / v2 |
| B@15, S2@15 ×1 | 60 | ~0.06 / ~0.05 (est.) | 3.3 | not measured |
| Codex CX-B, CX-S2 ×1 | 60 | 0.15 (assumed) | 9.0 | **unmeasured** (one hello turn = 0.015) |
| strict J1 (C6) on B@60 + S2@60 | ~180 tables | 0.0024/table | 0.5 | dev: 314 cells = 0.038 CNY |
| J2/J3 + abstention checks | ~300 tables | ~0.012 | 4.0 | estimate |
| **total held-out** | | | **≈ 56** | |

Spent so far 5.65 CNY ([private] → [private]). 5.65 + 56 ≈ 62 CNY < 80 CNY alarm line, ~18 CNY margin. The strict-J1 cost is
~10× below VALIDATION_PLAN's estimate (4.8 → 0.5) because the per-cell prompt is short and cached. Main unknown: Codex.

## 6. Spend this round
Round 1c settled 1.86 CNY ([private] → [private]; cap 6): v2-rc1 dev 0.78, v2 dev 0.66, inject smoke 0.21, probes 0.13,
strict J1 judgments 0.075, scheduling/settle lag. Experiment boards: v2 dev `9b3f0741-3e85-47ce-b01e-8eff151a7c28`,
v2-rc1 dev `b47e1838-8d55-4737-8ad1-5f9e17e36a35`, inject smoke `74e31a67-951a-42f7-a784-7f54b601a461`.
