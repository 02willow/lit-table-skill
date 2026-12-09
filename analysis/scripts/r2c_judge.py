"""Independent result-to-claim judgment (Type-B), non-Claude model. The prompt contains ONLY the raw files (claims,
plan, rubric, raw results, changelog, machine-computed stats.json) + role + goal. No analyst summary or interpretation.
python r2c_judge.py <dir with files> <out.json> [model]"""
import json, sys, pathlib, re, urllib.request, time
sys.path.insert(0, sys.argv[4]) if len(sys.argv) > 4 else None
D = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2]); MODEL = sys.argv[3] if len(sys.argv) > 3 else "deepseek-v4-pro"
key = re.search(r'DEEPSEEK_API_KEY\s*=\s*["\']?([^"\'\s]+)', pathlib.Path("~/.deepseek_env").expanduser().read_text()).group(1)
files = ["CLAIMS.md", "VALIDATION_PLAN.md", "RUBRIC.md", "HELDOUT_RESULTS.md", "CHANGELOG_v1_to_v2.md", "stats_for_judge.json"]
body = "\n\n".join("===== FILE: %s =====\n%s" % (f, (D / f).read_text()) for f in files)
role = ("You are an independent reviewer judging whether pre-registered research claims are supported by experimental results. "
        "You did not design or run the study. Be strict; do not inflate. Use the pre-registered thresholds in CLAIMS.md and the methods "
        "in VALIDATION_PLAN.md (revision v1.1 overrides where they conflict). stats_for_judge.json was computed by a script from the raw run "
        "files; field names explain themselves. Where a claim's criteria are only partly met, say so.")
goal = ("For each of C1, C2, C3 (3a, 3b, 3c separately), C4, C6, E1, E2, E3 output a JSON object in a JSON list with keys: "
        "claim, verdict (supported | not_supported | partial | inconclusive | not_tested), criteria_check (list of {criterion, value, met}), "
        "what_results_support, what_results_dont_support, missing_evidence, confidence (high|medium|low). "
        "Then add one object {claim: 'integrity', concerns: [...]} listing any integrity or validity concerns you see "
        "(e.g. judge model same family as agent, uncalibrated LLM judge, ceiling, confounds). Output JSON only.")
msgs = [{"role": "system", "content": role}, {"role": "user", "content": body + "\n\n===== TASK =====\n" + goal}]
req = urllib.request.Request("https://api.deepseek.com/chat/completions", json.dumps({"model": MODEL, "messages": msgs, "temperature": 0}).encode(),
                             {"Content-Type": "application/json", "Authorization": "Bearer " + key})
t0 = time.time(); r = json.load(urllib.request.urlopen(req, timeout=900))
OUT.write_text(json.dumps({"model": r.get("model"), "requested_model": MODEL, "usage": r.get("usage"), "elapsed_s": round(time.time() - t0, 1),
                           "files": files, "role": role, "goal": goal, "raw": r["choices"][0]["message"]["content"],
                           "reasoning": r["choices"][0]["message"].get("reasoning_content")}, ensure_ascii=False, indent=1))
print(json.dumps({"model": r.get("model"), "usage": r.get("usage")}))
