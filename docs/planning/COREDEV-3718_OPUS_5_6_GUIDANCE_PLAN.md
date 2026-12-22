# COREDEV-3718 — The plugin's guidance names Claude Opus 5.6 and Sonnet 5.6

**Status:** Planning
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
with 5.6 and a test that finds an old default.

**What does not change:**

- The aliases in frontmatter (3 `opus`, 7 `sonnet`, 11 `inherit`; `AGENT_CONTRACTS.md:474-476`). An alias moves to the
  newest model when Claude Code is updated: from 2.1.354, `opus` is Opus 5.6 and `sonnet` is Sonnet 5.6; an older
  version gives the earlier model, and today's `stable` channel (2.1.352) is older (F2).
- History: old `CHANGELOG.md` entries, `docs/planning/`, `docs/audits/`, and the README sections of past releases, which
  name 5.5 at `README.md:149-150`, `:168-169` and `:189`.
- The ids in `scripts/tests/test_validate_plugin_assembly.py:31-34`. They are examples that the validator must reject.
- The app's own code (COREDEV-3117).

## Approach

Line pins cite 1a61932 (plugin 2.8.39). The first draft of the change was applied to a scratch copy of it; "measured" means
there. The texts of 3.2, 3.2b and 3.3 changed after that run, so M1 and M2 measure them again.

### 1. Facts (pages read 2026-12-21)

P = `platform.claude.com/docs/en`, CC = `code.claude.com/docs/en`. "Both guides" = P/models/opus-5-6/migration-guide and
P/models/sonnet-5-6/migration-guide.

| # | Fact | Page |
|---|---|---|
| F1 | The newest ids in the three families the plugin names are `claude-opus-5-6`, `claude-sonnet-5-6` and `claude-haiku-5-5`. "If you're unsure which model to use, start with Claude Opus 5.6 for most workloads". Default effort on the API: `medium` for all three. Claude Fable 5.2 is also current; the plugin does not name it. | P/models/overview |
| F2 | On the Anthropic API the aliases give Opus 5.6, Sonnet 5.6 and Haiku 5.5. "Use Claude Code v2.1.354 or later with Opus 5.6 and Sonnet 5.6." | CC/model-config |
| F3 | Claude Code's default effort is `medium` for "Fable 5.2, Opus 5.5 and later, Sonnet 5.5 and later, and Haiku 5.5". | CC/model-config |
| F4 | An agent with no `effort`: (1) `CLAUDE_CODE_EFFORT_LEVEL`; (2) the level of the agent that started it, or of the current turn; (3) `CLAUDE_CODE_SUBAGENT_EFFORT`; only then the session's level, and only on the session's own model. | CC/sub-agents |
| F5 | Opus 5.6 "accepts the same thinking, effort, and tool choice settings as Claude Opus 5.5". The five settings in the table at `agents/ai-engineer.md:146-152` stay a 400 on Opus and Sonnet. | P/models/opus-5-6/whats-new-opus-5-6; both guides |
| F6 | `between_tools` thinking works on Sonnet 5.5 only. It is a 400 on Opus 5.6 and Sonnet 5.6. Haiku 5.5 takes `disabled` at `high` effort or lower. | P/build-with-claude/thinking/turn-off; both guides |
| F7 | Sampling: on API version `2023-06-01`, which the example sends (`agents/ai-engineer.md:92`), a non-default value is a 400. On `2026-10-21` every value is. | P/build-with-claude/thinking/reference/configuration |
| F8 | A changed `system`, `tools` or earlier message, with thinking blocks sent back: a 400 on Opus 5.6 and Sonnet 5.6, a possible 400 on Opus 5.5, Sonnet 5.5 and Haiku 5.5. | P/build-with-claude/preserved-thinking/prefix-checks |
| F9 | On models later than 5.5, an answer that misses the schema is a 200 with `schema_enforcement_failed`. Most keywords outside JSON Schema are a 400; `nullable` becomes a type list with `null`, or an `anyOf`. | P/build-with-claude/structured-outputs/later-models and /output-that-never-matches; both guides |
| F10 | Opus 5.6 needs 30-day data retention unless the organization is eligible for zero retention with it; otherwise a 400. The list holds the Fable and Mythos models and Opus 5.6. Sonnet 5.6, Opus 5.5 and Haiku 5.5 are not on it. | P/manage-claude/api-and-data-retention |
| F11 | Permitted fallbacks: Opus 5.6 to `claude-opus-5-5`, `claude-opus-5`, `claude-opus-4-8`; Sonnet 5.6 to `claude-sonnet-5-5`, `claude-sonnet-5`; Haiku 5.5: none. On Opus 5.6 and Sonnet 5.6, `general_harms` and `reasoning_extraction` are never retried. | P/build-with-claude/refusals-and-fallback/reference/fallback-models; both guides |

**Measured on macOS with the installed Claude Code 2.1.354 (npm `latest`; `stable` is 2.1.352):**

- **F12.** The commands of both CI steps pass on the old and on the changed tree: `claude plugin validate --strict
  .claude-plugin/marketplace.json`, `claude plugin validate .claude-plugin/plugin.json` (exit 0, with the
  warning that `plugin-ci.yml:284-285` expects) and `scripts/ci-load-check.sh` (`:582`). The mutants recorded in `scripts/ci-load-check.sh:35,49-53` still fail on 2.1.354: a `hooks` key in
  `plugin.json` fails at step 6, a wrong MCP path at step 5, a `github` source at step 1; a marketplace entry with no
  source and broken agent frontmatter each make `claude plugin validate` exit 1. An invented hook event is only a
  warning (exit 0), so `validate-hooks.py` stays the real check. On a good tree 2.1.354 also prints two new
  warnings (no plugin icon; advice on a README install line) and still exits 0.
- **F13.** The CI comment asks for a re-check of three copied sets at every bump (`plugin-ci.yml:270-271`). The 2.1.354
  binary is compiled and no longer shows them, so they were compared with the current pages.
  `KNOWN_EVENTS` misses two hook events, `Interrupt` and `PreSkillShellCommand` (CC/hooks); `claude plugin validate`
  knows both and the 33 old ones, and reports an invented event as unknown. `KNOWN_SKILL_KEYS` misses one documented
  key, `compatibility` (CC/skills). `MODEL_ALIASES` needs no change for what the plugin ships (§4).

**Not checked:** a live API call to any of these models (the rules come from the pages); the installation of 2.1.354 on
`ubuntu-latest` (the PR's CI run shows it); how the rules differ on Bedrock, Google Cloud and Foundry.

### 2. One place for the ids

**Recommended form:** the ids live in one block of `agents/ai-engineer.md`, the bullet "Which model", and in the line
`let defaultModel`. The section title and the two pointers to it carry no version. "5.5 and later" stands only where the
source page words it so (F3, F9). The review check repeats the ids, because a reviewer agent sees only its own file. A
new test holds a small table, `CURRENT`: at the next release, change the table, run the tests, and correct each file and id they
name; then search the shipped files for the old version in prose (`5.6`), `AGENT_CONTRACTS.md` §11 included, because the
tests do not read prose. A separate reference file was rejected, because no agent loads it by itself.

### 3. Changes

**3.1 `agents/ai-engineer.md`, the code example.** Lines `:78-79` (the default model) become the first part, and
`:119-122` (the effort comment) the second part:

```swift
    // The default: the newest Opus. The other ids are under "Claude request rules", "Which model".
    let defaultModel = "claude-opus-5-6"

        // Where supported, set it explicitly: the API default is per model and a new version can change
        // it (Sonnet: high on 5.5, medium on 5.6). On Opus and Sonnet 5.6, effort is the request
        // setting that controls how much the model thinks. See "Claude request rules".
```

**3.2 `agents/ai-engineer.md:138-171`** ("Claude 5.5 request rules") becomes:

```markdown
#### Claude request rules (API facts, read 2026-12-21)

Sources, all on platform.claude.com: the migration guides for Claude Opus 5.6, Sonnet 5.6 and Haiku 5.5,
_Prefix checks on thinking blocks_, _Structured outputs on later models_, _API and data retention_, _Change tools or
instructions_ (preserved thinking), _Refusals and fallback_ and _Mitigate jailbreaks_ (COREDEV-3718). Where a line says "Opus and Sonnet", it was checked on 5.5 and 5.6. For a later version, read
its migration guide first, then correct this section.

- **Which model.** `claude-opus-5-6` is the default: the models overview says to start with it, and it is the
  newest Opus. Cheap and bulk routes (classification, extraction, short summaries) use `claude-haiku-5-5`. A
  route that needs Sonnet uses `claude-sonnet-5-6`. An older id is never a route's choice; it is only a
  fallback after a refusal.

| Rejected with a 400 on Opus and Sonnet                     | Haiku 5.5                                  | Use instead (per the migration guides)                                   |
| ---------------------------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------------ |
| `thinking: {"type": "enabled", "budget_tokens": N}`        | also a 400                                 | adaptive thinking (send no `thinking` field) plus `output_config.effort` |
| `thinking: {"type": "disabled"}`                           | ACCEPTED at `low`/`medium`/`high` effort   | `output_config.effort: "low"`                                            |
| non-default `temperature`, `top_p` or `top_k`              | also a 400                                 | omit them, and guide the behaviour in the prompt                         |
| a prefilled final assistant turn                           | also a 400                                 | structured outputs, or instructions in the system prompt                 |
| `tool_choice` `{"type": "any"}` or `{"type": "tool", ...}` | ACCEPTED; the response then skips thinking | `tool_choice: auto` plus strict tool use, and handle "no tool called"    |

- **Sampling:** send none of the three. On `2023-06-01`, `temperature` with `top_p` is a 400 even at the defaults, and
  `top_p: 1` is a 400. `2026-10-21` rejects any value.
- **`thinking: {"type": "between_tools"}` works on Sonnet 5.5 only.** It is a 400 on Opus 5.6 and Sonnet 5.6.
- **Stop reason, every model.** Read it before the content. Use JSON only at `end_turn`; run tools only at
  `tool_use`. In a stream it comes last, in `message_delta`, so hold tool calls until then. Read the JSON from the
  last `text` block.
- **Thinking uses `max_tokens`.** On all three ids a response can start with `thinking` blocks and can stop at
  `max_tokens` with no text. Select blocks by `type`, never by position. Leave room: about 1,000 tokens more for a
  classifier, and about twice the expected output with a schema.
- **History is append-only.** When a request sends thinking blocks back, `system`, `tools` and every earlier
  message must be unchanged. If not, Opus 5.6 and Sonnet 5.6 return a 400 ("bound to a different
  conversation"); the 5.5 models can return it. Build `system` and `tools` once per conversation. Add, never edit:
  a new date goes in a text block of the next user message; a new instruction from the app goes in a
  `role: "system"` entry in `messages`, not in the top-level `system`. Email text is untrusted: send it only in a
  `tool_result` block. Sanitize each incoming text once, before it enters the history, and store the result. Never
  sanitize or rebuild an assistant turn: keep its content blocks as the API returned them, empty thinking blocks
  included. Cutting or summarizing old turns is also an edit: remove the thinking blocks from the turns you keep.
  If private data must go, remove it and every thinking block after it. To recover a conversation that already
  fails, see `drop_block` on the prefix-checks page. After a switch of model, keep sending the full history.
- **Structured outputs and strict tools (models later than 5.5).** An answer that does not match the schema is a
  200 with the stop reason `schema_enforcement_failed`: discard it, keep it out of the history, and retry a limited
  number of times. In an output schema or a strict tool, most keywords that are not JSON Schema are a 400: replace
  `nullable` with `"type": ["string", "null"]`; if the schema has `enum`, `const` or `allOf`, use `anyOf` with
  `{"type": "null"}`. Allow `null` for any value that an email may lack, or the model can invent one.
- **Refusals.** Branch on `stop_reason == "refusal"` BEFORE reading `content`. Discard partial output, run none of
  its tool calls, and remove the declined turn before you continue. For Opus and Sonnet on the Claude API, opt into
  server-side fallbacks: `fallbacks: "default"` with the beta header `server-side-fallback-2026-07-01`. A list may
  name only permitted models, for example `claude-opus-5-5` or `claude-opus-5` for Opus 5.6, `claude-sonnet-5-5` or
  `claude-sonnet-5` for Sonnet 5.6. A turn that a fallback model answered holds a `fallback` block: keep it in
  place and keep sending the beta header; if the refusal came partway through a stream, leave out the `thinking`
  and `tool_use` blocks before the last `fallback` block. On Opus 5.6 and Sonnet 5.6 the server never retries
  `general_harms` or `reasoning_extraction`, so the client still handles a refusal. For `reasoning_extraction`,
  change the prompt: do not ask for a `<thinking>` section or a `reasoning` field. Haiku 5.5 has **no**
  server-side fallback: never send `fallbacks` to it.
- **Data retention.** Opus 5.6 needs 30-day retention. An organization with standard retention already has it. One
  with zero data retention gets a 400 on every request, unless it is eligible for this model or turns on 30-day
  retention for the workspace of the key; that setting covers every model in the workspace. Do not retry the 400:
  say why, and offer `claude-sonnet-5-6`, which has no such rule. Opus 5.5 and Haiku 5.5 have none either.
- **Effort is per model.** Send `output_config.effort` only to a model that supports it: the Models API
  reports `capabilities.effort.supported`, and each level, per model. The three ids under "Which model"
  support it (default `medium`). Claude Haiku 4.5 does not, so an unconditional field breaks every request
  that overrides `model` with it.
- `concurrency-reviewer`, the declared correctness owner, flags these shapes at review time (`logic`).
```

`claude-opus-4-8` (F11) is left out on purpose: `test_d_no_agent_body_cites_a_superseded_model_id`
(`scripts/tests/test_doc_gates.py:453-464`) forbids 4.x ids in agent files, and a shorter list is still a valid one.

**3.2b `agents/ai-engineer.md:281-284`** (section 4, Safety). The example rebuilds every message, assistant turns
included, with sanitized text on each request. That drops thinking blocks and can change earlier text, against the
append-only rule. It changes to sanitize only the new user text or tool result, once, before it enters the history.

**3.3 `agents/concurrency-reviewer.md:273-279`** ("Claude 5.5 request shapes") becomes:

```markdown
- [ ] **Claude request shapes**: a request to `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-opus-5-5`,
      `claude-sonnet-5-5` or a later Opus or Sonnet that sets a thinking budget (`budget_tokens`),
      `thinking: {"type": "disabled"}`, non-default `temperature`/`top_p`/`top_k`, a prefilled final
      assistant turn, or a forced `tool_choice` (`any`/`tool`); a request to `claude-haiku-5-5` with a
      thinking budget, non-default sampling or a prefill (it accepts a forced `tool_choice`, and `disabled`
      at `high` effort or lower); `between_tools` thinking on any model but Sonnet 5.5; `nullable` in an
      output schema (`output_config.format`) or in a tool with `strict: true`, sent to a model later than
      5.5; or `output_config.effort` sent to a model without effort support (Haiku 4.5). Each fails on EVERY
      call: `category: "logic"`, severity `blocker`. Two more depend on the conversation or the answer
      (`warning`): `system`, `tools` or an earlier message changed while thinking blocks are sent back;
      JSON or a strict tool call used before `stop_reason` is read. Replacements: `ai-engineer`'s
      "Claude request rules"
```

The item grows by five lines, so `## Output Format` moves from line 287 to 292, and the anchor in
`AGENT_CONTRACTS.md:594` changes to `agents/concurrency-reviewer.md:292`. (The count is from the text above; the scratch
copy had the earlier, shorter text and 291. M2 re-measures it.)

**3.4 `AGENT_CONTRACTS.md` §11.** Lines `:513-517` become the first paragraph below, and `:523` becomes the second. The
list between them (`:519-521`) stays.

```markdown
**What an unset session runs at (Claude Code docs, model-config, re-read 2026-12-21; COREDEV-3718).**
With nothing set, a model runs at its own default. That is `medium` for **Opus 5.5 and later, Sonnet 5.5 and
later, and Haiku 5.5**; for any other model, see the model-config page
(code.claude.com/docs/en/model-config). An organization's default level replaces that default for the
organization's default model. The plugin's agents and skills omit `effort:`, so a session on one of these
models that sets no level runs them at `medium`, review agents and gate included. Resolution order:

**Set a level explicitly for any review or gate session.** This narrows the policy above: a level from
`/effort` or `--effort` reaches only the agents that run on the session's own model.
`CLAUDE_CODE_EFFORT_LEVEL` reaches every agent; `CLAUDE_CODE_SUBAGENT_EFFORT` sets a level for the subagents only
(Claude Code docs, sub-agents, read 2026-12-21).
```

**3.5 `.github/workflows/plugin-ci.yml`.** `CLAUDE_CODE_VERSION: 2.1.294` becomes `2.1.354` at `:272` and `:576`. The
comment at `:268-271` becomes:

```yaml
          # floor the plugin targets. 2.1.354 is the `latest` dist-tag (2026-12-21) and the lowest version
          # for Opus 5.6 and Sonnet 5.6; `stable` (2.1.352) is below that floor, so pinning ahead of it is
          # deliberate (COREDEV-3718). On every bump, re-check the three sets the validators transcribe
          # from the CLI: MODEL_ALIASES, KNOWN_SKILL_KEYS, KNOWN_EVENTS.
```

**3.6 The copied sets (F13).** `scripts/validate-hooks.py`: add both events to `KNOWN_EVENTS` (`:49`), add
`PreSkillShellCommand` to `TOOL_MATCHER_EVENTS` (`:87`; its matcher is a tool name, CC/hooks), and correct the count and
the date in the comment (`:42-46`). `scripts/validate-plugin-assembly.py`: add `compatibility` after `metadata` (`:193`),
and record the re-check in the comments at `:63-64` and `:161-162`.

**3.7 Release files.** Version 2.8.40, or the next free one at merge time (the COREDEV-3650 branch is not merged and says
2.8.40). `scripts/validate-version-sync.sh` reads it in five places: `.claude-plugin/plugin.json:3`,
`.claude-plugin/marketplace.json:15`, the title at `README.md:1`, the newest README section and the CHANGELOG heading.
The README section goes before `README.md:11`, the CHANGELOG section before `CHANGELOG.md:16`:

```markdown
### v2.8.40

**The app guidance names Claude Opus 5.6 and Sonnet 5.6, with their new request rules.** The agents' own models do
not change: they use aliases. With Claude Code 2.1.354 or later, `opus` is Opus 5.6 and `sonnet` is Sonnet 5.6 on the
Anthropic API; an earlier version gives an older model, so update it.

- **`ai-engineer`** defaults to `claude-opus-5-6`; cheap routes stay on `claude-haiku-5-5`. New: append-only
  history, `schema_enforcement_failed`, no `nullable`, and 30-day data retention for Opus 5.6.
  Also: `max_tokens` with thinking, and a refusal that holds partial tool calls.
- **`concurrency-reviewer`** flags the request shapes for 5.6 and still for 5.5.
- **Effort:** `AGENT_CONTRACTS.md` §11 says "5.5 and later", and which agents a level from `/effort` reaches.
- CI validates with Claude Code 2.1.354, the lowest version for Opus 5.6 and Sonnet 5.6.

## [2.8.40] — <date of the bump>

### Changed

- **App guidance for Claude Opus 5.6 and Sonnet 5.6.** `ai-engineer` defaults to `claude-opus-5-6` and gains the new
  request rules; `concurrency-reviewer` checks them for 5.6 and still for 5.5. The rules section has no version in its
  title, and new tests fail when the default model in the Swift example or in "Which model" is not the current one.
- **`AGENT_CONTRACTS.md` §11** words the default effort as "5.5 and later", and says which agents a session's level
  reaches.
- **CI pins Claude Code 2.1.354.** The validators now know the hook events `Interrupt` and `PreSkillShellCommand` and the
  skill key `compatibility`.
```

### 4. Out of scope, and risks

**Two findings for their own tickets** (parent Epic COREDEV-2485), to file when this plan is approved:

1. The effort policy says that every agent runs at the session's level (`AGENT_CONTRACTS.md:494-502`, `CLAUDE.md:44-45`,
   and a docstring at `scripts/validate-plugin-assembly.py:1275-1276`). By F4 the seven `sonnet` agents do not get the
   level of an Opus session. 3.4 adds the true sentence beside it; the policy text needs its own change.
2. `scripts/validate-plugin-assembly.py:44` rejects the agent keys `autoCompactWindow` and `omitClaudeMd` (CC/sub-agents)
   and the model `opusplan[1m]`, which `/model` accepts (CC/model-config). Nothing shipped uses them.

**Risks:**

- **The new default can be refused.** Opus 5.6 returns a 400 to an organization that does not meet F10. The guidance says
  so. The app itself changes only with COREDEV-3117.
- **A later model can differ.** The review check says "or a later Opus or Sonnet". If one accepts these settings again,
  the check gives a false finding until its text is corrected.
- **An alias can lag.** `opus` gives an earlier Opus on an older Claude Code (before 2.1.354), on Mantle, or under an
  organization's limits (CC/model-config).
- **2.1.354 is new.** It was released on the day of this plan (npm, 2026-12-21T18:16Z). If it is withdrawn or faulty,
  both required jobs go red; the repair is to set both pins and both digests back.

## Milestones

- [ ] **M1 — tests first.** Add the new tests and see them fail for the stated reason.
- [ ] **M2 — guidance.** 3.1 to 3.4. The new documentation tests and the §13 anchor test pass.
- [ ] **M3 — pin and sets.** 3.5 and 3.6, and the two job digests.
- [ ] **M4 — release files.** 3.7. Then format, and regenerate the exemptions file last (again if another PR is first).
- [ ] **M5 — verification and PR.** The whole validation list, the local diff review, a draft PR into `alpha`.

## Testing

**New tests, in `scripts/tests/test_doc_gates.py`, class `COREDEV3718_ModelCurrency`.** `CURRENT` holds the three ids of
F1. `OLDER_ON_PURPOSE` holds six pairs of file and older id: `ai-engineer.md` with `claude-opus-5-5`, `claude-opus-5`,
`claude-sonnet-5-5` and `claude-sonnet-5` (fallbacks), `concurrency-reviewer.md` with both 5.5 ids.

| Test (the first two read every `.md` in `agents/` and `skills/`) | What it asserts | On 1a61932 (measured) |
|---|---|---|
| `test_the_default_model_is_the_current_opus` | exactly one `let defaultModel = "…"`, equal to the current Opus | red: finds `claude-opus-5-5` |
| `test_an_older_id_appears_only_where_it_is_declared` | the pairs found equal `OLDER_ON_PURPOSE` | red: two pairs are not in the files yet |
| `test_which_model_names_exactly_the_current_ids` (new) | the ids in the "Which model" bullet of `ai-engineer.md` are exactly the three `CURRENT` ids | not run on 1a61932 (no such bullet); to be shown red by the mutants below |
| `test_the_review_check_covers_the_current_and_the_previous_models` | the "Claude request shapes" item names the three current ids and both 5.5 ids | red: no such item |
| `test_the_events_of_the_current_CLI_pin_are_known` (in `test_validate_hooks.py`) | a manifest with each new event gives no "unknown hook event" | red for both events |

**Mutants (measured, each red):** the default set back to `claude-opus-5-5`; `claude-opus-5-5` removed from the review
check; `claude-opus-5-5` added to a skill; `claude-opus-4-8` added as a fallback; the old anchor `:287`; to add at M1 (an earlier run showed these passed with the first three tests only):
"`claude-opus-5-5` is the default" and "a route that needs Sonnet uses `claude-sonnet-5-5`" in "Which model". The
`_shipped()` helper uses `pathlib` (`root = Path(_ROOT)`, then `path.relative_to(root).as_posix()` for each path in
`sorted((root / top).rglob("*.md"))`), because `os.path.join` adds two Ruff PTH118 findings.

**Existing tests that read these files:**

| Test file | What it reads | Change |
|---|---|---|
| `test_python39_floor.py:380-391` | a digest of each CI job | `validate`: `91ded5b374a8241b8b5e75093ba5754f6325728ed457cd8c976a1e2a62bb9f92`; `load-check`: `5ca81e4ee338fecbd23f560413e6fed8487e67e77fe99eba932d7330368bebf5` (measured on the scratch copy; the test prints them; if another PR changes `plugin-ci.yml` first, take the new ones from its output); one comment line at `:374` |
| `test_callers_scan.py` | `scripts/review/callers-scan-exemptions.tsv`: a path, a line number and a hash per line | regenerate the file, last |
| `test_shell_primitive_drift.py:218-224`; `test_doc_gates.py:441-464` and the class at `:467`; `test_validate_plugin_assembly.py`; `test_reviewer_roster.py`; `test_agy_recipe_gate.py` | the two pins agree; the alias note, 4.x ids, the §13 anchors; §11's table; agent names; launch recipes | none |

```bash
# The same for each test file above. `unittest scripts.tests.<name>` fails: test_doc_gates imports a neighbour.
python3 -m unittest discover -s scripts/tests -p 'test_doc_gates.py'
python3 scripts/review/generate-callers-exemptions.py          # after the last edit of any tracked file
```

**Before the PR:** the whole list in the plugin's `CLAUDE.md` ("Validate before committing"), `trunk-check` (a required check on `alpha`; the pre-commit hook runs `trunk check --index`, `.githooks/pre-commit:264-266`; not run here, only Ruff 0.16.3 on the changed Python files), the F12 commands on the
final tree, and the local Codex diff review against `origin/alpha`. In the PR, the `validate` and `load-check` jobs must
print `2.1.354` and pass; that is the check of the pin on Ubuntu.

**Test run on the scratch copy (macOS).** All 51 test files of `scripts/tests` ran on the changed tree; nine tests in
three files failed, and the same nine failed on the unchanged copy. A reader then found the drift-hook test fails only
when `CLAUDE_CONFIG_DIR` is set (COREDEV-3648; `docs/planning/COREDEV-3695_AGY_MODEL_LABEL_PLAN.md:308-311`), and
that the other eight pass on a clean clone of 1a61932 (`test_antigravity_arm.py` 292 OK, `test_gemini_cli_arm.py` 83
OK). Not re-run here. At M5, run the suite again with `env -u CLAUDE_CONFIG_DIR` and nothing else running, and report
that result. The local `shellcheck` step is expected to be red with one SC2337 warning (COREDEV-3684).

## Files Changed

The files in 3.1 to 3.7, the exemptions file, `agents/ai-engineer.md:281-284`, the three test files that change under "Testing", and this plan.

## Notes

- **Rollback.** Revert the merge commit and release the next version number, because an install moves only when the
  version changes (`README.md:114-115`). The change holds no data, setting or migration.
- **Open owner questions.** None.

## Progress Log

### 2026-12-21

- Facts read, change drafted and tested in a scratch copy, plan written. Next: the plan gate.
- Two readers checked the draft, one against the pages and one against the plugin. Their findings were verified and
  taken: 2 P1, 9 P2 and the P3 items, among them where email text may go and which schemas reject `nullable`.
