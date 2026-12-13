# maple-call-agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A host-independent agent skill and headless runner. It turns raw client-call notes into a sourced record, a coverage proof, questions for Nelson and drafts that are never sent. It is shown working with one real run on the Lakeshore CU notes.

**Architecture:** `SKILL.md` holds the workflow. Any agent CLI runs it through `run.sh`, which writes a run folder. A stdlib Python checker (`check.py`) checks the run folder deterministically: schema, coverage, rules applied, no invented numbers. That way "nothing dropped" is verified by code, not trusted to the model.

**Tech Stack:** Markdown, JSON, bash, Python 3.11 stdlib (no installs), Claude Code CLI 2.1.x (`claude -p`).

**Spec:** `docs/superpowers/specs/2026-12-13-maple-call-agent-design.md`

## Global Constraints
- No dependencies to install. Python stdlib only, plus bash.
- The agent never sends anything. Every draft starts with `DRAFT - NOT SENT`.
- Each assumption in a draft is marked inline as `[ASSUMES Q<n>: ...]`.
- Item types are exactly: `our_action`, `their_action`, `decision`, `risk`, `rule`, `info`.
- Runner default: `claude -p`. Override with the `AGENT_CMD` env var.
- "maple" appears in the repo name and the README title.

## Review Focus
- **Notes with no dates or owners at all:** no invented values. `due.normalized` is null and a question is raised. Test: `test_invented_date_flagged` in Task 1.
- **A notes fragment the model skipped:** check.py fails and names the fragment. Test: `test_uncovered_fragment_fails` in Task 1.
- **A rule item (cc Priya) the email draft doesn't follow:** check.py fails. Test: `test_rule_not_applied_fails` in Task 1.
- **Rerun with answers.md:** answered questions carry their answer, and drafts drop those `[ASSUMES]` markers. Covered by the manual check in Task 3.
- **The agent CLI exits non-zero or writes nothing:** run.sh exits non-zero with a clear message, not a half-written folder that looks complete. Covered by the manual check in Task 2.

---

### Task 1: Record schema + checker

**Files:**
- Create: `schema/extract.schema.json` (documented JSON Schema, used as reference and in the prompt)
- Create: `check.py`
- Create: `tests/test_check.py`, `tests/fixtures/good/` (notes.md, extract.json, coverage.md, drafts/followup-email.md)

**Interfaces:**
- Produces: `python check.py <run_dir>`. Exit code 0 means pass, 1 means fail, and each problem prints as one line `FAIL: <reason>`.
- Fragments: notes.md is split on `.`, `?` and newlines. Each trimmed fragment of 3 or more words must appear verbatim (case-insensitive, whitespace collapsed) in at least one `source_quote` of an item or fact.
- Rule check: every `rule` item that has `applies_to: "email_cc"` and `value: <name>` must have `<name>` on the `Cc:` line of `drafts/followup-email.md`.
- Number check: every `due.normalized` that is not null must come from a `due.raw` that contains a digit or a weekday name. Otherwise it fails with "invented date".
- Schema check: required keys `items[].{id,type,title,owner,due{raw,normalized},status,source_quote,depends_on,question_ids}`, `facts[].{id,kind,text,source_quote}`, `questions[].{id,question,why,blocks,answer}`. `type` must be one of the allowed types.

- [ ] Step 1: Write the tests (unittest), each copying the good fixture to a tempdir and changing it:
  `test_good_fixture_passes` (exit 0), `test_uncovered_fragment_fails` (delete the item quoting "Priya" and assert "uncovered" plus the fragment text appear in the output), `test_rule_not_applied_fails` (remove Priya from Cc and assert "rule" appears), `test_invented_date_flagged` (set raw "soon" and normalized "2026-12-18", assert "invented date"), `test_bad_type_fails` (type "todo").
- [ ] Step 2: `python -m unittest discover tests`. Expected: FAIL (check.py missing).
- [ ] Step 3: Implement `check.py` and the schema file.
- [ ] Step 4: `python -m unittest discover tests`. Expected: 5 tests OK.
- [ ] Step 5: `git init`, then commit `feat: record schema and run checker`.

### Task 2: SKILL.md + headless runner

**Files:**
- Create: `SKILL.md` (frontmatter: name `maple-call-agent` and a description; body covers the 5-step flow from the spec, the item types, the output file contract, the draft rules, and the rule that answers.md takes priority over assumptions)
- Create: `run.sh`

**Interfaces:**
- Consumes: `check.py <run_dir>` from Task 1.
- Produces: `./run.sh <notes.md> [--client <slug>] [--answers <answers.md>] [--out <run_dir>]`. It creates `runs/<YYYY-MM-DD>-<slug>/`, copies notes.md (and answers.md) in, and calls `$AGENT_CMD` (default `claude -p --permission-mode acceptEdits --add-dir <run_dir>`). The prompt is "Follow SKILL.md. Run dir: <run_dir>." with SKILL.md contents included. Afterwards it runs check.py and exits with its code.
- Run dir contract: `notes.md extract.json tracker.csv coverage.md questions-for-nelson.md answers.md drafts/followup-email.md drafts/timeline-skeleton.md drafts/*-brief.md` (a brief only if an upsell request exists).
- `answers.md` format: `## Q<n>` headings followed by free text. The template is generated with one empty heading per question.

- [ ] Step 1: Write SKILL.md and run.sh.
- [ ] Step 2: Failure check: `AGENT_CMD=false ./run.sh tests/fixtures/good/notes.md --client smoke`. Expected: non-zero exit and the line "agent command failed".
- [ ] Step 3: Commit `feat: skill and headless runner`.

### Task 3: Real Lakeshore run

**Files:**
- Create: `examples/lakeshore-notes.md` (the call notes copied word for word)
- Create: `runs/2026-12-13-lakeshore-cu/*` (generated)

- [ ] Step 1: `./run.sh examples/lakeshore-notes.md --client lakeshore-cu`. Expected: check.py exits 0.
- [ ] Step 2: Review by hand against the notes. All 8 items are present (demo feedback, joint accounts scope, Raj API docs, revised timeline, lending + cost, check-in 17/18, compliance reviewer, Priya cc). Questions cover: joint accounts scope, lending pricing intent, the 17th or 18th conflict, the compliance contact, the call date, and whether the timeline should wait for Raj's docs. The email draft has Priya in Cc and doesn't promise a date or price.
- [ ] Step 3: Answers rerun. Fill in two answers, run `./run.sh ... --answers`, and confirm those `[ASSUMES]` markers are gone. Revert to an unanswered state for the submission, and keep the answered rerun as `runs/...-answered/` to show the loop.
- [ ] Step 4: Commit `feat: lakeshore example run`.

### Task 4: Adapters doc, README, submission pack, push

**Files:**
- Create: `HOSTS.md` (local CLI, OpenBot: load SKILL.md into an agent plus a webhook routine, Slack/WhatsApp through its messaging; license and full-access caveats; Vercel eve agent directory; VPS; Granola intake; GitHub sync; model swap, including a local model)
- Create: `README.md` ("maple-call-agent", quickstart, what each output is for, limits)
- Create: `submission/notes-on-what-you-made.md` (150 words or fewer), `submission/questions-for-nelson.md` (taken from the run, ranked)

- [ ] Step 1: Write the docs. Check `submission/notes-on-what-you-made.md` with `wc -w` (150 or fewer).
- [ ] Step 2: Commit `docs: hosts, readme, submission pack`.
- [ ] Step 3: Ask the user whether the repo should be public or private, then `gh repo create maple-call-agent --source . --push --<visibility>`.
