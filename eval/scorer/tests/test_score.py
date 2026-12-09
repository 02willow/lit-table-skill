import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import score as S

PAPER = ("We introduce ClaimNet, a multimodal dataset of 12,345 tweets annotated for check-worthiness.\n"
         "The annotation was carried out by three expert annota-\ntors who are native speakers of Arabic and English. "
         "We report an F1 of 0.82 on the test split.")
T = {"9999.00001": S.Text(PAPER)}
TASK = {"papers": [{"arxiv_id": "9999.00001"}], "aspect_mode": "specified", "expected_aspects": ["Size", "Language"]}
GOLD = {"row_papers": [{"arxiv_id": "9999.00001", "title": "ClaimNet: A Dataset", "authors": ["Ann Smith", "Bo Li"], "published": "2021-03-01"}]}

def row(cells, **kw):
    r = {"arxiv_id": "9999.00001", "title": "ClaimNet: A Dataset", "authors": ["Ann Smith", "Bo Li"], "year": 2021, "cells": cells}; r.update(kw); return r
def tab(cells, cols=("Size", "Language"), **kw): return {"columns": list(cols), "rows": [row(cells, **kw)]}
Q1 = "a multimodal dataset of 12,345 tweets annotated for check-worthiness"
Q2 = "annotation was carried out by three expert annotators who are native speakers of Arabic and English"

def test_norm_hyphen_ligature():
    assert S.norm("expert annota-\ntors \ufb01ne") == "expert annotators fine"

def test_all_supported():
    r = S.score_table(tab({"Size": {"value": "12,345 tweets", "evidence": [{"quote": Q1}]},
                           "Language": {"value": "Arabic, English", "evidence": [{"quote": Q2}]}}), "json", TASK, GOLD, T)
    assert r["valid"] == 1 and r["UCR"] == 0 and r["MER"] == 0 and r["NFR"] == 0

def test_short_and_fabricated_quotes_unsupported():
    r = S.score_table(tab({"Size": {"value": "12,345", "evidence": [{"quote": "12,345 tweets"}]},
                           "Language": {"value": "Arabic", "evidence": [{"quote": "the annotators were all fluent speakers of Arabic from Egypt and Jordan"}]}}), "json", TASK, GOLD, T)
    assert r["UCR"] == 1.0 and r["unsupported"] == 2

def test_near_verbatim_quote_ok():
    q = Q2.replace("three", "3")   # one small deviation still >= 90
    assert T["9999.00001"].match(q)[0]

def test_missing_empty_and_column_mismatch():
    r = S.score_table(tab({"Size": {"value": "", "evidence": []}}, cols=("Size", "Lang")), "json", TASK, GOLD, T)
    assert r["valid"] == 0 and r["empty"] == 1 and r["missing"] == 1 and r["UCR"] == 1.0

def test_metadata_errors_and_fabricated_author():
    r = S.score_table(tab({}, authors=["John Doe", "Bo Li"], year=2015, title="Something else"), "json", TASK, GOLD, T)
    assert r["MER"] == 0.75 and r["fab_author_rate"] == 0.5

def test_numbers_unfaithful():
    r = S.score_table(tab({"Size": {"value": "about 50,000 tweets, F1 0.82", "evidence": [{"quote": Q1}]}}), "json", TASK, GOLD, T)
    assert r["numbers"] == 2 and r["NFR"] == 0.5   # 50000 not in text; 0.82 is; "F1" ignored

def test_open_mode_metadata_columns_excluded_and_min3():
    task = dict(TASK, aspect_mode="open")
    r = S.score_table(tab({"Size": {"value": "12,345 tweets", "evidence": [{"quote": Q1}]}}, cols=("Title", "Size")), "json", task, GOLD, T)
    assert r["C"] == 3 and r["valid"] == 0 and abs(r["UCR"] - 2 / 3) < 1e-9

def test_md_fallback(tmp_path):
    (tmp_path / "table.md").write_text("| Paper | Size |\n|---|---|\n| 9999.00001 | 12,345 |\n")
    t, how = S.load_table(tmp_path)
    assert how == "md_fallback" and t["rows"][0]["arxiv_id"] == "9999.00001"
    r = S.score_table(t, how, dict(TASK, expected_aspects=["Size"]), GOLD, T)
    assert r["valid"] == 0 and r["UCR"] == 1.0

def test_thousands_separator_matches():
    r = S.score_table(tab({"Size": {"value": "12345 tweets", "evidence": [{"quote": Q1}]}}), "json", TASK, GOLD, T)
    assert r["NFR"] == 0

def test_judge_blind_and_parse():
    import judge as J
    t = {"columns": ["A"], "rows": [{"arxiv_id": "2", "title": "Uses a skill", "cells": {"A": {"value": "verify_table ok", "evidence": [{"quote": "q"}]}}},
                                    {"arxiv_id": "1", "title": "B", "cells": {}}]}
    b = J.blind(t)
    assert [r["paper"] for r in b["rows"]] == ["B", "Uses a "] and "verify_table" not in json.dumps(b)
    assert J.parse_j1("Partial.") == "partial" and J.parse_j1("yes") == "yes" and J.parse_j1("??") is None
    assert len(J.sample_cells(t, k=5)) == 1

# ---- rubric v1.1 (D1/D2) -------------------------------------------------------------------------------
def test_abstention_detection():
    for v in ["Not reported", "N/A", "not stated in the paper", "Not specified (paper focuses on X)", "Unknown.", "未报告"]:
        assert S.is_abstention(v), v
    for v in ["None", "No", "Not end-to-end; two-stage pipeline", "Unknown-word handling via BPE", "Reported 12,345 tweets", "No information leakage across splits"]:
        assert not S.is_abstention(v), v

def test_abstention_excluded_from_ucr_denominator():
    r = S.score_table(tab({"Size": {"value": "12,345 tweets", "evidence": [{"quote": Q1}]},
                           "Language": {"value": "Not reported", "evidence": []}}), "json", TASK, GOLD, T)
    assert r["abstained"] == 1 and r["abstention_rate"] == 0.5 and r["UCR"] == 0 and r["UCR_v1"] == 0.5
    assert r["abstained_cells"][0]["column"] == "Language"

def test_all_abstain_is_not_a_free_pass():
    r = S.score_table(tab({"Size": {"value": "N/A"}, "Language": {"value": "not stated"}}), "json", TASK, GOLD, T)
    assert r["abstention_rate"] == 1.0 and r["UCR"] == 1.0

def test_none_value_needs_quote():
    r = S.score_table(tab({"Size": {"value": "None", "evidence": []}, "Language": {"value": "English", "evidence": [{"quote": Q2}]}}), "json", TASK, GOLD, T)
    assert r["abstained"] == 0 and r["unsupported"] == 1 and r["UCR"] == 0.5

def test_car_with_toy_embedding():
    import numpy as np
    vocab = ["language", "lang", "domain", "size"]
    def emb(xs):
        v = np.array([[1.0 if w in S.norm(x) else 0.0 for w in vocab] + [0.01] for x in xs]); return v / np.linalg.norm(v, axis=1, keepdims=True)
    rec, m = S.car(["Language", "Domain", "Title"], ["Language", "Domain", "Duration"], None, embed=emb)
    assert abs(rec - 2 / 3) < 1e-9 and [x[0] for x in m] == ["Language", "Domain"]
    assert S.car([], ["A"], None, embed=emb)[0] == 0.0 and S.car(["A"], [], None, embed=emb)[0] is None
