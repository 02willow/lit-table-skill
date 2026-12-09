#!/usr/bin/env python3
"""One-command runner.
run_condition.py --condition {bare,skill_v1,skill_v2,inject,hello} --split dev --tasks D01 D02 | all --reps 1 --tag smoke"""
import argparse, json, os, re, shutil, subprocess, sys, time, tempfile, pathlib, datetime
from concurrent.futures import ThreadPoolExecutor
import common as C, proxy, balance

def skill_dir(cond):
    return {"skill_v1":C.REPO/"skill/lit-table","skill_v2":C.REPO/"skill/v2/lit-table","inject":C.REPO/"skill/v2/lit-table","hello":C.REPO/"harness/hello-skill"}.get(cond)
def tree_hash(d):
    return C.sha(b"".join(f.relative_to(d).as_posix().encode()+f.read_bytes() for f in sorted(d.rglob("*"), key=lambda p: p.relative_to(d).as_posix()) if f.is_file() and "__pycache__" not in str(f)))[:16]

def prompt_for(task, cond, setting):
    p = task["request"] + C.SETTING_NOTE[setting] + C.CONTRACT
    if cond == "inject":
        md = (skill_dir(cond)/"SKILL.md").read_text()
        p = re.sub(r"^---\n.*?\n---\n","",md,flags=re.S).strip()+"\n\n---\n\n"+p
    return p

def parse_trace(path):
    """skill_load_tokens = skill text that entered the context: the SKILL.md body injected after the Skill tool call
    (user message starting 'Base directory for this skill:') + results of reading skill files (Read, cat/sed/head/tail).
    skill_script_output_tokens = results of commands that run a skill script (whole command output, so an upper
    bound when the command also does other things). Token counts use the DeepSeek-V4-Flash tokenizer."""
    out = {"num_turns":None,"result_subtype":None,"skill_triggered":False,"skill_files_loaded":[],"scripts_run":[],"tool_calls":{},"result_is_error":None}
    load_txt, script_txt, pending = [], [], {}
    # first_table_turn: index (1-based, counted like Claude Code num_turns = assistant API responses) of the response
    # whose tool call first wrote output/table.json without an error result. Used for post-hoc truncation (A10/E2).
    # APPROXIMATE (trace heuristic, used only for runs made before 2026-11-26 01:00). New runs get the exact
    # value from the proxy (table_turn_exact): before each API request the proxy checks whether output/table.json
    # exists and parses. Two variants: first_table_turn (call returned without error) and first_table_attempt_turn (any such call;
    # scripts often write the table and then exit 1 from their own verifier). Writers = Write/Edit/Bash mentioning
    # table.json, or running a script file whose content mentions table.json.
    msg_ids, write_calls, table_scripts = [], {}, set(); out["first_table_turn"] = None; out["first_table_attempt_turn"] = None
    for l in open(path, errors="replace"):
        try: e = json.loads(l)
        except ValueError: continue
        if e.get("type")=="system" and e.get("subtype")=="init":
            out["skills_available"], out["cc_version"], out["tools_available"] = e.get("skills"), e.get("claude_code_version"), e.get("tools")
        if e.get("type")=="assistant":
            mid = e["message"].get("id")
            if mid not in msg_ids: msg_ids.append(mid)
            for b in e["message"].get("content",[]):
                if b.get("type")=="tool_use":
                    inp_ = b.get("input",{}); bi = json.dumps(inp_)
                    if b["name"]=="Write" and "table.json" in str(inp_.get("content","")) and not str(inp_.get("file_path","")).endswith("table.json"):
                        table_scripts.add(os.path.basename(str(inp_.get("file_path",""))))
                    if b["name"]=="Bash":
                        for m in re.finditer(r"cat\s*>\s*(\S+)\s*<<", inp_.get("command","")):
                            if "table.json" in inp_.get("command",""): table_scripts.add(os.path.basename(m.group(1)))
                    cmd_ = inp_.get("command","") if b["name"]=="Bash" else ""
                    runs_py = lambda s: re.search(r"python3?\s+(?:-\w+\s+)*\S*%s" % re.escape(s), cmd_)
                    hit = (b["name"] in ("Write","Edit") and str(inp_.get("file_path","")).endswith("output/table.json")) or \
                          (b["name"]=="Bash" and (re.search(r"python3?\s+-\s*<<", cmd_) and "output/table.json" in cmd_ and re.search(r"(json\.dump|write\()", cmd_)
                                                  or any(s and runs_py(s) for s in table_scripts)))
                    if hit:
                        write_calls[b["id"]] = len(msg_ids)
                        if out["first_table_attempt_turn"] is None: out["first_table_attempt_turn"] = len(msg_ids)
                if b.get("type")!="tool_use": continue
                n, inp = b["name"], json.dumps(b.get("input",{}))
                out["tool_calls"][n] = out["tool_calls"].get(n,0)+1
                if n=="Skill" and ("lit-table" in inp or "hello" in inp): out["skill_triggered"]=True
                if "skills/lit-table/" in inp or "skills/hello" in inp:
                    fs = re.findall(r"skills/(?:lit-table|hello[\w-]*)/([\w./-]+)",inp)
                    cmd = b.get("input",{}).get("command","") if n=="Bash" else ""
                    runs_script = bool(re.search(r"python3?\s+(?:-\w+\s+)*\S*skills/(?:lit-table|hello)",cmd))
                    reads_file = n=="Read" or bool(re.search(r"\b(?:cat|sed|head|tail|less|more)\b[^|;&]*skills/(?:lit-table|hello)",cmd))
                    for f in fs:
                        (out["scripts_run"] if runs_script else out["skill_files_loaded"]).append(f)
                        if f.endswith("SKILL.md"): out["skill_triggered"]=True
                    # mixed commands (script + other output) count as script output; listings (ls) count as neither
                    if runs_script: pending[b["id"]] = "script"
                    elif reads_file: pending[b["id"]] = "load"
        if e.get("type")=="user":
            c = e["message"].get("content")
            if isinstance(c,list):
                for b in c:
                    if b.get("type")=="text" and b.get("text","").startswith("Base directory for this skill:"): load_txt.append(b["text"])
                    if b.get("type")=="tool_result" and b.get("tool_use_id") in write_calls and out["first_table_turn"] is None and not b.get("is_error"):
                        out["first_table_turn"] = write_calls[b["tool_use_id"]]
                    if b.get("type")=="tool_result" and b.get("tool_use_id") in pending:
                        x = b.get("content"); x = x if isinstance(x,str) else "".join(y.get("text","") for y in (x or []) if isinstance(y,dict))
                        (script_txt if pending[b["tool_use_id"]]=="script" else load_txt).append(x)
        if e.get("type")=="result":
            out.update(num_turns=e.get("num_turns"),result_subtype=e.get("subtype"),result_is_error=e.get("is_error"))
    lt, st = "\n".join(load_txt), "\n".join(script_txt)
    out.update(skill_load_chars=len(lt), skill_load_tokens=C.ds_tokens(lt) if lt else 0,
               skill_script_output_chars=len(st), skill_script_output_tokens=C.ds_tokens(st) if st else 0)
    return out

def redact(d):
    k, hits = C.key().encode(), 0
    for f in pathlib.Path(d).rglob("*"):
        if f.is_file() and not f.is_symlink():
            b = f.read_bytes()
            if k in b: hits += 1; f.write_bytes(b.replace(k,b"[REDACTED]"))
    return hits

def run_one(a, port, tid, rep):
    task = C.load_task(tid); rid = "%s__%s__%s__r%d"%(a.tag,a.condition,tid,rep)
    rd = C.RUNS/a.tag/a.condition/("%s_r%d"%(tid,rep))
    if (rd/"run.json").exists():
        old = json.loads((rd/"run.json").read_text())
        if old["exit_status"] in ("ok","success","error_max_turns","budget_cap","timeout") and old.get("max_turns")==C.MAX_TURNS: print("skip",rid); return old
        if old.get("max_turns")!=C.MAX_TURNS: sys.exit("run dir %s exists with max_turns=%s; use a new --tag" % (rd, old.get("max_turns")))
        shutil.move(str(rd), str(rd)+".failed_%d"%int(time.time()))     # keep failed attempts for audit
    if rd.exists(): shutil.rmtree(rd)
    (rd/"work/output").mkdir(parents=True); (rd/"home").mkdir()
    w = rd/"work"
    if a.setting=="fulltext":
        (w/"papers").mkdir()
        for p in task["papers"]: shutil.copy(C.TEXT_DIR/(C.safe(p["arxiv_id"])+".txt"), w/"papers")
    sd, sh = skill_dir(a.condition), None
    if sd:
        sh = tree_hash(sd)
        dst = w/".claude/skills"/("hello" if a.condition=="hello" else "lit-table")
        shutil.copytree(sd,dst,ignore=shutil.ignore_patterns("__pycache__"))
        if a.condition=="inject": (dst/"SKILL.md").unlink()     # content in prompt; scripts at same relative path
    prompt = prompt_for(task,a.condition,a.setting)
    inject_tokens = C.ds_tokens(prompt_for(task,"inject",a.setting)) - C.ds_tokens(prompt_for(task,"bare",a.setting)) if a.condition=="inject" else None
    desc_tokens = None
    if sd and a.condition!="inject":
        m = re.search(r"^description:\s*(.+)$", (sd/"SKILL.md").read_text(), re.M); desc_tokens = C.ds_tokens(m.group(1)) if m else None
    proxy.start(rid, rd/"api.jsonl", C.MAX_CNY_PER_RUN, dump_dir=(rd/"req_dump") if a.dump_requests else None, table_path=str(w/"output/table.json"))
    env = {"PATH":"/data/miniconda3/envs/env-3.8.8/bin:/usr/local/bin:/usr/bin:/bin","HOME":"/tmp/a9_agent/home","LANG":"en_US.UTF-8","TERM":"dumb",
      "ANTHROPIC_BASE_URL":"http://127.0.0.1:%d/r/%s/anthropic"%(port,rid),"ANTHROPIC_AUTH_TOKEN":"dummy-local-proxy","ANTHROPIC_MODEL":C.MODEL,
      "ANTHROPIC_DEFAULT_OPUS_MODEL":C.MODEL,"ANTHROPIC_DEFAULT_SONNET_MODEL":C.MODEL,"ANTHROPIC_DEFAULT_HAIKU_MODEL":C.MODEL,"CLAUDE_CODE_SUBAGENT_MODEL":C.MODEL,
      "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1","DISABLE_AUTOUPDATER":"1","DISABLE_TELEMETRY":"1","MAX_THINKING_TOKENS":"0","API_TIMEOUT_MS":"600000"}
    hide = ":".join([str(C.REPO),str(C.RUNS),str(C.KEY_FILE),os.path.expanduser("~/.loom")])
    cmd = [sys.executable,str(C.REPO/"harness/isolate.py"),str(w),str(rd/"home"),hide,"--",C.CLAUDE_BIN,"-p",prompt,"--output-format","stream-json",
           "--verbose","--max-turns",str(C.MAX_TURNS),"--dangerously-skip-permissions","--setting-sources","project"]
    t0 = time.time(); status = "ok"
    with open(rd/"trace.jsonl","wb") as o, open(rd/"stderr.txt","wb") as e:
        try: rc = subprocess.run(cmd,stdout=o,stderr=e,env=env,stdin=subprocess.DEVNULL,timeout=a.timeout).returncode
        except subprocess.TimeoutExpired: rc, status = -9, "timeout"
    t1 = time.time(); st = proxy.stop(rid); hits = redact(rd); tr = parse_trace(rd/"trace.jsonl")
    if st["table_turn"] is None and (w/"output/table.json").exists():
        try: json.load(open(w/"output/table.json")); st["table_turn"] = st["gen_n"]     # written in the final turn
        except Exception: pass
    if st["capped"]: status="budget_cap"
    elif status=="ok" and rc!=0: status = tr["result_subtype"] or "exit_%d"%rc
    files = {f.name:C.sha(f.read_bytes()) for f in (w/"output").glob("*") if f.is_file()}
    delivered = "table.json" in files
    turn_cap_no_table = (tr["result_subtype"]=="error_max_turns" or status=="budget_cap") and not delivered   # D1
    r = dict(run_id=rid,condition=a.condition,task_id=tid,rep=rep,setting=a.setting,harness="claude-code "+str(tr.get("cc_version")),model=C.MODEL,
      thinking_mode=C.THINKING,max_turns=C.MAX_TURNS,skill_hash=sh,start=t0,end=t1,wall_clock_s=round(t1-t0,1),exit_code=rc,exit_status=status,
      api_requests=st["n"],input_tokens_cache_hit=st["hit"],input_tokens_cache_miss=st["miss"],output_tokens=st["out"],cost_cny=round(st["cny"],5),
      peak=C.peak(),first_request=st["first"],key_hits_redacted=hits,output_files=files,delivered=delivered,turn_cap_no_table=turn_cap_no_table,prompt_sha256=C.sha(prompt.encode()),table_turn_exact=st["table_turn"],main_requests=st["gen_n"],skill_description_tokens=desc_tokens,inject_prompt_tokens=inject_tokens,**tr)
    shutil.rmtree(rd/"home",ignore_errors=True); shutil.rmtree(w/"papers",ignore_errors=True)
    (rd/"run.json").write_text(json.dumps(r,indent=1,ensure_ascii=False))
    print(rid,status,"turns",tr["num_turns"],"table" if delivered else "NO_TABLE","cny %.4f"%st["cny"],"%.0fs"%(t1-t0),"skill",tr["skill_triggered"],list(files),flush=True)
    return r

def reparse(run_dir):
    """Recompute trace-derived fields (skill load tokens, D1 flags) for an existing run without re-running it."""
    rd = pathlib.Path(run_dir); r = json.loads((rd/"run.json").read_text()); tr = parse_trace(rd/"trace.jsonl")
    r.update({k:v for k,v in tr.items() if k.startswith("skill_") or k in ("scripts_run","first_table_turn","first_table_attempt_turn")})
    r["delivered"] = "table.json" in r.get("output_files",{})
    r["turn_cap_no_table"] = (r.get("result_subtype")=="error_max_turns" or r.get("exit_status")=="budget_cap") and not r["delivered"]
    r.setdefault("max_turns", 30); (rd/"run.json").write_text(json.dumps(r,indent=1,ensure_ascii=False)); return r

if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[1]=="--reparse":
        for d in sys.argv[2:]: x = reparse(d); print(d, "load", x["skill_load_tokens"], "script", x["skill_script_output_tokens"], "delivered", x["delivered"], "cap_no_table", x["turn_cap_no_table"], "first_table_turn", x["first_table_turn"], "attempt", x["first_table_attempt_turn"], "turns", x.get("num_turns"))
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition",required=True,choices=["bare","skill_v1","skill_v2","inject","hello"])
    ap.add_argument("--split",default="dev",choices=["dev","heldout"]); ap.add_argument("--tasks",nargs="+",default=["all"])
    ap.add_argument("--reps",type=int,default=1); ap.add_argument("--setting",default="fulltext",choices=["fulltext","idonly"])
    ap.add_argument("--tag",default="default"); ap.add_argument("--jobs",type=int,default=2); ap.add_argument("--timeout",type=int,default=1500)
    ap.add_argument("--batch-cap-cny",type=float,default=3.0,help="stop launching new runs after this estimated spend")
    ap.add_argument("--unlock-heldout",action="store_true",help="required for heldout; only after v1/v2 are frozen")
    ap.add_argument("--dump-requests",action="store_true",help="save first/last request bodies (audit)")
    ap.add_argument("--max-turns",type=int,help="override max_turns (default common.MAX_TURNS=60); E2 uses 15/30/60")
    a = ap.parse_args()
    if a.max_turns: C.MAX_TURNS = a.max_turns
    if a.split=="heldout" and not a.unlock_heldout: sys.exit("heldout is locked: freeze skills first, then pass --unlock-heldout")
    tids = sorted(f.stem for f in (C.REPO/"eval/tasks"/a.split).glob("*.json")) if a.tasks==["all"] else a.tasks
    assert all((t[0]=="D")==(a.split=="dev") for t in tids), "task/split mismatch"
    assert os.access(C.CLAUDE_BIN, os.X_OK), C.CLAUDE_BIN
    b0 = balance.ledger("before %s/%s %s x%d"%(a.tag,a.condition,",".join(tids),a.reps))
    if b0 <= 50.01: sys.exit("balance alarm line reached: %.2f"%b0)
    port = proxy.serve(); spent = [0.0]; res = []
    def go(x):
        if spent[0] >= a.batch_cap_cny: print("batch cap, not launched:",x); return None
        r = run_one(a,port,*x); spent[0] += r["cost_cny"]; return r
    with ThreadPoolExecutor(a.jobs) as ex: res = [r for r in ex.map(go,[(t,k) for k in range(1,a.reps+1) for t in tids]) if r]
    time.sleep(20); b1 = balance.ledger("after %s/%s (%d runs)"%(a.tag,a.condition,len(res)),sum(r["cost_cny"] for r in res))
    with open(C.RUNS/a.tag/"index.jsonl","a") as f:
        for r in res: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    print("batch: %d runs, est %.4f CNY, balance %.2f -> %.2f"%(len(res),sum(r["cost_cny"] for r in res),b0,b1))
