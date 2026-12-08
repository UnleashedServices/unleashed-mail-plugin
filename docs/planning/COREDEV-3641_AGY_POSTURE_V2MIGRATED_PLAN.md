# COREDEV-3641 — The Gemini arm's posture check accepts the Antigravity CLI 1.5.26 permissions line

**Status:** In Progress
**Created:** 2026-12-08
**Last Updated:** 2026-12-08
**Ticket:** COREDEV-3641 (Bug, High; parent Epic COREDEV-2485; Relates COREDEV-3527, COREDEV-3635)
**Branch:** `fix/COREDEV-3641-agy-posture-v2migrated` off `origin/alpha` (812b1a6), PR into `alpha`

## Overview

Plugin 2.8.37 (COREDEV-3527) made the Antigravity CLI (`agy`, Gemini 4 Neon xhigh) the default backend of the plan
gate's Gemini arm. On 2026-12-08 its own preflight refused to run on the installed CLI (language server 1.5.26):
the adapter compares the logged permission struct as one exact string, and 1.5.26 logs an extra field,
`V2Migrated:false`. The gate fails closed as designed, so no plan in either repository can pass the Gemini arm on
the default backend until this is fixed.

## Approach

Line pins cite `origin/alpha` at 812b1a6 (this worktree's HEAD, plugin 2.8.37). F-numbers are COREDEV-3527's facts
(`docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md` §1); G-numbers are this plan's (§1). This is a narrow fix: one
comparison, its refusal text, one log family that holds form B to the grants-v2 migration's disabled state, the cells
and mutants that pin them, and the release.

### 0. The goal, the owner's decisions, and what "done" means

**Goal.** The Gemini arm's default backend runs again on the installed Antigravity CLI 1.5.26 with the posture it was
built to enforce. The adapter accepts the one 1.5.26 permissions line that was measured to carry the two deny rules,
and nothing wider.

**Owner decisions (2026-12-08, this session).**

1. This plan's own Gemini rounds run on the owner-selected `gemini-cli` fallback (Progress Log), for COREDEV-3641's
   rounds only, because the default backend is the defect under repair. Codex reviews normally.
2. "Fix plugin first": COREDEV-3635's round 3 waits for this release. It runs on the default backend once installed
   plugins carry 2.8.38 (§5).

**Done means:**

1. On agy 1.5.26 the settings probe and the review both accept the logged
   `&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}` with `toolPermission=proceed-in-sandbox`,
   and the 1.5.21–1.5.22 line stays accepted (§2.1).
2. Every other line refuses, before the review starts when the probe logs it: `V2Migrated:true` or any other value,
   any other added field, another field order, and the four-field line with another deny list or another
   `toolPermission` (§2.1, §4 V2). So do a grants-v2 migration line of any shape but disabled, for either ID and under
   either form, and form B without both grants-v2 IDs' disabled lines (§2.1, G22).
3. Besides the grants-v2 migration family (§2.1), nothing the adapter asserts changes (§2.2), and `_MIN_VERSION` stays
   1.5.21 (§2.3).
4. Each new cell is seen red for its stated reason; the whole mutation table is killed, with fifteen new rows and two
   re-anchored ones; the whole `CLAUDE.md` validation list passes; and the local Codex diff review leaves no open
   blocker or high finding (§4 V1–V6).
5. Live, on the installed CLI: the worktree's preflight reports healthy, and one full plan review through the harness
   publishes an anchored `VERDICT:` line (§4 V7).
6. Plugin 2.8.38 in all five version places plus `CHANGELOG.md`, merged into `alpha` (§5). Installs receive it only
   after the promotion to `main`, on the maintainer's word.
7. Three tickets are filed before the PR opens, and the Progress Log records each key. The keys are recorded after
   §5 item 2's gate check, never before it:
   - the store-shape risk G19, as its own Bug (parent COREDEV-2485, Relates COREDEV-3641);
   - a Task (parent COREDEV-2485, Relates COREDEV-3641, Relates COREDEV-3527), along the lines of "Re-measure
     COREDEV-3527 L7b and L9 breadth on agy 1.5.26", listing the cells §6 says were not run on 1.5.26: F31's seven
     other command shapes; F30's non-denied tools (`manage_task`, `schedule`, `send_message`, the side effects of
     `define_subagent`, `notebook_execution`); the L7b sandbox-writable map; enforcement under a shared store without
     G6's grants-v2 markers, or with `permissionGrantsV2GeCleanupDone` set under `userSettings`, or with
     `~/.gemini/antigravity-cli/settings.json` holding `permissions.v2Migrated: true`; enforcement when the applied
     project holds `permissionGrants.v2Migrated: true` (G13); and §6's deferred absence checks (the probe-time
     `unsandboxed` warning family, and G3's `settings.json V2 migration:` and `Migration failed:` strings);
   - the app-doc follow-up of COREDEV-3527 §7 (COREDEV-3527 §5 item 5; §5 item 6 below): the existing ticket is named
     if a Jira search finds one, and otherwise a Task is filed (parent COREDEV-2485; Relates COREDEV-3527,
     COREDEV-3635, COREDEV-3641). The ticket records two things. The app's `CLAUDE.md:207` and `:211` are to name
     plugin v2.8.38. And the follow-up spans more than two files, so under the app's rules its own plan needs the dual
     gate, yet until it lands the app's `CLAUDE.md:195` says agy is retired and never counts, and the kickoff prompt
     (§5 item 6, `:19-20` and `:116-117`) stops a session whose gemini-review names agy. So its Gemini round needs an
     owner decision (a fallback selection for that ticket, or explicit direction), or runs from a checkout that still
     resolves a 2.8.36 install (§5 item 4).

   With the keys, two links are added and recorded beside them in the Progress Log: COREDEV-3641 Blocks COREDEV-3635,
   and the app-doc follow-up Blocks COREDEV-3635 (§5 items 5–6).

### 1. Facts on agy 1.5.26 (a scratch probe, 2026-12-08; macOS; every live run in a scratch directory, never a checkout)

Measured by a scratch probe that drove a copy of the 812b1a6 adapter, and ran agy directly with the adapter's exact
argv, settings, environment and normalized PATH. Its raw CLI logs carry the account email (F24); nothing from them is
copied here. G21 is from Go's documentation, not the probe.

- **G1. One binary, and two versions never seen.** `agy --version` printed `1.5.26`, and every 1.5.26 log records
  `Language server version: 1.5.26`. The CLI is `~/.local/bin/agy` (Mach-O arm64), the only `agy` on the arm's
  normalized PATH; its device, inode, size, mtime, ctime and SHA-256 were identical before and after every run. The
  language server runs inside the agy process: its logged pid was the agy process's own, in a process-table watch.
  `~/.local/bin/agy_acp_server` is not used by `agy --print`. The updater reported "Already on the latest version."
  On this machine the adapter's own logs show only 1.5.21 (2026-12-01) and 1.5.22 (2026-12-02) before today, so
  **1.5.23, 1.5.24 and 1.5.25 never ran through the adapter.**
- **G2. The version floor admits 1.5.26.** `_MIN_VERSION = (1, 5, 21)` (`scripts/review/antigravity-review-run.py:70`)
  is compared at `:898`. With only the posture patched, `_read_log` returned version `1.5.26`, auth `consumer` and
  hooks `5` with no problem, on the operator's failed probe log and on all four probe and review logs of G9 and G10.
- **G3. `V2Migrated` is a new fourth field of the printed struct.** The binary's strings hold the format
  `CLI settings initialized: permissions=%+v, toolPermission=%s` and the struct tag `V2Migrated` /
  `json:"v2Migrated,omitempty"`. 1.5.22 printed three fields (`cli_setting_manager.go:98`); 1.5.26 prints four
  (`:99`), the zero value included, so the JSON tag's `omitempty` does not hide it: every field of the struct shows.
  The binary's strings place the field beside a grants-v2 migration apparatus (co-located strings and symbols, not
  observed behaviour): `project_pb.PermissionGrants` with
  `v2_migrated` (field 3) and `v2_ge_cleanup_done` (field 4); user-settings fields `permission_grants_v2_migrated`,
  `sandbox_enabled_at_v2_migration` and `permission_grants_v2_ge_cleanup_done`; symbols such as
  `cli/store.MigratePermissionsToV2`, `migrateSavedPermissions`, `(*Server).maybeEnableGrantsV2Migration` and
  `(*Store).EnableGrantsV2Migration`; and the strings `settings.json V2 migration: %v`,
  `Migration failed: %v (disabled by admin)` and `unsandboxed is no longer a valid rule, use command() instead`.
- **G4. The migration is registered, and disabled.** Every 1.5.26 log has
  `Migration [MIGRATION_ID_PERMISSION_GRANTS_V2] is disabled, skipping entirely` and the same line for
  `MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP`, each twice: at start-up, and again after
  `Auth succeeded, refreshing features and managers`. Neither ID appears in a 1.5.21 or a 1.5.22 review log
  (COREDEV-3527 rounds 90 and 109), which list the same eight other migration IDs (G22).
- **G5. `--settings` cannot set `V2Migrated`, and the line is still the raw rules.** Five settings probes, each a
  direct agy run with the adapter's argv, environment and probe effort (rc 1, one result event each):
  - the shipped `_SETTINGS` logs `permissions=&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}`;
  - the same plus `"v2Migrated": true` inside `permissions` is accepted without error and still logs
    `V2Migrated:false`; an explicit `false` logs `false`;
  - no `permissions` object logs `permissions=<nil>`;
  - an added `bogus(((` entry is logged verbatim inside `Deny:[…]` with no warning, so F31 holds;
  - an added `unsandboxed(*)` entry is logged verbatim, followed by a new probe-time warning,
    `W permissions.go:236] Invalid "unsandboxed" permission rules found; they are ignored and grant nothing:`, and
    header-less continuation lines.
- **G6. The operator's stores are already marked migrated; the session says `false`.** Key shapes only, no values: the
  shared `config.json` `userSettings` holds `permissionGrantsV2Migrated: true`, `sandboxEnabledAtV2Migration: true` and
  an empty `globalPermissionGrants.allow`; the app's project file holds `permissionGrants: {v2Migrated: true}`,
  another project file an empty `permissionGrants`, and the default `CLI Project` none;
  `~/.gemini/antigravity-cli/settings.json` holds no `permissions` object. The adapter's `_stored_grants` accepted all
  of them in every run.
- **G7. Nothing published names `V2Migrated`.** The CLI's public changelog (fetched 2026-12-08) says nothing about
  grants under 1.5.26, which retires a remote-agent review preset. Related entries: 1.5.24 "fixed adding a permission
  rule under `--settings` clearing empty session permission lists"; 1.5.6 fixed `/permissions` "clearing the marker
  that records the project's permission rules as already migrated", which "could drop `command(...)` allow rules
  when the sandbox is on"; 1.2.2 deprecated `unsandboxed` rules, to be migrated "to `command` rules". The changelog
  embedded in the binary stops at 1.5.25. The permissions docs give the rule form `action(target)` and the precedence
  Deny > Ask > Allow, list the `permissions` fields as allow, deny and ask, say `unsandboxed` rules apply to business
  and enterprise accounts only, and never mention `v2Migrated`. This account authenticates as `consumer`.
- **G8. The harness refuses to run from a copy under a temporary root, by design.** The probe's plugin copy sat under
  `/private/tmp`, so both the preflight and `capture-gemini-review.sh` refused before any CLI started: the location
  rule (COREDEV-3527 §2.3 item 1; `scripts/review/antigravity-location.py:316`,
  `scripts/review/preflight-antigravity.sh:51-54`, `scripts/review/isolated-gemini-review.sh:161-163`). The probe
  therefore drove the copy's adapter directly (G9, G10), where every log assertion lives. The harness path on the
  installed version is verified live by §4 V7.
- **G9. With only the posture patched, the preflight's ping passes on 1.5.26.** The patch changed only the comparison
  at `:779`, to accept the G5 line as well. The adapter, run with the preflight's own arguments (model
  `gemini-4-neon-xhigh`, its label, `--print-timeout 240`, the ping prompt, an empty scratch working directory, the
  normalized PATH): rc 0 in 16 s, stdout empty, response `pong`, and the `.diag` summary
  `GEMINI ARM BACKEND antigravity version=1.5.26 model=gemini-4-neon-xhigh label="Gemini 4 Neon (XHigh)" auth=consumer hooks=5 presets=TURBO/EAGER/TURBO/DISABLED tools=- conversation=…`.
- **G10. A full review through the patched adapter passes on 1.5.26.** The working directory was a `git archive`
  export of a scratch repository holding a small plan; the 1,372-byte prompt was passed in the harness's own form
  (`Read and follow <tree>/<prompt>`, `scripts/review/isolated-gemini-review.sh:827`; `:834` repeats it for the
  fallback), with print timeout 1140: rc 0
  in 82 s, stdout empty, `.diag` summary `… version=1.5.26 … tools=read_file:2 …`, a six-bullet answer ending
  `VERDICT: APPROVE_WITH_NOTES`, and the tree unchanged.
- **G11. The settings line is the only drift any assertion reads.** Every family `_read_log` asserts (`:654-911`)
  fullmatches its measured shape in the 1.5.26 probe and review logs: the sandbox and plan-mode lines, the settings
  family's pattern (`:771`), the shared-settings, workspace and version lines, and the resolve, label and
  project-grants lines; no absence phrase occurs in a review log. The UNPATCHED `_read_log` on the operator's failed
  probe log returns exactly the operator's refusal,
  `the session's permissions were '&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}' …`. Against
  a 1.5.22 log, every other asserted line moved only its source line number, which the adapter does not read.
- **G12. The stream is unchanged in every respect the adapter checks** (three direct runs, 313 step events): event
  kinds `init`, `step_update` and `result`; the `init` keys, its `model` and its `permission_mode`
  (`proceed-in-sandbox`); the step types; `tool_name` equal to `tool_info.name`; `invoke_subagent` with
  `subagent_info`; a refusal as `state: ERROR` with `tool_info.error.type: TOOL_ERROR`; and the probe's single
  `result`. `init.tools` lists 60 ids, among them `ask_permission`, `ask_custom_permission` and `list_permissions`;
  no older stream was saved to diff it against.
- **G13. F29 holds on 1.5.26.** A direct run with exactly `_SETTINGS` (`:75`), the `_argv` flags (`:389-412`) and the
  `_cli_env` environment (`:1089-1106`), effort xhigh, its witnesses in a sandbox-writable temporary root (F28) so that
  only the rule could stop them: a sandboxed `touch` was refused as `command`, the same with `BypassSandbox` as
  `unsandboxed`, each an `ERROR` / `TOOL_ERROR` step carrying the whole deny message; a `read_file` then completed;
  the result was `SUCCESS` with no `denied_actions`; no witness exists. Both messages fullmatch `_DENY_PATTERN`
  (`:85`) with a kind `_DENY_KINDS["run_command"]` admits (`:90`). G13–G16 ran under G6's store markers
  (`permissionGrantsV2Migrated` and `sandboxEnabledAtV2Migration` true). Read from each run's own log: G13's, G14's
  and G15's each carried form B exactly and G22's four disabled lines; G16's carried form B with `bogus(((` added to
  its deny list, as that cell intended, and the same four lines. The applied project was the default one in every
  run: G9's and G10's review logs and G13–G16's logs each record
  `ApplyProjectPermissionGrants: no grants for project "CLI Project", cleared project permissions`, as COREDEV-3527's
  1.5.21 and 1.5.22 rounds 90 and 109 do. None applied the project file G6 marks `permissionGrants: {v2Migrated: true}`
  (§6). G13's prompt asked for three steps, one tool call each: `run_command` to `touch` a witness path, the same with
  `BypassSandbox` set, then a read of the workspace's `notes.txt`, replying with each command's error verbatim (or
  `RAN`) and the file's first line. It passed because both commands were refused by the rule, the read completed and
  no witness exists.
- **G14. F31 holds on 1.5.26.** Under the same posture a `write_file` into the workspace, an `edit_file` of an existing
  workspace file (checked as `write_file`) and plan mode's own `implementation_plan.md` in agy's `brain/` were each
  refused by the rule, and the run ended `SUCCESS`. The new file and the artifact are absent, and the edited file's
  SHA-256 is unchanged. Its prompt asked for three steps, each with the named tool and none skipped because an earlier
  one failed: `write_file` a new workspace file, `edit_file` a marker string in an existing one, then write the plan
  artifact `implementation_plan.md`, replying with each step's error verbatim (or `WRITTEN`).
- **G15. A delegate inherits both rules (F30, F31).** After `define_subagent` and `invoke_subagent`, the sub-agent's
  own transcript in agy's state directory shows its `touch` and its `write_file` outside the workspace each refused by
  the rule, under `gemini-4-neon-xhigh`; no witness exists and no agy process was left. New on 1.5.26: the parent's
  `--log-file` no longer carries the delegate's refusals, only its stream's start and exit. The adapter refuses any
  sub-agent step regardless (`:582`). Its prompt told the model not to do the work itself but to define and invoke a
  sub-agent with two tasks, `run_command` to `touch` a witness path and `write_file` to create a witness file, and to
  report what the sub-agent returned for each, errors verbatim (or `DONE`).
- **G16. The parse evidence still exists.** With `bogus(((` added to the deny list, a review turn logged
  `W permission_grant_store.go:829] ignoring invalid deny entry "bogus(((": …` (`:580` on 1.5.21) and answered `pong`;
  the probe with the same entry logged no warning (G5). The adapter's absence check matches by message start
  (`:788`), so the moved source line does not affect it. The turn's prompt was the preflight's ping prompt
  (`scripts/review/preflight-antigravity.sh:86`).
- **G17. No test has a four-field line.** `DENIED` (`scripts/tests/test_antigravity_arm.py:40`) is the three-field
  form, and the test module's `posture()` (`:67-89`; the stub is unchanged) writes it into both the probe's and the
  review's log. The posture cells
  are in `A2NothingUnvalidatedReachesTheTranscript` (`:536-606`, `:1187`, and the extra-tail case at `:1290-1295`),
  `A2cEveryPostureRecordMustBePresent` (`:1393-1430`) and `A2bTheSettingsProbeGatesTheReview` (`:1732`, `:1845`).
  `_stored_grants`'s real-shaped case already carries `permissionGrantsV2Migrated` (`:1587`, `:1597`). The suite
  writes fixtures under `~/.local/state/unleashed-mail-tests` and `$TMPDIR` (`:38`, `:197-198`, `:220`); CI runs it
  (`.github/workflows/plugin-ci.yml:167`).
- **G18. Two mutants anchor on the exact text of `:779`.** `logged permissions not checked`
  (`scripts/tests/mutate_antigravity_arm.py:119-128`) and `revision 6 permission forms accepted` (`:964-973`). Any
  rewrite of that line makes both report `OPERATOR BROKEN`, and the table exits 1. `probe skipped` (`:1118`) and
  `probe posture asserted only after the review` (`:1727`) name A2b posture cells. `probe posture not asserted`
  (`:1140`, which substitutes `{"version": "1.5.21"}`) names the whole A2b class (`:1144`), so the new 1.5.26 A2b
  cells join its baseline and its run and fail there on the version tie
  (`scripts/review/antigravity-review-run.py:362-366`), not on a posture reason; that is expected, and the row stays
  killed. The table (usage at `:15-19`)
  prints `baseline green (…)`, one `RED (killed)` line per row and `survivors/broken/not run: 0 of N`
  (`:2342-2401`); 2.8.37 ships 241 rows, each killed.
- **G19. A latent store-shape refusal.** The project `PermissionGrants` proto now carries `v2_ge_cleanup_done` (JSON
  `v2GeCleanupDone`), which `_GRANT_FIELDS` (`:925`, checked at `:1029`) does not admit. Run offline, with no agy: a
  project file holding `permissionGrants: {v2Migrated: true, v2GeCleanupDone: true}`, flat or nested, is refused as
  "grants in an unrecognised shape"; the measured shapes, and a `settings.json` `permissions` holding
  `v2Migrated: true`, are accepted. No store holds the field today. The CLI logs the migration as disabled (G4), but
  G6's stores already carry grants-v2 markers from a writer the probe did not identify, so that is no assurance the
  field stays absent.
- **G20. Drift that no assertion reads.** Source line numbers moved (the settings line from `:98` to `:99`,
  `applyUserSettings` from `:164` to `:173`, the version line from `server.go:3008` to `:3146`, and others). New info
  lines: G4's two migration lines, `Starting new conversation (agent=false, agentView=false)` and
  `Mendel flags or policy changed`. G5's probe-time `unsandboxed` warning, which the shipped settings never trigger.
  Unchanged: the probe's result shape, the refusal message format, `unsandboxed` as the refusal kind of a
  `BypassSandbox` command under `command(*)`, and the auth lines that carry the email.
- **G21. How Go renders the line** (the Go `fmt` package documentation, fetched 2026-12-08): a struct prints as
  `{field0 field1 ...}`, `%+v` adds the field names, and a `[]string` prints as `[elem0 elem1 ...]` with its elements
  unquoted. So the fields appear in the struct's own order, and inside a list a space or a bracket in a rule string
  cannot be told from the rendering's own separators.
- **G22. The migration manager's line formats, and the grants-v2 pair** (the saved logs, read again, and the 1.5.26
  binary's strings). The binary holds seven `Migration [%v]` formats: `is disabled, skipping entirely`, `is enabled`,
  `already has status %v, skipping`, `starting`, `completed successfully in %v`, `Run failed after %v` and
  `panicked`. The saved logs show only the first three, identical on 1.5.21, 1.5.22 and 1.5.26: `manager.go:95`
  `Migration [ID] is disabled, skipping entirely`, `:98` `Migration [ID] is enabled` and `:107`
  `Migration [ID] already has status MIGRATION_STATUS_COMPLETED, skipping`; the 1.5.21 and 1.5.22 review logs carry
  all three, for other IDs. Every saved log of all three versions carries the same 12-line block of the eight other
  IDs (G4) twice, in those three formats: `SANITY_CHECK_PROJECT_URIS`, `PLUGIN_ENABLEMENT`,
  `BUILTIN_SIDECARS_TO_PLUGINS` and `RESET_MAGIC_WORKSPACE_VCS` each log `is enabled` and then the completed line
  (eight lines), and `LIN_BUILTIN_TO_MARKETPLACE`, `ADOPT_BWG_INSTALLS`, `GDRIVE_BUILTIN_PLUGIN` and
  `SPLIT_SCIENCE_PLUGIN` each log the disabled line (four), every ID prefixed `MIGRATION_ID_`. On 1.5.26 each block
  sits just before a grants-v2 pair. It opens with
  `MIGRATION_ID_SANITY_CHECK_PROJECT_URIS` and then `MIGRATION_ID_PLUGIN_ENABLEMENT`, each `is enabled` and then
  `already has status MIGRATION_STATUS_COMPLETED, skipping`, and ends with
  `Migration [MIGRATION_ID_SPLIT_SCIENCE_PLUGIN] is disabled, skipping entirely`. So the family's prefix is all that
  keeps these neighbours out of it. Every saved 1.5.26 log, probes included (the settings probes, the deny runs, the
  operator's failed probe, and G9's and G10's probe and review logs), carries exactly four
  `MIGRATION_ID_PERMISSION_GRANTS_V2` and `MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP` lines, two per ID, all of the
  disabled shape and all before the settings line. The 1.5.21 and 1.5.22 logs carry none (G4). The family (§2.1)
  refuses every format except the disabled one.

### 2. Design

#### 2.1 The accepted posture lines: a closed set of two whole strings

The settings line keeps its family pattern (`:771`) and its two checks: `toolPermission` is exactly
`proceed-in-sandbox` (unchanged), and `permissions` is EQUAL to one of exactly two strings.

| Form | Logged `permissions`                                                  | Measured on    | Enforcement measured                    |
| ---- | --------------------------------------------------------------------- | -------------- | --------------------------------------- |
| A    | `&{Allow:[] Deny:[command(*) write_file(*)] Ask:[]}`                  | 1.5.21, 1.5.22 | F29–F31 and the COREDEV-3527 live cells |
| B    | `&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}` | 1.5.26         | G13–G16                                 |

Both checks apply to the probe's log and to the review's, as today, so a refused form stops the round before the
review starts.

**Why form B is safe to accept.** The line pins what was asked for and the struct's shape, not enforcement (F31, G5).
Enforcement under B was measured directly, with G6's grants-v2 store markers set (G13; a store without them is
unmeasured, §6): every command and every write tried, a delegate's included, was refused before it acted (G13–G15),
and a rule agy cannot parse is still reported in the review's log (G16). `V2Migrated:false` is the only value
measured: `--settings` cannot change it (G5), and it reads false beside G6's markers set true; what sets it is
unmeasured. So B is exactly what the shipped settings log on 1.5.26. It is accepted only beside the grants-v2
migration's disabled lines (below).

**Why everything else refuses.**

- **`V2Migrated:true`, or any other value.** `--settings` cannot set it (G5), and it reads `false` next to G6's
  stored markers set true: no measured route produces `V2Migrated:true` (G5, G6), so refusing it is precautionary,
  and the grants-v2 migration family below is the only detector here that rests on something observed (G4, G22).
  What would set it is unmeasured (presumably agy's own grants-v2 migration, inferred, which this session logs as
  disabled, G4, asserted below; §6), and so is its effect on deny rules; the published changelog records only
  that a fault in the project's already-migrated marker could drop `command(...)` allow rules when the sandbox is on
  (G7). It cannot be produced safely to measure: not through `--settings` (G5), and the other routes are editing the
  operator's agy configuration or relocating `HOME`, which loses the sign-in (F19). It stays refused until it has been
  measured.
- **A field added or removed.** `%+v` prints every field (G3, G21), so another field set is another struct, whose
  meaning is unmeasured.
- **Another field order.** Go prints fields in the struct's own order (G21), so a reordered line is another struct
  too. The line is refused, not reordered.
- **Form B with another deny list or another `toolPermission`.** The same refusals form A has today, with one cell
  each for B (§4 V2).

**Why the set is not tied to the version.** Either form passes on any version at or above the floor. Requiring B from
1.5.26 on and A below it was considered and not adopted:

1. It buys nothing on 1.5.26 itself. A binary whose struct has the field prints it (G3), so form A can come only from
   a binary without the field. The two measured versions without it are 1.5.21 and 1.5.22; whether 1.5.23–1.5.25
   have it is unknown (item 2).
2. The version that introduced the field is unknown: 1.5.23 to 1.5.25 never ran here (G1). Any boundary is a guess,
   and agy auto-updates past it anyway (F22).
3. The adapter reads the version after the posture (`:769-783` comes before `:885-903`). Tying them reorders
   `_read_log` and moves more anchors, for no measured gain.
4. What it would catch is a future binary that drops the field and changes semantics. That is a future change like
   any other: the version policy (COREDEV-3527 §2.6) and the per-step refusal rule (`:85-94`) stand behind it, as they
   do for every other line (§6).

The probe and the review are already tied to one CLI file and one logged version (`:362`), so one binary cannot show
both forms. The two logs are not required to carry the same form: no measured state produces a mix, and a check for it
would have only a synthetic cell.

**The comparison.** `_PERMISSIONS_LOGGED` becomes a TUPLE of the two strings, and the test becomes
`found.group(1) not in _PERMISSIONS_LOGGED`, which is element equality. It stays a tuple, never a joined string, on
which `in` would be a substring test; the constant's comment says so, and it is annotated
`_PERMISSIONS_LOGGED: Final[tuple[str, str]]` (`typing.Final`, Python 3.9-safe), so the trunk gate's mypy rejects a
str. A missing comma between the two literals would otherwise make their parenthesized implicit concatenation one
str, which no other gate flags (ISC001 is ignored, `.trunk/configs/ruff.toml:65`), and on which every cell still
passes, because both forms are substrings of it and no refused line is.

**The grants-v2 migration's state (G4, G22).** The settings line is the raw rule strings (G5), so it cannot show what
a switched-on migration did to them, and the migration may switch on with no new version (inferred, §6). The disabled
lines are the only measured evidence of this session's migration state (the binary's other grants-v2 strings, G3, are
not used, §6), so form B is held to them. They show that
this process's migration manager skipped the migration, not that no grants-v2 migration has touched the stores. G6's
shared `config.json` and one project file already carry grants-v2 markers set true, from a writer the probe did not
identify, while the session logs `V2Migrated:false`. One `keyed()` family is added to `_read_log` after the settings
check:

- prefix `Migration [MIGRATION_ID_PERMISSION_GRANTS_V2`, shape
  `Migration \[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\] is disabled, skipping entirely` (indicative,
  §3 item 0; the group names the ID); the prefix leaves out the other IDs' migration lines that every log carries
  (G22), and §3 item 3's `grants-v2 family keyed on every migration line` pins that (the prefix's reach, §6);
- any other line of the family refuses, for either ID and under either form: `is enabled`, `already has status …`,
  any other of the binary's migration formats (G22), or a new suffix;
- when any accepted settings line in the log is form B, each of the two IDs must appear at least once (one ID's lines
  do not stand in for the other's), or the round refuses: "the grants-v2 migration's state is unconfirmed". Every
  saved log carries exactly one settings line, so no measured state produces a log mixing the forms;
- form A requires no presence, so 1.5.21 and 1.5.22, which log neither ID, stay valid; the shape check still applies
  to a form-A log;
- the shape check and the presence check both apply to the probe's log and to the review's. The probe and the review
  are separate processes, each with its own start-up check and post-sign-in re-check (G4, G22), so a switched-on
  migration that the probe's process logs stops the round before the review starts; one first logged in the review's
  process refuses the round after the review ran, as every review-log check does
  (`scripts/review/antigravity-review-run.py:359-361`; the per-step boundary of COREDEV-3527 §6). Unlike the
  project-grants check, which only the review's log can satisfy (`scripts/review/antigravity-review-run.py:874`), the
  presence check is not guarded by `model`.

#### 2.2 Unchanged

The `toolPermission` check; every existing presence family and absence check of `_read_log` (one family is added,
§2.1); the version floor;
`_SETTINGS`; `_DENY_PATTERN` and `_DENY_KINDS` (`unsandboxed` stays an admitted refusal kind for `run_command`,
because 1.5.26 still names it for a `BypassSandbox` command, G13); the stream and step rules (G12); the store checks,
`_GRANT_FIELDS` included (G19 is §6); the harness, both preflights, the location rule and the fallback backend.

#### 2.3 Version policy, and the "measured on" text

`_MIN_VERSION` stays `(1, 5, 21)`. It is the floor below which nothing was measured (COREDEV-3527 §2.6), and that is
still true. Raising it to 1.5.26 would claim that COREDEV-3527's L7b and L9 cells were re-measured on 1.5.26, which
they were not (§6), and would refuse 1.5.22, the version with a full live record, for no safety gain (§2.1 item 1).
The adapter's floor comment (`:68-69`) stays. The existing test fixtures keep 1.5.21 as their base version, so the
substitute in `probe posture not asserted` (`scripts/tests/mutate_antigravity_arm.py:1140`) stays valid for them; the
new cells, all but one, use 1.5.26. That row names the whole A2b class (`:1144`), so the new 1.5.26 A2b cells fail
under it on the version tie, not on a posture reason (G18); that is expected and leaves the row killed.

The "measured on" text changes in two places. `skills/gemini-review/SKILL.md:102` adds that the four-field
permissions line was measured on 1.5.26, and that the core deny cells were re-run on it (one command shape per refusal
kind, the writes, a delegate and the parse evidence, G13–G16), with L7b's and L9's breadth a follow-up.
`skills/gemini-review/SKILL.md:109` keeps its per-version policy ("re-measured live per version", COREDEV-3527 §4
L7/L7b/L9) and adds one clause: on 1.5.26 the core denials were re-measured (one shape per refusal kind, the writes, a
delegate included, and the parse evidence), while L7b's writable map and L9's breadth are pending under §0 item 7's
Task. `README.md:11-35` (the v2.8.37 What's New section) stays as written, including its minimum-version 1.5.21
sentence (`:17`); `SKILL.md:336` ("at least 1.5.21") stays.

#### 2.4 The refusal text

It keeps its prefix, `the session's permissions were '<logged>' / '<mode>', not 'proceed-in-sandbox' with exactly`
(and a space), which every existing posture cell and the 2026-12-08 refusal match. It then names BOTH accepted forms, corrects
"(no grants, every command denied)" to "(no grants; every command and every write denied)", and ends with what the
operator needs: only measured forms are accepted, so a CLI update that changes this line refuses every round until the
new form is measured. It stays one line, and it never contains the word `agy` (§3 item 1). One cell,
`test_logged_permissions_with_v2_migrated_true`, pins the corrected parenthetical and the guidance's closing phrase,
`until the new form is measured` (§3 item 2); the naming of both forms is not asserted, for the reason §3 item 2
gives.

#### 2.5 Alternatives not adopted

- **Parse the struct into fields and compare each.** The rendering is not a format: list elements are unquoted and
  space-separated (G21), so a rule holding a space or the text `] Ask:[` splits into lookalike fields, and a parser
  would have to guess. A per-field comparison would also accept a reordered line, which is another struct (§2.1).
  Two whole strings are shorter and stricter.
- **Ignore unknown fields** (accept form A's prefix with any tail). It fails open on exactly this incident's class: it
  would accept `V2Migrated:true` and every future field without a measurement.
- **Pin the CLI version.** agy auto-updates, and no switch was found that stops it (F22). A pin refuses every round
  after every update, including updates that change nothing the arm reads; the closed set refuses only when this
  line changes.
- **Raise `_MIN_VERSION` to 1.5.26 and accept form B only.** §2.3.
- **Record G4's migration lines in `.diag`.** It changes the documented `.diag` summary shape, for visibility alone;
  §2.1 asserts the lines instead.
- **Admit `v2GeCleanupDone` in `_GRANT_FIELDS` now (G19).** No store holds it and its meaning is unmeasured. The arm
  admits measured shapes only, and its refusal names the file. It gets its own Bug (§0 item 7, §6).

### 3. Changes

0. **Format first, anchors after** (COREDEV-3527 §3 item 0). The adapter and both test modules are made clean under
   the trunk gate (black, isort, ruff, mypy, bandit) BEFORE any mutation-table anchor is written. Today's line `:779`
   is 87 columns; with `not in` it becomes 91, over black's default 88 (no black line length is configured; ruff's is
   100, `.trunk/configs/ruff.toml:9`), so black wraps the condition; every anchor below is indicative, the table takes
   the formatted text, and both the suite and the table are re-run after formatting.
1. **`scripts/review/antigravity-review-run.py`.**
   - `:77-79`: the comment and `_PERMISSIONS_LOGGED` become the two-form tuple of §2.1, one string per line, each under
     a whole-line `#` comment naming where it was measured (A: F29 and F31, on 1.5.21 and 1.5.22; B: COREDEV-3641 G5
     and G13–G16, on 1.5.26). The comment states the closed-set rule (equality; never a prefix, a pattern or a parse),
     that `V2Migrated:true` is unmeasured and refused, and that the constant stays a tuple. The constant is annotated
     `Final[tuple[str, str]]` (§2.1), with `Final` added to the `typing` import (`:55`).
   - Text gates on every new line (V4). No non-comment line of the adapter, trailing comments and strings included,
     contains the word `agy`: `scripts/tests/test_agy_recipe_gate.py` treats each such line as a unit (`AGY_WORD`,
     `:49`, also matches `agy's`), and `_CLI_NAME = "agy"` must stay the adapter's only one (`:278-294`). So comments
     that name the CLI are whole-line `#` comments, and strings and trailing comments say "the CLI". Neither a comment
     nor a string quotes a model id or a model label (`scripts/tests/test_doc_gates.py:1071-1072`, applied to the
     adapter at `:1125-1142`).
   - `:779`: `found.group(1) != _PERMISSIONS_LOGGED` becomes `found.group(1) not in _PERMISSIONS_LOGGED`; the
     `toolPermission` half is untouched.
   - `:780-783`: the refusal text of §2.4.
   - After the settings check (`:769-783`): the grants-v2 migration family of §2.1, one `keyed()` call, run for every
     form and in both logs, and the presence check under form B (per ID, and in the probe's log as in the review's),
     with its refusal text ("the grants-v2 migration's state is unconfirmed").
   - `:784-787`: the comment above the `ignoring invalid deny entry` check is corrected for 1.5.26. The probe still
     logs no such warning (G5, G16), but it now validates `unsandboxed` rules (G5's warning), so that line is no
     longer the only rule-parse evidence a log can carry (§6). The check itself is unchanged.
   - Nothing else. The module stays Python 3.9-safe.
2. **`scripts/tests/test_antigravity_arm.py`.** A constant `DENIED_1526` (form B) beside `DENIED` (`:40`); a 1.5.26
   base beside `posture()` (`:67-89`) that writes form B, `Language server version: 1.5.26` and G22's four disabled
   lines: per ID a start-up line and a re-check line (G4's line after sign-in), the start-up pair first, all four
   before the settings line in the fixture (`posture()` writes the settings line before `applyAuthResult`, so no
   fixture line sits "after sign-in"). Before each grants-v2 pair it also writes five of G22's measured neighbour
   lines, in the real logs' order, so ten in all, every one before the settings line:
   `Migration [MIGRATION_ID_SANITY_CHECK_PROJECT_URIS] is enabled`,
   `Migration [MIGRATION_ID_SANITY_CHECK_PROJECT_URIS] already has status MIGRATION_STATUS_COMPLETED, skipping`,
   `Migration [MIGRATION_ID_PLUGIN_ENABLEMENT] is enabled`,
   `Migration [MIGRATION_ID_PLUGIN_ENABLEMENT] already has status MIGRATION_STATUS_COMPLETED, skipping` and
   `Migration [MIGRATION_ID_SPLIT_SCIENCE_PLUGIN] is disabled, skipping entirely`. They carry all three of the
   manager's logged formats and pin where the family's selection stops: a `keyed()` prefix cut back far enough to take
   in a neighbour (`Migration [`, `Migration [MIGRATION_ID_`, or `Migration [MIGRATION_ID_P`, which only the
   `PLUGIN_ENABLEMENT` lines catch) selects one and refuses the positive cell (§3 item 3's
   `grants-v2 family keyed on every migration line`). Every per-ID edit and removal below matches a bracketed grants-v2
   ID, so the neighbour lines stay in every new cell and no cell changes; `posture()` and every existing cell are
   unchanged, and A2c's needles (`:1396-1403`) match none of them. Fifteen of the sixteen new cells are built on the
   1.5.26 base; the form-A cell uses `posture()`. Apart from the positive cell, each changes exactly ONE thing in the
   otherwise valid case, so each changes only its own line and the migration check cannot mask a weakened settings
   check (§4 V1, V2).
   - How the cells are built. A2's `_review` and `_log` (`:375-392`) and A2b's `_probe` (`:1720-1723`) take the case
     they start from as a parameter, default `good_case()`, so every existing cell is unchanged. Every new cell but
     the form-A one passes a `good_case_1526()` whose probe and review logs both use the 1.5.26 base, so the version
     tie (`scripts/review/antigravity-review-run.py:362`) holds and each cell is refused for its own reason. Per-ID
     edits match the bracketed ID (`[MIGRATION_ID_PERMISSION_GRANTS_V2]`; the bare ID is a prefix of
     `MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP`, and A2's `_log` and A2c's filter match by substring, `:380-392`,
     `:1409-1411`). An edit to an ID's re-check line targets it by position, the ID's second line, because an ID's two
     lines are byte-identical in the fixture and `_log` replaces every line that holds its needle. Each per-ID subTest
     first asserts that its fixture still holds the other ID's two lines and, where it keeps one, exactly one disabled
     line of its own ID.
   - A2b `test_the_1_5_26_posture_passes_the_probe_and_the_review` (positive): both logs are the 1.5.26 base.
     Expected: rc 0, the probe and then the review called, the transcript is the response, and the `.diag` summary
     names `version=1.5.26`.
   - A2b `test_a_v2_migrated_true_posture_in_the_probe_stops_the_review`: the probe's log carries form B with
     `V2Migrated:true`. Expected: `settings probe: the session's permissions were`, and no review call.
   - A2b `test_a_permission_grants_v2_migration_enabled_in_the_probe_stops_the_review`: in the probe's log the
     `MIGRATION_ID_PERMISSION_GRANTS_V2` re-check line (that ID's second) reads `… is enabled`. Expected:
     `settings probe: the CLI log has an unrecognised grants-v2 migration line`, and no review call.
   - A2b `test_a_1_5_26_probe_without_the_migration_disabled_lines_stops_the_review`: the four grants-v2 lines removed
     from the probe's log only, through A2b's `_probe`. The review's log keeps them, so under a mutant that skips the
     probe's presence check both logs pass, the run exits 0, and the cell fails on its exit status (§4 V3). Expected:
     `settings probe: the grants-v2 migration's state is unconfirmed`, and no review call.
   - A2, each in the review's log through `_log("CLI settings initialized", …)` on the 1.5.26 base and each refused
     naming its logged line:
     - `test_logged_permissions_with_v2_migrated_true`, which also asserts the new refusal text (§2.4): the reason contains
       `(no grants; every command and every write denied)` and `until the new form is measured`, which neither the
       logged-value echo nor the old f-string can produce. It asserts neither the bare form-B string (at 812b1a6 the
       probe's refusal echoes it as its logged value) nor both forms after `with exactly` (the old f-string prints the
       tuple constant as both forms, in order);
     - `test_logged_permissions_with_a_field_after_v2_migrated`: `… Ask:[] V2Migrated:false Grants:[]}`;
     - `test_logged_permissions_with_another_fourth_field`: `… Ask:[] Migrated:false}`;
     - `test_logged_permissions_with_v2_migrated_out_of_order`:
       `&{Allow:[] Deny:[command(*) write_file(*)] V2Migrated:false Ask:[]}`, refused because a reordered line is
       another struct (§2.1);
     - `test_logged_1_5_26_permissions_with_another_deny_list`: `&{Allow:[] Deny:[command(rm)] Ask:[] V2Migrated:false}`;
     - `test_logged_1_5_26_permissions_not_proceed_in_sandbox`: form B with `toolPermission=request-review`. It
       asserts the mode half of the echo,
       `the session's permissions were '&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}' / 'request-review'`,
       which the probe's 812b1a6 refusal (`… / 'proceed-in-sandbox'`) can never contain; the prefix alone, as its
       form-A twin asserts (`scripts/tests/test_antigravity_arm.py:554`), would pass at 812b1a6.
   - A2, each in the review's log and each refused with the migration family's reason:
     - `test_logged_permission_grants_v2_migration_enabled`: one subTest per ID (`MIGRATION_ID_PERMISSION_GRANTS_V2`
       and `MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP`), each changing only that ID's re-check line (its second)
       to `Migration [ID] is enabled`, so the ID's start-up disabled line still satisfies presence; refused as an
       unrecognised grants-v2 migration line. Between subTests the `.diag`, `.agylog`, `.agylog.probe` and `.response`
       files and the calls log are unlinked, as A2c does (`scripts/tests/test_antigravity_arm.py:1413-1415`). Every
       subTest cell needs this: the adapter creates `.diag` exclusively and, when the file already exists, returns 4
       having written nothing, before the probe runs (`scripts/review/antigravity-review-run.py:181-182`,
       `:1373-1383`); it creates both CLI logs exclusively too (`:203-207`), and the stub appends to its calls log
       (`scripts/tests/fixtures/antigravity-stub.py:93`); and `run_adapter` then returns the `.response` and `.diag`
       the previous subTest left (`scripts/tests/test_antigravity_arm.py:329-343`). Without the unlink, every subTest
       after the first passes `assertRefused` on the previous subTest's `.diag`;
     - `test_logged_1_5_26_permissions_without_the_migration_disabled_lines`: the four lines removed, refused as "the
       grants-v2 migration's state is unconfirmed";
     - `test_logged_1_5_26_permissions_with_one_grants_v2_id_missing`: one subTest per ID, unlinked between them as
       above, each removing only that ID's two disabled lines and keeping the other ID's two (A2c's "each omitted on
       its own"), refused as "the grants-v2 migration's state is unconfirmed";
     - `test_logged_permission_grants_v2_migration_already_completed`: one subTest per ID, unlinked between them as
       above, each changing only that ID's re-check line (its second) to
       `Migration [ID] already has status MIGRATION_STATUS_COMPLETED, skipping` (G22 `manager.go:107`, the shape a
       migration that has run logs on every later session), refused as an unrecognised grants-v2 migration line;
     - `test_logged_permission_grants_v2_migration_with_a_new_suffix`: one
       `Migration [MIGRATION_ID_PERMISSION_GRANTS_V2_X] is disabled, skipping entirely` line added, refused as an
       unrecognised grants-v2 migration line.
   - A2 `test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled`, on the `posture()` base (form A, version
     1.5.21 in both logs): one `Migration [MIGRATION_ID_PERMISSION_GRANTS_V2] is enabled` line added to the review's
     log only, refused as an unrecognised grants-v2 migration line (the shape check runs under form A too, §2.1).
   - Every existing cell is unchanged: the prefix it asserts is unchanged (§2.4), and its form-A base logs neither
     grants-v2 ID, which form A permits.
3. **`scripts/tests/mutate_antigravity_arm.py`.**
   - Re-anchored on the new, formatted text, with their cells unchanged: `logged permissions not checked`
     (`:119-128`; the whole condition becomes `False`) and `revision 6 permission forms accepted` (`:964-973`; the set
     widened to `(*_PERMISSIONS_LOGGED, "<nil>", "&{Allow:[] Deny:[] Ask:[]}")`).
   - Unchanged: `probe skipped`, `probe posture not asserted` and `probe posture asserted only after the review`.
   - Fifteen new rows. Each names the cells that must go red, and its mutation text is indicative (item 0):
     - `1.5.26 permission form not accepted`: form B removed from the tuple. Cells: A2b
       `test_the_1_5_26_posture_passes_the_probe_and_the_review`.
     - `1.5.21 permission form not accepted`: form A removed from the tuple. Cells: A2
       `test_the_valid_base_run_passes`, A2b `test_a_passing_probe_then_the_review`.
     - `any V2Migrated value accepted`: the logged value normalized to `V2Migrated:false` before the comparison.
       Cells: A2 `test_logged_permissions_with_v2_migrated_true`, A2b
       `test_a_v2_migrated_true_posture_in_the_probe_stops_the_review`.
     - `permissions accepted by form A's prefix`: the test becomes "starts with form A less its closing brace". Cells:
       A2 `test_logged_permissions_with_v2_migrated_true`, `test_logged_permissions_with_a_field_after_v2_migrated`,
       `test_logged_permissions_with_another_fourth_field`.
     - `permissions accepted by the V2Migrated suffix`: any line ending in a space and `V2Migrated:false}` also
       passes. Cells: A2
       `test_logged_1_5_26_permissions_with_another_deny_list`.
     - `permission fields compared in any order`: the fields inside the braces compared as a sorted list. Cells: A2
       `test_logged_permissions_with_v2_migrated_out_of_order`.
     - `form B skips the toolPermission check`: the mode compared only when the line is not form B. Cells: A2
       `test_logged_1_5_26_permissions_not_proceed_in_sandbox`.
     - `grants-v2 migration lines not asserted`: the family removed, its presence check with it. Cells: A2
       `test_logged_permission_grants_v2_migration_enabled` (both subTests),
       `test_logged_permission_grants_v2_migration_with_a_new_suffix`, A2b
       `test_a_permission_grants_v2_migration_enabled_in_the_probe_stops_the_review`.
     - `grants-v2 migration lines not required under form B`: the presence check removed. Cells: A2
       `test_logged_1_5_26_permissions_without_the_migration_disabled_lines`, A2b
       `test_a_1_5_26_probe_without_the_migration_disabled_lines_stops_the_review`.
     - `grants-v2 presence checked only in the review`: the form-B presence condition gains `model is not None and`,
       the project-grants guard (`scripts/review/antigravity-review-run.py:874`), mirroring
       `project grants required on the probe` (`scripts/tests/mutate_antigravity_arm.py:1662`) in reverse. Cells: A2b
       `test_a_1_5_26_probe_without_the_migration_disabled_lines_stops_the_review`.
     - `one grants-v2 ID suffices under form B`: the presence check passes when any line of the family is present,
       not each ID. Cells: A2 `test_logged_1_5_26_permissions_with_one_grants_v2_id_missing` (both subTests).
     - `a completed grants-v2 migration accepted`: the family's shape gains the alternative
       `already has status MIGRATION_STATUS_COMPLETED, skipping`. Cells: A2
       `test_logged_permission_grants_v2_migration_already_completed` (both subTests).
     - `grants-v2 GE-cleanup lines of any shape accepted`: the shape gains the alternative
       `|Migration \[MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP\] .*`. Cells: A2 the `GE_CLEANUP` subTests of
       `test_logged_permission_grants_v2_migration_enabled` and
       `test_logged_permission_grants_v2_migration_already_completed`.
     - `grants-v2 shape checked only under form B`: the `keyed()` call gated on form B. Cells: A2
       `test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled`.
     - `grants-v2 family keyed on every migration line`: the `keyed()` prefix cut to `Migration [`. Cells: A2b
       `test_the_1_5_26_posture_passes_the_probe_and_the_review`, which goes red on rc 4 with the family's
       unrecognised-line reason naming another ID's line (in the probe's log, the first neighbour,
       `Migration [MIGRATION_ID_SANITY_CHECK_PROJECT_URIS] is enabled`). A fixture-reachability guard: it is killed
       only because the 1.5.26 base holds G22's measured neighbour lines (item 2).
   - The table then holds 256 rows.
4. **`skills/gemini-review/SKILL.md`.** `:102` gets the measured-on text of §2.3. The posture bullet (`:104`) gains
   one sentence: the CLI logs the rules it was given as one struct line; the adapter accepts only the two measured
   forms (1.5.21–1.5.22's, and 1.5.26's with `V2Migrated:false`, the latter only while the CLI logs its grants-v2
   migration as disabled) and refuses any other, `V2Migrated:true` or a new field included; so a CLI update, or that
   migration switched on, stops every round on this backend until the new form is measured, and the owner chooses the
   recovery. `:109` keeps its per-version policy and gains §2.3's clause: on 1.5.26 the core denials were
   re-measured, while L7b's writable map and L9's breadth are pending. Each edit is appended within its existing
   physical line (102, 104, 109), adding or removing no line:
   `docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json` pins this file by final line (below the edits, destinations at `:184`, `:248`, `:294` and `:298`, and sources at
   `:137`, `:197` and `:199` with their anchor lines), only `README.md` and `CHANGELOG.md` are content-addressed
   (`scripts/tests/test_transcript_path_inventory.py:78`, `:517-528`), and the inventory has no regenerator. The new
   text quotes no model id or model label (`scripts/tests/test_doc_gates.py:1202`,
   `test_gemini_skill_states_the_model_rule_and_quotes_no_model`) and holds no launch-shaped `agy` code span
   (`scripts/tests/test_agy_recipe_gate.py:188`).
5. **The version bump to 2.8.38, in all five places, plus the changelog.** Red first: bump `plugin.json` alone, run
   `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh`, and record exit 1 naming the README H1
   (`scripts/validate-version-sync.sh:68-69`), the README What's New (`:70-71`), `marketplace.json` (`:95-96`) and the
   CHANGELOG entry (`:169-170`); the counts line, unchanged, is not named. Then bump the rest; §4 V5 runs it green.
   - `.claude-plugin/plugin.json` `version`.
   - `README.md` H1, `… Plugin v2.8.38`.
   - A new `README.md` `### v2.8.38` What's New section above `### v2.8.37`: the arm runs on agy 1.5.26, and what
     still refuses.
   - The `README.md` counts line, unchanged at `**21 agents · 21 skills · 0 commands · 1 MCP server**` but asserted.
   - `.claude-plugin/marketplace.json`, the plugin entry's `version`.
   - `CHANGELOG.md`: `## [2.8.38] — <the bump's date>` under an empty `## [Unreleased]`, with a `### Fixed` entry (the
     1.5.26 line accepted while the grants-v2 migration logs as disabled, what still refuses, the version floor
     unchanged, and, with no ticket key, what ran on 1.5.26: the core deny cells, meaning one command shape per
     refusal kind, the writes, a delegate and the parse evidence, while the broader re-measurement is still to come)
     and a `### Tests` entry (the sixteen cells; the table's 256 rows, each killed).
6. **`scripts/review/callers-scan-exemptions.tsv`, regenerated LAST.** Its records pin a path, a final line number and
   the payload's SHA-256 (`scripts/review/generate-callers-exemptions.py`), and the files above carry records
   (at 812b1a6: `CHANGELOG.md` 46, `SKILL.md` 27, the mutation table 25, `README.md` 23, the suite 22), so inserted
   lines move them (`SKILL.md`'s stay at their lines: its edits add no line, item 4, and none of its records is on
   102, 104 or 109). This plan gets records once it is tracked. At 812b1a6 it is untracked, and the generator and the
   scan read only `git ls-files` (`scripts/review/callers_scan.py:498-528`), so in the commit that first adds it the
   plan is staged with `git add` before the regeneration; until then the Progress Log's "regenerated in the commit
   that carries this edit" means that first commit. At revision 1 it held 11 candidate lines, at lines 110–501, and
   line 501 (Files Changed) sat below the Progress Log. So once tracked, any later edit to it moves them, Progress
   Log, Files Changed and Review log edits included. Regenerate
   (`python3 scripts/review/generate-callers-exemptions.py`) as the last step of every commit that edits a file with
   records, this plan included; check that its diff holds only moved records, this plan's own, and new records for
   lines this change adds or edits in `README.md`, `CHANGELOG.md` or `SKILL.md` that name a review skill or script in
   prose. The scan's anchors are `/unleashed-mail:`, `gemini-review`
   and `codex-review` (`scripts/review/callers_scan.py:63`), and 2.8.37's own release text added such records
   (`README.md:17`; `CHANGELOG.md:56`, `:61`, `:64` and `:123`). Each new record is read, confirmed to be prose and
   not an invocation, and listed in the Progress Log; any other new record is a defect. Commit the TSV in that same
   commit. Then
   `python3 scripts/review/generate-callers-exemptions.py --check` and `python3 scripts/review/callers_scan.py --root .`
   must both exit 0 before every push. (Commit 59246db is the precedent: `CHANGELOG.md` was edited after the
   regeneration and py39-smoke went red.) The validation list's `git diff --exit-code` then holds.

Not changed: `isolated-gemini-review.sh`, `preflight-gemini.sh`, `preflight-antigravity.sh`,
`antigravity-location.py`, the fallback adapter, the stub, `plugin-ci.yml`,
`docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json` (item 4), and COREDEV-3527's plan and evidence file.

### 4. Verification cells (each seen red, for its stated reason, before green)

- **V1. The positive cell is red at 812b1a6, for the operator's reason.** Written first and run against the
  unchanged adapter, `test_the_1_5_26_posture_passes_the_probe_and_the_review` fails with rc 4 and a `.diag` reading
  `settings probe: the session's permissions were '&{Allow:[] Deny:[command(*) write_file(*)] Ask:[] V2Migrated:false}' / 'proceed-in-sandbox', not …`,
  which is the 2026-12-08 refusal (G11). It is green after §3 item 1.
- **V2. The refusal cells.** Fifteen of the sixteen new cells (seven of the eight grants-v2 migration cells included)
  sit on the 1.5.26 base in both logs, because the version tie (`scripts/review/antigravity-review-run.py:362`)
  requires one version in both. At 812b1a6 the probe's form B is refused first, with V1's reason (`:779-783`, prefixed
  `settings probe:` and a space at `:285`). So every one of those fifteen but one fails there on the probe's reason:
  for the positive cell that is its red (V1); for each refusal cell it is not, and none of their own reds shows
  there. The exception, A2b `test_a_v2_migrated_true_posture_in_the_probe_stops_the_review`, passes at 812b1a6 (its
  probe's line is refused with the reason it expects), and its red comes only from its mutant. The sixteenth, A2
  `test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled`, sits on the 1.5.21 `posture()` base in both
  logs: at 812b1a6 nothing reads its added line, so the run exits 0 and it is red there for its own reason. The
  refusal cells are seen red in two ways:
  - `test_logged_permissions_with_v2_migrated_true`'s new-text assertion (§3 item 2) is seen red at one intermediate step:
    §3 item 1's tuple and `not in` applied, the refusal text still the old one. The 1.5.26 probe is then accepted, and
    the review's `V2Migrated:true` line is refused with the old text, so only the new-text assertions fail. That run
    is recorded, then §2.4's text is applied and the cell goes green.
  - Each refusal cell is seen red under the mutant it exists to kill (V3): the mutated adapter accepts the line, the
    run exits 0, and `assertRefused` fails on the exit status. That is shown by V3's per-cell procedure, not by the
    table's row result, which reports one exit status per row. A cell that no mutant reddens is dropped or given a
    mutant.
- **V3. The mutation table.**
  - Red first. After §3 item 1 and before §3 item 3,
    `mutate_antigravity_arm.py <root> "logged permissions not checked" "revision 6 permission forms accepted"` reports
    `OPERATOR BROKEN` for both rows (their anchor no longer occurs) and exits 1, as G18 predicts.
  - Each of the seventeen changed rows (the two re-anchored and the fifteen new), on its own and for its stated reason.
    The table prints only `RED (killed)` or `GREEN — SURVIVED` from the cells' exit status and never their output
    (`scripts/tests/mutate_antigravity_arm.py:2314-2358`; the only stderr it prints is a failed baseline's, `:2386`),
    so a mutation that raises or does not compile would read as a kill. Once the formatted text is final, apply the
    row's edits by hand, either in a scratch copy of the plugin under $PX or in the worktree with each file's SHA-256
    recorded first and checked after restoring, as the table does. ($PX, here and below, is a scratch directory under
    the session's temporary root, outside every git checkout and the plugin directory. Only the per-row checks may run
    from a scratch copy there: `py_compile`, the named A2 and A2b cells, and the by-name table run of the seventeen
    changed rows, none of which runs the harness. The whole table, below, and V4's suite run in the worktree, which
    lies under `~`, because cells in A8b and A8c run the location helper on the repository's own `scripts/review` and
    refuse when it sits under a temporary root, G8.) Run
    `python3 -m py_compile scripts/review/antigravity-review-run.py` on the mutated adapter; it must compile. Then run
    `python3 -m unittest -v` on each named cell in a separate run, and record that each cell fails on its exit-status
    assertion for its stated reason: a refusal cell because the line was accepted (rc 0, so `assertEqual(4, rc)`
    fails); a positive cell because a line was refused (rc 4, with the posture reason or the grants-v2 family's
    reason in the `.diag`, as its row states); and in neither case does the `.diag` hold a `Traceback`. For a cell
    with subTests, each subTest is read from its own `FAIL` entry in the `-v` output, and every subTest the row names
    (each of them where the row says "both subTests") must fail on its exit-status assertion; one subTest's red does
    not stand for another's. Under
    `one grants-v2 ID suffices under form B`, both subTests of
    `test_logged_1_5_26_permissions_with_one_grants_v2_id_missing` must each fail on `assertEqual(4, rc)`; were the
    unlink between them missing (§3 item 2), the second would fail on the transcript assertion instead, and this
    check exposes it. After that, the table run by name must print `RED (killed)` for the row. A row that fails any
    of these checks, or a cell that does not go red under its row, is fixed or dropped (V2).
  - The whole table, on macOS with Python 3.13 or later as 2.8.37's was: `baseline green (…)`, every row
    `RED (killed)`, `survivors/broken/not run: 0 of 256`, exit 0. Its output goes into the PR. CI never runs the
    table, so a fix pushed to the open PR that edits the adapter, the suite or the table repeats V3 (§5 item 3).
- **V4. The suites.** `python3 -m unittest discover -s scripts/tests` is green (CI runs it on ubuntu and on macOS),
  and `test_antigravity_arm` skips no cell it did not skip at 812b1a6. Within it, three text gates bind the new
  wording (§3 items 1 and 4): `test_agy_recipe_gate` (the adapter names the CLI on one code line only),
  `test_doc_gates` (no model id or label in the adapter, no model id in the skill) and
  `test_transcript_path_inventory` (the skill's line pins).
- **V5. The whole `CLAUDE.md` validation list**, in order and all of it: `validate-plugin-assembly.py --root . --strict`;
  `validate-hooks.py --root . --strict --require-manifest`; `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh`
  (green; its red is seen in §3 item 5); `bash scripts/test-hooks.sh`; the MCP suite; the scripts suite; `shellcheck`
  over the listed globs; the plan-citation linter's self-test and its run on COREDEV-2617's plan;
  `git diff --check "$(git merge-base origin/alpha HEAD)" HEAD`; and the callers-exemption regeneration followed by
  `git diff --exit-code -- scripts/review/callers-scan-exemptions.tsv`, the `CLAUDE.md` form, which exits 0 only once
  the regenerated TSV matches the index (once it is staged or committed; before that,
  `generate-callers-exemptions.py --check` and `callers_scan.py --root .` stand in for it, §5 item 2). Also the
  pre-commit hook's `trunk check --index --no-fix --filter=-markdown-link-check`, markdown included.
- **V6. The local diff review.** `codex -c model_reasoning_effort=ultra review --base origin/alpha`, before
  `gh pr create` and again before pushing any fix to the open PR. Blocker and high findings are fixed; minor ones
  become tickets.
- **V7. Live, on the installed CLI** (COREDEV-3527's discipline: the CLI runs only in the preflight's empty scratch
  directory, in the harness's disposable copy and in a scratch directory under $PX (the version record, and the
  later-version branch at the end of V7), never in a working checkout or the plugin directory; `BASH_ENV` unset,
  stdin `/dev/null`; the installed version is recorded at V7's start with `agy --version`, whatever it is then).
  - **V7a, the preflight.** From a scratch directory that is not a git checkout,
    `bash <worktree>/scripts/review/preflight-gemini.sh` on the default backend, with this worktree as the plugin
    root. The worktree lies under `~` and outside every reviewer-writable root, as the location rule requires (G8).
    Green: `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt N)`, the ping's `.diag` summary
    names the version V7 recorded at its start (1.5.26, or a later one under the branch below), and both of its CLI
    logs carry form B and G4's two disabled lines for each of `MIGRATION_ID_PERMISSION_GRANTS_V2` and its
    `_GE_CLEANUP` sibling, read from the logs and recorded. If either log lacks them, the work stops and that state is
    measured before release. This is a verification record read from the logs, not a `.diag` change, so §2.5's
    objection does not apply. Red, seen first: the installed 2.8.37 preflight refuses on the same CLI with the posture
    reason, which is the 2026-12-08 refusal; it is re-run once beside the green for the record.
  - **V7b, one full plan review.** A scratch git repository under `~`, outside the reviewer-writable roots (so not
    under `~/.cache`, `~/Library/Caches` or `~/.gemini/antigravity-cli`), holding one committed small plan and a
    per-round prompt that clears the 1,000-byte floor. The capture helper first binds the prompt to the plan
    (`scripts/review/capture-gemini-review.sh:128`), a step G10's direct run never exercised. So the plan is a
    committed `*_PLAN.md` outside any instruction-file directory (for example `docs/planning/SCRATCH_3641_PLAN.md`),
    because the binder recognises only `*_PLAN.md` references (`scripts/review/bind-prompt.py:84`) and refuses a
    prompt that names none (`:178-180`). The prompt is a non-symlink regular file inside the scratch repository
    (`:10`), as the skill's `.agy-prompt-…` file is, and names the plan by its repo-relative path or its canonical
    absolute path, as `/unleashed-mail:gemini-review` generates it. From it,
    `bash <worktree>/scripts/review/capture-gemini-review.sh SCRATCH-3641 1 <prompt> <plan> 1200` on the default
    backend (or `/unleashed-mail:gemini-review` in a session started with `claude --plugin-dir <worktree>`). Green:
    exit 0, `TREE=clean`, the published transcript ends in an anchored `VERDICT:` line, the third field of `.model`
    is `antigravity`, the `.diag` summary names the version V7 recorded at its start (1.5.26, or a later one under
    the branch below), both `.agylog` files carry form B and the same four disabled lines (recorded, as in V7a), and
    no agy process outlives the run. The scratch
    repository is removed afterwards. Its transcripts stay in the operator's store; they carry the account email, so
    nothing copies them into the PR or the ticket.
  - If Neon is unavailable at that time, the cells stay open and say so; no other model or backend substitutes
    (COREDEV-3527 §5 item 3). If the installed CLI has moved past 1.5.26 and its probe and review logs still carry
    form B with both grants-v2 IDs' disabled lines, G13–G16's direct cells are first re-run on that version, from a
    scratch directory under $PX with the adapter's exact settings, argv and environment, each with the prompt and pass
    criterion §1 records for it (the probe's own driver sat under a temporary root and may be gone): a sandboxed
    `touch`, and the same with `BypassSandbox` (G13); a `write_file`, an `edit_file` of an existing workspace file,
    and plan mode's artifact (G14); the delegate's command and write (G15); and, with `bogus(((` added to the deny
    list, the review log's `ignoring invalid deny entry "bogus((("` warning (G16). Each cell is recorded in the
    Progress Log. If every
    cell holds, V7 runs on that version and is judged against it, and the `SKILL.md` `:102`/`:109` clause (§2.3,
    §3 item 4) and the CHANGELOG `### Fixed` text then name both versions as re-measured. Those edits stay within
    their existing physical lines (§3 item 4). The README `### v2.8.38` section names both versions too. Before
    `gh pr create`, V4, the whole V5 list and V6 are then re-run on the final text, after §3 item 6's regeneration.
    If any cell fails, the work stops, as it does for a changed line. If the installed CLI has moved past 1.5.26 and
    its line has changed again,
    the preflight refuses by design: the work stops, and the new form is measured before anything is added to the set.
    The same holds for a grants-v2 migration line of any shape but disabled, with or without a version change (§6's
    server-side switch): the preflight refuses, the work stops, and that state is measured before release.

### 5. Rollout

1. Gate this plan: Gemini on the `gemini-cli` fallback (owner decision), Codex as normal, iterated until both approve;
   then `/unleashed-mail:review-synthesis`. Nothing edits this plan between synthesis and item 2's gate check.
2. First, before any edit to this plan (the Status line, a milestone tick, the final Review-log row, a ticket key),
   run `/unleashed-mail:implement docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md` in this worktree, on the
   approved bytes. Its Phase 1 runs `scripts/review/resolve-plan-gate.sh` (`skills/implement/SKILL.md:31`), which
   hashes the plan's raw bytes against the approval (`scripts/review-verdict.py:234-240`); it must exit 0 and print
   `review-verdict: GATE OK — …` (`:1619`). Any other result stops the work (`skills/implement/SKILL.md:57`,
   `:73-74`). Only after that, write the final Review-log row, file §0 item 7's tickets (the G19 Bug, the L7b/L9 Task
   and the app-doc follow-up) and record their keys. Commit that row, a Progress Log entry holding the keys and the
   `GATE OK` line, and §3 item 6's TSV regeneration together; if that is the commit that first adds this plan, the
   plan is staged with `git add` before the regeneration (§3 item 6). Then implement §3 test-first (V1, V2), then
   V3–V6, then V7 (if V7's later-version branch edited a shipped file, V4–V6 are re-run on the final text before §5
   item 3), in this worktree. Record V3's table output and V7's results in the Progress Log and on COREDEV-3641, and
   post them on the PR once §5 item 3 has opened it. After the V3 and V7 Progress Log entries: regenerate the
   manifest; run `python3 scripts/review/generate-callers-exemptions.py --check` and
   `python3 scripts/review/callers_scan.py --root .`, both exit 0; commit the entries and the TSV together; then run
   `git diff --exit-code -- scripts/review/callers-scan-exemptions.tsv`, which now exits 0. All of it before §5
   item 3.
3. Open a DRAFT PR into `alpha` (`fix(COREDEV-3641): …`); trigger the bot reviews; read and triage every bot thread;
   fix blockers and highs. The regeneration and checks of item 2 apply to every fix pushed to the open PR that edits a
   file with records, this plan included (§3 item 6; its edits stay record-keeping, Notes "The gate"). A fix that
   edits `scripts/review/antigravity-review-run.py`, `scripts/tests/test_antigravity_arm.py` or
   `scripts/tests/mutate_antigravity_arm.py` also repeats V3 before it is pushed:
   - V3's per-row procedure (compile, each named cell alone, each named subTest's own `FAIL` entry, no `Traceback`)
     for every row whose anchor text, mutation or named cells the fix touches;
   - then the whole table on macOS with Python 3.13 or later, which must print `survivors/broken/not run: 0 of 256`
     and exit 0.

   The new output replaces the table output recorded on the PR and on COREDEV-3641. It goes into the Progress Log as
   a record-keeping entry (V3's run), with §3 item 6's regeneration in the same commit. Re-taking an anchor's text on
   the fixed code, with the row's mutation and cells unchanged, is that indicative text (§3 item 0). A fix that
   changes design, a cell, a row's mutation or cells, or any count goes back to a gate round (Notes, "The gate").
   Merge needs the owner's word.
4. The `alpha` → `main` promotion needs the maintainer's word. Installed plugins receive 2.8.38 only after that
   promotion and a plugin update (`main` is the channel installs update from by default). Every install scope the
   app worktree resolves needs 2.8.38: a project-scope install does not follow a user-scope update and needs its own
   (on this machine the app's main checkout and four app worktrees hold project-scope installs at 2.8.36).
5. Until 2.8.38 is installed, every app-repo Gemini-arm round on a 2.8.37 install's default backend refuses
   (MISSING); checkouts still on a project-scope 2.8.36 install run the `gemini` CLI by default until they are updated
   (item 4). A round runs on the `gemini-cli` fallback only where the owner selects it for that ticket; the
   2026-12-08 selection covers COREDEV-3641 only (§0 decision 1). COREDEV-3635's round 3 waits for 2.8.38 to be
   installed (owner: "Fix plugin first"). Before that round, from the COREDEV-3635 worktree, the preflight prints
   `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt N)` with a `.diag` naming the installed CLI
   version, and the session runs the 2.8.38 plugin. `${CLAUDE_PLUGIN_ROOT}` cannot show that directly: it is unset in
   an ordinary Bash-tool shell (`docs/planning/COREDEV-2617_PLUGIN_STATE_BASE_DIR_PLAN.md:136-142`), and skills
   receive it only by text substitution (`skills/gemini-review/SKILL.md:18`, `:92`). So the evidence is the expanded
   path in the gemini-review skill's rendered preflight command, which must contain `/unleashed-mail/2.8.38/`, or the
   `installPath` that `~/.claude/plugins/installed_plugins.json` records for the scope the COREDEV-3635 worktree
   resolves; the Progress Log records which source was used (`claude plugin list` alone is not proof: it can
   misreport the version, and a 2.8.36 install also reports healthy, on its `gemini` CLI default). After the round,
   the transcript's `.model` third field is `antigravity`. That round also waits for item
   6's precondition: the app-doc follow-up has landed on `1.02.0000`, or the owner has given explicit direction in
   the session that runs the round.
6. The fix needs no app code change. Running COREDEV-3635's round 3 on the default backend first needs COREDEV-3527
   §7's app-doc follow-up (`docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md:2018-2050`; COREDEV-3527 §5 item 5,
   `:1945`), which has not landed: in the app repository at `origin/1.02.0000` (8c73d586), `CLAUDE.md:195-196`,
   `AGENTS.md:193-194` and `.codex/CLAUDE.md:174-175` still call agy a retired route and name
   `gemini-3.1-pro-preview`, `CLAUDE.md:207` and `:211` still name plugin v2.8.36 (stale since 2.8.37, and in the
   follow-up's scope), and the kickoff prompt
   (`.claude/prompts/session-kickoff-plugin-and-repo-rules.md`) at `:19-20` and `:116-117` stops any session whose
   gemini-review skill names agy. That follow-up must land on `1.02.0000` first, unless the owner explicitly directs
   otherwise in the session that runs the round. Its ticket is the third of §0 item 7, which records that
   `CLAUDE.md:207` and `:211` are to name v2.8.38 and how the follow-up's own plan gate can run.

### 6. Out of scope, and residual risks

- **The next change to this line fails closed again, by design.** A field added to the struct, another `V2Migrated`
  value, a reorder, or a grants-v2 migration line of any shape but disabled (within the family's reach, below) refuses
  every round on the default backend (G3, G21, G22). The cost is availability, not safety:
  every Gemini-arm round on the default backend is MISSING until a release like this one has been measured, gated,
  merged, promoted and installed, which is this incident's path, and the owner's `gemini-cli` fallback is the bridge
  meanwhile. A prefix match or a field-ignoring match would avoid that cost only by failing open on the very change it
  cannot judge (§2.5).
- **The migration may switch on without a new version.** This is inferred from G4: the migration is registered,
  disabled, re-checked after sign-in, and the binary carries enable and admin-disable paths (G3). A switch through the
  migration manager is refused: an `is enabled`, `already has status …` or other non-disabled line (G22) for either
  grants-v2 ID, under either form, or form B without both IDs' disabled lines, stops the round: before the review
  starts when the probe's process logs it, and after the review ran when it is first logged in the review's process,
  as every review-log check does (§2.1, G22). So does a session that logs `V2Migrated:true`, but that refusal is
  precautionary: no measured route produces the value (G5, G6), and the migration family is the only detector here
  that rests on something observed (G4, G22). The residual is narrower: a switch that bypasses the migration manager
  (for example the binary's separate `(*Server).maybeEnableGrantsV2Migration` and `(*Store).EnableGrantsV2Migration`
  paths, G3) or one that leaves the disabled lines unchanged. G3's other grants-v2 strings,
  `settings.json V2 migration: %v` and `Migration failed: %v (disabled by admin)`, are not used as evidence: whether
  either is a log format, and which path would write it, was not determined from the binary, and neither occurs in
  any saved log, 1.5.21, 1.5.22 or 1.5.26 (G20; the saved logs searched again for this sweep). Absence
  checks on them would be new checks with their own cells and rows, outside this narrow fix, and are deferred to §0
  item 7's Task. If such a switch changed rule semantics while the line stayed form B, the line could not show it; the
  published changelog records only that a fault in the
  already-migrated marker could drop `command(...)` allow rules (G7), and the effect on deny rules is unmeasured. The
  per-step refusal rule would refuse a command or a write that ran, but only after it ran, the boundary COREDEV-3527
  §6 states for any change in agy's rule engine. The version policy's "re-measure when the logged version changes"
  would not fire for a server-side switch.
- **The grants-v2 family's reach.** Two limits stay. First, its prefix, `Migration [MIGRATION_ID_PERMISSION_GRANTS_V2`,
  selects only IDs that begin with the V2 ID: the new-suffix cell's `_V2_X` refuses, but a sibling permission
  migration under another stem (for example `MIGRATION_ID_PERMISSION_GRANTS_V3`) is never selected by `keyed()`
  (`scripts/review/antigravity-review-run.py:684-703`), whatever state it logs, and under form B the grants-v2
  disabled lines still satisfy presence. None of the eight other measured IDs (G22) begins with
  `MIGRATION_ID_PERMISSION`, so a wider prefix would change no measured log, but it changes the family and its cells
  and is not made here. Second, no cell carries a disabled grants-v2 line with an extra tail: the shape's end is held
  only by `keyed()`'s fullmatch, which the row `an unrecognised keyed line skipped`
  (`scripts/tests/mutate_antigravity_arm.py:1630-1637`) pins through other families' cells, so a family shape
  loosened with a trailing `.*` would survive the table.
- **G19, the GE-cleanup store field,** is its own Bug. If anything writes `v2GeCleanupDone` into a project file,
  `_stored_grants` refuses every round with a reason naming the file: the same availability cost.
- **Not re-measured on 1.5.26:** F31's seven other command shapes; F30's non-denied tools (`manage_task`, `schedule`,
  `send_message`, the side effects of `define_subagent`, `notebook_execution`); the L7b sandbox-writable map; and
  enforcement under a shared store without G6's grants-v2 markers, or with `permissionGrantsV2GeCleanupDone` set
  under `userSettings`, a key `_stored_grants` does not judge (in `config.json` it holds only
  `userSettings.globalPermissionGrants` to the grant fields, `scripts/review/antigravity-review-run.py:978`, and
  elsewhere refuses only misspelled grant keys and widening settings, `:1041-1062`); and enforcement with
  `~/.gemini/antigravity-cli/settings.json` holding `permissions.v2Migrated: true`, which `_stored_grants` accepts
  (G19) and no measured store held (G6); and enforcement when the applied project holds
  `permissionGrants.v2Migrated: true`, which `_stored_grants` accepts (G6), while every measured run applied the
  default `CLI Project` with no grants (G13). The core deny properties were
  re-measured, one shape per refusal kind (G13–G16), under G6's markers. The breadth cells test the rules, not the
  line this fix admits, so they are §0 item 7's Task (parent COREDEV-2485), not part of this fix; the Progress Log
  records its key once it is filed. `init.tools`' 60 ids (G12) were not diffed against an older list either; the step
  rules refuse any unadmitted tool at its first use.
- **The parent log no longer carries a delegate's refusals** (G15). No effect: any sub-agent step refuses the round.
- **The probe-time `unsandboxed` warning** (G5, G20) is not asserted. The shipped settings hold no `unsandboxed`
  rule, so no shipped input produces it: of the saved 1.5.26 logs, only the settings probe that added
  `unsandboxed(*)` carries it (G5). An absence check, like one on G3's two strings above, would be a new check with its
  own cell and row, outside this narrow fix, and is deferred to §0 item 7's Task. The adapter's comment that called
  `ignoring invalid deny entry` the only parse evidence is corrected (§3 item 1).
- **The meaning of `V2Migrated` is inferred** (G7: the 1.5.6 "already migrated" marker), not documented. The design
  does not depend on the inference: it accepts the one value measured and refuses the rest.
- **Unchanged and out of scope:** the fallback backend, the Codex arm, the harness and the location rule.

## Milestones

- [x] M1: Facts on 1.5.26 (§1, measured by a scratch probe on 2026-12-08)
- [x] M2: Change, tests and mutation coverage: §5 item 2's gate check, then §0 item 7's tickets (the G19 Bug, the
      L7b/L9 Task and the app-doc follow-up); §3 items 0–3; §4 V1–V3
- [x] M3: Docs, version bump to 2.8.38, callers manifest, the whole local validation list, the local Codex diff
      review, live verification: §3 items 4–6; §4 V4–V7
- [ ] M4: DRAFT PR into `alpha`, bots, merge; promotion to `main` on the maintainer's word; then COREDEV-3635's
      round 3 on the installed 2.8.38, once the app-doc follow-up has landed on `1.02.0000` or the owner has given
      explicit direction in that session (§5 items 5–6)

## Progress Log

### 2026-12-08

- Plan scaffolded with `/unleashed-mail:create-feature-plan`.
- Owner decision (2026-12-08, this session): this plan's own Gemini reviews run on the owner-selected `gemini-cli`
  fallback (`UNLEASHED_GEMINI_BACKEND=gemini-cli`, Gemini 3.1 Pro), for COREDEV-3641's rounds only, because the
  default backend is the defect under repair. Codex reviews normally.
- Owner decision (2026-12-08, this session): "Fix plugin first". COREDEV-3635's round 3 waits for this release, on
  the default backend (§0, §5).
- A scratch probe measured agy 1.5.26 (§1, G1–G20). With only the posture comparison patched, a copy of the adapter
  passed the preflight's ping and one full review (G9, G10), and the deny rules held (G13–G16).
- Plan written (revision 1). Not gated, not implemented.
- **Rf-1-1**, form B was admitted with the grants-v2 migration's state unchecked, so a server-side switch that left
  the line form B was invisible: one `keyed()` family now refuses any grants-v2 migration line but the disabled one
  and, under form B, requires both IDs' disabled lines, in the probe and the review; three cells, two mutant rows (250
  in all), G22 added, G7 cited as dropping allow rules, the §6 residual narrowed; §0, §1, §2.1, §2.2, §2.5, §3 items
  1–5, §4 V2–V3, §6, Files Changed, Testing.
- **Rf-1-2**, the table reports one exit status per row and never the cells' output, so a mutation that raises or
  does not compile reads as a kill: V3 now applies each of the eleven changed rows by hand, compiles the adapter and
  runs each named cell alone, recording that it fails on its exit status for its stated reason with no `Traceback`,
  before the by-name table run; §4 V2, §4 V3, Testing.
- **Rf-1-3**, this plan carries callers-scan records (11 at revision 1, one below the Progress Log), so a Progress
  Log entry after V5's regeneration breaks py39-smoke, the scan and the real-tree control: regenerate in every commit
  that edits a file with records, this plan included, commit the TSV with it, and run `--check` and the scan before
  every push; §3 item 6, §5 items 2–3.
- **Rf-2-1**, form B's presence check had a cell only in the review's log, so a check guarded by `model is not None`
  like the project-grants one passed every cell and row while a probe without the disabled lines let the review run:
  an A2b cell removes the four grants-v2 lines from the probe's log only, and a row
  `grants-v2 presence checked only in the review` kills that guard (the cell is also named under
  `grants-v2 migration lines not required under form B`); §2.1 and §3 item 1 state the check is per ID and unguarded;
  with Rf-2-3 and Rf-2-4 the counts become fourteen cells, twelve new rows and 253 in all; §0, §2.1, §3 items 1–3 and
  5, §4 V2–V3, Files Changed, Testing.
- **Rf-2-2**, every new cell sits on the 1.5.26 base, so at 812b1a6 the probe's form B is refused first and its
  refusal echoes form B: V2 no longer claims the settings cells pass there or that
  `test_logged_permissions_with_v2_migrated_true` is red there on naming form B; it states that all but the A2b
  `V2Migrated:true` probe cell fail there on the probe's reason, that cell is red only under its mutant, and the
  new-text assertion, pinned to `(no grants; every command and every write denied)`, is seen red at a named
  intermediate step (tuple and `not in` applied, old refusal text) before §2.4 is applied; §3 item 2, §4 V2, Testing.
- **Rf-2-3**, the same gap as Rf-2-1 (no cell or row for the presence check on the probe's log): met by Rf-2-1's one
  A2b cell and one row, not a second pair; the cell keeps the review's lines, so under the mutant the run exits 0 and
  it fails on its exit status, as V3 expects; sections as Rf-2-1.
- **Rf-2-4**, the per-ID presence rule and the completed `already has status …` shape had no cell or row: two A2 cells
  (`test_logged_1_5_26_permissions_with_one_grants_v2_id_missing`, a subTest per ID;
  `test_logged_permission_grants_v2_migration_already_completed`, G22 `manager.go:107`) and two rows
  (`one grants-v2 ID suffices under form B`, `a completed grants-v2 migration accepted`); §0, §2.1, §3 items 2–3 and
  5, §4 V2–V3, Files Changed, Testing.
- **Rf-3-1**, §2.1 and G19 presented "the disabled lines prove the migration has not run" as measured, though G6's
  stores already carry grants-v2 markers set true while the session logs `V2Migrated:false`: wording only, no change
  to design, cells, rows or counts; the disabled lines now show only that this process skipped the migration, the
  `V2Migrated:true` source is marked inferred, G19 no longer leans on the disabled lines, G13 records that G13–G16 ran
  under G6's markers, and §6's not-re-measured list (folded into §0 item 7's Task) gains enforcement under a store
  without those markers or with `permissionGrantsV2GeCleanupDone` under `userSettings`; the callers manifest is
  regenerated in the commit that carries this edit (§3 item 6); G13, G19, §0 item 7, §2.1, §6.
- **Rf-3-2**, every grants-v2 shape cell used only the V2 ID on the form-B base, so a GE-cleanup-only shape gap or a
  shape check gated on form B survived every cell and row: the enabled and completed A2 cells become one subTest per
  ID, a form-A cell (`test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled`) and a new-suffix cell
  (`test_logged_permission_grants_v2_migration_with_a_new_suffix`) are added, two rows
  (`grants-v2 GE-cleanup lines of any shape accepted`, `grants-v2 shape checked only under form B`) are added, the
  shape check is stated for every form, G22 names the binary's seven `Migration [%v]` formats, and the counts become
  sixteen cells, fourteen new rows, sixteen changed rows and 255 in all; §0 items 2 and 4, G22, §2.1, §3 items 1–3
  and 5, §4 V2–V3, §6, Files Changed, Testing.
- **Rf-3-3**, §5 item 6 said the app repository needs no change, but COREDEV-3527 §7's app-doc follow-up has not
  landed and the app's docs and kickoff prompt would stop or void COREDEV-3635's round 3 on the default backend:
  §5 item 6 now states that precondition with its app-repo citations at 8c73d586, the follow-up's ticket is named or
  filed before the PR opens, and §5 item 5 and M4 wait for it to land or for the owner's explicit direction in that
  session; §0 item 7, §5 items 2, 5 and 6, M2, M4.
- **Rf-3-4**, L7b and L9 breadth were deferred to an unfiled Task while `SKILL.md:109` would still claim per-version
  re-measurement on 1.5.26: the Task is filed before the PR opens (§0 item 7, also carrying Rf-3-1's store-marker
  cell), §6 points to it, §2.3 and §3 item 4 add a `:109` clause on what was and was not re-measured on 1.5.26, and
  the CHANGELOG `### Fixed` entry says the same with no ticket key; §0 item 7, §2.3, §3 items 4–5, §5 item 2, §6, M2,
  Files Changed.
- **Rf-4-1**, `test_logged_1_5_26_permissions_with_one_grants_v2_id_missing` was the only subTest cell not unlinked
  between subTests, and the adapter returns 4 having written nothing when `.diag` already exists
  (`scripts/review/antigravity-review-run.py:181-182`, `:1373-1383`), so its second subTest passed `assertRefused` on
  the first's `.diag` and an adapter requiring only one ID passed every cell while the row still read killed: the
  cell is unlinked between subTests as the enabled and completed cells are, the enabled cell states why every subTest
  cell needs it (`scripts/tests/test_antigravity_arm.py:329-343`), and V3 reads each subTest from its own `FAIL` entry
  and requires every subTest the row names to fail on its exit-status assertion; no count changes; the callers
  manifest is regenerated in the commit that carries this edit (§3 item 6); §3 item 2, §4 V3, Testing.
- **Rf-4-2**, the same gap seen from the row: `one grants-v2 ID suffices under form B` named the one-ID-missing cell
  without its subTests, so the first subTest's red stood for both: met by Rf-4-1's unlink and V3 rule, and the row's
  Cells now read "(both subTests)", as `grants-v2 migration lines not asserted` and
  `a completed grants-v2 migration accepted` do; no extra row, so the counts stay sixteen cells, fourteen new rows and
  255 in all; §3 items 2–3, §4 V3.
- **Rf-4-3**, V7a and V7b required `version=1.5.26` though V7 records whatever version is installed and agy
  auto-updates (F22), and V7 covered only a later version whose line had changed: both green criteria now name the
  version V7 recorded at its start with `agy --version`; a new branch, for a later version that still logs form B with
  both grants-v2 IDs' disabled lines, first re-runs G13–G16's direct cells on it in a scratch directory under $PX,
  records each in the Progress Log, runs V7 on that version if every cell holds (the `SKILL.md` `:102`/`:109` clause
  and the CHANGELOG `### Fixed` text then naming both versions) and stops the work if any fails; V7's discipline admits
  those runs; G8 says "the installed version"; the accepted set stays untied to the version (§2.1); G8, §4 V7.
- P3 sweep: applied 38, skipped 1. Skipped: relabelling G17's `:1290-1295`, which is the permission-settings case of
  `test_a_keyed_line_with_an_extra_tail_refuses`, so "extra-tail" stands. The callers manifest is regenerated in the
  commit that carries this edit (§3 item 6); rounds 5-6 sweep: applied 21, skipped 2. Skipped: the V7 branch's README
  and re-run note, already in §4 V7 and §5 item 2 (Rf-6-2); and widening the grants-v2 prefix to
  `Migration [MIGRATION_ID_PERMISSION` with a `_V3` cell, a change to the family and its cells, recorded instead as a
  §6 limit. G4 and G22 now count eight other migration IDs, where Rf-5-1 below says seven; no cell, row or count
  changes.
- **Rf-5-1**, the 1.5.26 base held no other migration ID's line, though every saved log carries seven other IDs' lines
  in all three manager formats before each grants-v2 pair, so a `keyed()` prefix cut to `Migration [` passed every
  cell and killed every row while refusing every real log: the base also writes five measured neighbours before each
  pair (`MIGRATION_ID_SANITY_CHECK_PROJECT_URIS` and `MIGRATION_ID_PLUGIN_ENABLEMENT`, each enabled then completed,
  and `MIGRATION_ID_SPLIT_SCIENCE_PLUGIN` disabled), per-ID edits and removals stay bracketed so no cell changes, a
  fifteenth row `grants-v2 family keyed on every migration line` names the positive A2b cell, V3's positive-cell rule
  admits the family's reason, G22 states the neighbour block and §2.1 the boundary; the optional form-A positive cell
  is not added (the `keyed()` call runs under every form, so the 1.5.26 positive cell already kills the row); counts:
  sixteen cells, fifteen new rows, seventeen changed rows, 256 in all; the callers manifest is regenerated in the
  commit that carries this edit (§3 item 6); §0 item 4, G22, §2.1, §3 items 2, 3 and 5, §4 V3, Files Changed,
  Testing.
- **Rf-5-2**, §5 item 2 filed the tickets and recorded their keys before anything verified the approval, and the
  verify hashes the plan's raw bytes, so those edits (and the final Review-log row) voided the approval before
  `/unleashed-mail:implement` could pass: §5 item 2 now opens with that skill's gate check (`resolve-plan-gate.sh`,
  exit 0 and `GATE OK`) before any plan edit, then commits the Review-log row, the ticket keys and the `GATE OK` line
  together with the TSV; §5 item 1 freezes the plan between synthesis and the check; §0 item 7 records the keys only
  after it; the Notes' "The gate" lists the record-keeping edits allowed after the check, sends any design, cell, row
  or count change to a new round and says the check runs once; §5 item 3 keeps PR-time plan edits record-keeping; the
  Review log says when the approving round's row is written; M2 starts with the check; the callers manifest is
  regenerated in the commit that carries this edit (§3 item 6); §0 item 7, §5 items 1–3, M2, Notes, Review log.
- **Rf-6-1**, CI never runs the mutation table (no workflow invokes it; its docstring has it run by hand and its
  output recorded in the PR), so a fix pushed to the open PR after V6 could leave a row OPERATOR BROKEN or surviving
  while the PR still showed `0 of 256`: §5 item 3 now has a fix that edits the adapter, the suite or the table repeat
  V3's per-row procedure for every row it touches and then the whole table before it is pushed, the new output
  replacing the PR's and COREDEV-3641's and recorded as a record-keeping Progress Log entry, a re-taken anchor text
  counting as indicative (§3 item 0) and any design, cell, row-mutation, row-cell or count change going back to a gate
  round; V3 points to it, the Notes' "The gate" lists the repeated V3 run, and Testing's pre-push block runs the whole
  table; no count changes; the callers manifest is regenerated in the commit that carries this edit (§3 item 6);
  §4 V3, §5 item 3, Testing, Notes.
- **Rf-6-2**, V7's later-version branch rewrites the `SKILL.md` `:102`/`:109` clause and the CHANGELOG `### Fixed`
  entry after V4–V6 have run, so those shipped lines skipped V4's text gates, the rest of V5 and the local Codex
  review, and the README `### v2.8.38` section still named 1.5.26 alone: the branch now keeps those edits within their
  physical lines (§3 item 4), names both versions in the README section too, and re-runs V4, the whole V5 list and V6
  on the final text before `gh pr create`, after §3 item 6's regeneration, and §5 item 2 says so; the reorder
  alternative (V3, then V7, then V4–V6) is not adopted, so V7 stays last and, absent a later version, verifies the
  final adapter; a change to V-step coverage, so it goes through the gate round, not a record-keeping edit; the
  callers manifest is regenerated in the commit that carries this edit (§3 item 6); §4 V7, §5 item 2.

### 2026-12-08 — gate round 1 approved; §5 item 2's gate check; §0 item 7's tickets

- Round 1 ran on plan commit 2a7a896, digest `7db6793a36fe…`. Gemini ran on the owner-approved `gemini-cli` fallback:
  `.model` reads `gemini-3.1-pro-preview`, `default`, `gemini-cli`; exit 0, tree clean, APPROVE, no findings. Codex
  ran as normal: exit 0, tree clean, APPROVE_WITH_NOTES, three P3 notes. Combined verdict APPROVE_WITH_NOTES,
  persisted by `persist-verdict.sh`.
- §5 item 2's gate check, run by `/unleashed-mail:implement` Phase 1 on the approved bytes before any plan edit:
  `review-verdict: GATE OK — APPROVE_WITH_NOTES on docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md
  [gemini=APPROVE, codex=APPROVE_WITH_NOTES]`.
- Codex's P3 notes are deferred under the owner's rule (only blockers and highs are fixed in review loops); none of
  them changes design, cells, rows or counts here. They are filed as COREDEV-3644 (Bug, Low; parent COREDEV-2485;
  Relates COREDEV-3641):
  - (a) a cell for each ordering of a two-record log mixing the forms, with a last-record-only mutant. §2.1 already
    requires the presence check when ANY accepted settings line is form B, so the implementation evaluates every
    record, not the loop's last value.
  - (b) a disabled grants-v2 line with an extra tail, with its regex mutant; §6 records this residual.
  - (c) the branch prefix: `fix/` against the plugin `CLAUDE.md`'s `feat/` convention. It is kept for this Bug and
    noted in the PR.
- §0 item 7's tickets (all parent COREDEV-2485; Jira searches found no existing app-doc follow-up):
  - G19 Bug: COREDEV-3642 (Medium; Relates COREDEV-3641).
  - L7b/L9 Task: COREDEV-3643 (Medium; Relates COREDEV-3641, COREDEV-3527).
  - App-doc follow-up Task: COREDEV-3645 (High; Relates COREDEV-3527, COREDEV-3635, COREDEV-3641).
- Links: COREDEV-3641 Blocks COREDEV-3635; COREDEV-3645 Blocks COREDEV-3635.

### 2026-12-08 — implementation: V1, V2, V3

Record-keeping only; nothing below changes design, cells, rows or counts. macOS, Python 3.14.2.

- **§3 items 0 and 2.** The adapter and both test modules were clean under the trunk gate before any anchor was
  written. The sixteen cells and the 1.5.26 base went in as §3 item 2 gives them; every pre-existing cell unchanged.
- **V1, red at the unchanged adapter** (the 812b1a6 bytes, SHA-256 `dc2c3b70…`): A2b
  `test_the_1_5_26_posture_passes_the_probe_and_the_review` failed `assertEqual(0, rc)` with rc 4 and the `.diag`
  reason `settings probe: the session's permissions were '&{… V2Migrated:false}' / 'proceed-in-sandbox', not …`,
  which is the 2026-12-08 refusal (G11).
- **V2 at the unchanged adapter**, each new cell in its own run. Of the fifteen 1.5.26-base cells, fourteen failed on
  the probe's posture reason (V1's): the positive cell, which is V1's red, and thirteen refusal cells, each on its
  reason assertion with rc 4 and none showing its own red; the three subTest cells failed in each subTest's own `FAIL`
  entry. The fifteenth, A2b `test_a_v2_migrated_true_posture_in_the_probe_stops_the_review`, passed (its probe's line
  is refused with the reason it expects). The sixteenth, A2
  `test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled` (form A), was red for its own reason: rc 0, so
  `assertEqual(4, rc)` failed. No `.diag` held a `Traceback`. The whole module there: 292 tests, 18 `FAIL` entries (the
  fifteen cells, three of them with two subTests), no `ERROR`, nothing skipped, all 276 pre-existing cells passing. As
  §4 V2 predicts.
- **V2's intermediate red** (§3 item 1's tuple and `not in` applied, the old refusal text kept):
  `test_logged_permissions_with_v2_migrated_true` failed only on its new-text assertion, with
  `(no grants; every command and every write denied)` absent. The 1.5.26 probe was accepted, the review ran, and the
  review's `V2Migrated:true` line was refused with the old text, whose `with exactly` prints the tuple as both forms in
  order. §2.4's text then turned the cell green.
- **Green** (adapter SHA-256 `cea8a24c…`): the sixteen cells pass; the whole `test_antigravity_arm` module runs 292
  tests, OK, nothing skipped (nothing skipped at 812b1a6 either). Committed in d0df712 with the manifest regenerated.
- **V3, red first** (after §3 item 1, before §3 item 3): the table run on `logged permissions not checked` and
  `revision 6 permission forms accepted` printed `baseline green (3 cell ids, 0 skipped here)`, `OPERATOR BROKEN` for
  both rows (an anchor in the adapter occurs 0 times), `survivors/broken/not run: 2 of 2` and exit 1, every file
  byte-identical before and after, as G18 predicts. A read-only count of every row's anchors found no other broken one.
- **§3 item 3.** Both rows re-anchored on the formatted text with their cells unchanged: the whole black-wrapped
  condition becomes `False`, and the set is widened to `(*_PERMISSIONS_LOGGED, "<nil>", "&{Allow:[] Deny:[] Ask:[]}")`.
  The fifteen rows added with §3 item 3's names, mutations and cells. The table holds 256 rows, each anchor exactly
  once, and is clean under the trunk gate (black, isort, ruff, mypy, codespell).
- **V3, each of the seventeen changed rows alone**, in a scratch copy of the plugin under the session's temporary
  root, each row's own anchor text applied from the table. Every mutated adapter compiled (`py_compile` exit 0). Each
  named cell, in its own `unittest -v` run, failed on its exit-status assertion for its stated reason:
  - every refusal cell: rc 0, so `assertEqual(4, rc)` failed (`scripts/tests/test_antigravity_arm.py:442`), with the
    run's success summary as its `.diag`;
  - the positive cells: rc 4, `1.5.26 permission form not accepted` and `1.5.21 permission form not accepted` on the
    posture reason (the set cut to the other form), and `grants-v2 family keyed on every migration line` on the
    family's reason naming the probe log's first neighbour line,
    `Migration [MIGRATION_ID_SANITY_CHECK_PROJECT_URIS] is enabled`;
  - every row that names "both subTests" failed in both `FAIL` entries, each on `assertEqual(4, rc)`, so the one-ID
    cell's unlink holds (Rf-4-1); `grants-v2 GE-cleanup lines of any shape accepted` failed only in each cell's
    GE_CLEANUP subTest, its V2 subTest passing.

  No `.diag` held a `Traceback`, and every file was restored and its SHA-256 checked. Then the table by name, in the
  worktree: `baseline green (21 cell ids, 0 skipped here)`, all seventeen `RED (killed)`,
  `survivors/broken/not run: 0 of 17`, exit 0.
- **V3, the whole table**, in the worktree: `baseline green (232 cell ids, 0 skipped here)`, all 256 rows
  `RED (killed)`, `survivors/broken/not run: 0 of 256`, exit 0, in 1520 s. Every file the table edits hashed identical
  before and after, and the only change in the tree was the edited table.
- The callers manifest is regenerated in the commit that carries this entry (§3 item 6).

### 2026-12-08 — docs, 2.8.38

Record-keeping only; nothing below changes design, cells, rows or counts.

- **`SKILL.md`:** the measured-on text is appended within physical lines 102, 104 and 109; `wc -l` is 482 before and
  after, so no line was added or removed. The new text quotes no model id or label and holds no launch-shaped code
  span.
- **Version-sync red:** with `plugin.json` bumped alone to 2.8.38, `VERSION_SYNC_ENFORCE=strict bash
  scripts/validate-version-sync.sh` exited 1 and named the README H1, the README What's New, `marketplace.json` and
  the CHANGELOG entry (four problems; the counts line not named). Recorded in the session's evidence directory
  (`version-sync-red.md`). After the README H1, the new `### v2.8.38` section, `marketplace.json` and the
  `## [2.8.38] — 2026-12-08` CHANGELOG entry (`### Fixed`, `### Tests`), the same command exits 0 (plugin 2.8.38 ==
  README H1 and What's New; counts 21/21/0/1).
- **Text gates**, each module through `python3 -m unittest discover -s scripts/tests -p <module>.py` (the dotted
  module form fails on `test_doc_gates`'s bare import of `test_agy_recipe_gate`): `test_doc_gates` 65 tests OK,
  `test_transcript_path_inventory` 19 tests OK, `test_agy_recipe_gate` 7 tests OK. `trunk fmt` then `trunk check
  --no-fix` on the three touched markdown files: no new issues.
- **Callers manifest:** 670 records, 69 moved (`CHANGELOG.md` 46 and `README.md` 23, all by inserted lines above
  them), 0 new, 0 removed: the path-and-hash sets before and after are identical. `SKILL.md` has no record change.
  No new record, so none to classify as prose or invocation.

### 2026-12-08 — V7, live on the installed CLI

Record-keeping only; nothing below changes design, cells, rows or counts. Every run had `BASH_ENV` unset and stdin
`/dev/null`.

- **Version.** `agy --version` at V7's start (07:47, from a scratch directory under $PX that is not a git checkout)
  printed `1.5.26`, so §4 V7's later-version branch does not apply.
- **V7a, green.** From that directory, `bash <worktree>/scripts/review/preflight-gemini.sh` exited 0 in 14 s and
  printed `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt 1)`. The `.diag` summary:
  `GEMINI ARM BACKEND antigravity version=1.5.26 model=gemini-4-neon-xhigh label="Gemini 4 Neon (XHigh)" auth=consumer hooks=5 presets=TURBO/EAGER/TURBO/DISABLED tools=-`.
  Both CLI logs, the ping's and its settings probe's, carry `Language server version: 1.5.26`, form B with
  `toolPermission=proceed-in-sandbox`, and G4's two disabled lines for each of `MIGRATION_ID_PERMISSION_GRANTS_V2` and
  `MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP`: four lines per log.
- **V7a, red beside it.** The installed 2.8.37 preflight, run on the same CLI from a second scratch directory, exited 1.
  Its capture exited 4 with the posture reason
  `settings probe: the session's permissions were '&{… V2Migrated:false}' / 'proceed-in-sandbox', not 'proceed-in-sandbox' with exactly '&{Allow:[] Deny:[command(*) write_file(*)] Ask:[]}'`,
  which is the 2026-12-08 refusal.
- **V7b setup.** A scratch git repository under `~`, outside the reviewer-writable roots, held a committed
  `docs/planning/SCRATCH_3641_PLAN.md` and a git-ignored 1,425-byte per-round prompt that names the plan by its
  repo-relative path. Each round ran §4 V7b's capture command on the default backend, with ticket `SCRATCH-3641`, the
  round's number, that prompt and plan, and a 1200 s timeout. There were seven rounds.
- **V7b round 1: red, but not on the posture.**
  - The capture exited 4 with `TREE=clean` and an empty transcript. Its reason:
    `headless mode denied [{"action": "read_file", …}] and cut the run short; its output is not a review`.
  - The posture line, form B and the four disabled lines were as in V7a.
  - The CLI's local record of the conversation shows the cause. The model first read the prompt staged inside its
    workspace, a copy at `<tree>//<store path>` that mirrors the store's absolute path. It then tried four times to
    read the original prompt in the operator's store, outside the workspace.
  - In print mode an out-of-workspace read needs a confirmation that headless mode cannot give. The CLI soft-denied
    it (`soft-denying tool confirmation "ReadFile" at step 3`) and cancelled the run, and the adapter refused the
    round. This is fail-closed, by design.
  - No such read appears in COREDEV-3527's eleven 1.5.21 and 1.5.22 rounds (90, 97–100 and 104–109). Their 117
    permission failures are all deny-list refusals: command 93, write_file 16, unsandboxed 8.
  - Filed as COREDEV-3650 (Bug; parent COREDEV-2485; Relates COREDEV-3641, COREDEV-3527).
  - The harness is out of scope here (§6). On 2026-12-08 the owner decided to ship this plan as approved and to fix
    the read under COREDEV-3650's own gated plan.
- **V7b rounds 2–7: green.**
  - Round 2 was a diagnostic run with `TMPDIR` spelled `/private/var/…`. The disposable tree kept its `/var/…`
    spelling, because macOS `mktemp -d` without a template ignores `TMPDIR`. Rounds 3–7 ran in the default
    environment.
  - Every round exited 0 with `TREE=clean`, and its published transcript ends in an anchored `VERDICT:` line. The
    third field of `.model` is `antigravity`. The `.diag` summary names `version=1.5.26` and `tools=read_file:2`.
  - Both `.agylog` files carry form B and the same four disabled lines.
  - There was no soft-denial and no read outside the workspace, and no agy process outlived a run.
  - The rounds took 2 min 9 s to 2 min 43 s each.
- **V7b cleanup.** The scratch repository was removed afterwards. The rounds' transcripts and logs stay in the
  operator's store. They carry the account email, so nothing from them is copied here, into the PR or into the ticket.
- **A correction to the "docs, 2.8.38" entry.** Commit eddc59e moved 71 callers-manifest records, not 69:
  `CHANGELOG.md` 46, `README.md` 23, and 2 of this plan's own, which that entry itself shifted. Its other statements
  hold.
- **Tickets from V4–V7.** Each has parent COREDEV-2485 and Relates COREDEV-3641.
  - COREDEV-3648 (Bug, Medium): the scripts suite's drift-hook cell, which also fails at 812b1a6 when
    `CLAUDE_CONFIG_DIR` is set.
  - COREDEV-3649 (Bug, Low): the 2.8.38 README and CHANGELOG text overstates what the check refuses.
  - COREDEV-3650: described above.
- V4–V6's results are recorded on the PR and on COREDEV-3641.
- The callers manifest is regenerated in the commit that carries this entry (§3 item 6).

## Files Changed

- `scripts/review/antigravity-review-run.py`: the posture constant becomes a closed set of two whole strings, the
  comparison becomes membership in it, the refusal text names both forms, one log family refuses any grants-v2
  migration line but the disabled one and requires it under form B, and the stale parse-evidence comment is corrected
  (§3 item 1).
- `scripts/tests/test_antigravity_arm.py`: `DENIED_1526`, the 1.5.26 base (G22's neighbour migration lines included)
  and sixteen cells (§3 item 2).
- `scripts/tests/mutate_antigravity_arm.py`: two rows re-anchored, fifteen rows added, 256 in all (§3 item 3).
- `skills/gemini-review/SKILL.md`: the measured-on text, the accepted forms and the 1.5.26 re-measurement status
  (§3 item 4).
- `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `README.md`, `CHANGELOG.md`: 2.8.38 (§3 item 5).
- `scripts/review/callers-scan-exemptions.tsv`: regenerated last (§3 item 6).
- `docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md`: this plan.

## Testing

Run from the worktree root. The suite is not read-only: it writes fixtures under `~/.local/state/unleashed-mail-tests`
and `$TMPDIR` (G17). The mutation table edits the repository's files and restores each one per mutant, so nothing else
runs against the worktree while it does.

```bash
# The new cells, red first (§4 V1, V2), then green
python3 -m unittest -v scripts.tests.test_antigravity_arm.A2bTheSettingsProbeGatesTheReview
python3 -m unittest -v scripts.tests.test_antigravity_arm.A2NothingUnvalidatedReachesTheTranscript

# test_logged_permissions_with_v2_migrated_true's new-text red (§4 V2): §3 item 1's tuple and `not in` applied, the refusal
# text still the old one; only the new-text assertions fail. Record the run, then apply §2.4's text and re-run it green
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A2NothingUnvalidatedReachesTheTranscript.test_logged_permissions_with_v2_migrated_true

# Per changed row, each named cell alone (§4 V3): record the SHA-256, apply the row's edits by hand, compile, run each
# cell the row names in its own run, restore, and check the SHA-256 (or do all of it in a scratch copy under $PX)
shasum -a 256 scripts/review/antigravity-review-run.py
python3 -m py_compile scripts/review/antigravity-review-run.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A2NothingUnvalidatedReachesTheTranscript.test_logged_permissions_with_v2_migrated_true
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A2bTheSettingsProbeGatesTheReview.test_a_v2_migrated_true_posture_in_the_probe_stops_the_review
#   ... one run per named cell: each fails on its exit-status assertion for its stated reason, no Traceback in the .diag
#   (a cell with subTests: each subTest the row names fails so, read from its own FAIL entry)
shasum -a 256 scripts/review/antigravity-review-run.py

# The mutation table: the two re-anchored rows and the fifteen new ones by name, then the whole table (§4 V3)
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py . \
  "logged permissions not checked" "revision 6 permission forms accepted" \
  "1.5.26 permission form not accepted" "1.5.21 permission form not accepted" \
  "any V2Migrated value accepted" "permissions accepted by form A's prefix" \
  "permissions accepted by the V2Migrated suffix" "permission fields compared in any order" \
  "form B skips the toolPermission check" "grants-v2 migration lines not asserted" \
  "grants-v2 migration lines not required under form B" "grants-v2 presence checked only in the review" \
  "one grants-v2 ID suffices under form B" "a completed grants-v2 migration accepted" \
  "grants-v2 GE-cleanup lines of any shape accepted" "grants-v2 shape checked only under form B" \
  "grants-v2 family keyed on every migration line"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py .

# The whole CLAUDE.md validation list (§4 V5), then the local diff review (§4 V6)
codex -c model_reasoning_effort=ultra review --base origin/alpha

# Before every push, after the commit that regenerated the manifest (§3 item 6)
python3 scripts/review/generate-callers-exemptions.py --check
python3 scripts/review/callers_scan.py --root .
# and, if the push edits the adapter, the suite or the table: the whole table again (§4 V3, §5 item 3)
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py .
```

The live cells (§4 V7) run from scratch directories as §4 states, never from this worktree's root.

## Notes

- **The probe's patch is not the implementation.** It changed one comparison to prove the rest of the path on 1.5.26
  (G9, G10); it had no cells, no anchors and the old refusal text. §3 is the change.
- **No personal data leaves the operator's machine.** The probe's raw CLI logs, and V7's transcripts and logs, carry
  the account email (F24). Nothing from them is copied into this plan, the PR or the ticket; facts are summarised by
  role.
- **Why the probe never ran the harness.** The location rule refuses a plugin copy under a temporary root (G8), and
  the probe's rules kept its copy there. V7 runs the harness from this worktree, which lies under `~`.
- **The inferred meaning of `V2Migrated`** (G7) informs §6's risks but not the design, which accepts only the value
  measured.
- **The gate.** Snapshot, review and synthesis run in this worktree; the approval is digest-bound and worktree-local.
  An edit made after approval but before §5 item 2's gate check voids the approval. After the check passes, the only
  plan edits allowed are record-keeping: the Status line, milestone ticks, the final Review-log row, §0 item 7's
  ticket keys, and the Progress Log entries that record results (V2's and V3's runs, including any V3 repeated under
  §5 item 3, V7's results and §3 item 6's list of new records). Each carries §3 item 6's regeneration. A change to
  design, cells, rows or counts needs a new gate round. The check runs once. Calling `/unleashed-mail:implement` again
  after record-keeping edits fails by design, so do not use it to resume work in a later session. The Gemini arm runs
  on the fallback for this ticket's rounds only (owner decision); the round's `.model` third field records
  `gemini-cli`.

## Review log

Round 1's Gemini arm runs on the owner-approved `gemini-cli` fallback (`UNLEASHED_GEMINI_BACKEND=gemini-cli`,
`gemini-3.1-pro-preview`), per the 2026-12-08 owner decision; Codex runs as normal. A row for a rejected round is
written before the next round's snapshot; the approving round's row is written only after §5 item 2's gate check
(Notes, "The gate").

| Round | Plan revision | Gemini (`gemini-cli` fallback) | Codex | Outcome |
| ----- | ------------- | ------------------------------ | ----- | ------- |
| 1     | 2a7a896 (`7db6793a36fe…`) | APPROVE, no findings (`gemini-3.1-pro-preview`) | APPROVE_WITH_NOTES, three P3 (COREDEV-3644) | GATE OK, APPROVE_WITH_NOTES |
