#!/usr/bin/env python3
"""Deterministic checks on a run folder. "Nothing dropped" is verified here, not trusted to the model.

Usage: python check.py <run_dir>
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


def norm(text):
    """Lowercase, drop ?!. and collapse whitespace, so quotes match notes despite formatting."""
    text = re.sub(r"[?!.]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def fragments(notes):
    """Split notes into the smallest pieces that must each be accounted for."""
    parts = re.split(r"[.?!\n,;]", notes)
    return [p.strip() for p in parts if re.search(r"[a-z0-9]", p, re.I)]


def check(run_dir):
    run = Path(run_dir)
    fails = []
    for f in REQUIRED_FILES:
        if not (run / f).is_file():
            fails.append(f"missing file {f}")
    if fails:
        return fails

    notes = (run / "notes.md").read_text(encoding="utf-8")
    try:
        data = json.loads((run / "extract.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"extract.json is not valid JSON: {e}"]

    items, facts, questions = data.get("items", []), data.get("facts", []), data.get("questions", [])
    for name, rows, keys in (("item", items, ITEM_KEYS), ("fact", facts, FACT_KEYS),
                             ("question", questions, QUESTION_KEYS)):
        for r in rows:
            missing = [k for k in keys if k not in r]
            if missing:
                fails.append(f"{name} {r.get('id', '?')} missing keys {missing}")
    if fails:
        return fails

    q_ids = {q["id"] for q in questions}
    notes_n = norm(notes)
    quotes = []
    for r in items + facts:
        q = norm(r["source_quote"])
        quotes.append(q)
        if q and q not in notes_n:
            fails.append(f"{r['id']} source_quote not in notes: {r['source_quote']!r}")
    for i in items:
        if i["type"] not in ITEM_TYPES:
            fails.append(f"{i['id']} bad type {i['type']!r} (allowed: {sorted(ITEM_TYPES)})")
        for ref in i["question_ids"]:
            if ref not in q_ids:
                fails.append(f"{i['id']} references unknown question {ref}")
        due = i["due"] or {}
        if due.get("normalized") and not DATE_HINT.search(due.get("raw") or ""):
            fails.append(f"{i['id']} invented date: normalized {due['normalized']!r} from raw {due.get('raw')!r}")

    for frag in fragments(notes):
        if not any(norm(frag) in q for q in quotes):
            fails.append(f"uncovered notes fragment: {frag!r}")

    email = (run / "drafts" / "followup-email.md").read_text(encoding="utf-8")
    cc_line = next((l for l in email.splitlines() if l.lower().startswith("cc:")), "")
    for i in items:
        if i["type"] == "rule" and i.get("applies_to") == "email_cc":
            if str(i.get("value", "")).lower() not in cc_line.lower():
                fails.append(f"rule {i['id']} not applied: {i.get('value')!r} missing from Cc line")

    for d in sorted((run / "drafts").glob("*.md")):
        if not d.read_text(encoding="utf-8").lstrip().startswith(DRAFT_BANNER):
            fails.append(f"drafts/{d.name} must start with {DRAFT_BANNER!r}")
    return fails


def main():
    if len(sys.argv) != 2:
        print("usage: python check.py <run_dir>")
        return 2
    fails = check(sys.argv[1])
    for f in fails:
        print(f"FAIL: {f}")
    if not fails:
        print("PASS: every notes fragment covered, rules applied, no invented dates, drafts marked")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
