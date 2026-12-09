#!/usr/bin/env bash
# One-command held-out batch (G3) for Nova — Claude Code conditions on Venus. Codex (C4) runs separately on MC5
# with harness/codex/run_codex.py (see harness/README.md "Codex").
#
# usage (from a9_skill/harness on Venus):
#   A9_TOOLS=<tools dir> A9_RUNS=<raw runs dir> A9_DATA=<merged data dir> bash run_heldout.sh <phase>
# phases (VALIDATION_PLAN v1.1 §A):
#   check                 freeze / leak / data / balance / peak-hour checks, no API spend
#   bare60   (B@60 x3)    skillv2_60 (S2@60 x3)    skillv1_60 (S1@60 x2)    inject60 (INJ@60 x2)
#   bare30   (B@30 x1)    skillv2_30 (S2@30 x1)    bare15     (B@15 x1)     skillv2_15 (S2@15 x1)
#   main     = bare60 skillv2_60 skillv1_60 inject60      e2 = bare30 skillv2_30 bare15 skillv2_15
#   score                 tier-1 scores + summaries + board for every tag
#   strict                C6 strict SCR (LLM J1 on every quote_ok cell) for B@60 and S2@60
# Every phase is resumable (finished runs are skipped). E2 budgets are independent runs (not truncated @60
# runs; README "Is max_turns visible to the model?").
set -euo pipefail
PHASE=${1:-check}
: "${A9_TOOLS:?set A9_TOOLS}"; : "${A9_RUNS:?set A9_RUNS}"; : "${A9_DATA:?set A9_DATA (merged data dir, see merge_data.py)}"
export A9_TOOLS A9_RUNS A9_DATA
PY="$A9_TOOLS/venv/bin/python"; HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(dirname "$HERE"); cd "$HERE"
JOBS=${A9_JOBS:-4}; P=${A9_TAG_PREFIX:-ho}

check() {
  echo "== freeze + leak + data checks"
  "$PY" "$REPO/eval/verify_frozen.py"
  grep -q "^v1 " "$REPO/skill/FROZEN.md" && grep -q "^v2 " "$REPO/skill/FROZEN.md" || { echo "v1/v2 not both frozen"; exit 1; }
  "$PY" "$REPO/eval/leak_check.py" "$REPO/skill/lit-table" "$REPO/skill/v2/lit-table" > "$A9_RUNS/leak_check_pre_heldout.txt"
  tail -1 "$A9_RUNS/leak_check_pre_heldout.txt"; grep -q "RESULT PASS" "$A9_RUNS/leak_check_pre_heldout.txt"
  "$PY" - <<PYEOF
import json, pathlib, hashlib
R = pathlib.Path("$REPO"); D = pathlib.Path("$A9_DATA"); m = json.loads((D/"MANIFEST.json").read_text())
ids = {p["arxiv_id"] for f in (R/"eval/tasks/heldout").glob("*.json") for p in json.loads(f.read_text())["papers"]}
bad = [i for i in ids if i not in m or not (D/"papers_txt"/(i.replace("/","_")+".txt")).exists()
       or hashlib.sha256((D/"papers_txt"/(i.replace("/","_")+".txt")).read_bytes()).hexdigest() != m[i]["txt_sha256"]]
print("heldout papers", len(ids), "missing/bad", sorted(bad)); assert not bad
PYEOF
  "$PY" balance.py "pre-heldout check ($PHASE)"
  date '+%u %H' | awk '{d=$1;h=$2+0; if (d<=5 && ((h>=9&&h<12)||(h>=14&&h<18))) {print "WARNING: DeepSeek peak hours now (price x2). Run weekday 18:00-09:00, 12:00-14:00, or weekends."; exit 3} else print "off-peak ok"}'
}
run() {  # $1 condition  $2 max_turns  $3 reps  $4 batch cap CNY
  local tag="${P}_${1}_t${2}"
  "$PY" run_condition.py --condition "$1" --max-turns "$2" --split heldout --tasks all --reps "$3" --tag "$tag" \
        --jobs "$JOBS" --batch-cap-cny "$4" --unlock-heldout 2>&1 | tee -a "$A9_RUNS/$tag.log"
}
score() {
  for d in "$A9_RUNS"/${P}_*_t*/; do t=$(basename "$d"); "$PY" report_batch.py --tag "$t" --name "A9 held-out $t"; done
}
case "$PHASE" in
  check)      check ;;
  bare60)     check; run bare 60 3 16 ;;          # 90 runs, dev 0.152/run
  skillv2_60) check; run skill_v2 60 3 14 ;;      # 90 runs
  skillv1_60) check; run skill_v1 60 2 9 ;;       # 60 runs
  inject60)   check; run inject 60 2 10 ;;        # 60 runs
  bare30)     check; run bare 30 1 5 ;;           # 30 runs, E2 main point
  skillv2_30) check; run skill_v2 30 1 4 ;;
  bare15)     check; run bare 15 1 3 ;;           # E2 descriptive
  skillv2_15) check; run skill_v2 15 1 3 ;;
  main)       check; run bare 60 3 16; run skill_v2 60 3 14; run skill_v1 60 2 9; run inject 60 2 10 ;;
  e2)         check; run bare 30 1 5; run skill_v2 30 1 4; run bare 15 1 3; run skill_v2 15 1 3 ;;
  score)      score ;;
  strict)     cd "$REPO/eval/scorer"; "$PY" strict_scr.py --runs "$A9_RUNS/${P}_bare_t60" "$A9_RUNS/${P}_skill_v2_t60" \
                  --out "$A9_RUNS/${P}_strict_scr.jsonl" --workers 8 --max-cny 8 ;;
  *) echo "unknown phase $PHASE"; exit 2 ;;
esac
