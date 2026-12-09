# skill lit-table: v1 → v2 (eval-driven revision, dev only)

- v1 frozen `65b771e95a12ab50` (skill/lit-table, untouched). v2 frozen `85c82adfe84ef339` (skill/v2/lit-table).
- Evidence used: **only dev runs D01–D08** (`runs/dev_v1`, `runs/dev_bare60`, `runs/g1_fulltext`), the H4 strict-support
  precheck on those outputs (`runs/judge/h4_precheck_dev.*`) and the dev abstention check (`runs/abstention_check_dev.jsonl`).
  No held-out task, held-out paper or gold table content was read. Leak check PASS for v1+v2 (`eval/leak_check.txt`).
- Failure types registered before the v2 validation run, for C2's "targeted failure types drop ≥ 50%":
  **three targeted plus one secondary type**. Targeted: **T1 weak support** (J1 = partial/no on quote_ok cells),
  **T2 wrong abstention** (Not-reported while the paper has the information), **T3 unrelated quote for Year**.
  Secondary: **T4 turn overrun** (introduced by rc1, see below). The report uses the same phrase; nothing here changes
  which edits were made.

| # | change in v2 | dev evidence that motivated it |
|---|---|---|
| 1 | Goal now says the quote must *on its own show the value*; step 4 "pick the sentence that states the fact itself" | H4 precheck: v1 strict SCR 0.477 (yes 77 / partial 66 / no 15 of 158 judged cells), bare@60 0.542 — i.e. quotes exist (UCR ≈ 0) but often do not support the value (T1) |
| 2 | Step 5: values from quotes only, < 12 words, one quote per fact, no remembered details | Judged "no"/"partial" examples in v1: values with details absent from the quote (D01 "Img, Vid, Txt, Meta (caption, shares, likes, tags, timestamp)" quoting a sentence fragment; D03 "Main limitation" quoting an unrelated sentence) |
| 3 | Year column: take year from `meta.json`, quote abstract/venue line | v1 D02 Year cells judged "no": quotes were unrelated sentences ("The channels present are color, depth, thermal and infrared.") (T3) |
| 4 | Step 6: "Not reported" only after ≥ 3 synonym greps; incompatibility/non-use is an answer, not an abstention | Dev abstention check: v1 D08 "Secure Aggregation" = Not reported judged **incorrect** (paper discusses it); v1 abstention rate 0.049, highest of the three conditions (T2) |
| 5 | Step 7: save a complete table early, then repair | bare@30: 3/8 runs used all turns repairing quotes and never saved a table (round 1); kept as a guard for E2's tight budgets |
| 6 | `verify_table.py` v2: `WEAK` check (content words of the value absent from all its quotes) and `NOT-REPORTED` listing | Same evidence as #1, #4: a deterministic nudge toward #2/#4 the agent can act on |
| 7 | Step 8: checker is the authority, don't write your own checker/builder; fix each WEAK once, WEAK does not block; ≤ 3 checker runs | **rc1 regression on dev** (`runs/dev_v2_rc1`, same items 1–6 but WEAK had to be cleared): turns 33.5 mean vs v1 19.3, D05 hit the 60-turn cap after 27 checker runs, turns ratio vs bare@60 1.08 (T4) |
| 8 | Example table value made consistent with its quote | The v1 example itself fails the new WEAK check ("Attention-only encoder-decoder") |
| 9 | Columns: "never more than 6" | bare@60 D05 produced 7 content columns (valid = 0) |

## Dev validation (1 rep per task, descriptive; these are the tasks v2 was developed on, so optimistic)
| dev, mean of 8 | v1 @30 | v2-rc1 @60 | **v2 @60 (frozen)** | bare @60 |
|---|---|---|---|---|
| delivered | 8/8 | 8/8 | 8/8 | 8/8 |
| UCR (rubric v1.1) | 0.000 | 0.000 | 0.005 | 0.021 |
| abstention rate | 0.049 | 0.000 | 0.036 | 0.035 |
| **strict SCR** (C6, LLM J1, yes only) | 0.477 | 0.720 | **0.741** | 0.542 |
| lenient SCR (partial = 0.5) | 0.691 | 0.826 | 0.842 | 0.731 |
| turns | 19.3 | 33.5 | 25.1 | 30.1 |
| cost / run (CNY) | 0.086 | 0.097 | 0.082 | 0.152 |
| input tokens | 0.57 M | 1.03 M | 0.80 M | 1.79 M |
| geo-mean ratio vs bare@60: turns / cost / input | – | 1.08 / 0.64 / 0.58 | **0.85 / 0.50 / 0.37** | 1 |
| skill_load_tokens | 1,596 | 1,711 | 1,873 | – |

Targeted failure types, v1 → v2 (dev): T1 judged partial+no 81/158 (51%) → 39/160 (24%), −52%; T2 the D08
"Secure Aggregation" cells are now filled from the paper ("No - server inspects each client's received update", etc.;
v2 abstentions remain in D05/D06, unchecked this round); **T3 not fixed**: the four D02 Year cells are judged "no" in both v1 and v2
(bare@60: 4/4 "yes") — v2 still quotes a sentence that does not state the year; the rule in change #3 did not take. Cost of the revision: v2 uses more turns than v1 (25.1 vs 19.3 at a
larger cap) and one task (D07) became slower and more expensive than bare (turns ×1.65, cost ×1.46).

Caveat: the judge (deepseek-flash, non-thinking, prompt judge-v0.1) is the same model family that wrote the tables and is
not yet calibrated against humans (RUBRIC §3); strict SCR differences on 8 tasks × 1 rep are descriptive only.
