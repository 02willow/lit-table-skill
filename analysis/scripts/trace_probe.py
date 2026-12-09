"""Felix read-only trace probe (round 1). Reads trace.jsonl / table.json / table.md from Nova's run dirs; writes nothing there.
Outputs JSON lines per run with: tool-use counts, self-written-checker indicators, final assistant text (for no-table runs),
columns of delivered tables, number of Read calls on papers, max context."""
import json, sys, pathlib, re
RUNS = pathlib.Path(sys.argv[1]); tags = sys.argv[2:]
CHK = re.compile(r"(?i)(verbatim|quote).{0,200}(\bin\b\s+\w*text|find\(|rapidfuzz|difflib|SequenceMatcher|normaliz)|(def\s+\w*(verify|check)\w*)")
for tag in tags:
    for rd in sorted((RUNS / tag).glob("*/*_r*")):
        tr = rd / "trace.jsonl"
        if not tr.exists(): continue
        L = [json.loads(l) for l in open(tr) if l.strip()]
        turns = 0; tools = []; chk_turns = []; last_text = ""; reads = 0; writes_table = []
        for x in L:
            if x.get("type") != "assistant": continue
            turns += 1
            for c in x["message"].get("content", []):
                if c.get("type") == "text": last_text = c["text"]
                if c.get("type") == "tool_use":
                    inp = json.dumps(c.get("input", {}))
                    tools.append(c["name"])
                    if c["name"] == "Read" and "papers/" in inp: reads += 1
                    if c["name"] in ("Bash", "Write", "Edit") and CHK.search(inp) and "verify_table.py" not in inp: chk_turns.append(turns)
                    if "table.json" in inp and c["name"] in ("Write", "Bash", "Edit"): writes_table.append(turns)
        res = [x for x in L if x.get("type") == "result"]
        out = rd / "work/output"
        cols = None
        try: cols = len(json.load(open(out / "table.json")).get("columns", []))
        except Exception: pass
        print(json.dumps({"tag": tag, "run": rd.parent.name + "/" + rd.name, "assistant_msgs": turns, "n_tools": len(tools),
            "bash": tools.count("Bash"), "write": tools.count("Write"), "edit": tools.count("Edit"), "read_papers": reads,
            "selfcheck_msgs": len(chk_turns), "first_selfcheck": chk_turns[0] if chk_turns else None,
            "table_write_msgs": writes_table[:8], "n_cols": cols, "outputs": sorted(p.name for p in out.glob("*")) if out.exists() else [],
            "result_subtype": res[0].get("subtype") if res else None, "last_text": last_text[-600:]}, ensure_ascii=False))
