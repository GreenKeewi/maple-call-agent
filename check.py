#!/usr/bin/env python3
"""Deterministic checks on a run folder. "Nothing dropped" is verified here, not trusted to the model.

Usage: python -I check.py <run_dir>
Exit 0 = pass, 1 = fail. Each problem prints one line: FAIL: <reason>
"""
import json
import re
import sys
from pathlib import Path

ITEM_TYPES = {"our_action", "their_action", "decision", "risk", "rule", "info"}
ITEM_KEYS = ["id", "type", "title", "owner", "due", "status", "source_quote", "depends_on", "question_ids"]
FACT_KEYS = ["id", "kind", "text", "source_quote"]
QUESTION_KEYS = ["id", "question", "why", "blocks", "answer"]
REQUIRED_FILES = ["notes.md", "extract.json", "coverage.md", "questions-for-nelson.md",
                  "tracker.csv", "drafts/followup-email.md"]
DRAFT_BANNER = "DRAFT - NOT SENT"
DATE_HINT = re.compile(r"\d|\b(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\b|next w", re.I)
HEDGE = re.compile(r"\bor\b|maybe|\?|\bish\b|\babout\b|\baround\b", re.I)
MAX_QUOTE_SENTENCES = 2   # a quote may span two sentences ("X asked Y. N said Z") but not the whole notes
MAX_QUOTE_WORDS = 45
CURLY = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "﻿": ""})


def norm(text):
    """Make quotes and notes comparable: fold curly quotes/BOM, drop markdown bullets, headings,
    emphasis and ?!., lowercase, collapse whitespace."""
    text = text.translate(CURLY).lower()
    text = re.sub(r"(?m)^\s*(?:[-*+•>]|#+|\d+[.)])\s+", " ", text)
    text = re.sub(r"[?!.*#]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def contains(haystack_n, needle_n):
    """Whole-word containment on normalized text, so 'n' is not covered by 'mon'."""
    if not needle_n:
        return True
    return re.search(r"(?<![a-z0-9])" + re.escape(needle_n) + r"(?![a-z0-9])", haystack_n) is not None


def fragments(notes):
    """The smallest pieces of the notes that must each be accounted for."""
    out = []
    for p in re.split(r"[.?!\n,;]", notes.translate(CURLY)):
        p = re.sub(r"^\s*(?:[-*+•>]|#+|\d+[.)])\s+", "", p).strip(" *#\t")
        if re.search(r"[a-z0-9]", p, re.I):
            out.append(p)
    return out


def sentence_count(quote):
    return len([s for s in re.split(r"[.?!]+(?:\s|$)", quote.strip()) if s.strip()])


def parse_coverage(text):
    """coverage.md table rows -> [(normalized fragment, {ids})]."""
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and not set(cells[0]) <= set("-: "):
            rows.append((norm(cells[0]), set(re.findall(r"\b[IF]\d+\b", " ".join(cells[1:])))))
    return rows


def parse_answers(text):
    """answers.md -> {Qn: answer text} for questions the owner actually answered."""
    answers = {}
    for m in re.finditer(r"(?ms)^##\s*(Q\d+)\b[^\n]*\n(.*?)(?=^##\s*Q\d+|\Z)", text):
        body = [l for l in m.group(2).splitlines()
                if l.strip() and not re.fullmatch(r"\s*[*_].*[*_]\s*", l)]
        if body:
            answers[m.group(1)] = "\n".join(body).strip()
    return answers


def check_shapes(items, facts, questions):
    fails = []
    for name, rows, keys in (("item", items, ITEM_KEYS), ("fact", facts, FACT_KEYS),
                             ("question", questions, QUESTION_KEYS)):
        if not isinstance(rows, list):
            return [f"{name}s must be a list"]
        for r in rows:
            if not isinstance(r, dict):
                fails.append(f"{name} entry is not an object: {r!r}")
                continue
            missing = [k for k in keys if k not in r]
            if missing:
                fails.append(f"{name} {r.get('id', '?')} missing keys {missing}")
            elif not isinstance(r.get("source_quote", ""), str):
                fails.append(f"{name} {r['id']} source_quote must be a string")
    for i in items:
        if not isinstance(i, dict) or any(k not in i for k in ITEM_KEYS):
            continue
        if not isinstance(i["due"], dict):
            fails.append(f"{i['id']} due must be an object {{raw, normalized}}, got {i['due']!r}")
        for k in ("depends_on", "question_ids"):
            if not isinstance(i[k], list):
                fails.append(f"{i['id']} {k} must be a list, got {i[k]!r}")
    return fails


def check(run_dir):
    run = Path(run_dir)
    fails = [f"missing file {f}" for f in REQUIRED_FILES if not (run / f).is_file()]
    if fails:
        return fails

    notes = (run / "notes.md").read_text(encoding="utf-8-sig")
    try:
        data = json.loads((run / "extract.json").read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        return [f"extract.json is not valid JSON: {e}"]
    if not isinstance(data, dict):
        return ["extract.json must be an object"]

    items, facts, questions = data.get("items", []), data.get("facts", []), data.get("questions", [])
    fails = check_shapes(items, facts, questions)
    if fails:
        return fails

    notes_n = norm(notes)
    by_id = {}
    for r in items + facts:
        q = r["source_quote"]
        by_id[r["id"]] = norm(q)
        if q and not contains(notes_n, norm(q)):
            fails.append(f"{r['id']} source_quote not in notes: {q!r}")
        if sentence_count(q) > MAX_QUOTE_SENTENCES or len(q.split()) > MAX_QUOTE_WORDS:
            fails.append(f"{r['id']} source_quote too long (max {MAX_QUOTE_SENTENCES} sentences / "
                         f"{MAX_QUOTE_WORDS} words): quote the specific part")

    q_ids = {q["id"] for q in questions}
    for i in items:
        if i["type"] not in ITEM_TYPES:
            fails.append(f"{i['id']} bad type {i['type']!r} (allowed: {sorted(ITEM_TYPES)})")
        for ref in i["question_ids"]:
            if ref not in q_ids:
                fails.append(f"{i['id']} references unknown question {ref}")
        raw, normalized = i["due"].get("raw") or "", i["due"].get("normalized")
        if raw and not contains(notes_n, norm(raw)):
            fails.append(f"{i['id']} due.raw not in notes: {raw!r} (copy it word for word)")
        if normalized and (not DATE_HINT.search(raw) or HEDGE.search(raw)):
            fails.append(f"{i['id']} invented date: normalized {normalized!r} from raw {raw!r}")

    # Nothing dropped: every fragment quoted by some item/fact, and mapped in coverage.md.
    coverage = parse_coverage((run / "coverage.md").read_text(encoding="utf-8-sig"))
    for frag in fragments(notes):
        f_n = norm(frag)
        quoted_by = {rid for rid, q in by_id.items() if contains(q, f_n)}
        if not quoted_by:
            fails.append(f"uncovered notes fragment: {frag!r}")
        elif not any(contains(row, f_n) and ids & quoted_by for row, ids in coverage):
            fails.append(f"coverage.md does not map fragment {frag!r} to an id that quotes it "
                         f"(any of {sorted(quoted_by)})")

    # Rules: a cc instruction in the notes must become an email_cc rule, and be on the Cc line.
    cc_rules = [i for i in items if i["type"] == "rule" and i.get("applies_to") == "email_cc"]
    if re.search(r"\bcc\b", notes, re.I) and not any(str(i.get("value", "")).strip() for i in cc_rules):
        fails.append("notes mention cc but no rule item has applies_to 'email_cc' with a value")
    email = (run / "drafts" / "followup-email.md").read_text(encoding="utf-8-sig")
    cc_line = next((l for l in email.splitlines() if re.match(r"^\W*cc\W*:", l, re.I)), "")
    for i in cc_rules:
        name = str(i.get("value", "")).strip()
        if name and not contains(norm(cc_line), norm(name)):
            fails.append(f"rule {i['id']} not applied: {name!r} missing from Cc line")

    # Drafts: marked, and the client email carries no numbers or prices the notes don't have.
    drafts = {d.name: d.read_text(encoding="utf-8-sig") for d in sorted((run / "drafts").glob("*.md"))}
    for name, text in drafts.items():
        if not text.lstrip().startswith(DRAFT_BANNER):
            fails.append(f"drafts/{name} must start with {DRAFT_BANNER!r}")
        for price in re.findall(r"[$€£]\s?\d[\d,.]*\s?[kKmM]?", text):
            if not contains(notes_n, norm(price)):
                fails.append(f"drafts/{name} has a price not in notes: {price!r}")
    for num in set(re.findall(r"(?<![A-Za-z$\d])\d+(?:st|nd|rd|th)?\b", email.split(DRAFT_BANNER, 1)[-1])):
        if not contains(notes_n, num.lower()):
            fails.append(f"drafts/followup-email.md has a number not in notes: {num!r} (dates/amounts need Nelson)")

    # Answers: anything Nelson answered must be applied, and its assumption markers gone.
    answers_path = run / "answers.md"
    if answers_path.is_file():
        q_by_id = {q["id"]: q for q in questions}
        for qid in parse_answers(answers_path.read_text(encoding="utf-8-sig")):
            if not (q_by_id.get(qid) or {}).get("answer"):
                fails.append(f"{qid} is answered in answers.md but its answer is not applied in extract.json")
            for name, text in drafts.items():
                if re.search(r"\[ASSUMES " + qid + r"\b", text):
                    fails.append(f"drafts/{name} still contains [ASSUMES {qid}...] although {qid} is answered")
    return fails


def main():
    if len(sys.argv) != 2:
        print("usage: python -I check.py <run_dir>")
        return 2
    try:
        fails = check(sys.argv[1])
    except Exception as e:  # never a traceback: a malformed run is a failed run
        fails = [f"checker could not read the run: {type(e).__name__}: {e}"]
    for f in fails:
        print(f"FAIL: {f}")
    if not fails:
        print("PASS: every notes fragment quoted and mapped, rules applied, no invented dates or prices, "
              "answers applied, drafts marked")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
