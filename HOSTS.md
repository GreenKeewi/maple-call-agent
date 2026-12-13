# Hosts and channels: plug in whatever you like

The core of this repo is `SKILL.md` (the workflow), `schema/` (the record format), `check.py` (the deterministic checker)
and `run.sh` (the headless runner). None of them depend on where the agent runs, which model it uses, or how
notes arrive and questions go out. Everything below is an adapter. None of these adapters are built yet; each
section is the integration plan.

```
 intake            core (this repo)                          review channel
 ───────           ─────────────────                         ──────────────
 paste / file ┐                                              ┌ files (today: answers.md)
 Granola      ├──► run.sh → agent + SKILL.md → check.py ───► ┤ Slack thread
 transcript   ┘          ▲                                   └ WhatsApp
                         └──────── answers.md ◄──────────────── owner replies
```

## Model: any agent CLI that takes a prompt
| Model or CLI | `AGENT_CMD` | Notes |
|---|---|---|
| Claude Code (default) | *(unset)* | Uses your Claude plan. `--restricted --strict-mcp-config --tools Read,Write,Edit,Glob,Grep`: no shell, web or MCP tools (so no mail connectors), file tools confined to the workspace. For unattended runs (VPS, cron), run `claude setup-token` and set `CLAUDE_CODE_OAUTH_TOKEN`, because interactive logins expire. |
| Codex | `codex exec -s workspace-write --skip-git-repo-check` | The example run in `runs/` was produced this way. |
| Local model | any ACP or OpenAI-compatible CLI, e.g. OpenCode with Ollama | Notes never leave the machine. Use a model with tool calling and 64k or more of context. Smaller models miss items more often, and `check.py` catches those misses. |

Whatever the model, `check.py` decides whether a run counts. Failures go back to the agent once (`MAX_REPAIRS=1`).
The agent always works in a throwaway workspace, not in the repo, and the checker verifies against the owner's own copies of the
notes and answers. A run that changes repo files, `.git` config or hooks, or those owner copies is rejected (exit 4).
Residual risk: an agent CLI that ignores its own folder sandbox could still reach other files on the machine. For notes you don't
trust, run it in a container or as a separate user, and recover from a fresh clone after a rejected run.

## Where it runs
- **Local:** `./run.sh notes.md --client acme`. Done.
- **VPS:** clone the repo, install one agent CLI and log it in with a long-lived token, then trigger `run.sh` from cron, a
  webhook handler or a file watcher on an inbox folder. Run it as an unprivileged user that can write only to `runs/`.
- **OpenBot** ([openbot.run](https://openbot.run)): create an agent and install `SKILL.md` as a skill. OpenBot skills
  are `SKILL.md` folders, so it loads as is. Add a *webhook routine* (signed POST to `hooks.openbot.run`) so a
  Granola or Zapier event starts a run. Questions and drafts go to Slack or WhatsApp through OpenBot's messaging.
  ⚠️ Two caveats for client work: the license is PolyForm Noncommercial (commercial use needs a paid license), and
  agents run with full access and approvals off. Give it a dedicated machine with no other credentials on it.
- **Vercel eve:** an eve agent is a directory of instructions, skills, tools and channels. Drop `SKILL.md` in as a
  skill and wrap `check.py` as a tool (or port its ~100 lines to TS). Use eve's channels for Slack. Choose this when you
  want durable, hosted, multi-user operation.

## Intake
- **Granola:** when a meeting ends, export the notes or transcript to a `notes.md` and call `run.sh` (through a webhook, Zapier or
  Granola's API or MCP, depending on your plan; check which one you have access to). The skill treats AI-generated
  summaries the same as handwritten notes: everything must be quoted from them.
- **Transcripts:** they work, but coverage is per sentence, so long transcripts produce long coverage tables. Summarize
  first, or loosen the fragment rule in `check.py`.

## Review channel (the question loop)
- **Today (headless):** the owner fills in `runs/<run>/answers.md`, then runs
  `./run.sh notes.md --client acme --answers runs/<run>/answers.md`. Answered assumptions disappear from the drafts.
- **Slack or WhatsApp:** post `questions-for-nelson.md` as a thread, collect replies into `answers.md` (one reply per
  `Q<n>`), rerun, and post the updated drafts with Approve and Edit buttons. Sending the client email stays a human
  action.

## Sync
`runs/` is plain files. Commit them to a private repo per client, or sync them to Notion or Linear from `tracker.csv`. Over
time the `facts[]` in each run become the client profile (people, rules such as "cc Priya", constraints). The next
step is to feed the previous run's facts into the next call automatically.

## Data handling
Call notes from a regulated client (here a credit union) go to whichever model provider you configure. Use a provider
with a business data agreement, or a local model, before running real client notes. The agent has no
shell, web or email access by default, and nothing is ever sent automatically.
