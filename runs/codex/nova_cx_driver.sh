#!/usr/bin/env bash
# Nova Codex held-out driver (MC5). Calls Cole's harness/codex/run_codex.py unchanged, one run at a time.
# Order per ROUTE_PLAN D7: CX-S2 (all 30) first, then CX-B (truncate if the 20 CNY step budget runs out).
# Off-peak only (weekday 09-12 / 14-18 are peak, price x2): the driver sleeps through peak windows.
set -uo pipefail
N=${A9_CODEX_WORKSPACE:?Set A9_CODEX_WORKSPACE}
C=${A9_HARNESS_WORKSPACE:?Set A9_HARNESS_WORKSPACE}
export PATH=$C/tools/node/bin:$PATH A9_CODEX=$C/tools/npm/node_modules/.bin/codex A9_RUNS=$N/runs_codex
export HOME=$N/a9home            # shim: harness reads the key from $HOME/.deepseek_env (symlink -> ~/.a9proxy.env)
L=$N/cx_driver.log; STEP_CAP=20.0; FLOOR_HARD=50.01
log(){ echo "[$(date '+%F %T')] $*" | tee -a "$L"; }
bal(){ /usr/bin/python3 $N/bal.py "$1" | awk -F'|' '{gsub(/ /,"",$4); print $4}'; }
is_peak(){ read d h <<<"$(date '+%u %H')"; h=$((10#$h)); [ "$d" -le 5 ] && { { [ $h -ge 9 ] && [ $h -lt 12 ]; } || { [ $h -ge 14 ] && [ $h -lt 18 ]; }; }; }
wait_offpeak(){ while is_peak; do log "peak hour, sleeping 15 min"; sleep 900; done; }
# step spend = usage-based sum over this step's run.json (precise for my runs; other sessions also draw on the balance)
spent(){ /usr/bin/python3 -c "
import json,glob
print('%.3f'%max(sum(json.load(open(p))['cost_cny'] for p in glob.glob('$A9_RUNS/cx_ho_*/*/*/run.json')), 0.0))"; }
run_group(){ # cond tag tasks... (serial: --jobs not supported here, runner is serial by design)
  local cond=$1 tag=$2; shift 2
  /usr/bin/python3 run_codex.py --condition "$cond" --split heldout --tasks "$@" --reps 1 --tag "$tag" \
     --repo $N/repo --unlock-heldout --batch-cap-cny 3 2>&1 | tee -a "$N/$tag.log"
}
cd $N/repo/harness/codex
for tag_cond in "cx_ho_s2 skill_v2" "cx_ho_b bare"; do
  set -- $tag_cond; TAG=$1; COND=$2
  TASKS=$(/usr/bin/python3 -c "
import json,pathlib
done={p.parent.name.split('_r')[0] for p in pathlib.Path('$A9_RUNS/$TAG').rglob('run.json')} if pathlib.Path('$A9_RUNS/$TAG').exists() else set()
print(' '.join(t for t in sorted(p.stem for p in pathlib.Path('$N/repo/eval/tasks/heldout').glob('*.json')) if t not in done))")
  log "TAG $TAG cond=$COND pending: $TASKS"
  for t in $TASKS; do
    wait_offpeak
    B=$(bal "before $TAG/$t"); S=$(spent "$B")
    log "$TAG $t balance=$B step_spent=$S"
    if /usr/bin/python3 -c "import sys;sys.exit(0 if $B<=$FLOOR_HARD else 1)"; then log "BALANCE<=50.01 STOP"; exit 9; fi
    if /usr/bin/python3 -c "import sys;sys.exit(0 if $S>=$STEP_CAP else 1)"; then log "STEP CAP $STEP_CAP reached, STOP (balance $B)"; exit 8; fi
    run_group "$COND" "$TAG" "$t"
  done
  B=$(bal "after $TAG"); log "TAG $TAG done balance=$B step_spent=$(spent "$B") runs=$(ls -d $A9_RUNS/$TAG/cx_$COND/*/ 2>/dev/null | wc -l)"
done
B=$(bal "Codex held-out batches done"); log "ALL DONE balance=$B step_spent=$(spent "$B")"