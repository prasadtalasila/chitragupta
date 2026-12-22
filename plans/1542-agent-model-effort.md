# Choose the agent's model and effort in the webapp

Status: approved by the owner on 2026-12-22, then finalised against real runs
of all three agents (see Tested).

## Problem

The webapp starts Claude Code, Codex or OpenCode with whatever model and
effort that agent's own config names. The page neither shows nor changes
them. The token log records the model after the fact and never the effort.

## Behaviour

- A control beside Send shows the model and effort. Until the first message
  it opens two lists, Model and Effort, both starting at "Agent's own
  setting".
- Both lists come from the running agent. Effort offers only the levels the
  chosen model supports, and is hidden when it supports none.
- The first message fixes the choice. The control then says that changing it
  needs a new conversation, and offers one. A new conversation starts with
  the last choice selected.
- Once the agent reports its model, the control shows that. If it differs
  from the chosen model, the conversation says so.
- If the agent gives no list, the control shows "Agent's own setting" and
  offers no choice. Prompts still work.
- The token log records the effort the agent's own log reports. The Tokens
  panel and `draft tokens show` gain an Effort column; a session without one,
  including every earlier one, reads "not recorded".

## Out of scope

- Changing model or effort during a conversation.
- API keys, providers and the agents' own config files.
- A model list kept in this repository.
- Choosing a model per skill.
- Splitting a session's tokens by model, or recording subagents' models.

## Approaches

| Approach | Trade-off |
| --- | --- |
| A. Fields in the New conversation dialog | Smallest change, but the first conversation offers no choice and the model is not visible afterwards |
| **B. A control beside Send (chosen by the owner, 2026-12-22)** | Covers the first conversation and stays visible; an unsent choice has to reach an agent that is already running |

## How it works

1. **Model list.** Each adapter reads it once its agent is ready, and the
   stream carries it to the page. Claude Code: `models` in its `initialize`
   reply. Codex: `model/list`. OpenCode: `GET /config/providers`.
2. **Sending the choice.** `POST /api/agent/prompt` gains optional `model`
   and `effort`. The server refuses them after the first prompt, and refuses
   any value that is not in the agent's list, so no free text reaches a
   command line.
3. **Applying it.** Claude Code: the still-empty process restarts with
   `--model` and `--effort`. Codex: `model` and `effort` on `turn/start`.
   OpenCode: `model` and `variant` on `prompt_async`.
4. **Keeping it.** The adapter passes both values again at every process
   start and on every prompt, never relying on the agent to remember them:
   Claude Code's `--resume` keeps the model but drops the effort. The page
   saves the choice with the session id and sends it when it resumes a
   conversation after a reload.
5. **Reported model.** Compared with the resolved model of the chosen entry,
   since Claude Code's `opus` runs as a full model id. Main agent only.
   Codex reports one only at a thread's start and when it reroutes a turn.
6. **Effort in the token log.** The three readers in `core/tokens/` gain
   `effort`, taken from the last main-agent reply, as `model` is. Claude Code:
   `effort` on assistant rows. Codex: `effort` in `turn_context`. OpenCode:
   `variant` in the session's `model` column, where `default` means not
   recorded.
7. **Terminal runs.** A skill's closing `draft tokens mark`, the end-of-turn
   hook and the webapp's own mark all use those readers, so all three record
   effort with no change to any skill or hook.

## Tested on 2026-12-22

One-word prompts, from an empty folder, outside the webapp.

| Agent | What ran | Result |
| --- | --- | --- |
| Claude Code 2.1.323 | haiku/low, sonnet/high, opus/medium, sonnet/unset | Each ran as chosen, and the transcript names both |
| Codex 0.173.0 | gpt-6.2-sol/low, gpt-6.2-astra/high | Each request carried both; the rollout names both |
| OpenCode 1.19.6 | Three free models over the variants none, low, high and max; one model without variants | Each ran as chosen, and the session row names both |

Codex is not logged in on the test machine, so it ran against a local server
that recorded its requests. No OpenAI model has answered with a chosen effort.
OpenCode's `subq-savant-1.4-free` with `max` gave no answer within 45 s
through the server, and answered when retried with `opencode run`.

What the runs settled:

- **A bad effort is never refused by the agent.** Claude Code ignores it with
  a warning. Codex sends it on. OpenCode runs and records it. The server's
  check against the agent's list is therefore the only guard.
- **A bad Claude Code model fails only at the first reply**, as an error result.
- **Resuming without the choice** keeps both on Codex, but on Claude Code
  only the model.
- **A model without effort support** (Claude Haiku 4.5) records none.

## Calls made here, open to correction

- No new CLI flag: in a terminal, the agents' own flags already choose a
  model. The Effort column does appear in both the CLI and the webapp.
- The lists load on first open, because the initial JavaScript is close to
  its size limit.
- One issue, one PR, one MINOR version.

## Done when

- For each agent, a test shows the chosen model and effort reaching it, on
  the first prompt, after a process restart and after a resume.
- A choice sent after the first prompt, or absent from the agent's list, is
  refused.
- With nothing chosen, each agent gets exactly what it gets today.
- The Effort column appears in the Tokens panel and in `draft tokens show`,
  and logs written before this change still read.
- A mark from a terminal skill run and an end-of-turn checkpoint both carry
  the effort, for all three agents.
- `docs/CLI.md` and the webapp documentation describe both.
