# maple-call-agent: design

## Intent
Maple Ventures work sample (30 to 45 min; judgment is graded above polish). Nelson's raw client-call notes must turn into
a full record where nothing is dropped. The tool must also work for every future call like this one. The
submission needs: what we made (repo link plus output files), this AI session, and the questions we'd ask Nelson
before acting. "maple" goes in every title.

## Goals
- Raw call notes in. Out comes a structured record of **actions** and **facts** (people, roles, systems,
  constraints, preferences, uncertainties), each tied to the exact source text.
- **Proof that nothing was dropped:** `coverage.md` maps every fragment of the notes to one or more item IDs.
- **Questions for Nelson** sit between extraction and drafting. A draft that depends on an unanswered question is
  still written, with its assumptions marked.
- **Drafts only, never sent:** a follow-up email to the client (cc rules applied), a revised-timeline outline with
  marked blanks, and an internal brief for any upsell request.
- A headless Q&A loop: Nelson fills in `answers.md`, and a rerun updates the record and the drafts.
- The full notes stay as context for every step.

## Non-goals (for now)
Slack or WhatsApp loop, Granola intake, hosting, a UI, GitHub Actions. All are documented as adapters, none built.

## Anti-goals
- The agent sends anything external, or makes scope or pricing decisions.
- A timeline or price is invented and stated as fact.
- A detail from the notes is missing from the output.
- A demo-only tool that can't run on the next call's notes.

## Architecture (approved)
The core is independent of any host. Hosts and channels are adapters that you plug in.

```
maple-call-agent/
  SKILL.md                     the workflow and rules (works in Claude Code, Codex, OpenBot, eve)
  schema/extract.schema.json   record format
  run.sh                       headless: run.sh <notes.md> [answers.md] → runs/<date>-<client>/
  runs/<date>-<client>/
    notes.md  extract.json  tracker.csv  coverage.md
    questions-for-nelson.md  answers.md
    drafts/followup-email.md  drafts/timeline-skeleton.md  drafts/<upsell>-brief.md
  HOSTS.md                     adapters: local CLI · OpenBot (SKILL.md + webhook routine, Slack/WhatsApp
                               via its messaging) · Vercel eve (agent dir) · VPS · Granola intake · GitHub sync
  README.md
```

### Record model (extract.json)
- `items[]`: id, type (`our_action` | `their_action` | `decision` | `risk` | `rule` | `info`), title, owner,
  due (raw text plus a normalized value or null), status, `source_quote`, `depends_on[]`, `question_ids[]`, confidence.
- `facts[]`: people (name, org, role, contact rules), systems, constraints. Each has a `source_quote`.
- `questions[]`: id, for (Nelson by default), question, why it matters, which items or drafts it blocks, answer (from answers.md).

### Flow
1. Read the notes, plus answers.md if present.
2. Extract items and facts, then write the coverage map.
3. Raise questions for every ambiguity, inferred value, or missing owner or date.
4. Write drafts. Apply every `rule` item (e.g. cc Priya). Mark each assumption inline as `[ASSUMES Q3: …]`.
5. Check: no line uncovered, every rule applied, no invented numbers.

## Approaches considered
- **OpenBot-native workflow:** rejected as the core. Workflows are built in its app with no file format to put in a
  repo. It also has a PolyForm Noncommercial license (commercial use needs a paid license) and runs agents with
  full access, which matters for a credit-union client who has raised compliance. Kept as an adapter.
- **Vercel eve hosted agent:** rejected for now, because it means deploying a platform within a 45-min budget. It's
  the documented scale-up path.
- **Portable skill + headless runner + repo (chosen):** reviewers can read it, it runs on any host, and it ships today.

## Decisions (user)
Plan B (brain + one real run + deployment notes). Headless first. Host-agnostic: Slack, eve, VPS and local are plug-ins.
Synced to a GitHub repo.

Model is swappable. Claude Code CLI is the default: it uses the user's Claude plan, with no API key and no local GPU needed.
The repo is a framework and base to build on, not a finished product. Approved 2026-12-13.

## Calls I made (correct if wrong)
- `run.sh` uses `claude -p` by default, and the `AGENT_CMD` env var swaps in `codex exec` or others.
- No GitHub Actions; repo sync is a plain push.
- Repo lives at `Documents/code/maple-call-agent`; public or private visibility is the user's choice at push time.
- The call date is unknown ("tues"). Today is Sun 2026-12-13, which makes Thu = Dec 17 and Fri = Dec 18. The record
  flags this; it is not resolved.

## Left to the builder
Exact prompt wording, the CSV columns, and the README copy.
