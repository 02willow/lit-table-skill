# Known issues

Problems we know about and have chosen **not** to fix in this release. Each entry records where the problem came
from, what a fix would look like, and why it is not fixed here.

**Frozen trees.** v2 (`skill/v2/lit-table/`, tree hash `85c82adfe84ef339`) and v1 (`skill/lit-table/`,
`65b771e95a12ab50`) are frozen. `python3 eval/verify_frozen.py` recomputes both hashes from `skill/FROZEN.md` and exits
non-zero on any mismatch. **This round changes no byte under either tree**; the two issues below are candidates for v3,
not fixes already applied.

## From outside use (2026-12)

Source: an outside user who is not a member of the project installed `lit-table` from the public `README.md`,
generated a 3×3 table over three papers on agent-skill evaluation, and blind-judged the cells closed-book. Her record
is in `runs/user_trial/` (`lit-table试用反馈.docx`, transcribed in `TRIAL_FEEDBACK.md`). Two of the problems she noted
are **unfixed in the frozen v2 tree**.

### 1. Over-precision: "approximately 500" becomes `500`

- **What she saw.** The source text says "approximately 500"; the generated cell value is `500`, dropping the hedge.
  Her note: “一是第三篇的 500 在正文里是 “approximately 500”，表格直接写成了 500，严谨口径上可以加个“约”字”.
- **Why it matters.** `SKILL.md` step 5 writes the value "from the quotes only" and says not to "add details you
  remember or infer". A value that is more precise than the sentence it cites breaks that rule, even though every
  digit does occur in the paper.
- **Why the checker misses it.** `scripts/verify_table.py` checks each number in a value by searching the paper text
  for the same digit string with no adjacent digits. `500` occurs verbatim inside "approximately 500", so the number
  check passes; the WEAK test compares value words against quote words, and `500` matches there too. Neither FAIL nor
  WEAK is raised.
- **v3 candidate.** Add an approximate-quantifier check to the checker: when a value is a bare number, flag it if
  every occurrence of that number in the paper is preceded by a hedge (`approximately`, `about`, `roughly`, `around`,
  `nearly`, `over`, `under`, `circa`, `~`), and require the hedge (or `≈`) to survive in the value. Optionally add one
  sentence to `SKILL.md` step 5.

### 2. Evidence drawn almost only from abstracts

- **What she saw.** Most quotes came from abstracts, so questions that need the method or experiment sections —
  which dataset, which metric, which settings — cannot be answered from the table. Her note: “二是引文基本都取自摘要，想了解具体模型、数据集和指标细节，仍然需要回到原文”.
- **Why it matters.** This is the finding behind the new `## When not to use it` bullet in the repository README
  ("The quotes are mostly abstract sentences, so the table rarely answers 'which dataset, which metric'").
- **Why the current instructions do not prevent it.** `SKILL.md` step 4 tells the agent to grep the paper text and
  "pick the sentence that states the fact itself", but it never asks for the method or experiment sections. Abstracts
  are the densest and easiest place to find one short, self-contained quotable sentence, and nothing in
  `verify_table.py` records or checks where a quote comes from.
- **v3 candidate.** In `SKILL.md`, require that a quote for a data, metric, method or setup column come from the body
  (method / experiments) rather than the abstract, and state that in step 4. Optionally record a `section` field per
  quote so the checker can report the abstract share of a table.

**Scope of this evidence.** Both issues come from one trial — one person, one session, three papers on a single topic,
no control condition — so they are observations about what can go wrong, not rates. Boundaries are in
`runs/user_trial/README.md`.