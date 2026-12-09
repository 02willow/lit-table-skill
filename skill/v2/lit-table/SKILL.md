---
name: lit-table
description: Build a literature comparison table of several research papers (arXiv IDs or local paper texts) where every cell is backed by a verbatim quote from the paper. Use when the user asks to compare, tabulate or summarize multiple papers for related work, a survey, or a report.
---

# lit-table: evidence-backed paper comparison tables

Goal: one row per paper, one column per aspect, and **every cell value backed by a quote copied
character-for-character from that paper that, on its own, shows the value**. Metadata comes from the
arXiv API, never from memory. Save a first complete table early, then improve it.

## Workflow

1. **Locate the papers.** If `papers/<arxiv_id>.txt` exists, use it. Otherwise fetch text with
   `python3 .claude/skills/lit-table/scripts/arxiv_meta.py --text <id> ...` (writes `papers/<id>.txt`).
2. **Get metadata from the API, not memory.**
   `python3 .claude/skills/lit-table/scripts/arxiv_meta.py <id1> <id2> ... > output/meta.json`
   Copy `title`, `authors` (full list) and `year` from this file into each row.
3. **Fix the columns.** If the user named columns, use exactly those names, same spelling, same order,
   nothing extra. Otherwise choose 3-6 aspects that actually *differ* across the papers (task, data,
   method family, supervision, evaluation, key limitation). Do not add Title/Authors/Year columns -
   those are row fields. Never more than 6.
4. **Extract evidence before writing values.** For each paper and column, search its text
   (`grep -n -i "<keyword>" papers/<id>.txt`, try synonyms) and read the surrounding lines.
   Copy one or two sentences (at least 8 words) **exactly as they appear** - do not paraphrase,
   shorten mid-sentence, fix typos, or merge sentences. Hyphenated line breaks may be joined.
   Pick the sentence that states the fact itself, not a nearby sentence about something else.
5. **Write the value from the quotes only.** Short, comparable values within a column (a category,
   yes/no, a short phrase, or a number that appears in the quote), ideally under 12 words.
   Everything the value claims must be visible in its quotes; if a value combines two facts, give one
   quote for each. Do not add details you remember or infer (dates from the arXiv ID, numbers, names).
   - For a **Year** column use the arXiv `year` from `output/meta.json` and quote the paper's first
     sentence of the abstract or its venue/copyright line - not an unrelated sentence.
6. **"Not reported" is a last resort.** Before writing it, grep the paper for at least three synonyms
   of the column (e.g. "secure aggregation" -> "aggregat", "encrypt", "privacy-preserving",
   "homomorphic"). If any hit describes the aspect - even to say the method is incompatible with it or
   does not use it - fill the cell from that sentence (e.g. "No - requires access to individual
   updates"). Only write `Not reported` when nothing relevant exists, and still quote the closest
   sentence that shows what the paper does instead.
7. **Save early** `output/table.json` (schema below) and `output/table.md` as soon as every cell has a
   value and a quote - then verify and repair. A saved table that needs fixes beats no table.
8. **Verify and repair (mandatory), at most 3 checker runs.**
   `python3 .claude/skills/lit-table/scripts/verify_table.py output/table.json --papers papers`
   This script is the checker - do **not** write your own quote checker or table-builder script; write
   `output/table.json` directly and fix it with small targeted edits.
   - `FAIL` (quote not found, missing value, number not in paper, metadata mismatch) must be fixed:
     re-grep and copy the sentence exactly, or fix the value.
   - `WEAK` (quote exists but does not show the value's words): fix each WEAK cell **once** - swap in the
     sentence that states the value, or shorten the value to what the quote says. Do not loop on WEAK.
   - `NOT-REPORTED`: do step 6 for that cell, once.
   Stop when it prints `ALL CELLS VERIFIED` (WEAK lines may remain), then regenerate `output/table.md`.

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
  handle whitespace, but do not change words. Copy symbols (e.g. ∈, ×, ℓ) from the file, not by hand.
- A quote that merely exists in the paper is not enough: it must say what the cell says.
- Keep each quote to the specific supporting sentence; long multi-paragraph quotes are not better.
- See `examples/example_table.json` for a filled-in example.
