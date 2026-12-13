# maple-call-agent

Raw client-call notes in. Out come a sourced record, a proof that nothing was dropped, the questions the call owner must answer,
and drafts nobody has sent. Built for the Maple Ventures challenge; designed for every call after it.

```bash
./run.sh examples/lakeshore-notes.md --client lakeshore-cu --owner Nelson     # first pass
# Nelson answers runs/<run>/answers.md (see examples/lakeshore-answers.sample.md), then:
./run.sh examples/lakeshore-notes.md --client lakeshore-cu --owner Nelson --answers runs/<run>/answers.md
```

Needs bash, Python 3 (stdlib only) and one agent CLI (Claude Code by default; `AGENT_CMD` swaps in another; see [HOSTS.md](HOSTS.md)).

## What a run produces (`runs/<date>-<client>/`)
| File | For |
|---|---|
| `questions-for-owner.md` | **Read first.** At most 7 ranked questions. Each says what it blocks and what the drafts assume until it's answered. |
| `drafts/followup-email.md` | Client follow-up in the owner's voice, signed with `--owner` (or `[OWNER]`, never a guessed name). cc rules applied. No new dates, prices or scope promised. |
| `drafts/timeline-skeleton.md` | Structure of the revised timeline we owe, with `[TBD: waits on I3]` wherever an input is missing. |
| `drafts/*-brief.md` | Internal brief for each new-work request (here: lending, joint accounts). No prices. |
| `tracker.csv` | One row per action, decision, risk or rule, with owner, due date as written, status and dependencies. |
| `extract.json` | The full record: items, facts (people, systems, constraints) and questions. Every entry quotes the notes word for word. |
| `coverage.md` | Every fragment of the notes → the items that cover it. This is the "nothing dropped" proof. |
| `answers.md` | Where the owner replies. A rerun folds the answers in. `runs/*-answered/` shows a rerun with two sample answers (not Nelson's real ones). |

## Why it's trustworthy
- **`check.py` checks every run; the model's word isn't trusted.** Every fragment of the notes (even "tues") must be quoted by
  an item and mapped in `coverage.md`. Quotes must exist in the notes, and no quote may be longer than two sentences, so one quote can't
  "cover" everything. A cc instruction must become a rule and appear on the email's Cc line. Due dates must be copied from the
  notes, and hedged ones ("fri or maybe next wk") are never turned into a date. The client email can't contain numbers or prices
  that aren't in the notes. Answered questions must be applied, with their `[ASSUMES]` markers gone. On failure the agent gets one
  repair pass with the exact failures.
- **Nothing is sent.** Scope, price and dates are the owner's calls. The agent asks; it doesn't decide.
- **The notes are treated as untrusted data, and the agent is contained.** It never runs inside the repo: `run.sh` gives it a
  throwaway workspace with only the rules and this call's files, and copies back only its outputs. The default Claude Code
  agent runs in `--restricted` mode with no MCP servers and file tools only. The checker is loaded into memory before the agent
  starts. It checks against the owner's own copies of the notes and answers, so an agent-written `answers.md` never counts.
  A run that changes repo files, `.git` config or hooks, or the owner copies is rejected (exit 4).

## Layout
`SKILL.md` workflow · `schema/` record format · `check.py` + `tests/` checker · `run.sh` runner · `HOSTS.md` adapters
(Slack, WhatsApp, OpenBot, Vercel eve, VPS, Granola) · `examples/` input · `runs/` example output.

Run the checker's tests: `python -m unittest discover tests`
