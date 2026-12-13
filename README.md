# maple-call-agent

Raw client-call notes in. Out come a sourced record, a proof that nothing was dropped, the questions the call owner must answer,
and drafts nobody has sent. Built for the Maple Ventures challenge; designed for every call after it.

```bash
./run.sh examples/lakeshore-notes.md --client lakeshore-cu          # first pass
# Nelson answers runs/<run>/answers.md, then:
./run.sh examples/lakeshore-notes.md --client lakeshore-cu --answers runs/<run>/answers.md
```

Needs bash, Python 3 (stdlib only) and one agent CLI (Claude Code by default; `AGENT_CMD` swaps in another; see [HOSTS.md](HOSTS.md)).

## What a run produces (`runs/<date>-<client>/`)
| File | For |
|---|---|
| `questions-for-nelson.md` | **Read first.** At most 7 ranked questions. Each says what it blocks and what the drafts assume until it's answered. |
| `drafts/followup-email.md` | Client follow-up in the owner's voice. cc rules applied. No new dates, prices or scope promised. |
| `drafts/timeline-skeleton.md` | Structure of the revised timeline we owe, with `[TBD: waits on I3]` wherever an input is missing. |
| `drafts/*-brief.md` | Internal brief for each new-work request (here: lending, joint accounts). No prices. |
| `tracker.csv` | One row per action, decision, risk or rule, with owner, due date as written, status and dependencies. |
| `extract.json` | The full record: items, facts (people, systems, constraints) and questions. Every entry quotes the notes word for word. |
| `coverage.md` | Every fragment of the notes → the items that cover it. This is the "nothing dropped" proof. |
| `answers.md` | Where the owner replies. A rerun folds the answers in. |

## Why it's trustworthy
- **`check.py` checks every run; the model's word isn't trusted.** Every fragment of the notes (even "tues") must be quoted by an item,
  every quote must exist in the notes, rules like "cc Priya" must appear in the email, dates can't be invented, and every draft
  must be marked `DRAFT - NOT SENT`. On failure the agent gets one repair pass with the exact failures.
- **Nothing is sent.** Scope, price and dates are the owner's calls. The agent asks; it doesn't decide.
- **The notes are treated as untrusted data.** By default the agent gets file tools only, and a run that changes the checker or the rules is rejected.

## Layout
`SKILL.md` workflow · `schema/` record format · `check.py` + `tests/` checker · `run.sh` runner · `HOSTS.md` adapters
(Slack, WhatsApp, OpenBot, Vercel eve, VPS, Granola) · `examples/` input · `runs/` example output.

Run the checker's tests: `python -m unittest discover tests`
