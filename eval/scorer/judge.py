"""Tier-2 LLM judge interface (RUBRIC section 3-4). Implemented as an interface only in round 1; not run at scale.
Evaluation type: llm_judge (secondary; never the primary metric).

blind(table)            -> normalized table (columns, rows sorted by arxiv_id, values only), scrubbed of skill/script words
sample_cells(table, scores, k=12, seed) -> cells with a quote_ok quote, for J1
j1_messages(cell)       -> chat messages: does the quote support the value? yes/partial/no
j2j3_messages(request, abstracts, blind_table) -> chat messages: usefulness 1-5, comparability 1-5 (JSON reply)
call(messages, key)     -> deepseek-flash, non-thinking, temperature 0 (OpenAI-format endpoint)
Prompts are versioned here; raw replies must be saved next to the parsed result for audit."""
import json, random, re, urllib.request
PROMPT_VERSION = "judge-v0.1"
SCRUB = re.compile(r"(?i)\b(skill|script|verify_table|arxiv_meta|lit-table)\b")

def blind(table):
    cols = [c for c in table.get("columns", []) if isinstance(c, str)]
    rows = sorted(table.get("rows", []), key=lambda r: str(r.get("arxiv_id")))
    out = {"columns": cols, "rows": []}
    for r in rows:
        cells = r.get("cells") or {}
        out["rows"].append({"paper": SCRUB.sub("", str(r.get("title", ""))),
                            "values": {c: SCRUB.sub("", str((cells.get(c) or {}).get("value", "")) if isinstance(cells.get(c), dict) else "") for c in cols}})
    return out

def sample_cells(table, k=12, seed=20261125):
    cells = []
    for r in table.get("rows", []):
        for c, v in (r.get("cells") or {}).items():
            if isinstance(v, dict) and v.get("evidence"):
                q = v["evidence"][0].get("quote", "") if isinstance(v["evidence"][0], dict) else str(v["evidence"][0])
                cells.append({"arxiv_id": r.get("arxiv_id"), "column": c, "value": v.get("value", ""), "quote": q})
    random.Random(seed).shuffle(cells); return cells[:k]

def j1_messages(cell):
    return [{"role": "system", "content": "You check evidence for a literature comparison table. Answer with one word: yes, partial, or no."},
            {"role": "user", "content": "Aspect: %s\nTable value for this paper: %s\nQuote from the same paper: \"%s\"\n"
             "Does the quote support the value for this aspect of this paper?" % (cell["column"], cell["value"], cell["quote"])}]

def j2j3_messages(request, abstracts, table_blind):
    rubric = ("J2 usefulness 1-5: 5 directly usable for related work (columns separate the papers, cells specific, accurate, comparable); "
              "4 mostly usable, 1-2 vague cells; 3 needs revision (low-discrimination columns or generic cells, maybe 1 doubtful fact); "
              "2 limited help (many vague/mismatched cells or several clear errors); 1 unusable (broken, wrong papers, fabricated). "
              "J3 comparability 1-5: within each column, values use consistent granularity/type (5 all columns, 3 about half, 1 none).")
    return [{"role": "system", "content": "You grade literature comparison tables. " + rubric + " Reply JSON {\"J2\": int, \"J3\": int, \"reason\": str}."},
            {"role": "user", "content": "Request: %s\n\nPaper abstracts:\n%s\n\nTable:\n%s" % (request, abstracts, json.dumps(table_blind, ensure_ascii=False, indent=1))}]

def call(messages, key, model="deepseek-flash"):
    body = {"model": model, "messages": messages, "temperature": 0, "thinking": {"type": "disabled"}}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    return r["choices"][0]["message"]["content"], r.get("usage", {})

def parse_j1(text):
    t = text.strip().lower()
    return "partial" if t.startswith("partial") else "yes" if t.startswith("yes") else "no" if t.startswith("no") else None

# ---- D2: abstention correctness check (RUBRIC v1.1) ----------------------------------------------------
# For a cell the agent marked "Not reported"-type, ask whether the paper really lacks the information.
# Retrieval-limited: we pass the k paragraphs of the paper most lexically similar to the column name
# (a full paper is too long for a cheap judge). The judge answers correct / incorrect / unsure.
def top_paragraphs(paper_text, query, k=6, max_chars=6000):
    paras = [p.strip() for p in re.split(r"\n\s*\n", paper_text) if len(p.strip()) > 80]
    q = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    scored = sorted(paras, key=lambda p: -len(q & set(re.findall(r"[a-z0-9]{3,}", p.lower()))))
    out, n = [], 0
    for p in scored[:k]:
        if n + len(p) > max_chars: break
        out.append(p); n += len(p)
    return out

def abstention_messages(cell, paper_text, topic=""):
    ctx = "\n---\n".join(top_paragraphs(paper_text, cell["column"] + " " + topic))
    return [{"role": "system", "content": "You verify a literature table. A cell was left as 'not reported'. Decide from the excerpts whether the paper "
             "actually states this information. Reply JSON {\"verdict\": \"correct\"|\"incorrect\"|\"unsure\", \"evidence\": \"short quote or empty\"}. "
             "correct = the excerpts do not contain the information; incorrect = they do (quote it)."},
            {"role": "user", "content": "Aspect (column): %s\nCell value: %s\n\nExcerpts from the paper:\n%s" % (cell["column"], cell["value"], ctx)}]

def parse_json_reply(text):
    m = re.search(r"\{.*\}", text, re.S)
    try: return json.loads(m.group(0)) if m else None
    except ValueError: return None
