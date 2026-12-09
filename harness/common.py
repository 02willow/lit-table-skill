"""Shared config. Paths are overridable by env so the repo runs on any Linux host."""
import os, json, re, datetime, pathlib, hashlib
REPO = pathlib.Path(__file__).resolve().parents[1]
TOOLS = pathlib.Path(os.environ.get("A9_TOOLS", REPO.parent / "tools")).resolve()
CLAUDE_BIN = os.environ.get("A9_CLAUDE", str(TOOLS / "cc/package/claude"))
# Paper texts: default <repo>/data/papers_txt; override with A9_DATA=<dir containing papers_txt/ and MANIFEST.json>
# (held-out texts are fetched by Nova into a separate checkout; see README "Data directories").
DATA_DIR = pathlib.Path(os.environ.get("A9_DATA", REPO / "data")).resolve()
TEXT_DIR = DATA_DIR / "papers_txt"
RUNS = pathlib.Path(os.environ.get("A9_RUNS", REPO.parent / "runs")).resolve()   # raw traces: outside git
KEY_FILE = pathlib.Path(os.path.expanduser("~/.deepseek_env"))
MODEL, THINKING = "deepseek-flash", "disabled"
MAX_TURNS = int(os.environ.get("A9_MAX_TURNS", 60))   # decision D1 (2026-11-26): 60 for every condition; 30 was round-1 dev only
MAX_CNY_PER_RUN = 1.00          # same ceiling for every condition (raised with max_turns 60; bare@30 peaked at 0.18)
PRICE = {"hit": 0.02, "miss": 1.0, "out": 4.0}   # CNY per 1M, off-peak, deepseek-flash, read 2026-11-25
CONTRACT = ('\n\nSave the final table to `output/table.json` with this structure: `{"columns": [..], "rows": '
 '[{"arxiv_id": "...", "title": "...", "authors": ["..."], "year": 2020, "cells": {"<column>": {"value": "...", '
 '"evidence": [{"quote": "<verbatim text from the paper>"}]}}}]}`. Every cell needs at least one verbatim quote '
 'from that paper as its source. Also save a readable `output/table.md`.')
SETTING_NOTE = {"fulltext": "\n\nThe full text of each paper is in `papers/<arxiv_id>.txt`.", "idonly": ""}

def key():
    m = re.search(r'DEEPSEEK_API_KEY\s*=\s*["\']?([^"\'\s]+)', KEY_FILE.read_text())
    return m.group(1)
def peak(now=None):
    n = now or datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    return n.weekday() < 5 and (9 <= n.hour < 12 or 14 <= n.hour < 18)
def cost(hit, miss, out, pk=None):
    k = 2 if (peak() if pk is None else pk) else 1
    return k * (hit*PRICE["hit"] + miss*PRICE["miss"] + out*PRICE["out"]) / 1e6
def safe(aid): return aid.replace("/", "_")
def sha(b): return hashlib.sha256(b).hexdigest()
def load_task(tid):
    return json.loads((REPO/"eval/tasks"/("dev" if tid[0]=="D" else "heldout")/(tid+".json")).read_text())

DS_TOKENIZER = pathlib.Path(os.environ.get("A9_DS_TOKENIZER", TOOLS / "models/dsv4flash/tokenizer.json"))
_TOK = None
def ds_tokens(text):
    """Token count with the DeepSeek-V4-Flash tokenizer (hf-mirror deepseek-ai/DeepSeek-V4-Flash tokenizer.json);
    an approximation of deepseek-flash (V4.1) billing tokens. None if the tokenizer is unavailable."""
    global _TOK
    try:
        if _TOK is None:
            from tokenizers import Tokenizer; _TOK = Tokenizer.from_file(str(DS_TOKENIZER))
        return len(_TOK.encode(text).ids)
    except Exception: return None
