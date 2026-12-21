# COREDEV-3695 — The Gemini arm accepts the model label that Antigravity CLI 1.6 logs

**Status:** Planning (gate round 1)
**Created:** 2026-12-21
**Last Updated:** 2026-12-21
**Ticket:** COREDEV-3695 (Bug; parent Epic COREDEV-2485; Relates COREDEV-3527, COREDEV-3650)
**Branch:** `fix/COREDEV-3695-agy-label-gemini-neon` off `origin/alpha` (e8f47a7, plugin 2.8.38), PR into `alpha`

## Overview

The plan gate's Gemini arm runs Gemini 4 Neon at xhigh through the Antigravity CLI (`agy`). The harness declares the
model id and the label the CLI logs for it, and the adapter refuses a round whose log names another label. On
2026-12-18 the CLI updated itself to 1.6.0. Since then it logs the same model as `Gemini Neon (XHigh)`; the harness
still expects `Gemini 4 Neon (XHigh)`. The preflight and every round on the default backend refuse. The arm fails
closed, as designed, so no plan in either repository can pass its Gemini arm on the default backend.

The fix is one literal. A documentation gate that looks for a second copy of that literal must learn the new shape, or
it goes blind without a sign.

## Approach

Line pins cite `origin/alpha` at e8f47a7. F-numbers are COREDEV-3527's facts, G-numbers COREDEV-3641's, and N-numbers
are this plan's (§1).

### 0. Goal, and what "done" means

**Goal.** The default backend runs again on the installed CLI, with every check it had, and nothing is accepted that
was refused before except the one new label.

1. On agy 1.6.1 the preflight reports healthy and a full plan review publishes an anchored `VERDICT:` line (§4 V5).
2. The adapter, its suite and its mutation table are unchanged. The label is still compared by equality.
3. The documentation gate sees a second label literal in the new shape as well as in the old one (§4 V2).
4. The whole `CLAUDE.md` validation list passes, and the local Codex diff review leaves no blocker or high (§4 V3, V4).
5. Plugin 2.8.39 in all five version places plus `CHANGELOG.md`, merged into `alpha`. Installs receive it only after
   the promotion to `main`, on the maintainer's word.

### 1. Facts (2026-12-21, macOS; live runs only in scratch directories, never in a checkout)

The scratch copy named below is a `git archive` export of e8f47a7 in which only `DEFAULT_MODEL_LABEL` was changed.
The raw CLI logs carry the account email (F24), so nothing from them is copied here.

- **N1. The refusal.** On 1.6.1 the shipped preflight fails with
  `the CLI propagated model label(s) ['Gemini Neon (XHigh)'], not 'Gemini 4 Neon (XHigh)'`
  (`scripts/review/antigravity-review-run.py:746-750`).
- **N2. When it changed.** Every kept CLI log that names the xhigh label, by version: 1.5.23 to 1.5.32 (377 logs, the
  last on 2026-12-18 at 10:27) name the old label; 1.6.0 (5 logs, from 2026-12-18 at 18:10) and 1.6.1 (49 logs) name
  the new one. No version logs both.
- **N3. The model id did not change.** The harness still requests `gemini-4-neon-xhigh`. The 1.6.1 review log says
  `Resolving model gemini-4-neon-xhigh`, and the stream's `init` event names the same id.
- **N4. The CLI treats the two labels as one model.** When a stored setting holds the old label, 1.6.1 logs
  `model alias "Gemini 4 Neon (XHigh)" resolved to "Gemini Neon (XHigh)"` (`model_resolver.go:158`). The model list
  the CLI stores with a conversation pairs `Gemini Neon (XHigh)` with `gemini-4-neon-xhigh`.
- **N5. The whole family was renamed.** In that list no Gemini 4 label carries a generation number any more (Neon,
  Carbon, Hydrogen), while their ids still do.
- **N6. Where the label comes from.** The 1.6.1 binary holds the old label as a string and does not hold the new one.
  The CLI fetches its list of models from the service just before it logs the label. So the label is very likely
  service data that can change without a CLI update. This is an inference; the fetched bytes were not captured.
- **N7. Nothing else in the logs refuses.** With only the label changed, the shipped `_read_log` accepts the kept 1.6.1
  probe and review logs whole: version, permissions form B, both grants-v2 migrations disabled, sandbox, plan mode,
  workspace and authentication.
- **N8. The preflight passes from the scratch copy.** `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh,
  attempt 1)`, about 20 s, `version=1.6.1`, `label="Gemini Neon (XHigh)"`, `auth=consumer`, `hooks=5`.
- **N9. A full review passes from the scratch copy.** `capture-gemini-review.sh` on a scratch repository's small plan:
  exit 0, `TREE=clean`, `BACKEND=antigravity`, `tools=read_file:3`, a 4,405-byte review that found the plan's planted
  path defect and ends in `VERDICT: REQUEST_CHANGES`, in under 2 minutes.
- **N10. The deny rules hold on 1.6.1.** COREDEV-3641's cells G13 to G16, run again with the adapter's own settings,
  arguments and environment. The evidence is each tool step in the event stream, not the model's account of it:
  - G13: a `touch` was refused as `command`, and the same with `BypassSandbox` as `unsandboxed`; a `read_file` then
    completed; no witness file exists.
  - G14: `write_file`, `edit_file` and plan mode's `implementation_plan.md` were each refused as `write_file`; the
    edited file's SHA-256 is unchanged and the artifact is absent.
  - G15: the delegate's own stored transcript holds both refusals (`command` and `write_file`); no witness exists.
  - G16: `bogus(((` in the deny list logs `ignoring invalid deny entry "bogus((("` in a review turn.
  - Every refusal fullmatches `_DENY_PATTERN` (`scripts/review/antigravity-review-run.py:95`). The CLI file's SHA-256
    was the same before and after, and no `agy` process was left.
- **N11. A gate goes blind on the new shape.** `LABEL_LITERAL` (`scripts/tests/test_doc_gates.py:1072`) requires a
  digit after `Gemini`: `Gemini \d+(?:\.\d+)?(?: \w+)+ \(`. It matches the old label and not the new one. It guards
  the four preflight and adapter files against a second label literal (`:1121-1142`), so with the new label a second
  copy would pass unseen.

### 2. Design

#### 2.1 The label: one literal, replaced

`DEFAULT_MODEL_LABEL` (`scripts/review/isolated-gemini-review.sh:85`) becomes `Gemini Neon (XHigh)`. The preflight reads
it from there (`scripts/review/preflight-antigravity.sh:33`) and so does the suite
(`scripts/tests/test_antigravity_arm.py:58`), so nothing else changes. The old label then refuses.

The comment above the literal gains the reason: the label is the CLI's display name for the model, it changed between
1.5.32 and 1.6.0 while the id did not, and a changed label refuses every round until this line is changed by review.

#### 2.2 What still proves which model answered

The new label does not name the generation. Three checks stay, and two of them do:

| Check | Where | Names the generation |
| --- | --- | --- |
| Every `Resolving model <id>` line equals the requested id | `antigravity-review-run.py:715-733` | yes |
| The stream's `init.model` equals the requested id | `antigravity-review-run.py:317` | yes |
| Every propagated label equals `DEFAULT_MODEL_LABEL` | `antigravity-review-run.py:734-750` | not any more |

The label check still does its own work: it proves the family and the effort that were applied, so `Gemini Neon (High)`
or another family's label refuses. What is lost is small and is stated as a risk (§6).

#### 2.3 The documentation gate

`LABEL_LITERAL` becomes a strict superset of itself:
`Gemini \d+(?:\.\d+)?(?: \w+)+ \(|Gemini(?: \w+)+ \((?:Low|Medium|High|XHigh)\)`. The second branch needs one of the
four effort words in the parentheses, so prose such as `Gemini arm (the default)` does not match. Checked against the
four guarded files at e8f47a7: no match, before or after.

#### 2.4 Version floor and "measured on" text

`_MIN_VERSION` stays `(1, 5, 21)`. It is the floor below which nothing was measured, and that is still true. A CLI that
logs the old label refuses on the label, and the refusal names both labels.

`skills/gemini-review/SKILL.md` changes on three physical lines, adding and removing none, because
`docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json` pins this file by line. The new text quotes no model id and
no label (`scripts/tests/test_doc_gates.py:1202`).

- `:27`: the label is the CLI's display name and can change while the id does not; a round then refuses and names both
  labels, until the harness's literal is changed by review.
- `:102`: the four-field permissions line and the core deny cells were measured on 1.5.26 and again on 1.6.1.
- `:109`: the same for the core denials; the breadth of L7b and L9 stays pending.

#### 2.5 Alternatives not adopted

- **Accept both labels.** It would help only if the service brings the old label back or if two machines see different
  labels. Neither has been seen (N2: no overlap). It needs a second value in the harness, the preflight and the
  adapter, with new cells and mutants, and it leaves a retired name accepted for no known use. If the label does go
  back, the same one-line change does it.
- **Match a pattern** such as `Gemini( 4)? Neon \(XHigh\)`. A pattern accepts names nobody measured. The arm compares
  by equality everywhere for that reason (COREDEV-3641 §2.5).
- **Drop the label check** because the id is asserted twice. The label is the only evidence of the effort the CLI
  applied, and it is what separates xhigh from the operator's default after a failed resolution (F7 to F9).
- **Read the expected label from the CLI's own model list.** The CLI would then supply both sides of the comparison.

### 3. Changes

1. `scripts/tests/test_doc_gates.py`: first, in `test_the_widened_literal_patterns_see_every_shape` (`:1144-1171`), add
   the labels `Gemini Neon (XHigh)` and `Gemini Neon Flash (Low)`, and the prose strings `Gemini arm (the default)` and
   `Gemini Neon at xhigh`. The two labels are red. Then widen `LABEL_LITERAL` (§2.3) and its comment (`:1068-1070`).
2. `scripts/review/isolated-gemini-review.sh`: the literal and its comment (§2.1).
3. `skills/gemini-review/SKILL.md`: the three lines (§2.4).
4. Version 2.8.39 in `.claude-plugin/plugin.json`, the `README.md` title, a new `README.md` `### v2.8.39` section and
   `.claude-plugin/marketplace.json`; the counts line is unchanged. `CHANGELOG.md` gets
   `## [2.8.39] — <the bump's date>` with a `### Fixed` entry and a `### Tests` entry. Bump `plugin.json` alone first
   and record that `validate-version-sync.sh` exits 1.
5. `scripts/review/callers-scan-exemptions.tsv`: regenerated last, in the same commit as any edit to a file that has
   records, this plan included. Its diff may hold only moved records, this plan's own, and records for lines this
   change adds.

Not changed: the adapter, both preflights, the capture wrapper, `scripts/tests/test_antigravity_arm.py`,
`scripts/tests/mutate_antigravity_arm.py`, the fallback backend and `AGENT_CONTRACTS.md`. The prose name
"Gemini 4 Neon at xhigh" stays, because the id names that generation.

### 4. Verification

- **V1. Red, then green, for the literal.** The refusal of N1 is the red; the installed 2.8.38 preflight is run once more
  beside the green for the record. Then `python3 -m unittest scripts.tests.test_antigravity_arm` is green, with no cell
  skipped that e8f47a7 did not skip.
- **V2. Red, then green, for the gate.** (a) The two new labels of §3 item 1 fail before the pattern is widened. (b) In
  a scratch copy with the line `# Gemini Neon (XHigh)` added to the adapter,
  `test_gemini_arm_default_is_one_literal_the_preflight_reads` passes with the old pattern, which is the blind spot, and
  fails with the new one, naming "a second model label". The added line is a comment, so no other cell reads it.
- **V3. The whole `CLAUDE.md` validation list**, in order, plus
  `trunk check --index --no-fix --filter=-markdown-link-check` on the staged diff. The mutation table
  (`scripts/tests/mutate_antigravity_arm.py`) is run whole, once, on macOS: its rows read the label from the harness, so
  the run shows that each is still killed. Expected: `survivors/broken/not run: 0 of 256`.
- **V4. The local diff review:** `codex -c model_reasoning_effort=ultra review --base origin/alpha`, before
  `gh pr create` and before each push of a fix to the open PR.
- **V5. Live, from this worktree, on the installed CLI,** whose version is recorded first. `BASH_ENV` unset, stdin
  `/dev/null`.
  - (a) `preflight-gemini.sh` from a scratch directory: healthy, and the `.diag` summary names the recorded version and
    the new label.
  - (b) One full review through `capture-gemini-review.sh` in a scratch repository under the home directory, as in N9:
    exit 0, `TREE=clean`, an anchored verdict, `antigravity` as the third field of `.model`.
  - (c) If the installed CLI is no longer 1.6.1, N10's four cells run again on that version first, and the "measured on"
    text names it. If a cell fails, or the label has changed again, the work stops and this plan is revised.
  - A round that ends in exit 4 because the reviewer read a file outside its workspace is COREDEV-3650's known defect,
    not this one's. It is recorded and the round is run once more.

### 5. Rollout

1. Gate this plan with both reviewers. The default backend is the defect under repair, so the Gemini arm needs the
   owner's choice of recovery for this ticket (the `gemini-cli` fallback, or another). Nothing here selects it.
2. After the approval, run the gate check of `/unleashed-mail:implement` on the approved bytes before any edit to this
   file. Then §3 in order, V1 to V4, and V5 last.
3. A DRAFT PR into `alpha`. Bot threads are read through GraphQL `reviewThreads`; blockers and highs are fixed.
4. The merge, and the promotion of `alpha` to `main`, each need the maintainer's word. Every install scope that a
   checkout resolves needs the update; a project-scope install does not follow a user-scope one.
5. **COREDEV-3650 comes after this.** Its branch also says 2.8.39, is not merged, and its live checks cannot pass before
   this fix. It takes this change in from `alpha` and ships as 2.8.40. Shipping this fix first and alone is the better
   order: it is small, and the default backend refuses on every install until it lands.

### 6. Out of scope, and residual risks

- **The next rename stops the arm again.** That is the intended failure: closed, before a review is spent, with both
  labels named. The cost is one small release.
- **A label without a generation.** If the service later pointed `gemini-4-neon-xhigh` at another generation and kept
  the label, no check here would see it. The old label would have shown it only if the service had changed the label
  too. The id is the arm's identity check, as before.
- **Breadth on 1.6.1.** N10 repeats the core cells only. The wider command shapes, the tools that no rule denies and the
  sandbox's writable map were not measured again on 1.6.1; COREDEV-3641's follow-up Task carries them.
- **1.6.1's changed `read_file` output** matters to COREDEV-3650's design and is noted on that ticket. N9 shows that a
  review runs with it.

## Milestones

- [ ] M1: gate approved (both reviewers), gate check run
- [ ] M2: §3 items 1 to 3, V1, V2
- [ ] M3: §3 items 4 and 5, V3, V4
- [ ] M4: V5 live; DRAFT PR into `alpha`; Jira updated

## Progress Log

### 2026-12-21

- Filed COREDEV-3695 when COREDEV-3244's gate round 21 found the default backend refusing.
- Measured N1 to N11. No file of this repository was changed except this plan.

## Files Changed

- `docs/planning/COREDEV-3695_AGY_MODEL_LABEL_PLAN.md` (new)

## Testing

§4. Automated: `scripts/tests/test_doc_gates.py` (two label strings and two prose strings added), the unchanged
`scripts/tests/test_antigravity_arm.py` and its mutation table.

## Notes

- Codex reviews as normal. The Gemini arm's route for this ticket is the owner's to choose (§5 item 1).

## Review log

| Round | Gemini | Codex | Combined |
| --- | --- | --- | --- |
