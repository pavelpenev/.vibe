# .vibe — Mistral Vibe configuration

Configuration for Mistral Vibe sessions: system prompt, agent profiles,
skills, and harness config.

## Layout

- `prompts/orchestrator.md` — the system prompt every new session loads
  (~5.5KB): identity, autonomy directive, hard stops, subagents, large
  tasks, working directory, output style, notes.
- `agents/*.toml` — 11 subagent profiles (roster below).
- `skills/` — design, plan, review, git-workflow, lisp-implementor,
  lisp-spec-writer, web-search.
- `config.toml` — models, providers, tools, and the goal continuation
  prompt override.
- `AGENTS.md` — user-level instructions: long-running commands, record
  integrity, skill loading, autonomy.

## How sessions work

New sessions resolve `system_prompt_id = "orchestrator"` (set in
`agents/orchestrator.toml`) to `prompts/orchestrator.md` via the harness's
`load_prompt` (user prompts dir first). The prompt leads with an autonomy
directive — take the next step yourself, flag assumptions in one line —
followed by a short mechanical Hard Stops section, which always wins.
Large tasks are explored and decomposed into ordered, verifiable chunks
before any code is written. Goal continuations re-inject two standing
rules every turn (config.toml `goal_continuation_prompt`): parked or
deferred work counts as remaining work, and self-invented limits are not
blocks.

## Roster

| Profile | Model | Role |
|---|---|---|
| orchestrator | mistral-5-0-flash (low) | this prompt; delegates |
| executor | mistral-5-0-nano (high) | implements bounded chunks |
| executor-escalation | mistral-5-0-flash (high) | hard chunks, failed-twice chunks |
| explorer | mistral-5-0-nano (high) | read-only codebase mapping |
| researcher | mistral-5-0-nano (high) | web research |
| designer | mistral-5-0-flash (high) | design proposals |
| planner | mistral-5-0-flash (high) | ordered chunk plans |
| advisor | mistral-5-0-flash (max) | second opinions |
| reviewer-ds | deepseek-v4-1-flash-1214 (high) | independent review |
| reviewer-m5f | mistral-5-0-flash (high) | panel second seat |
| verify-executor | mistral-5-0-nano (low) | runs verification commands |

## Review model

Orchestrator direct-read of every diff plus verify-executor at committed
HEAD for all code. reviewer-ds alone for ordinary semantic deltas; a
ds+m5f panel for security-sensitive, cross-module, or large/hairy code.
Mechanical diffs (proven whitespace-only or token-identical) skip
reviewers. Secrets findings are relayed verbatim immediately.

## Records

Per-project notes live in `~/.vibe/workspaces/<project>/notes.md`
(gitignored), append-only via `>>`. Record decisions, assumptions, and
blockers as they happen; never store secrets or logs there.

## Operating principles

- Rules are added only when a measured failure justifies them.
- Deletions are preferred over archiving; everything is git-recoverable.
