---
name: lit-table
description: Build a literature comparison table of several research papers (arXiv IDs or local paper texts) where every cell is backed by a verbatim quote from the paper. Use when the user asks to compare, tabulate or summarize multiple papers for related work, a survey, or a report.
---

# lit-table: evidence-backed paper comparison tables

Goal: one row per paper, one column per aspect, and **every cell value backed by a quote copied
character-for-character from that paper**. Metadata comes from the arXiv API, never from memory.

## Workflow

1. **Locate the papers.** If `papers/<arxiv_id>.txt` exists, use it. Otherwise fetch text with
   `python3 .claude/skills/lit-table/scripts/arxiv_meta.py --text <id> ...` (writes `papers/<id>.txt`).
2. **Get metadata from the API, not memory.**
   `python3 .claude/skills/lit-table/scripts/arxiv_meta.py <id1> <id2> ... > output/meta.json`
   Copy `title`, `authors` (full list) and `year` from this file into each row.
3. **Fix the columns.** If the user named columns, use exactly those names, same spelling, same order,
   nothing extra. Otherwise choose 3-6 aspects that actually *differ* across the papers (task, data,
   method family, supervision, evaluation, key limitation). Do not add Title/Authors/Year columns -
   those are row fields.
4. **Extract evidence before writing values.** For each paper and column, search its text
   (`grep -n -i "<keyword>" papers/<id>.txt`, try synonyms) and read the surrounding lines.
   Copy one or two sentences (at least 8 words) **exactly as they appear** - do not paraphrase,
   shorten mid-sentence, fix typos, or merge sentences. Hyphenated line breaks may be joined.
5. **Write the value from the quote.** Short, comparable values within a column (a category, yes/no,
   a short phrase, or a number that appears in the quote). Never put a number in a value that is not
   in the paper. If the paper truly does not cover the aspect, write `Not reported` and quote the
   closest relevant sentence that shows what the paper does instead.
6. **Save** `output/table.json` (schema below) and `output/table.md`.
7. **Verify and repair (mandatory).**
   `python3 .claude/skills/lit-table/scripts/verify_table.py output/table.json --papers papers`
   It re-checks every quote against the paper text and the metadata against `output/meta.json`.
   For each FAIL line, re-grep the paper, replace the quote with an exact copy, and re-run until it
   prints `ALL CELLS VERIFIED` (or at most 3 rounds). Then regenerate `output/table.md`.

## table.json schema
```json
{"columns": ["Aspect A", "Aspect B"],
 "rows": [{"arxiv_id": "2101.00001", "title": "...", "authors": ["First Author", "..."], "year": 2021,
           "cells": {"Aspect A": {"value": "short value",
                                  "evidence": [{"quote": "exact sentence copied from the paper"}]}}}]}
```
`arxiv_id` without version suffix. Cell keys must equal the column names.

## Pitfalls
- Quotes from memory or from the abstract you "remember" usually fail verification - always grep.
- PDF text can contain line breaks inside sentences; copy the words in order and let the checker
  handle whitespace, but do not change words.
- Keep each quote to the specific supporting sentence; long multi-paragraph quotes are not better.
- See `examples/example_table.json` for a filled-in example.
