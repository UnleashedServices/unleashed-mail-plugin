# COREDEV-3695 — The Gemini arm accepts the model label that Antigravity CLI 1.6 logs

**Status:** In Progress (approved in gate round 3; M1 and M2 done)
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

1. On the installed agy (1.6.1 when this was written) the preflight reports healthy and a full plan review publishes an
   anchored `VERDICT:` line (§4 V5).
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
  the new one. No version logs both. These are one machine's logs, in time order; they do not show what another
  machine or account receives.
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

Four checks stay, and none of them is proof alone. The id is the authority: it names the generation, the family and
the effort (COREDEV-3527 F10).

| Check | Where | Names the generation |
| --- | --- | --- |
| Every `Resolving model <id>` line equals the requested id | `antigravity-review-run.py:715-733` | yes |
| The stream's `init.model` equals the requested id | `antigravity-review-run.py:317` | yes |
| Every propagated label equals `DEFAULT_MODEL_LABEL` | `antigravity-review-run.py:734-750` | not any more |
| No line reports that the model could not be resolved | `antigravity-review-run.py:751-757` | no |

The label corroborates the family and the effort that the CLI passed on to its backend, so `Gemini Neon (High)` or
another family's label refuses. It cannot stand alone: after a failed resolution the CLI logged the operator's default,
whose label was the expected one (COREDEV-3527 F8). That run exited 1, so the adapter refuses it on its exit status
(`antigravity-review-run.py:310-313`); the fourth check refuses it from the log alone, should the CLI ever exit 0. All
four trust what the CLI and the service report; none attests what the server ran. What the new label loses is the
corroboration of the generation (§6).

#### 2.3 The documentation gate

`LABEL_LITERAL` becomes a strict superset of itself:
`Gemini \d+(?:\.\d+)?(?: \w+)+ \(|Gemini(?: \w+)+ \((?:Low|Medium|High|XHigh|Max)\)`. The second branch needs one of
the five effort words the adapter knows (`antigravity-review-run.py:62`) in the parentheses, so prose such as
`Gemini arm (the default)` does not match. Checked against the four guarded files at e8f47a7: no match, before or after.

The gate's coverage is the label shapes seen so far, with and without a number. It is not a detector of every possible
label. A hyphenated name such as `Gemini Neon-Flash (Low)` would pass unseen. Prose such as `Gemini arm (High)` in a
guarded file would fail the gate, and is then reworded.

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

- **Accept both labels.** It needs a second value in the harness, the preflight and the adapter, with new cells and
  mutants, and today it would accept a retired name for no known use. An exact set of the two labels is the right change
  if one of these is shown: supported machines or accounts receive different labels at the same time, the service goes
  back and forth, or an older CLI has to be supported. If the label simply goes back, the same one-line change does it.
- **Match a pattern** such as `Gemini( 4)? Neon \(XHigh\)`. That one is only another spelling of "accept both", and the
  old label is not needed now. An open pattern would accept names nobody measured. The model id, the label and the
  permissions line are each compared by equality for that reason (COREDEV-3641 §2.1 for the last).
- **Drop the label check** because the id is asserted twice. The label is a separate record, written when the CLI passes
  the model on to its backend. Dropping it would remove a check to save one line.
- **Read the expected label from the CLI's own model list.** The CLI would then supply both sides of the comparison.

### 3. Changes

1. `scripts/tests/test_doc_gates.py`: first, in `test_the_widened_literal_patterns_see_every_shape` (`:1144-1171`), add
   the labels `Gemini Neon (XHigh)`, `Gemini Neon Flash (Low)` and `Gemini Neon (Max)`, and the prose strings
   `Gemini arm (the default)` and `Gemini Neon at xhigh`. The three labels are red. Then widen `LABEL_LITERAL` (§2.3)
   and its comment (`:1068-1070`).
2. `scripts/review/isolated-gemini-review.sh`: the literal and its comment (§2.1).
3. `skills/gemini-review/SKILL.md`: the three lines (§2.4).
4. Version 2.8.39 in `.claude-plugin/plugin.json`, the `README.md` title, a new `README.md` `### v2.8.39` section and
   `.claude-plugin/marketplace.json`; the counts line is unchanged. `CHANGELOG.md` gets
   `## [2.8.39] — <the bump's date>` with a `### Fixed` entry and a `### Tests` entry. Bump `plugin.json` alone first
   and record that `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh` exits 1. Without `strict` the
   script only warns and exits 0 (`scripts/validate-version-sync.sh:24-26`).
5. `scripts/review/callers-scan-exemptions.tsv`: regenerated last, in the same commit as any edit to a file that has
   records, this plan included. Its diff may hold only moved records, this plan's own, and records for lines this
   change adds.

Not changed: the adapter, both preflights, the capture wrapper, `scripts/tests/test_antigravity_arm.py`,
`scripts/tests/mutate_antigravity_arm.py`, the fallback backend and `AGENT_CONTRACTS.md`. The prose name
"Gemini 4 Neon at xhigh" stays, because the id names that generation.

### 4. Verification

- **V1. Red, then green, for the literal.** The refusal of N1 is the red; the installed 2.8.38 preflight is run once
  more beside the green for the record, on the default backend as in V5. Then `python3 -m unittest
  scripts.tests.test_antigravity_arm` is green, with no cell skipped that e8f47a7 did not skip. That suite reads its
  label from the harness, so its green shows only that nothing else broke. The evidence that the literal is the right
  one is V5.
- **V2. Red, then green, for the gate.** (a) The three new labels of §3 item 1 fail before the pattern is widened. (b) In
  a scratch copy with the line `# Gemini Neon (XHigh)` added to the adapter,
  `test_gemini_arm_default_is_one_literal_the_preflight_reads` passes with the old pattern, which is the blind spot, and
  fails with the new one, naming "a second model label". The added line is a comment, so no other cell reads it. Both
  run as `python3 -m unittest discover -s scripts/tests -p test_doc_gates.py`; V1's dotted form cannot import this
  module (`scripts/tests/test_doc_gates.py:10`). A red is the named subtests failing, never an import error.
- **V3. The whole `CLAUDE.md` validation list**, in order, plus
  `trunk check --index --no-fix --filter=-markdown-link-check` on the staged diff. The mutation table
  (`scripts/tests/mutate_antigravity_arm.py`) is run whole, once, on macOS: its rows read the label from the harness, so
  the run shows that each is still killed. Expected: `survivors/broken/not run: 0 of 256`.
- **V4. The local diff review:** `codex -c model_reasoning_effort=ultra review --base origin/alpha`, before
  `gh pr create` and before each push of a fix to the open PR. A fix also repeats V3's validation list and trunk check
  first. A fix that edits a script under `scripts/review/` repeats the mutation table and V5 too, because CI runs
  neither.
- **V5. Live, from this worktree, on the installed CLI and the default backend.** `BASH_ENV`,
  `UNLEASHED_GEMINI_BACKEND` and `MODEL` unset, stdin `/dev/null`. `agy --version`, run from a scratch directory, gives
  **V5's version**, which is recorded first.
  - (a) `preflight-gemini.sh` from a scratch directory: healthy, and the `.diag` summary names V5's version and the new
    label.
  - (b) One full review through `capture-gemini-review.sh` in a scratch repository under the home directory, as in N9:
    exit 0, `TREE=clean`, an anchored verdict, `antigravity` as the third field of `.model`, and a `.diag` summary that
    names V5's version and the new label.
  - **What (c) and (e) may excuse.** Each excuses one cause, and only when that cause is the round's only failure. The
    adapter writes its reason or its summary to `.diag` before the harness checks the live tree, the staged plan and
    prompt, and the disposable copy (`isolated-gemini-review.sh:886-954`), so one round can hold a cause named below
    and a failure of its own. So neither rule applies unless the harness's last line says `TREE=clean` with `EXIT=0` or
    `EXIT=4` and the harness printed no `GATE FAILED` line; for (a), unless the preflight reports no changed and no
    unreadable checkout. Any other round falls under (f), whatever its `.diag` says.
  - (c) **The version rule.** N10 measured 1.6.1. If V5's version is another one, N10's four cells run on it before (a),
    with the prompts and pass criteria of COREDEV-3641 §1, G13 to G16. The CLI updates itself, so the version can also
    change during V5. Two things show that: a cell's log or the summary of (a) or (b) names another version, or the
    adapter refuses because the CLI file changed or because the probe and the review ran different versions
    (`antigravity-review-run.py:300-303`, `:372-376`). Either way the result is not accepted, the version is recorded
    again, and (c), (a) and (b) start again on it. If a cell fails, or the label has changed again, the work stops and
    this plan is revised.
  - (d) **Text that names the measured version.** If V5's version is not 1.6.1, `SKILL.md`, `CHANGELOG.md` and the
    `README.md` section name it too, in `SKILL.md` inside the same physical lines. Any such edit makes the earlier checks
    stale. So §3 item 5's regeneration, V3's validation list and trunk check, and V4 are run again on the final diff.
    Wording alone needs no second mutation run and no second live run.
  - (e) **One retry, for one named cause.** COREDEV-3650's known defect is a round cut short because the reviewer tried
    to read its original prompt in the operator's store. It is recognised by two things together. The `.diag` reason is
    `headless mode denied` with `read_file` as the only action. And the CLI's own record of that conversation shows that
    the refused path is that prompt, because `denied_actions` carries no path (COREDEV-3650 H14); the round's `.agylog`
    gives the conversation's id (`Created conversation <id>`). Such a round is recorded as MISSING. It says nothing about
    the label, because the adapter returns before it reads the review's label (`antigravity-review-run.py:340-344`,
    `:369`). One new capture, on a new leaf, may follow, and only a capture that meets all of (b) completes V5. A restart
    under (c) allows one new retry.
  - (f) **Every other outcome.** A failure of (a) or (b) that neither (c) nor (e) covers, refused or not, leaves V5 open,
    and it is reported as open with its cause. No later green completes V5 until that cause is explained in the Progress
    Log. While V5 is open no PR is opened or merged.
  - The CLI's logs and records carry the account email, so nothing is copied from them into the PR or the ticket.

### 5. Rollout

1. Gate this plan with both reviewers. The default backend is the defect under repair, so the Gemini arm needs the
   owner's choice of recovery for this ticket (the `gemini-cli` fallback, or another). Nothing here selects it.
2. After the approval, run the gate check of `/unleashed-mail:implement` on the approved bytes before any edit to this
   file. Then §3 in order, V1 to V4, and V5 last, with V5 (d)'s repeats if it changed text.
3. A DRAFT PR into `alpha`. Bot threads are read through GraphQL `reviewThreads`; blockers and highs are fixed.
4. The merge, and the promotion of `alpha` to `main`, each need the maintainer's word. Every install scope that a
   checkout resolves needs the update; a project-scope install does not follow a user-scope one. V5 proves the worktree,
   not an install. So after the promotion: refresh the marketplace and update the plugin under the key each install has
   (`README.md:803-805`; `:814-818` for the old `npranson-` key, which this machine uses), a project-scope install with
   `--scope project` from its own checkout. Then restart the session that will run gates, and check which copy it uses:
   the gemini-review skill's preflight command contains `/unleashed-mail/2.8.39/`, or the `installPath` in
   `installed_plugins.json`, for the scope its checkout resolves, ends in `/unleashed-mail/2.8.39`.
   `claude plugin list` is not proof (COREDEV-3641 §5 item 5). Last, that install's `preflight-gemini.sh` reports
   healthy on the default backend.
5. **COREDEV-3650 comes after this.** Its branch also says 2.8.39, is not merged, and its live checks cannot pass before
   this fix. It takes this change in from `alpha` and ships as 2.8.40. Shipping this fix first and alone is the better
   order: it is small, and the default backend refuses on every install until it lands.

### 6. Out of scope, and residual risks

- **The next rename stops the arm again.** That is the intended failure: closed, with both labels named. The preflight
  shows it before a review is spent; a rename between the preflight and the round is refused at the end of that round,
  because the settings probe reads no label (`antigravity-review-run.py:291-293`). The cost is one small release.
- **A label without a generation.** If the service later pointed `gemini-4-neon-xhigh` at another generation and kept
  the label, no check here would see it. The old label would have shown it only if the service had changed the label
  too. The id is the arm's identity check, as before.
- **Breadth on 1.6.1.** N10 repeats the core cells only. The wider command shapes, the tools that no rule denies and the
  sandbox's writable map were not measured again on 1.6.1; COREDEV-3641's follow-up Task carries them.
- **1.6.1's changed `read_file` output** matters to COREDEV-3650's design and is noted on that ticket. N9 shows that a
  review runs with it.

## Milestones

- [x] M1: gate approved (both reviewers), gate check run
- [x] M2: §3 items 1 to 3, V1, V2 (V1's installed red runs beside V5)
- [x] M3: §3 items 4 and 5, V3, V4
- [x] M4: V5 live ((d) had nothing to repeat); DRAFT PR into `alpha`; Jira updated
- [ ] M5: after the promotion, the installed copy checked in a restarted session (§5 item 4)

## Progress Log

### 2026-12-21

- Filed COREDEV-3695 when COREDEV-3244's gate round 21 found the default backend refusing.
- Measured N1 to N11. No file of this repository was changed except this plan and the callers manifest that indexes it.
- Gate round 1: Codex REQUEST_CHANGES with no blocker or high (three medium, three low); the Gemini arm did not run,
  because its route waits for the owner (§5 item 1). Codex accepted the design: one literal, replaced. Revision 2 takes
  all six findings: V5's version rule (1), the narrow retry (2), the repeats after a text edit (3), `strict` for the
  version check (4), the check of the installed copy (5), and what the label proves (6). It also takes two remarks: the
  gate's pattern knows `Max` and states its limits, and V1 says what its green does not show.
- Two read-only checks of revision 2 before round 2 found no blocker or high. V5 was rewritten so that a CLI update in the
  middle of a round has one outcome, and every other failure has one too.
- Gate round 2, on revision 2: Codex REQUEST_CHANGES with one medium finding; it found the design supported by the code
  and five of the six round 1 findings closed. The Gemini arm did not run (§5 item 1). Revision 3 closes the rest: V5
  (c) and (e) no longer apply to a round that also failed a check of the harness, and an open V5 needs its cause
  explained.
- Gate round 3, on revision 3 (digest 52b4324a…): Gemini APPROVE, on the `gemini-cli` fallback, which the owner approved
  for this ticket's plan reviews; Codex APPROVE_WITH_NOTES. Gate check: `GATE OK — APPROVE_WITH_NOTES`. The edits to this
  file after that line are record-keeping only.
- Codex's one note (LOW), carried here as the reading to follow: the signals in "What (c) and (e) may excuse" are for the
  rounds (a) and (b). A deny cell prints no harness summary, so a restart because of a cell's log needs that cell's other
  pass criteria to hold. A cell that fails still stops the work.
- §3 items 1 to 4 done, test first. Baseline at b066d96: `test_doc_gates.py` 65 tests OK,
  `test_antigravity_arm` 292 tests OK, none skipped.
  - V2 (a): red with exactly the three new label subtests (`failures=3`, no import error), then 65 OK.
  - V2 (b): with the planted comment the named test passes on the old pattern and fails on the new one, with "the
    antigravity adapter carries a second model label". An independent check repeated both halves.
  - V1, unit half: `test_antigravity_arm` 292 tests OK with the new literal, none skipped.
  - Version red: with `plugin.json` alone at 2.8.39 the strict check exits 1 with 4 problems (README title, README
    section, `marketplace.json`, `CHANGELOG.md`); after item 4 it exits 0.
- The independent check found no blocker or high. Its wording points are taken in `README.md`, `CHANGELOG.md` and
  `SKILL.md` `:102`: the versions measured, the old name as newly refused, and what the gate's pattern sees.
- §3 items 4 and 5 are commit a62014c. V3 and V4 ran on it:
  - The validation list: every step exits 0 except two, and neither comes from this change.
    - `shellcheck` exits 1 with one warning, SC2337, at `scripts/review/linux-primitive-probe.sh:127`. The rule is new in
      shellcheck 0.12.0, the warning is the same at e8f47a7, and this change does not touch that file (COREDEV-3684).
    - The scripts suite ran in two halves at the same time: 1,950 tests (319 and 1,631), 1 skipped, 1 failure. The failure
      is the drift hook's `test_it_returns_instead_of_blocking_on_cat`, which fails when `CLAUDE_CONFIG_DIR` is set
      (COREDEV-3648). With the variable unset that module's 52 tests pass; with it set the same one test fails.
  - Trunk's pinned shellcheck 0.11.0 is killed at start on this machine's macOS beta, so its check could not run on the
    shell scripts. The commit used 0.12.0 through a local override that is not committed (COREDEV-3702).
  - The mutation table, whole, in a scratch clone at a62014c: `survivors/broken/not run: 0 of 256`, exit 0, and the clone
    unchanged afterwards.
  - V4: `codex review --base origin/alpha` found no actionable regression.
- V5, live on 1.6.1, the version that N10 measured. So (c) and (d) had nothing to do, and (e)'s retry was not used.
  - V1's installed red: the 2.8.38 preflight refuses with N1's line, exit 1.
  - (a) `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt 1)`; the `.diag` summary has
    `version=1.6.1` and `label="Gemini Neon (XHigh)"`.
  - (b) One full review in a scratch repository, at the first try: exit 0, `TREE=clean`, `BACKEND=antigravity`,
    `tools=read_file:2`, `antigravity` as the third field of `.model`, the same version and label, and a 6,022-byte review
    that found the plan's planted path defect and ends in `VERDICT: REQUEST_CHANGES`. No `agy` process was left.
- After a62014c only this file and the regenerated callers manifest changed.

## Files Changed

- `docs/planning/COREDEV-3695_AGY_MODEL_LABEL_PLAN.md` (new)
- `scripts/review/callers-scan-exemptions.tsv` (the records for this plan, and moved records)
- `scripts/review/isolated-gemini-review.sh`, `scripts/tests/test_doc_gates.py`, `skills/gemini-review/SKILL.md`
- `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `README.md`, `CHANGELOG.md`

## Testing

§4. Automated: `scripts/tests/test_doc_gates.py` (three label strings and two prose strings added), the unchanged
`scripts/tests/test_antigravity_arm.py` and its mutation table.

## Notes

- Codex reviews as normal. The Gemini arm's route for this ticket is the owner's to choose (§5 item 1).

## Review log

| Round | Gemini | Codex | Combined |
| --- | --- | --- | --- |
| 1 | MISSING (not run: the route waits for the owner) | REQUEST_CHANGES | REQUEST_CHANGES |
| 2 | MISSING (not run: the route waits for the owner) | REQUEST_CHANGES | REQUEST_CHANGES |
| 3 | APPROVE (`gemini-cli` fallback, owner-approved) | APPROVE_WITH_NOTES | APPROVE_WITH_NOTES |
