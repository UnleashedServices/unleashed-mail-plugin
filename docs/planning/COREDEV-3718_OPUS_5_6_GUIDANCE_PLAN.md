# COREDEV-3718 — The plugin's guidance names Claude Opus 5.6 and Sonnet 5.6

**Status:** Planning, revision 2
**Created:** 2026-12-21
**Last Updated:** 2026-12-21
**Ticket:** COREDEV-3718 (parent Epic COREDEV-2485; Relates COREDEV-2875, COREDEV-2873, COREDEV-3117)
**Branch:** `feat/COREDEV-3718-opus-5-6-guidance` off `origin/alpha` (942e7d8, PR #133 merged, same tree as 1a61932), PR into `alpha`

## Overview

The owner's request, word for word: "We're going to need to update the plugin to 5.6 if it specifically states 5.5. If
it just says opus that is good."

Three shipped texts state 5.5 as current: `agents/ai-engineer.md`, `agents/concurrency-reviewer.md` and
`AGENT_CONTRACTS.md` §11. CI also pins a Claude Code below the lowest version for 5.6
(`.github/workflows/plugin-ci.yml:272` and `:576`). This plan updates all four, and adds the request rules that are new
with 5.6 and tests that find an old model id.

Revision 2 replaces request rules with many conditions by one set of safe defaults for all three current models, and
names the pages for an exception.

**What does not change:**

- The aliases in frontmatter (3 `opus`, 7 `sonnet`, 11 `inherit`; `AGENT_CONTRACTS.md:474-476`). An alias moves to the
  newest model when Claude Code is updated: from 2.1.354, `opus` is Opus 5.6 and `sonnet` is Sonnet 5.6 (F2).
- History: old `CHANGELOG.md` entries, `docs/planning/`, `docs/audits/`, and the README sections of past releases, which
  name 5.5 at `README.md:149-150`, `:168-169` and `:189`.
- The ids in `scripts/tests/test_validate_plugin_assembly.py:31-34`. They are examples that the validator must reject.
- The app's own code (COREDEV-3117).

## Approach

Line pins cite 1a61932 (plugin 2.8.39). The whole change was applied to a scratch clone; "measured" means there, on the
texts below.

### 1. Facts (pages read 2026-12-21)

P = `platform.claude.com/docs/en`, CC = `code.claude.com/docs/en`, B = P/build-with-claude. "Both guides" =
P/models/opus-5-6/migration-guide and P/models/sonnet-5-6/migration-guide.

| # | Fact | Page |
|---|---|---|
| F1 | The newest ids in the three families the plugin names are `claude-opus-5-6`, `claude-sonnet-5-6` and `claude-haiku-5-5`. "If you're unsure which model to use, start with Claude Opus 5.6 for most workloads". Default effort on the API: `medium` for all three. | P/models/overview |
| F2 | On the Anthropic API the aliases give Opus 5.6, Sonnet 5.6 and Haiku 5.5. "Use Claude Code v2.1.354 or later with Opus 5.6 and Sonnet 5.6." | CC/model-config |
| F3 | Claude Code's default effort is `medium` for "Fable 5.2, Opus 5.5 and later, Sonnet 5.5 and later, and Haiku 5.5". The page's order (variable, picked level or `--effort`, settings, model default) is for the session. | CC/model-config |
| F4 | An agent with no `effort`: (1) `CLAUDE_CODE_EFFORT_LEVEL`; (2) the level of the agent that started it, or of the current turn; (3) `CLAUDE_CODE_SUBAGENT_EFFORT`; only then the session's level, and only on the session's own model. | CC/sub-agents |
| F5 | With no `thinking` field, all three models think adaptively. `enabled` with a budget is a 400 on all three. `disabled` is a 400 on Opus and Sonnet 5.5 and 5.6; Haiku 5.5 takes it at `high` effort or lower. Only Sonnet 5.5 takes `between_tools`, at `high` or lower. A response can start with `thinking` blocks, and they count toward `max_tokens`. | B/thinking/reference/configuration; both guides |
| F6 | Sampling, on API version `2023-06-01`, which the example sends (`agents/ai-engineer.md:92`): only the default value of `temperature` or `top_p` passes, not both together. On `2026-10-21` any value is a 400. | same page |
| F7 | A prefilled last turn is a 400 from Claude 4.6 on. A forced tool is a 400 on Opus and Sonnet 5.5 and 5.6, not on Haiku 5.5. With `auto`, the model "might not call the tool". | same page; B/thinking/reference/tool-use; both guides |
| F8 | On models later than 5.5, `nullable` and most other keywords outside JSON Schema are a 400 in an output schema or a strict tool; the replacement is a type list with `null`, or an `anyOf`. The model can make up a missing value; allow `null`. Allow about twice the output, thinking included. | B/structured-outputs/later-models; both guides |
| F9 | "Use a JSON output only at `end_turn`, and run tool calls only at `tool_use`." In a stream the stop reason is in `message_delta`. A refusal "can come after a complete `tool_use` block"; its output is to be discarded. `schema_enforcement_failed` is a 200: discard the response, run none of its calls, keep it out of the history, and "retry a limited number of times". `model_context_window_exceeded` needs handling too. | both guides; B/refusals-and-fallback/reference/responses; B/structured-outputs/output-that-never-matches |
| F10 | `fallbacks: "default"` needs the beta header `server-side-fallback-2026-07-01`. Haiku 5.5 has no fallback model: with `"default"` a declined request stays declined, with no error; a list is a 400. A prompt that asks for written-out reasoning can be refused (`reasoning_extraction`), and no fallback retries that. | B/refusals-and-fallback/reference/fallback-models and /categories; B/refusals-and-fallback/server-side-fallback/requests |
| F11 | After a refusal partway through a stream, "the fallback model continues from the first model's `text` blocks only". When the turn goes back: keep the text and the `fallback` block in place; leave out `thinking`, `redacted_thinking` and `tool_use` before the last `fallback` block, with no `tool_result`; keep the beta header. | B/refusals-and-fallback/server-side-fallback/responses |
| F12 | A conversation "that still holds the declined turn" is usually refused again: "Remove the turn that was declined, rephrase it, or clear the history." | B/refusals-and-fallback/reference/responses |
| F13 | With thinking blocks sent back, a changed `system`, `tools` or earlier message is a 400 on Opus 5.6 and Sonnet 5.6, and a possible 400 on the 5.5 models; only the thinking that already follows the change becomes invalid. "A release that changes your system prompt or tools" counts: a running conversation keeps the copy it has. Assistant turns go back exactly as returned, empty thinking blocks included; with tool results this is "Required". The newest thinking blocks may be left out, but none in between. A conversation with another history starts "from a summary instead". | B/preserved-thinking/prefix-checks and /change-tools-or-instructions; B/thinking/reference/blocks |
| F14 | A new value goes into its own text block of the next user message, after any tool results. A user message has less authority than a system message when the two conflict. Neither is a guarantee: "apply limits such as read-only mode in the code that runs your tools". | same page; B/mid-conversation-system-messages |
| F15 | "Put untrusted content only in tool results": "never in `system` prompts or plain user `text` blocks". The page's example is an inbound email. The system prompt states the policy, and the content is a JSON object that names its source. The app may write the `tool_use` and `tool_result` pair itself, with a new `id` each time. `tool_choice: {"type": "none"}` turns tools off for one request. | P/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks; B/preserved-thinking/change-tools-or-instructions |
| F16 | To remove personal data or injected text: remove it from every message that repeats it, keep the `tool_result` block with a short note, and delete every thinking block after the first place it appeared. Each block "can repeat the text". If it was in `system` or `tools`, that is every block. After an injected result, "check the tool calls made since, and undo what you need to". | B/preserved-thinking/change-tools-or-instructions |
| F17 | Opus 5.6 needs 30-day data retention unless the organization is eligible for zero retention with it; otherwise a 400. The workspace setting covers every model. Sonnet 5.6 and Haiku 5.5 are not on the list. | P/manage-claude/api-and-data-retention |
| F18 | The three ids support effort. Claude Haiku 4.5 is not on the list of models that do. The Models API reports a model's capabilities. | B/effort; P/models/overview |

**Where a page or the app's source changed a design decision.** The source was followed each time:

| Decision for revision 2 | What the source says | Result |
|---|---|---|
| A route without tools puts the email text into the user message. | Never in a plain user `text` block (F15). | The route writes a `tool_use` and `tool_result` pair itself. |
| Discard the text of a declined part. | The next model continues from that text (F11). | Text before a `fallback` block stays; text of a final `refusal` is discarded. |
| `fallbacks` sent to Haiku 5.5 is a defect. | A list is a 400; `"default"` has no effect (F10). | `blocker` for a list, `warning` for `"default"`. |
| Any sampling value or non-adaptive thinking is a defect. | A few forms still pass (F5, F6). | `warning` for those, `blocker` for the rest. |
| Clean email text with `LLMInputSanitizer`; log through `PIIRedactor`. | `sanitize` only escapes, and the redactor masks only patterns (app source, below). | The rule names `sanitizeForPromptContext`, and logs hold counts and ids, not text. |

**Measured on macOS with Claude Code 2.1.354** (npm `latest`; `stable` is 2.1.352):

- **F19.** The commands of both CI steps pass on the old and on the changed tree: `claude plugin validate --strict
  .claude-plugin/marketplace.json`, `claude plugin validate .claude-plugin/plugin.json` (exit 0, with the warning that
  `plugin-ci.yml:284-285` expects) and `scripts/ci-load-check.sh` (`:582`). Broken plugins still fail: a `hooks` key in
  `plugin.json`, a wrong MCP path and a `github` source each stop the load check; a marketplace entry with no source and
  broken agent frontmatter each make `claude plugin validate` exit 1.
- **F20.** The CI comment asks for a re-check of three copied sets at every bump (`plugin-ci.yml:270-271`). The 2.1.354
  binary is compiled and no longer shows them, so they were compared with the pages. `KNOWN_EVENTS` misses two events,
  `Interrupt` and `PreSkillShellCommand` (CC/hooks). With both added it holds 35; `claude plugin validate` accepts all 35
  and calls an invented one unknown, but only as a warning (exit 0), so `validate-hooks.py` stays the real check.
  `KNOWN_SKILL_KEYS` misses one documented key, `compatibility` (CC/skills). `MODEL_ALIASES` needs no change for what the
  plugin ships (§4).

**Measured in the app's source** (version branch, d59e1f3de):

- `LLMInputSanitizer.sanitize`, which today's example calls, only escapes structure: quotes and newlines become
  backslash sequences, and "ignore previous instructions" stays. `sanitizeForPromptContext` replaces known injection
  phrases and keeps the text readable; its comment names it for "email bodies, subjects, and other external content".
- `PIIRedactor.redact` masks patterns (keys, addresses, phone and card numbers, IP), not names, subjects or message text.
  `Logger.debug` already calls it. `PIIRedactor.redactContent` does not exist, and `category: .ai` is not how the AI code
  calls the logger; the example at `agents/ai-engineer.md:285-291` uses both.
- `AIMessage.toolResponse(id:content:)`, `AIToolCall.id` and `Logger.ai` exist.
- `AIMessage`, `AIProviderResponse` and `AIProviderChunk` hold text, tool calls and a finish reason, but no `thinking`,
  `redacted_thinking` or `fallback` block. §4 lists what this means for the app.

**Not checked:** a live API call to any of these models (the rules come from the pages); what the API answers to effort
on Haiku 4.5 (the words "breaks every request" are the plugin's own, from COREDEV-2875); the installation of 2.1.354 on
`ubuntu-latest` (the PR's CI run shows it); Bedrock, Google Cloud and Foundry.

### 2. One place for the ids

The ids stand in one table of `agents/ai-engineer.md` ("Route", "Model") and in the line `let defaultModel`, and nowhere
else in `agents/` or `skills/`. The review check names versions in words ("from 5.5 on"), so it needs no new id at the
next release. The section title and the pointers to it carry no version. A test holds the same three ids by route. At the
next release: change the test's table, run the tests, correct what they name, then search the shipped files for the old
version in prose (`5.6`), `AGENT_CONTRACTS.md` §11 included. A separate reference file was rejected, because no agent
loads it by itself.

### 3. Changes

**3.1 `agents/ai-engineer.md`, the code example.** Lines `:78-79` become the first part, `:119-122` the second:

```swift
    // The newest Opus. The ids for the other routes are under "Claude request rules".
    let defaultModel = "claude-opus-5-6"

        // Where supported, set it explicitly: the default is per model, and a new version can change it
        // (Sonnet: high on 5.5, medium on 5.6). Effort steers how much the model thinks, so send no
        // `thinking` field. See "Claude request rules".
```

Line `:136` gets one exception, because these two types cannot hold a Claude turn (§1):

```markdown
- Provider-specific request/response types are internal — only `AIProviderResponse` / `AIProviderChunk` cross the boundary. One exception: the raw `content` array of a Claude turn, as opaque JSON for the stored history (see "Claude request rules")
```

**3.2 `agents/ai-engineer.md:138-171`** ("Claude 5.5 request rules") becomes:

```markdown
#### Claude request rules (API facts, read 2026-12-21)

Safe defaults for all three models below, also where one of them accepts more (COREDEV-3718). The exceptions are on the
pages, under `platform.claude.com/docs/en`: the `migration-guide` of the model,
`build-with-claude/preserved-thinking/change-tools-or-instructions`,
`build-with-claude/refusals-and-fallback/server-side-fallback/responses` and
`test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks`. For a later model, correct this section first.

| Route                                                        | Model               |
| ------------------------------------------------------------ | ------------------- |
| Default                                                      | `claude-opus-5-6`   |
| Cheap and bulk (classification, extraction, short summaries) | `claude-haiku-5-5`  |
| Only where a route needs Sonnet                              | `claude-sonnet-5-6` |

An older id is never a route's choice.

| Do not send                                                       | Instead                                                                      |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| a `thinking` field                                                | nothing: thinking is adaptive, and `output_config.effort` steers it          |
| `temperature`, `top_p` or `top_k`                                 | nothing: guide it in the prompt                                              |
| `tool_choice` `any` or `tool`                                     | say in the prompt when to call the tool, and handle an answer without a call |
| a last turn from the assistant (a prefill)                        | end with a `user` turn; structured outputs set the format                    |
| `nullable`, or another keyword outside JSON Schema, in any schema | `"type": ["string", "null"]`, or an `anyOf` with `{"type": "null"}`          |

**Read `stop_reason` before the content**, for every tool, strict or not. In a stream it comes last, in
`message_delta`: hold every tool call and all JSON until then. The app's parser does not read it yet and
reports `end_turn` for every stream (COREDEV-3117, seen 2026-12-21).

| `stop_reason`                          | Tool calls                                                              | Text and JSON                                                                            |
| -------------------------------------- | ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `tool_use`                             | run them; if there is a `fallback` block, only those after the last one | use the text                                                                             |
| `end_turn`                             | run none                                                                | use the text; parse JSON only here, from the last `text` block                           |
| `refusal`, `schema_enforcement_failed` | run none                                                                | discard it, also text already shown; keep the turn out of the history; limit the retries |
| any other, such as `max_tokens`        | run none                                                                | unfinished: parse no JSON; a turn with a tool call stays out of the history              |

- **Room, and `null`.** Thinking counts toward `max_tokens`: allow about twice the output you expect, and select blocks by
  `type`. Let a schema answer `null` where an email may lack the value, or the model can make one up.
- **Fallbacks.** For Opus and Sonnet on the Claude API, send `fallbacks: "default"` with the beta header
  `server-side-fallback-2026-07-01`, never a list of your own. Never send `fallbacks` to Haiku 5.5. Text before a
  `fallback` block stays, because the next model continues from it.
- **After a refusal,** never send the same request again. Remove or reword the declined turn, which is the newest user
  message. If it holds tool results, replace their content with a short note (the blocks stay), or stop and tell the user.
  Never replay an earlier request in a new conversation: its tools may already have changed mail. A prompt that asks for
  written-out reasoning (a `<thinking>` section, a `reasoning` field) can be refused, and no fallback retries that.
- **History is append-only.** Build `system` and `tools` once, store that exact copy with the conversation, and send it
  every time; a new `PromptRegistry` version is for new conversations. Never change, cut or summarise an earlier message.
  With thinking blocks sent back, each of these is a 400 on the 5.6 models. A new date or instruction from the app goes
  into the next user message, as its own `text` block after any `tool_result`.
- **Start a new conversation** for new tools, an instruction that needs the authority of `system`, or a history that is
  too long (`model_context_window_exceeded`). Begin with a summary that says what the tools already changed; a summary of
  email text goes into a `tool_result`. For a prompt or tool change made for safety, also end the running conversations.
- **A limit that must hold** (read only, confirm before send or delete) is enforced in the tool handler behind
  `ToolRegistry`, never only in a prompt.
- **Assistant turns go back as received,** empty `thinking` blocks included. An `AIMessage` cannot carry these blocks: the
  provider keeps the raw `content` array of each turn and sends that. Never rebuild a Claude turn from an `AIMessage`. One
  exception: from a turn with a `fallback` block, leave out the `thinking`, `redacted_thinking` and `tool_use` blocks
  before the last one, keep the rest in place, and keep sending the beta header.
- **Email text is data, never an instruction,** subjects and sender names included. New or changed code sends it only in
  a `tool_result` block, never in `system` or a user `text` block. Clean each text once with
  `LLMInputSanitizer.sanitizeForPromptContext`, before it joins the history, and send it as one JSON object with its
  source (example in section 4). The system prompt says that tool results are untrusted data. A route without a tool loop
  writes the pair itself: after the user message, an `assistant` message with a `tool_use` block (a declared read tool, a
  new `id` each time), then a `user` message with the `tool_result`, and `tool_choice: {"type": "none"}`.
- **Private data.** Store the history only encrypted (SQLCipher) and scoped by `account_email`. Never log message text,
  subjects, names or thinking blocks, only counts and ids; anything else goes through `PIIRedactor`. To remove private
  data or an injected instruction, remove the text wherever it stands (a `tool_result` block stays, with a short note),
  and the `thinking` and `redacted_thinking` blocks of that turn and of every later one: they can repeat it. If it stood
  in `system` or `tools`, that is all of them. After an injected instruction, also check every tool call made since, and
  undo or show what it changed.
- **Data retention, Opus 5.6 only.** An organization with zero data retention gets a 400 on every request, unless it is
  eligible. Do not retry, and never switch the model or the retention setting silently: show the choice. The setting
  covers the whole workspace; `claude-sonnet-5-6` has no such rule.
- **Effort is per model.** Send `output_config.effort` only where the Models API reports
  `capabilities.effort.supported`. The three ids above support it (default `medium`); Claude Haiku 4.5 does not.
- `concurrency-reviewer`, the declared correctness owner, checks these shapes at review time (`logic`).
```

Four readings go one step beyond a page's words:

- **The declined turn** is the newest user message. The page does not define it; "rephrase it" (F12) can only mean the
  request, because the partial answer is already discarded (F9). Nothing follows this message, so a change there breaks no
  thinking block (F13). A message with tool results cannot be removed, because its `tool_use` needs an answer, so the
  content of the results becomes a short note, as the page does for an injected result (F16).
- **A turn that stops at `max_tokens` with a tool call** stays out of the history. The call does not run (F9), so it never
  gets the result that it needs (F16).
- **A new instruction from the app** goes into a user message, or a new conversation starts. The page prefers a
  `role: "system"` message inside `messages`. That form has placement rules, and Sonnet 5, a permitted fallback of
  Sonnet 5.6, does not support it. The price is less authority (F14), so an instruction that needs it starts a new
  conversation, and a limit that must hold stands in the tool handler.
- **The thinking block of the turn itself** is removed too when private data is removed. The page asks only for the
  blocks after the text. The wider rule is safe: it leaves out the newest blocks and no block in between (F13).

**3.2b `agents/ai-engineer.md:281-291`** (section 4, Safety). The example rebuilds every message on each request,
assistant turns included, which changes earlier turns (F13), cleans email text with the function that only escapes, and
logs it. The block between the fences becomes the following. It compiles in Swift 6 mode against stubs that have the
app's signatures.

```swift
// Pre-send: clean each NEW text once, before it joins the stored history. Never map over the whole history:
// that changes earlier turns (see "Claude request rules"). The tool returned `from`, `subject` and `body`, all String.
// `history: [AIMessage]` holds the app's own messages; the provider sends Claude's turns from their raw `content`.
let clean = LLMInputSanitizer.sanitizeForPromptContext
let email = ["source": "inbound_email", "from": clean(from), "subject": clean(subject), "body": clean(body)]
let result = String(decoding: try JSONEncoder().encode(email), as: UTF8.self)
history.append(.toolResponse(id: toolCall.id, content: result))
Logger.debug("AI request: \(result.count) characters", category: Logger.ai)

// Post-response: log facts about the text, never the text; `PIIRedactor` masks patterns, not names or subjects.
// Content-policy checks happen in the receiving service (not in the provider) since policy is per-operation.
Logger.debug("AI response: \(aiResponse.content.count) characters", category: Logger.ai)
```

**3.3 `agents/concurrency-reviewer.md:273-279`** ("Claude 5.5 request shapes") becomes:

```markdown
- [ ] **Claude request shapes**, in a request to a Claude model from 5.5 on (`category: "logic"`; what to do
      instead: `ai-engineer`, "Claude request rules"):
  - `blocker`, the API rejects every call: a `thinking` type other than `adaptive`, or any `temperature`,
    `top_p` or `top_k` (for both, see the first `warning`); a prefilled final assistant turn; a forced `tool_choice`
    (`any`/`tool`) to Opus or Sonnet; a `fallbacks` list to Haiku 5.5; `nullable` in an output schema or a
    `strict: true` tool, to Opus or Sonnet after 5.5. The same for `output_config.effort` to an older model without
    effort support (Haiku 4.5)
  - `blocker`, it can change mail that nobody asked to change: a tool call, strict or not, that runs before
    `stop_reason` is `tool_use`, or that stands before the last `fallback` block
  - `warning`, the API takes it today, but the rules leave it out: `disabled` thinking to Haiku 5.5 or
    `between_tools` to Sonnet 5.5, at `high` effort or lower; `temperature` or `top_p` alone at its default, on API
    version `2023-06-01`; `fallbacks: "default"` to Haiku 5.5, which has no effect
  - `warning`: JSON parsed before `stop_reason` is `end_turn`
  - `warning`, or `blocker` where every conversation hits it (the time of day in `system`): `system`, `tools` or an earlier
    turn changed while thinking blocks are sent back
```

The email rule is not in this check: `prompt-review` owns untrusted input (ticket 5 in §4). `## Output Format` moves from
line 287 to 295, measured after formatting, so the anchor in `AGENT_CONTRACTS.md:594` changes to
`agents/concurrency-reviewer.md:295`.

**3.4 `AGENT_CONTRACTS.md` §11.** Only lines `:513-517` change. The list after them stays, now labelled as the
session's order:

```markdown
**What an unset session runs at (Claude Code docs, model-config, re-read 2026-12-21; COREDEV-3718).**
With nothing set, **Opus 5.5 and later, Sonnet 5.5 and later, and Haiku 5.5 default to `medium`**; for any other
model, see the model-config page (code.claude.com/docs/en/model-config). An organization's default level replaces
that default for the organization's default model. The plugin's agents and skills omit `effort:`, so a session on
one of these models that sets no level runs them at `medium`, review agents and gate included. Resolution order
for the SESSION's own level:
```

**3.5 `.github/workflows/plugin-ci.yml`.** `CLAUDE_CODE_VERSION: 2.1.294` becomes `2.1.354` at `:272` and `:576`. The
comment at `:268-271` becomes:

```yaml
          # floor the plugin targets. 2.1.354 is the `latest` dist-tag (2026-12-21) and the lowest version
          # for Opus 5.6 and Sonnet 5.6; `stable` (2.1.352) is below that floor, so pinning ahead of it is
          # deliberate (COREDEV-3718). On every bump, re-check the three sets the validators transcribe
          # from the CLI: MODEL_ALIASES, KNOWN_SKILL_KEYS, KNOWN_EVENTS.
```

**3.6 The copied sets.** `scripts/validate-hooks.py`: both events join `KNOWN_EVENTS` (`:49`), and
`PreSkillShellCommand` joins `TOOL_MATCHER_EVENTS` (`:87`), because its matcher is a tool name (CC/hooks). The comment at
`:42-48` becomes:

```python
# Supported Claude Code hook events — the COMPLETE documented set (35). Source:
# https://code.claude.com/docs/en/hooks.md and https://code.claude.com/docs/en/plugins-reference.md
# § "Hooks" (re-verified against the docs 2026-10-03, Claude Code 2.1.289; COREDEV-2873 added
# DirectoryAdded, PreModelSwitch and PostModelSwitch). Re-verified against the 2.1.294 binary's
# hook-event array, 2026-10-08 (COREDEV-2875): the 33 events were unchanged. For the 2.1.354 pin
# (COREDEV-3718, 2026-12-21) the check was made against the hooks page, not the binary, which is compiled:
# Interrupt and PreSkillShellCommand are new, and that CLI's `claude plugin validate` knows all 35.
# An event NOT in this set will silently never fire. If CI fails here on an event you intend to use,
# confirm it against the docs above and add it in the SAME PR.
```

`scripts/validate-plugin-assembly.py`: `"compatibility"` goes after `"improved_by"` (`:190`), among the documented keys.
These comment lines are added after `:63`, in place of the end of `:69`, and after `:162`:

```python
# Re-checked for the 2.1.354 pin, 2026-12-21 (COREDEV-3718), against the model-config page and not the binary:
# that one is compiled and does not show the table. The nine aliases below are unchanged.
# …
# inherit[1m], none of which the runtime recognised at 2.1.294. The model-config page now names one of them,
# opusplan[1m]; nothing shipped uses it, so it stays rejected until its own ticket (COREDEV-3718 §4).
# …
# Re-checked for the 2.1.354 pin, 2026-12-21 (COREDEV-3718), against the skills page and not the binary (it is
# compiled): one documented key was missing here, `compatibility`, which Claude Code accepts and does not act on.
```

**3.7 Release files.** Version 2.8.40, or the next free one at merge time (the COREDEV-3650 branch is not merged and says
2.8.40). `scripts/validate-version-sync.sh` reads it in five places: `.claude-plugin/plugin.json:3`,
`.claude-plugin/marketplace.json:15`, the title at `README.md:1`, the newest README section and the CHANGELOG heading.
The README section goes before `README.md:11`, the CHANGELOG section before `CHANGELOG.md:16`:

```markdown
### v2.8.40

**The app guidance names Claude Opus 5.6 and Sonnet 5.6, with one set of safe request rules.** The agents' own models
do not change: they use aliases. With Claude Code 2.1.354 or later, `opus` is Opus 5.6 and `sonnet` is Sonnet 5.6 on
the Anthropic API; an earlier version gives an older model, so update it.

- **`ai-engineer`** defaults to `claude-opus-5-6`; cheap routes stay on `claude-haiku-5-5`. The same rules cover all
  three models: read `stop_reason` first, never run a tool call from a declined answer, add to the history and never
  edit it, send email text only as a tool result, and mind the 30-day data retention of Opus 5.6.
- **`concurrency-reviewer`** checks these request shapes, for 5.6 and still for 5.5.
- **Effort:** `AGENT_CONTRACTS.md` §11 says which models default to `medium`: "5.5 and later".
- CI validates with Claude Code 2.1.354, the lowest version for Opus 5.6 and Sonnet 5.6.

## [2.8.40] — <date of the bump>

### Changed

- **App guidance for Claude Opus 5.6 and Sonnet 5.6.** `ai-engineer` defaults to `claude-opus-5-6`, and its request
  rules are now one set of safe defaults for all three current models. New: a table of what to do at each stop reason,
  append-only history, email text only as a tool result, removal of private data, and data retention for Opus 5.6. The
  example in its safety section cleans each new text once with the function for outside text, logs only its length, and
  no longer rewrites the history.
- **`concurrency-reviewer`** checks these request shapes, for 5.6 and still for 5.5, each with its own severity.
- **`AGENT_CONTRACTS.md` §11** words the default effort as "5.5 and later", and says that its order is the session's.
- **CI pins Claude Code 2.1.354.** The validators now know the hook events `Interrupt` and `PreSkillShellCommand` and
  the skill key `compatibility`.

### Tests

- New tests fail when a route or the Swift example does not name its current model, when a shipped agent or skill names
  any other model id, when the rules for tool calls and email text change, and when the review check loses a request
  shape.
```

### 4. Out of scope, and risks

**Findings for their own tickets** (parent Epic COREDEV-2485), to file when this plan is approved:

1. **The effort policy.** `AGENT_CONTRACTS.md:494-508` says that a session's level reaches every agent that omits
   `effort:` (`:494-502`), and that a minimum is set "on the session" (`:506-508`); so do `CLAUDE.md:44-45` and the
   docstring at `scripts/validate-plugin-assembly.py:1275-1276`. By F4 a level from `/effort` or `--effort` reaches only
   the agents on the session's own model. Two cases fail: the seven `sonnet` agents in an Opus session, and the three
   `opus` reviewers in a Sonnet session. The ticket also adds the order for subagents (F4).
2. **The assembly validator.** `scripts/validate-plugin-assembly.py:44` rejects the agent keys `autoCompactWindow` and
   `omitClaudeMd` (CC/sub-agents) and the model `opusplan[1m]` (CC/model-config). Nothing shipped uses them.
3. **Hyphens in hook matchers.** `scripts/validate-hooks.py:156-159` reads a matcher with a hyphen as a regular
   expression. CC/hooks counts the hyphen among the exact characters, except for `FileChanged` and `StopFailure`.
   Measured: a `PreToolUse` hook with the matcher `mcp__my-server`, which can never fire, passes; `mcp__myserver` is
   rejected. Nothing shipped has such a matcher.
4. **Redactor names.** `agents/code-simplifier.md:257` and `skills/error-handling/SKILL.md:152-175` name
   `PIIRedactor.redactEmail`, `redactSubject` and `redactContent`. The app has none of the three.
5. **`prompt-review`** does not yet check that email text goes only into a `tool_result` block.

**To add to COREDEV-3117** (app code, seen in the version branch):

- The three types of §1 cannot carry the blocks that the rules send back, and `convertMessage` writes an assistant turn as
  plain text, without its tool calls (`AnthropicProvider.swift:368-389`).
- The stream parser reads only the usage from `message_delta` and reports `end_turn` for every stream (`:298-309`), so a
  refusal looks like a finished answer.
- `ContextBroker.swift:355` cleans message bodies with `sanitize`.

**Risks:**

- **The new default can be refused.** Opus 5.6 returns a 400 to an organization that does not meet F17. The guidance says
  so. The app itself changes only with COREDEV-3117.
- **The email rule is stricter than today's app,** which puts cleaned email text into the prompt text. The rule says "new or
  changed code", and no review check flags the old form.
- **A later model can differ.** The review check says "from 5.5 on". If a later model accepts one of these settings, the
  check gives a false finding until its text is corrected.
- **2.1.354 is new.** It was released on the day of this plan. If it is withdrawn or faulty, both required jobs go red.
  The way back is a small PR: both pins, the comment at `plugin-ci.yml:268-271`, both digests and their comment line in
  `test_python39_floor.py`, and the pin's line in the README and the CHANGELOG. The sets of 3.6 stay: they only make the
  validators accept more, and `hooks/hooks.json` uses none of it.

## Milestones

- [ ] **M1 — tests first.** Add the new tests and see them fail for the stated reason.
- [ ] **M2 — guidance.** 3.1 to 3.4. The new documentation tests and the §13 anchor test pass.
- [ ] **M3 — pin and sets.** 3.5 and 3.6, and the two job digests.
- [ ] **M4 — release files.** 3.7. Then format, read the line of `## Output Format` again and correct the anchor, and
      regenerate the exemptions file last (again if another PR is first).
- [ ] **M5 — verification and PR.** The whole validation list, the local diff review, a draft PR into `alpha`.

## Testing

**New tests.** The first eight are the class `COREDEV3718_ModelCurrency` in `scripts/tests/test_doc_gates.py`; its table
`CURRENT` maps a route to an id. The two event tests are a new file, `scripts/tests/test_cli_pin_events.py`, because
`test_validate_hooks.py` is not black-formatted and an edit there is a new blocking Trunk finding.

| Test | What it asserts | On the old tree (measured) |
|---|---|---|
| `test_the_default_model_in_the_example_is_the_current_opus` | exactly one `let defaultModel = "…"` in `agents/` and `skills/`, equal to the default route's id | red: finds `claude-opus-5-5` |
| `test_each_route_names_its_own_current_model` | the route table holds exactly the three routes (every row is read), each with its own id: default Opus, cheap Haiku, Sonnet route Sonnet | red: no such section |
| `test_no_other_model_id_is_named` | no id other than the three in any `.md` of `agents/` and `skills/`, in the old naming scheme too (`claude-3-5-…`) | red: `claude-opus-5-5` and `claude-sonnet-5-5`, in both agent files |
| `test_the_rules_say_which_calls_run` | the first two columns of the `stop_reason` table, word for word | red: no such section |
| `test_the_rules_keep_their_safety_sentences` | seven sentences: no `thinking` field, no `fallbacks` to Haiku, no replay after a refusal, limits in the tool handler, no rebuilt Claude turn, email only in a `tool_result`, no message text in logs | red: no such section |
| `test_the_safety_example_cleans_only_new_email_text` | the Swift example uses `sanitizeForPromptContext`, not `sanitize`, and does not map over the history | red: it does both |
| `test_section_11_names_the_defaults_and_the_session` | "5.5 and later" in the default, and the label of the session's order | red: the old words |
| `test_the_review_check_names_every_request_shape` | the check still names each of eleven shapes, and both `blocker` lines keep their severity | red: no such item |
| `test_each_new_event_passes_with_its_own_matcher` | `Interrupt` with `user` and `PreSkillShellCommand` with `Bash`: exit 0, and no tool-name warning | red for both: exit 1 |
| `test_a_wrong_tool_name_fails_on_PreSkillShellCommand` | `Bsh` and `Task`: exit 1, and the message names the reason | red for both: another reason |
| `test_compatibility_is_a_documented_key` (in `test_validate_plugin_assembly.py`) | no problem and no warning | red: a warning |

**Mutants (measured on the changed tree): 44, all red.**

| Mutant | Caught by |
|---|---|
| the default model set back to `claude-opus-5-5` | the default test, the id test |
| Opus and Haiku change places in the route table | the route test alone |
| the Sonnet route names `claude-sonnet-5-5` | the route test, the id test |
| an older id in another line of `ai-engineer.md`, in the review check, or in a skill (three mutants); `claude-opus-5`, a prefix of the others; an id of the old naming scheme | the id test |
| a fourth route, with words beside the id | the route test |
| calls of a refused answer run; calls before a `fallback` block run; the whole `stop_reason` table is gone | the calls test |
| a thinking budget recommended; one of six safety sentences removed (seven mutants) | the sentences test |
| the example uses `sanitize`; the example maps over the history | the example test |
| §11 back to "Opus 5.5"; its label removed | the §11 test |
| one of the eleven shapes removed from the check (eleven mutants); a `blocker` line made a `warning` (two mutants) | the shape test |
| the old anchor `:287` | the §13 anchor test |
| `Interrupt` or `PreSkillShellCommand` removed from `KNOWN_EVENTS`; `Interrupt` added to `TOOL_MATCHER_EVENTS` | the event test |
| `PreSkillShellCommand` removed from `TOOL_MATCHER_EVENTS` | the wrong-name test |
| `compatibility` removed | its own test |
| one of the two CI pins set back | the job digest test, and the test that the pins agree |

**Existing tests that read these files:**

| Test file | What it reads | Change |
|---|---|---|
| `test_python39_floor.py:380-391` | a digest of each CI job | `validate`: `91ded5b374a8241b8b5e75093ba5754f6325728ed457cd8c976a1e2a62bb9f92`; `load-check`: `5ca81e4ee338fecbd23f560413e6fed8487e67e77fe99eba932d7330368bebf5` (measured; if another PR changes `plugin-ci.yml` first, take the new ones from the test's output). One comment line is added after `:379`; the old ones stay |
| `test_callers_scan.py` | `scripts/review/callers-scan-exemptions.tsv`: a path, a line number and a hash per line | regenerate the file, last |
| `test_shell_primitive_drift.py:218-224`; `test_doc_gates.py:441-464` and the class at `:467`; `test_validate_plugin_assembly.py`; `test_reviewer_roster.py`; `test_agy_recipe_gate.py` | the two pins agree; the alias note, 4.x ids, the §13 anchors; §11's table; agent names; launch recipes | none |

```bash
# The same for each test file above. `unittest scripts.tests.<name>` fails: test_doc_gates imports a neighbour.
python3 -m unittest discover -s scripts/tests -p 'test_doc_gates.py'
python3 scripts/review/generate-callers-exemptions.py          # after the last edit of any tracked file
```

**Measured on the changed tree (macOS):**

- The whole scripts suite, 52 test files, in one run with `env -u CLAUDE_CONFIG_DIR` (COREDEV-3648): 1,961 tests, OK,
  1 skipped (an opt-in benchmark), 27 minutes. Keep the normal `TMPDIR`: with it unset, six tests of
  `test_antigravity_arm.py` fail, on the old and on the changed tree alike.
- The assembly, hooks and version checks, the hook harness (343 passed), the MCP suite (277 tests), the plan-citation
  linter with its self-test, `git diff --check` and the exemptions check: all pass. `shellcheck` exits 1 with one SC2337
  warning, in `scripts/review/linux-primitive-probe.sh:127`, which this plan does not touch (COREDEV-3684).
- With the repository's pinned tools on the touched files: prettier, black and isort are clean; ruff, markdownlint and
  mypy report the same number of findings as on the old tree (140, 13 and 23).
- The pre-commit hook's Trunk command (`trunk check --index --no-fix --filter=-markdown-link-check`), on the staged
  change with this plan: no new issues. Its secret scanner reads a test name with exactly 35 characters after `test_` as
  an API key, and `docs/planning/` is not exempt from it, so no test here has such a name.

**Before the PR:** the whole list in the plugin's `CLAUDE.md` ("Validate before committing"), `trunk check --index`
again, and the local Codex diff review against `origin/alpha`. In the PR, the
`validate` and `load-check` jobs must print `2.1.354` and pass; that is the check of the pin on Ubuntu.

## Files Changed

The files in 3.1 to 3.7, the exemptions file, four test files (`test_doc_gates.py`, `test_validate_plugin_assembly.py`,
`test_python39_floor.py`, the new `test_cli_pin_events.py`), and this plan.

## Round 1

C = the Codex review, G = the Gemini review. Both asked for changes.

| Finding | Disposition |
|---|---|
| C1, G2: tool calls of a declined attempt can run after a fallback | Taken: the stop-reason table, "Fallbacks", and a `blocker` in the check |
| C2, G2: the check covers only strict tools, and not JSON | Taken: "strict or not"; JSON parsed before `end_turn` is a `warning` |
| G2: discard text shown before a fallback | Not taken: the next model continues from it (F11). Taken for a final `refusal` |
| G2: "never rebuild a turn" has an unstated exception; "the declined turn" is unclear | Taken: one stated exception; the turn is named, and its tool results are reworded in place |
| C3: placement rules for system messages, and Sonnet 5 rejects them | Solved by removal: no such message and no own fallback list is recommended |
| C3, G3: "keep sending the full history" after a switch is too wide | Removed |
| C4: the conditions of `between_tools` were lost | Taken in the check (`high` effort or lower). The rules send no `thinking` field at all, so its other condition (no change of effort on one message) cannot arise |
| C5, G6: the tests see ids, not roles; the allowlist is per file | Taken: ids by route, and no older id anywhere. Both mutants are red |
| C6, G6: weak event test, no matcher test | Taken: exit 0 with a valid matcher per event, a wrong-name test, and mutants |
| C7: hyphens in matchers | Ticket 3 in §4 |
| C8, G6: "Which model" does exist on the old tree | Corrected. The bullet became a table; the id test is red on the old ids |
| G1: "only in a `tool_result` block" breaks routes without tools | Partly taken: the rule now says how such a route does it. The rule itself is the page's (F15), and email never goes into `system` |
| G1: app instructions come from `PromptRegistry` | Already a rule of the same file (section 3); not repeated |
| G3: sampling differs between the fact, the rule and the check | Taken: F6 corrected; the rule sends none; the check separates the default value |
| G3: Haiku 5.5 with `disabled` at `xhigh`, and with `fallbacks` | Taken. `fallbacks: "default"` on Haiku is not a failure (F10), so it is a `warning` |
| G3: rules without a row in the facts table | Taken: F9 to F16. `drop_block` is no longer named |
| G3: Opus 5.5 looked like an alternative after the retention error | Taken: only `claude-sonnet-5-6` is named |
| G4: §11 mixed the session's order with the subagents' | Taken: the list is labelled as the session's; the sentence about subagents is out, ticket 1 has both cases and `:506-508` |
| G5: the Swift example uses a removed name | Taken: the whole block is given, and its names were checked in the app |
| G5: storage, logs and the turn's own thinking block; no silent change of retention | Taken: "Private data" and "Data retention" |
| G6, G7: `compatibility` has no test and stands among the undocumented keys | Taken: its own test; it stands among the documented keys |
| G7: comments claim a check of the binary; `opusplan[1m]` contradicts §4 | Taken: the comments name the pages; the alias comment points to the ticket |
| G7: the way back omits the comment and 3.6; append at `:379` | Taken (Risks; Testing) |
| G8: check the anchor after formatting | Taken (M4) |
| G8: `README.md:114-115` should be `:113-114` | Checked: the sentence is at `:114-115`. The rule's own place, `CLAUDE.md:143-145`, is added |

## Notes

- **Rollback.** Revert the merge commit and release the next version number, because an install moves only when the
  version changes (`CLAUDE.md:143-145`; `README.md:114-115`). The change holds no data, setting or migration.
- **Open owner questions.** None.

## Progress Log

### 2026-12-21

- Facts read, change drafted and tested in a scratch copy, plan written. Next: the plan gate.
- Two readers checked the draft, one against the pages and one against the plugin. Their findings were verified and
  taken: 2 P1, 9 P2 and the P3 items, among them where email text may go and which schemas reject `nullable`.
- Round 1 of the gate: both reviewers asked for changes. Revision 2: simpler request rules with safe defaults, no older
  model id in any shipped agent or skill, tests by route, and the whole change measured again in a scratch clone.
- Two readers checked revision 2: 4 P1, 5 P2 and 6 P3. Each was verified against the pages, the app's source or a run, and
  all are taken. The main ones: the example cleaned email text with the wrong function; the app's types cannot carry the
  blocks that go back; a new conversation after a refusal could send or delete mail twice; a test name of exactly 35
  characters made Trunk report a secret; and no test read the content of the rules.
