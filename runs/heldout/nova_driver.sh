#!/usr/bin/env bash
# Nova held-out driver (not part of harness; calls harness scripts unchanged). Runs inside masked.sh.
# Order: protected B@60, S2@60 -> C6 strict -> E2 @30 -> S1@60, INJ@60 -> E2 @15 ; scoring after each batch.
# Recorded step budget: 60 CNY.
set -uo pipefail
PY="$A9_TOOLS/venv/bin/python"; START=${A9_STARTING_BALANCE:?Set A9_STARTING_BALANCE}; FLOOR=$(awk -v b="$START" 'BEGIN{print b-60}'); L=$A9_RUNS/driver.log
log(){ echo "[$(date '+%F %T')] $*" | tee -a "$L"; }
spent(){ "$PY" - <<EOF
import json,glob
est=sum(json.load(open(p)).get("cost_cny",0) for p in glob.glob("$A9_RUNS/ho_*/*/*/run.json"))
import os
s=0.0
for p in glob.glob("$A9_RUNS/ho_strict*.summary.json"):
    try: s+=float(json.load(open(p)).get("cost_cny",0))
    except Exception: pass
print("%.3f"%(est+s))
EOF
}
bal(){ "$PY" balance.py "$1"; }
wait_offpeak(){ while true; do read d h <<<"$(date '+%u %H')"; h=$((10#$h)); if [ "$d" -le 5 ] && { [ $h -ge 9 -a $h -lt 12 ] || [ $h -ge 14 -a $h -lt 18 ]; }; then log "peak hour, sleeping 10 min"; sleep 600; else return; fi; done; }
# guard <expected CNY> : prints remaining; returns 1 if hard stop
guard(){ local b s used rem; b=$(bal "guard before $PHASE_NAME" | tail -1); s=$(spent)
  used=$("$PY" -c "print('%.3f'%max($START-$b,$s))"); rem=$("$PY" -c "print('%.3f'%(60-$used))")
  log "PHASE $PHASE_NAME balance=$b est_spent=$s used=$used remaining=$rem expected=$1"
  if "$PY" -c "import sys;sys.exit(0 if $b<=50.01 else 1)"; then log "BALANCE <= 50.01 -> STOP"; exit 9; fi
  if "$PY" -c "import sys;sys.exit(0 if $b<=$FLOOR else 1)"; then log "BALANCE <= $FLOOR -> step budget used, STOP"; exit 8; fi
  REM=$rem; return 0; }
fits(){ "$PY" -c "import sys;sys.exit(0 if $REM>=$1 else 1)"; }
runc(){ # cond turns reps cap
  local tag="ho_${1}_t${2}"; wait_offpeak; bash run_heldout.sh check >>"$L" 2>&1 || { log "check failed rc=$? before $tag"; exit 7; }
  log "START $tag reps=$3 cap=$4"
  "$PY" run_condition.py --condition "$1" --max-turns "$2" --split heldout --tasks all --reps "$3" --tag "$tag" \
     --jobs "${A9_JOBS:-4}" --batch-cap-cny "$4" --unlock-heldout >>"$A9_RUNS/$tag.log" 2>&1; local rc=$?
  log "END $tag rc=$rc $(tail -1 $A9_RUNS/$tag.log)"
  "$PY" report_batch.py --tag "$tag" --name "A9 held-out $tag" > "$A9_RUNS/$tag.score.log" 2>&1; log "SCORE $tag rc=$? exp_id=$(cat $A9_RUNS/$tag/exp_id.txt 2>/dev/null)"
}
for PH in ${PHASES:-bare60 skillv2_60 strict bare30 skillv2_30 skillv1_60 inject60 bare15 skillv2_15}; do
  PHASE_NAME=$PH
  case $PH in
    bare60)     guard 14; runc bare 60 3 16 ;;
    skillv2_60) guard 10; runc skill_v2 60 3 14 ;;
    strict)     guard 5; fits 5 || { log "SKIP strict (remaining $REM)"; continue; }
                (cd "$(dirname "$PWD")/eval/scorer" && "$PY" strict_scr.py --runs "$A9_RUNS/ho_bare_t60" "$A9_RUNS/ho_skill_v2_t60" \
                   --out "$A9_RUNS/ho_strict_scr.jsonl" --workers 8 --max-cny 8) >"$A9_RUNS/ho_strict_scr.log" 2>&1; log "strict rc=$? $(tail -2 $A9_RUNS/ho_strict_scr.log | tr '\n' ' ')" ;;
    bare30)     guard 4.5; fits 4.5 || { log "SKIP bare30"; continue; }; runc bare 30 1 5 ;;
    skillv2_30) guard 3.5; fits 3.5 || { log "SKIP skillv2_30"; continue; }; runc skill_v2 30 1 4 ;;
    skillv1_60) guard 6; if fits 6; then runc skill_v1 60 2 9; elif fits 3; then log "CUT S1 to 1 rep"; runc skill_v1 60 1 4.5; else log "SKIP S1"; fi ;;
    inject60)   guard 7; if fits 7; then runc inject 60 2 10; elif fits 3.5; then log "CUT INJ to 1 rep"; runc inject 60 1 5; else log "SKIP INJ"; fi ;;
    bare15)     guard 2.5; fits 2.5 || { log "SKIP bare15 -> use t15 snapshots (plan §D downgrade)"; continue; }; runc bare 15 1 3 ;;
    skillv2_15) guard 2; fits 2 || { log "SKIP skillv2_15 -> use t15 snapshots"; continue; }; runc skill_v2 15 1 3 ;;
  esac
done
PHASE_NAME=final; guard 0; log "DRIVER DONE"
