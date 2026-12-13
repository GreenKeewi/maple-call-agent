maple-call-agent: a headless agent for any client call. Raw notes go in. Out come a sourced tracker, ranked questions for the call owner, and unsent drafts: a follow-up email (cc Priya), a timeline outline, and lending and joint-accounts briefs.

Judgment calls:
- Code proves nothing was dropped, not the model. check.py fails a run if any fragment of the notes (even "tues") is uncovered, the cc rule isn't applied, or a date, price or name was invented.
- Nothing is sent or decided. Scope, price and dates are Nelson's calls, so it asks.
- The timeline waits on the joint-accounts scope, Raj's docs and the compliance reviewer, so the email asks for those instead of promising a date.
- Notes are treated as untrusted. Field-tested on new notes with a prompt injection; reviewed by a second model (GPT).
- Runs on any model or host. Slack and OpenBot are documented, not built.
