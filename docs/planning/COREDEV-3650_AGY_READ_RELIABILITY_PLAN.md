# COREDEV-3650 — The Gemini arm's Antigravity backend keeps a review going past a stray read

**Status:** Planning
**Created:** 2026-12-08
**Last Updated:** 2026-12-13
**Ticket:** COREDEV-3650 (Bug; parent Epic COREDEV-2485; Relates COREDEV-3641, COREDEV-3527), with COREDEV-3652 (Bug;
Relates COREDEV-3650) and the diagnosability gap in COREDEV-3652's comment 19258
**Branch:** `fix/COREDEV-3650-agy-read-reliability` off `origin/alpha` (e8f47a7, plugin 2.8.38), PR into `alpha`. The
`fix/` prefix follows COREDEV-3641's branch, not `CLAUDE.md`'s `feat/` rule; that deviation is COREDEV-3644 item (c).

## Overview

Plugin 2.8.37 made the Antigravity CLI (`agy`, Gemini 4 Neon xhigh) the default backend of the plan gate's Gemini
arm. A round on it ends MISSING whenever the reviewer reads a file the CLI will not read without asking: headless
print mode cannot answer, so the CLI soft-denies the read and cancels the run (H4). On record: the staged prompt
mirrors its transcript-store path inside the tree, baiting the model toward the "original" outside (COREDEV-3650; H2,
H3); a committed root `.vscode`, a protected root name, leads a reviewer citing it into the same cut (COREDEV-3652;
H5); and the refusal names the tool, never the path (comment 19258; H14).

The fix (§2): stage the prompt inside the workspace (D1); put the default backend's tree alone in a private run
directory under the real `/tmp` and deny every outside path present at the start (D2) and the protected root names
(D3); assert that posture and name refused paths (D4); refuse a verdict resting on nothing read or on a changed host
(D5); leave the fallback and the Codex arm as they are (D6); ship 2.8.39 (D7).

## Approach

Line pins cite `origin/alpha` at e8f47a7 (this worktree's HEAD). F-numbers are COREDEV-3527's facts
(`docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md` §1), G-numbers COREDEV-3641's
(`docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md` §1), H- and D-numbers this plan's facts (§1) and
decisions (§2). Three read-only measurement sessions (reports outside the repository, see Notes) feed §1; a fact from
them is labelled **measured** with its cell:

| Report | Cells | CLI version |
| --- | --- | --- |
| measure.md | E1–E5, the read-permission matrix | 1.5.27 (labelled 1.5.26, H1) |
| measure-3b.md | C1–C7, complete coverage, tree under `~` | 1.5.27 |
| measure-v2.md | P1–P7 and X1–X3, this plan's design | 1.5.30 |

The CLI's logs, conversation stores and stream files carry the account email (F24), so nothing from them is copied
here: facts are summarised by role, home paths are written `~`, and every probe was a file made for the purpose.

### 0. Goal, decisions on record, and what "done" means

**Goal.** A default-backend round survives a read of any path the computed list covers: the read is refused, the model
is told, the review completes. A read the list cannot cover still fails closed, as today, and is now named.

**Decisions on record.** The owner shipped 2.8.38 as approved and put this fix "under COREDEV-3650's own gated plan"
(`docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md:1162-1164`).

**Done means:**

1. D1–D5 are implemented as §2 states, with each refusal's exit status, and D6's surfaces are unchanged.
2. §4 V1–V6 hold.
3. §4 V7 holds on the installed CLI.
4. Plugin 2.8.39 in all five version places plus `CHANGELOG.md`; `SKILL.md`, `AGENT_CONTRACTS.md` and `README.md`
   updated; the callers manifest regenerated; merged into `alpha` on the owner's word; promoted to `main` only on the
   maintainer's word.
5. V3's and V7's results are recorded in the Progress Log and on COREDEV-3650 and COREDEV-3652 before the PR opens,
   the plan link is posted on both, and §7's tickets are filed (or found) with their keys recorded.

### 1. Facts

- **H1. Versions** (measured; code). The E-session's runs, labelled 1.5.26, logged `Language server version: 1.5.27`;
  the C-session ran on 1.5.27; measure-v2 on **1.5.30** (all 19 logs; the auto-updater had replaced 1.5.29 first).
  COREDEV-3641's V7 ran on 1.5.26. The **1.5.28** changelog fixed `deny` and `ask` matching so symlinks (loops,
  symlinked subdirectories or ancestors) cannot bypass them. No route back exists (F22).
- **H2. The staged prompt mirrors its store path** (code). `scripts/review/capture-gemini-review.sh:141-144` hands the
  harness the bound prompt's absolute store path as `PROMPT_REL` (`scripts/review/isolated-gemini-review.sh:66`);
  staging passes it as `--rel` (`:596-598`) and `scripts/review/stage-prompt.py:88` drops empty components, so the copy
  lands at the tree plus the whole store path. Both launch lines say `"Read and follow ${TREE}/${PROMPT_REL}"` (`:827`,
  `:834`). The header still calls the operand relative to the repo root (`:29-31`).
- **H3. The bait, observed.** COREDEV-3641 V7b round 1: the model read the staged copy, then tried four times to read
  the original outside the workspace, and was cut (`docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md:1150-1164`).
  Measured (E4): a cheap model given the harness's launch shape read the "original" once and was cut.
- **H4. A read ends one of two ways** (measured: E1–E3, C2, C5, P2, P6, X3), each an `ERROR` step with
  `tool_info.error.type` `TOOL_ERROR`:
  - **Asked, then auto-denied** (a protected root name, or a path no rule covers): message
    `permission check failed for read_file "<requested>": user denied permission for read_file(<path>)` then "Do not
    attempt to circumvent…"; the log shows `Print mode: soft-denying tool confirmation "ReadFile" at step N`; the result
    is `SUCCESS`, an empty response, `denied_actions: [{"action":"read_file","display_name":"ReadFile"}]`, rc 0. In one
    run the soft-denied step ended `DONE` with no `output`.
  - **Refused by a deny rule:** message
    `permission check failed for read_file "<quoted>": Permission denied for read_file(<resolved>). Matches user-configured deny rule.`
    The run continues, with no `denied_actions`. `<quoted>` was the resolved path on 1.5.27 and is **the model's own
    spelling on 1.5.30** (`/tmp/…`, `/var/folders/…`); only the parenthesised path is resolved (P2).
  - Neon behaves as the cheap models do (E5). 2.8.38 refuses the first outcome through `denied_actions`
    (`scripts/review/antigravity-review-run.py:340-344`) and admits a `read_file` step in any state, counting only
    `DONE` (`:630-633`).
- **H5. Protected root names** (measured: E1, C3, P2; names only): `.git`, `.vscode`, `.env`, `.env.local`,
  `.env.development`, `.env.production`, `.env.staging`, `.netrc`, `.npmrc`, `.pypirc`, `.git-credentials`; of the two
  repositories only the app repository tracks one, `.vscode` (E1). A read of one at the workspace root, or under the
  `.git` or `.vscode` directory, asks and is cut, present or missing. Protection is root-only and case-sensitive (t11:
  an upper-cased `.vscode` spelling escaped it and a `.vscode` deny alike). About fifty other names were allowed. Under
  a relative deny rule per name the read is refused and the run continues; a `<name>.unleashed-review` copy of
  `.vscode` and of `.env` reads `DONE` (C3, P2).
- **H6. How read rules match** (measured: E3, C4, C5, X1–X3). A rule is `kind(target)`, a prefix matched by whole path
  components; globs match nothing, silently. A relative rule resolves against the workspace root; an absolute rule also
  applies to the same path under it (**re-rooting**: `/plain` denied `<ws>/plain/…`). The requested path is resolved
  through symlinks before matching; the rule was not on 1.5.27 (a rule on a symlink entry such as `/etc` or `/tmp`
  never matched) and **is on 1.5.30**: a rule spelled through `/tmp` refused its target's read (X1), and keeping the
  root's symlink entries refused every in-tree read, `/tmp` resolving to a tree ancestor (X2). Matching is
  case-sensitive (C5; X3: an upper-cased spelling of a denied sibling asked and was cut). A deny beats the workspace's
  own access and an explicit allow (E3); under a deny a missing path is a refusal. `read_file` takes an absolute
  `Path` (a relative one is a recoverable tool error, E4).
- **H7. The settings grammar** (measured: E3). `--settings` is strict: an unknown key exits 1 before any model turn;
  `nonWorkspaceFileAccessPolicy` is rejected. Accepted keys include `permissions` (`allow`, `deny`, `ask`),
  `toolPermission` and `allowNonWorkspaceAccess` (a boolean, never run). No key denies "every read outside the
  workspace".
- **H8. A prompt inside the workspace draws no outside read** (measured). E4: Neon 3 of 3 with
  `Read and follow .unleashed-review/<file>`, 2 of 2 with the absolute in-workspace form. C6 and P4: the harness's leaf
  shape under the computed list, on `claude-sonnet-5-5-low` and `gemini-4-hydrogen-low`; the prompt, a README, the plan
  and an application file read `DONE`, zero outside reads, `VERDICT: APPROVE`.
- **H9. Where a tree can live, by list size** (measured). The list holds every sibling at every level of the tree's
  real path, so the crowded level decides. The per-user temporary directory's level held 1,178 entries, alone past one
  log line (H13). `$HOME` held 115 and was most of the C-session's 166–187-rule lists. During measure-v2
  `/private/tmp` held 27–36 entries, `/` 22 and `/private` 4.
- **H10. Complete coverage under `/private/tmp`** (measured: P1–P4, 1.5.30; 67 rules). The probe logged the computed
  string verbatim (2,336 bytes, no warning; P1). All seven outside reads were refused and the run continued (`~`,
  `$TMPDIR`, a `/private/tmp` sibling and an earlier second run directory, the last three by both spellings); every
  in-tree read completed, a file with a space and the tree's `/tmp/…` spelling included, on both model families (P2,
  P3); the in-tree prompt launch read the staged plan and gave a verdict (P4). The C-session measured the same under
  `~` on 1.5.27, odd names included (C1–C3).
- **H11. Re-rooting collisions** (measured: C4, P5). Without handling, in-tree `bin/…` and `Library/…` were refused.
  Dropping the colliding root rules fixed those but exposed what they covered (an outside `/bin/ls` asked and was cut).
  Descending (a colliding rule replaced by its directory's entries) kept every in-tree read `DONE` and every outside
  read refused: C4e, and P5 on 1.5.30 (171 rules; `/bin` and `/Library` descended one level).
- **H12. What still asks** (measured; each run cut): an entry created at a chain level after the computation (C5c; P6,
  whose path is in `parameters.Path` and the message); a case variant (C5, X3); an ancestor of the tree (C5d, 1.5.27
  only). An entry created later under a denied sibling stays covered.
- **H13. The log line's size limit** (measured: C1, measure-v2). The CLI's log cuts each line at 15,000 bytes (14,999
  and the newline); a cut settings line loses its `, toolPermission=` tail and 2.8.38's pattern
  (`antigravity-review-run.py:779-783`) finds nothing, though a rule past the cut is still enforced (C1c). The prefix
  before the logged form (glog header, thread id, source line, message) was 96 bytes in all 19 measure-v2 logs (an
  update can change it) and the tail 35, leaving the logged form 14,868 bytes.
- **H14. Where a read's path appears** (measured: C6, P2, P6, X3). `step_update.tool_info.parameters` has exactly one
  key, `Path`, the model's own spelling, on the `ACTIVE` event and on the final event of the same `step_index`. A
  `DONE` step's `output` is `"N lines, M bytes"`. `result.denied_actions` carries no path. 2.8.38's `_Stream` keeps
  only a step's name and error (`antigravity-review-run.py:468-661`): comment 19258's gap.
- **H15. Writes during a run** (measured: C7, P7). Nothing was written into the tree (its `.git` included), its run
  directory, or the `/private/tmp` level; the CLI writes only its own state (F21).
- **H16. The computation measure-v2 validated:**

  ```python
  base = realpath("/tmp")  # /private/tmp on macOS
  run = mktemp -d base + "/<prefix>.XXXXXXXX"  # mode 0700, holds only tree/
  real = realpath(run + "/tree")
  parts = real.strip("/").split("/")
  def entries(parent, skip):  # symlink entries skipped
      return [parent.rstrip("/") + "/" + e for e in sorted(listdir(parent)) if e != skip and not islink(...)]
  rules = entries("/", parts[0])
  for i in range(1, len(parts)):  # siblings of every chain component
      rules += entries("/" + "/".join(parts[:i]), parts[i])
  # DESCEND (C4e): R whose spelling exists under real is replaced by entries(R, None), each placed the same way;
  # a colliding non-directory, or a directory that cannot be listed, is dropped
  deny = ["command(*)", "write_file(*)"] + ["read_file(%s)" % n for n in PROTECTED] + ["read_file(%s)" % r for r in rules]
  settings = json.dumps({"toolPermission": "proceed-in-sandbox", "permissions": {"deny": deny}},
                        separators=(",", ":"), ensure_ascii=False)
  logged = "&{Allow:[] Deny:[" + " ".join(deny) + "] Ask:[] V2Migrated:false}"  # verbatim on 1.5.30
  ```

  `/.nofollow` and `/.resolve` are root entries that are not symlinks and stay in the list; `/Users` and `/private/var`
  are single rules, covering all of `$HOME` and `$TMPDIR`; `/tmp` is absent.

- **H17. Neither repository collides** (measured, evidence outside the repository). Neither the app repository's HEAD
  nor this worktree has a top-level name equal to a root entry.
- **H18. The adapter today** (code). `_SETTINGS` (`antigravity-review-run.py:75`) goes through `_argv` (`:399-422`) to
  the probe (`:260-268`) and the review (`:304-306`). `_PERMISSIONS_LOGGED` is a closed two-form tuple (`:84-89`)
  compared by membership (`:786-800`); form B gates the grants-v2 check (`:821-835`). `_DENY_PATTERN` admits
  `command`, `unsandboxed` and `write_file` (`:95-104`). The workspace is `realpath(cwd)` (`:290`). `_fail` prints one
  `GEMINI ARM FAILED […] — <reason>` line, status 4 by default (`:1441-1449`). The `GEMINI ARM BACKEND` line already
  counts `<name>(refused)` (`:378-392`). `_read_log` keeps the largest N of each log's `loaded N named hooks from`
  lines (`:962-966`), printed as `hooks=` (`:388`); of the two logs' facts `_review` compares only `version`
  (`:372-376`).
- **H19. The harness and preflight today** (code). `SCR="$(mktemp -d)"` (`isolated-gemini-review.sh:188`); `cleanup()`
  (`:193-227`) removes `${SCR}` (`:194`); `trap cleanup EXIT` (`:228`). Both backends' tree is `${SCR}/tree`
  (`:249-254`), under the per-user temporary directory on macOS (F34; comment `:435`). The rename pass and `GUARD_NOTE`
  (`:429-493`); the post-staging walk's refusal names the store-path mirror (`:646-649`), as does the fallback's
  `fileFiltering` comment (`:677-682`); the baseline is `:715`. The preflight's scratch is made under `$TMPDIR`
  (`scripts/review/preflight-antigravity.sh:72`), its trap set after it (`:74-75`). On this backend
  `scripts/review/reviewer-env.sh` puts `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin` first on `PATH` (`:115-126`) and
  unsets `BASH_ENV` only for child shells, after the sourcing shell has read it (`:19-22`, `:183`).
- **H20. Constraints on the edit** (code). The transcript-path inventory asserts `scripts/pty-capture.py` lines 27, 32
  and 592 and `skills/gemini-review/SKILL.md` lines 18, 184, 248, 294 and 298 by line; only `CHANGELOG.md` and
  `README.md` are content-addressed (`scripts/tests/test_transcript_path_inventory.py:68-78`). The callers manifest
  pins records by line; `scripts/tests/test_agy_recipe_gate.py` lists every shipped non-comment line naming the CLI;
  A7c requires two byte-identical `instruction_entries` copies (`scripts/tests/test_antigravity_arm.py:2826`); A7d
  reads `GUARD_NOTE` as one tab-indented, double-quoted line. The antigravity table holds 256 rows, the fallback's 78.
- **H21. The test fixtures** (code): what §3 item 5 changes, pinned there.
- **H22. Trust and leftovers.** The operator's `trustedWorkspaces` holds `~` (F31,
  `docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md:842-843`); a tree under the real `/tmp` is outside it, as 2.8.38's
  and every E- and P-cell's were. macOS empties `/private/tmp` at boot (observed after a reboot). Writable by every
  local account (sticky), it becomes the first shared level above the tree; under 2.8.38 every level above was the
  operator's or root's. F32 found an `AGENTS.md` and an `.agents/rules` file in a git workspace's immediate parent not
  loaded, before 1.5.28; nothing two levels up, above a non-git workspace, in a hook (hooks run unsandboxed, F18) or
  in a `.env` was measured. The hooks line counts hooks and files and names no path (measured:
  `loaded N named hooks from K hooks.json file(s)` in every measure-v2 log). On 2026-12-13 (by count), `/`, `/private`
  and `/private/tmp` held no instruction, reviewer-configuration or `.git` name.
- **H23. Quota** (measured). measure-v2 used seven `claude-sonnet-5-5-low` and two `gemini-4-hydrogen-low` runs and no
  Neon; settings probes reach no model turn. Neon draws on the Gemini pool.

### 2. Design

#### 2.1 D1 — the prompt is staged inside the workspace, on both backends

**Accepted.**

- The bound prompt is staged at `.unleashed-review/<leaf>.prompt` (`<leaf>` is the transcript's basename) through a new
  variable `STAGED_PROMPT_REL`, passed as `stage-prompt.py --rel`. `stage-prompt.py` is unchanged; its no-follow walk
  creates the directory. Staging stays before the baseline (`:715`), so a reviewer's edit still voids the round.
- **Default backend:** `"Read and follow ${STAGED_PROMPT_REL}"`, the better-measured form (H8). **Fallback:**
  `"Read and follow ${TREE}/${STAGED_PROMPT_REL}"`, the absolute shape its CLI and shim take
  (`scripts/tests/fixtures/gemini-cli-shim.py:26-36`), minus the store path.
- A checkout holding a root entry whose NFD-normalised, case-folded name is `.unleashed-review` refuses (exit 1) on
  both backends right after the checkout is made (`:254`): staging would write into a committed entry. Matching by
  case-fold, not `lexists`, gives the same answer on a case-sensitive volume.
- Dependent sites: the digest check (`:922`) reads `${TREE}/${STAGED_PROMPT_REL}`; the post-staging refusal
  (`:646-649`) drops its store-path clause; the `fileFiltering` comment (`:677-682`) keeps only its remaining reason (a
  reviewed repository's ignore rules could hide the staged plan or `.unleashed-review`); `scripts/pty-capture.py:30-31`
  says `$PROMPT_REL` in its example is the staged path inside `$TREE`, within those two lines; the header (`:29-31`)
  describes the operand as the bound prompt in the transcript store.

**Not adopted.** An absolute in-tree path on the default backend (H8); a fixed name such as `prompt.md` (the leaf ties
a copy to its round); keeping the mirror and denying `/Users` (re-rooting refused the mirror itself, E4).

#### 2.2 D2 — the tree's location and the computed read-deny list (default backend)

**Accepted.**

1. **Where the tree lives.** On the default backend, right after `trap cleanup EXIT` (`:228`):
   `TMP_ROOT="$(CDPATH='' cd -P /tmp && pwd -P)"`, then
   `CANDIDATE="$(mktemp -d "${TMP_ROOT}/unleashed-review.XXXXXXXX")"`, each failing with its own `GATE FAILED` line and
   exit 1; then the shape check, else a `GATE FAILED` shape refusal (exit 1):
   `[[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ! -L ${CANDIDATE} && -O ${CANDIDATE} && -z $(find "${CANDIDATE}" -mindepth 1 -print -quit) ]]`
   (it compares the parent whole, so no `..` or nested value passes; requires the template's leaf, which BSD and GNU
   `mktemp` fill with letters and digits; and a directory the operator owns, empty as a fresh one is). Only then
   `TREE_RUN="${CANDIDATE}"`: under `set -uo pipefail` without `-e`, an empty or foreign value must never become
   `/tree` or `rm -rf`'s target, and `cleanup()` does not re-check (that would mask row 72). A `TREE_RUN` inside the
   checkout refuses (`:152-155`'s reason). `TREE_BASE` is `${TREE_RUN}` there and `${SCR}` on the fallback; the
   checkout is at `${TREE_BASE}/tree` (`:249-254`). The directory is mode 0700 and holds only `tree` (H16).
   - `TREE_RUN=""` is initialised beside `RESERVED` and `PUBLISHED` (`:190-191`); `cleanup()` gains, on its own line
     right after `rm -rf "${SCR}"` (`:194`), `[[ -n ${TREE_RUN} ]] && rm -rf -- "${TREE_RUN}"`, so the anchor two
     mutation rows use is unchanged (§3 item 6).
   - `${SCR}/round`, written on the default backend after `TREE_RUN`, holds `${OUT##*/}`: the link from a round to its
     scratch that the test fixtures select by now that the tree is elsewhere (§3 item 5).
   - **Leftovers.** A round that cannot run its EXIT trap (SIGKILL, power loss) leaves its 0700 run directory until the
     next boot (H22), as 2.8.38 leaves its scratch; a signal between `mktemp -d` and the assignment leaks an empty one.
     No pruning: each leftover is one more sibling (about 45 bytes of list).
   - The comment at `:435` ("The disposable copy stays under `$TMPDIR`") says where the copy now lives and why.
2. **The preflight's ping scratch** (`preflight-antigravity.sh:72`) is made the same way, as
   `unleashed-preflight.XXXXXXXX` under `TMP_ROOT` with the same shape check on that template, with `SCRATCH=""` and
   the trap, its body guarded `[[ -n ${SCRATCH} ]] &&`, set BEFORE the `mktemp -d`; the ping runs in its only entry, an
   empty `ping`, so the workspace's parent is the private 0700 directory, as the tree's is. Under `$TMPDIR` its list
   would exceed the budget (H9).
3. **The list**, built by the adapter once per invocation from `realpath(cwd)`, before the probe: `command(*)`,
   `write_file(*)`, the eleven protected names (§2.3), then H16's chain rules in chain order.
   - **Symlink entries are skipped** at every level, descent included (required on 1.5.30, X2; harmless on 1.5.27).
   - **Collisions descend one level** (all P5 and C4e needed). A rule `R` whose spelling exists under the workspace
     (`lexists(real + R)`) is replaced by `R`'s entries (symlinks skipped); one of those still colliding refuses the
     round (exit 1, naming the tree entry, rendered). A colliding `R` that is not a directory, or cannot be listed, is
     dropped and named in `.diag` as uncovered (a read of it still asks, §6). A colliding `/Users` or `/Volumes`
     refuses (exit 1) instead: its entries are account and volume names.
   - **Identity tokens stay out.** A chain rule holding `@`, an email-shaped token, or (case-insensitive, NFC) `$USER`
     or the home basename is left out and listed uncovered, redacted; a read of it asks and is cut. The test is
     `_identity_bearing(rule, user, home)`, given the environment's `USER` and `HOME`.
   - `_read_denies(workspace, root="/")` returns `(rules, uncovered, problem)`; `root` lets unit cells drive it over a
     synthetic tree. A chain level that cannot be listed is its problem.
4. **Refusals before the probe** (exit 1, no CLI started), held by `_list_problem(deny, real)` and, for the last,
   `_ancestor_problem(real)`:
   - a chain level that cannot be listed, a two-level collision, or a colliding `/Users` or `/Volumes` (from
     `_read_denies`);
   - a rule holding a control character (it would split the logged line);
   - a rule whose target, resolved, is the workspace, an ancestor of it, or inside it (skipping symlinks rules this out
     at computation, and the check holds that, X2; a later swap is D5's in-tree refusal);
   - a logged form B longer than **14,000 bytes** (H13's room less an 868-byte margin for a longer prefix; a line cut
     anyway fails closed at D4's posture check), naming the rule count, the bytes and the three levels contributing
     most;
   - an entry at any real ancestor of the workspace (the run directory, `/private/tmp`, `/private`, `/`) whose
     NFD-normalised, case-folded name is a harness instruction name (`isolated-gemini-review.sh:98`), a
     reviewer-configuration name (`.gemini`, `.antigravity`, `.antigravitycli`, `hooks.json`, `mcp_config.json`, `.env`,
     or beginning `.env.`) or `.git` (a planted one would become the non-git ping's git root): `_ANCESTOR_NAMES`, the
     entry named rendered and labelled host-supplied. One adapter walk covers the harness and the preflight before
     either starts a CLI; a second follows the stream (D5). The walks and D5's hooks comparison serve one goal, that a
     file any local account plants in `/private/tmp` steers no verdict (H22); §6 records what they cannot stop.
5. **A deny only narrows** (E3), so these rules make nothing newly readable. D3's `.vscode` rename is the one
   deliberate widening; and since a refused read no longer cuts the run, a case-variant retry is reachable (§6).

**Not adopted.** The tree under `$HOME` (the earlier draft: trusted, H22; firmlink spellings of `/Users` defeated
descent; leftovers needed locks and a prune; the list too long, H9). `$TMPDIR` (H9, H13). `$TMPDIR`'s parent (no
shared level on 2026-12-13, but never measured as a location and not emptied at boot; §7 item 1). A shared parent
under `/tmp` (late siblings, ownership checks in a sticky directory). Relying on F32 (H22, F22). The static 29-rule
root list (the crowded level uncovered). Dropping only colliding root rules (C4c, C4d). Unbounded descent (a committed
`Users/<name>/Documents/…` would list the operator's home). Keeping symlink entries (X2). Denying `/` and allowing the
tree, or globs (H6). `nonWorkspaceFileAccessPolicy` or `allowNonWorkspaceAccess` (H7). Relocating `HOME` (F19).

#### 2.3 D3 — protected root names

**Accepted.**

- The eleven names of H5 are relative deny rules, in H5's order, in every list: a read is refused and the run
  continues, present or missing (C3, P2).
- After the instruction renames, a root entry of any kind matching `.vscode` under `instruction_entries`' matcher (NFD,
  case folding, the volume's identity) is renamed `<entry>.unleashed-review`. An existing target refuses (exit 1)
  naming it, as the instruction pass does (`:486-488`). Only the root is touched (protection is root-only, H5).
  COREDEV-3652 needs only this name: editor configuration the fallback's CLI and the Codex arm already read; writes
  stay denied.
- **The nine credential-class names** (`.env` and its four variants, `.netrc`, `.npmrc`, `.pypirc`,
  `.git-credentials`) **are withheld**: denied and never renamed, so a read is refused and the run continues (C3, P2);
  a rename would hand a committed credential to the model provider. A root entry matching one under the same matcher
  but not spelled exactly so (`.ENV`, `.Netrc`) refuses (exit 1), named rendered, since the protection and the
  relative deny are case-sensitive (H5, H6) and it would otherwise be read. A plan citing a committed credential file
  cannot be reviewed on this backend; neither repository commits one (E1, H5).
- **Where the code goes.** The pass is appended after the instruction renames' loop and takes the ten names other than
  `.git` as a third argument. It calls the existing `instruction_entries`, so A7c's two copies stay. The embedded
  Python from `def instruction_entries` through `os.rename(path, target)` is left byte-identical, and the new rename is
  spelled differently, because rows anchor on that text (§3 item 6).
- `.git` is not renamed: it is the disposable clone `disposable_fingerprint` reads
  (`scripts/review/tree-fingerprint.sh:560-596`); its relative deny refuses reads of it (C3). On the default backend
  `${TREE}/.git/logs` is removed right after the checkout (`:254`), before the baseline: its `logs/HEAD` likely holds
  git's implicit identity (full name, `user@host`; inferred from `tree-fingerprint.sh:529-533`), readable as `.GIT/…`
  (§6). Nothing reads it (the fingerprint does not descend `.git`).
- On the default backend, a bound plan whose first path component case-folds to one of the eleven names refuses
  (exit 1) before staging.
- `GUARD_NOTE` (`:493`) stays one line with no double quote (A7d). Indicatively, it keeps today's sentences and adds
  that a root `.vscode`, if any, was renamed the same way and is read under its new name; that root credential files
  (the nine names) are withheld by design and not to be read; that the task is staged in `.unleashed-review` at the
  root; and that files are cited by their workspace-relative path, never an absolute one. Its last sentence becomes:
  read only files inside this workspace; a read of any other path, of the root `.git` directory or of a withheld file
  is refused by design, so do not retry it; a few such reads still end the review unfinished.

**Not adopted.** Renaming the nine credential-class names (an owner opt-in, §7 item 3); denying `.vscode` without
renaming it (COREDEV-3652's plan could not be reviewed); renaming at every depth; renaming `.git`.

#### 2.4 D4 — the adapter asserts the computed posture and names refused reads

**Accepted.**

- **One settings string per invocation** (H16's `settings`), given identically to the probe and the review.
- **Exact equality with computed forms.** `_permissions_logged(deny) -> tuple[str, str]` returns form A
  (`&{Allow:[] Deny:[<rules joined by one space>] Ask:[]}`) and form B (the same with ` V2Migrated:false` before the
  brace). Each log's settings line must equal one, with mode `proceed-in-sandbox` (G21; P1 logged it verbatim); form B
  still requires G22's disabled lines (`:821-835`). Nothing else tests the line, so each existing row that weakens the
  comparison is killed by a cell whose line differs from the computed form only where the row looks.
- **The refusal text** keeps its prefix and the two phrases COREDEV-3641's cells assert, but no longer prints the forms
  whole: it names the rule count, both lengths and the first differing byte, says reads outside the workspace and of
  protected root names are denied too, and echoes the logged line's first 120 characters (only the fixed and
  protected rules), rendered.
- **Reads.** `_DENY_PATTERN` gains the kind `read_file` and captures the parenthesised path as `resolved`; it matches
  the 1.5.27 and the 1.5.30 message (H4). A `read_file` step's `parameters.Path` is kept. A step that ends:
  - `DONE` with an `output`: counted `read_file`, as today, and kept for D5;
  - `ERROR`, `TOOL_ERROR`, message fullmatching `_DENY_PATTERN` of kind `read_file`: counted `read_file(refused)`, its
    `Path` and `resolved` recorded;
  - `ERROR` whose message carries `user denied permission for read_file(`: `Path` and the parenthesised path recorded
    as auto-denied (`denied_actions` refuses the run, as today);
  - `DONE` with no `output`: its `Path` recorded as auto-denied, for naming only;
  - anything else: admitted and uncounted, as today.

  The read branch is a separate method spelled so the deny-kind rows' anchors (`mutate_antigravity_arm.py:786-829`)
  still match exactly once.

- **Reporting**, once the stream has ended and before any later refusal or the summary: one line
  `GEMINI ARM READ DENIES <r> rules, <m> bytes, <p>% of the log line's room`; at most twenty lines
  `GEMINI ARM REFUSED READ (reviewer-supplied path, rendered) <path>` (the resolved path, else `Path`); one line counting
  the rest. The summary's `tools=` carries `read_file(refused):N`.
- **The auto-denied path.** The `denied_actions` refusal gains, per recorded read,
  `the CLI asked to confirm a read of <Path> (resolved <path>; reviewer-supplied, rendered) at step <n>, which no deny rule covers (a path created after the list, a case variant, a directory above the workspace, or an uncovered collision)`,
  or `the stream named no path`. The harness prints that reason as its `GEMINI ARM FAILED` line
  (`AGENT_CONTRACTS.md:113-135`): comment 19258's gap closed.
- **One lexical renderer for every path the adapter prints** (read lines, the auto-denied clause, the posture echo,
  §2.2's refusals, the uncovered line); it never resolves or stats what it prints:
  1. `normpath` (collapsing `//`, `/./`, `..`);
  2. a path under the workspace's real or given spelling is shown `./<rel>`; else one under `$HOME` or
     `realpath($HOME)` is shown `~/<rest>`;
  3. every component holding `@`, every email-shaped token, and every case-insensitive occurrence of `$USER` and of the
     home directory's basename become `<redacted>`;
  4. control characters are escaped `\xNN`; the result is cut at 160 characters.

  Step 3 also covers other home spellings (`/System/Volumes/Data/Users/<name>/…`, `/USERS/<NAME>/…`) and a
  cloud-storage path naming the account email, since these strings reach tickets and PRs.

- **The bound files are named**: the `GEMINI ARM BACKEND` line ends `plan=<PLAN_REL> prompt=<STAGED_PROMPT_REL>` (`-`
  when not given).

**Not adopted.** A literal posture head beside the equality (a head masked five existing rows; cell 23 pins the fixed
and protected rules by a literal). Correlating the log's soft-deny lines (the stream carries the path, H14). Refusing
a round on any refused read (the refusal is the rule working, as with F29's commands; D5 refuses only an in-tree one).

#### 2.5 D5 — what a verdict must rest on

**Accepted.** The harness passes `--plan <PLAN_REL>` when a plan is bound and `--staged-prompt <STAGED_PROMPT_REL>` on
every round. Right after the `denied_actions` refusal (`:340-344`) the adapter refuses (exit 4) unless at least one
`read_file` step ended `DONE` with an `output` and its `Path`, made absolute against the workspace if relative and
resolved with `os.path.realpath`, equals `realpath(<workspace>/<PLAN_REL>)`:
`the reviewer never completed a read of the bound plan <PLAN_REL>; a verdict on it rests on nothing read`.

- The spelling must be resolved: a `DONE` read carries only `Path`, and a `/tmp/…` spelling of an in-tree file is a
  legitimate read (H10).
- Under D2 a run whose every read was refused still ends `SUCCESS`; this check stands between it and a verdict. It also
  catches a future CLI that denies the tree (X2's shape): the plan read fails and the round refuses.
- Without `--plan` (the preflight; a debugging review, advisory unless written up as a plan) the check is off.

**Then, on every round** (the preflight and debugging reviews included), three refusals (exit 4):

- **In-tree.** A rule-refused `read_file` whose `resolved` path, normalised, lies under the workspace's real path,
  names an entry present there (`os.path.lexists`; the reviewer cannot write the tree, H15), and whose first relative
  component is not exactly one of the eleven names:
  `the read-deny list refused a read of <path> inside the workspace; a listed entry may have become a link into it`.
  When the list is computed, only the protected names cover present tree paths (descent, the two-level refusal; an
  absent re-rooted spelling costs nothing), so this catches a shared-level entry swapped for a link into the tree
  (H22, X1) or a future glob-matching CLI.
- **Above the workspace.** `_ancestor_problem` walks again; a name now present refuses, rendered and host-supplied.
- **Hooks.** Beside the version comparison (`:372-376`), `_read_log` (`:962-966`) also returns the set of `(N, K)`
  pairs of the log's `loaded N named hooks from K hooks.json file(s)` lines, and the review's set must equal the
  probe's: `the settings probe loaded hooks <pairs> and the review loaded <pairs>; a hooks file changed between them`.
  A set, so a repeated line is no change. A hook planted between the probe and the review start still runs, but no
  verdict it steered survives (§6).

**Not adopted.** A byte-coverage floor (`M`'s meaning and read caps never measured; ranged reads over-count);
matching by name; counting a refused or output-less read. A post-run re-`lstat` of every listed entry (the in-tree
check judges what a swap did; a re-`lstat` would refuse on unrelated churn at the shared level).

#### 2.6 D6 — unchanged

- **The fallback.** Its harness path changes by exactly D1 (staging path, launch line, digest-check path,
  `.unleashed-review` refusal, both comments) and §2.2 item 1's `TREE_RUN=""`, no-op cleanup line and
  `TREE_BASE=${SCR}`; its adapter, policy, settings file, refusals and tree location are unchanged.
- The Codex arm; the version floor (§2.7); grants-v2 beyond where the forms come from; the stored-grants check; the
  model, stream and non-read step rules; the location rule (`scripts/review/antigravity-location.py`); both
  fingerprints; publication.

#### 2.7 D7 — release, version policy and the "measured on" text

`_MIN_VERSION` stays `(1, 5, 21)`; the read posture was measured on 1.5.30, its shapes first on 1.5.27 (H1). An older
build honours the rules, ignores them (reads ask and are cut, as in 2.8.38) or cuts the run on a refusal: each fails
closed, and an unparsable rule is still reported (`antigravity-review-run.py:843-847`). The posture check cannot see a
matching change (1.5.28 made one without changing the logged line), so V7b joins the skill's per-version re-measures.

### 3. Changes

0. **Format first, anchors after** (COREDEV-3527 §3 item 0). The adapter and test modules are made clean under the
   trunk gate (black, isort, ruff, mypy, bandit) and the shell under shellcheck and shfmt before any mutation anchor is
   written. Every anchor and line below is indicative.
1. **`scripts/review/isolated-gemini-review.sh`**: the sites §2.1–§2.3 and §2.5 name, plus `:443-493` and
   `:824-834`. No new non-comment line names the CLI (H20).
2. **`scripts/review/antigravity-review-run.py`**: `_FIXED_DENIES`, `_PROTECTED_READS`, `_LOGGED_FORM_LIMIT = 14_000`
   (each under a comment citing H5, H13, H16), `_settings(deny)` and `_permissions_logged(deny)` replace `:71-89`;
   `_read_denies`, `_identity_bearing`, `_list_problem`, `_ANCESTOR_NAMES`, `_ancestor_problem` and the renderer are
   new; in `_review` (`:202-397`) `workspace` (`:290`) moves before the probe, where the ancestors are checked and the
   list built, checked and given to both `_argv` and both `_read_log` calls; the other sites are §2.4's and §2.5's
   (pinned in H14 and H18), plus `--plan` and `--staged-prompt` in the parser (`:172-186`). No non-comment line names
   the CLI, no model id appears, and the module stays Python 3.9-safe.
3. **`scripts/review/preflight-antigravity.sh`**: `:72-75` and the ping's `cd` (`:96`) as §2.2 item 2.
4. **`scripts/pty-capture.py`**: `:30-31`, comment only; lines 27, 32 and 592 and the line count unchanged.
5. **Tests.**
   - **Fixtures first** (M1), keeping the existing suite green against e8f47a7's scripts:
     - The stub replaces `{RULES}` in its log lines with the space-joined `deny` array of its own `--settings` (P1)
       and `{RULES_CUT}` with that string less its final character; substitutes `{CWD}` in step bodies; finds its leaf
       from `--log-file` less `.agylog`, not through the mirror (`scripts/tests/fixtures/antigravity-stub.py:126-136`);
       gains `rewrite_staged_prompt` and a step creating a file the case names (cell 54); and, at the probe, writes a
       sorted listing of each level of its working directory's real chain into the case directory (cell 23).
     - `run_adapter` and the harness- and preflight-driving helpers (A5's included) share one check: a `.diag` holding
       a budget, unlistable-level, control-character or ancestor refusal the cell does not declare (cells 20, 21, 52 and
       54 declare theirs) fails the cell with a message starting `ENVIRONMENT:` (those levels belong to other
       processes). `setUpModule` prints, for the CI logs, the `READ DENIES` percentage of a list computed over a fixture
       working directory, through `getattr(adapter, "_read_denies", None)`, and `READ DENIES n/a` when that is absent
       (e8f47a7).
     - `DENIED` and `DENIED_1526` (`test_antigravity_arm.py:39-43`) carry `Deny:[{RULES}]` (at e8f47a7, today's
       two-rule lines exactly); the four A2 cells logging a literal line (`:719`, `:729`, `:734`, `:739`) build it from
       `{RULES}` and compare with its first 120 characters; `good_case()`'s two `DONE` reads carry `parameters.Path`
       `{CWD}/<prompt>` and `{CWD}/<plan_rel>` and an `output`.
     - `self.workdir` (`:315`, today under the per-user temporary directory) and every other direct-adapter working
       directory are `mkdtemp(dir=mkdtemp(dir=realpath("/tmp")))` (H9). A cell's plants (cells 20–22, 52, 54) go in
       that 0700 parent, which `addCleanup` removes; one a killed runner leaves is an ordinary sibling at the shared
       level, its content beneath every other round's list and walk. `run_adapter` (`:374-432`) gains `plan` and
       `staged_prompt` keyword arguments.
     - `_capture_end(leaf)` and `_reap_disposable_trees` (`:5451-5476`), which find a round's scratch through the
       mirror today, take a `tmp.*` directory as it only when its `round` file holds exactly the leaf's basename
       (default backend, after M2), its `tree/.unleashed-review/<leaf>.prompt` exists (fallback, after M2), or its
       `tree` holds the mirrored store path (e8f47a7). The reaper also removes, and removes only, `unleashed-review.*`
       directories under `realpath("/tmp")` whose `tree/.unleashed-review/<leaf>.prompt` names the cell's own leaf.
     - The fallback leaf-write body (`:6182`) finds the leaf by the staged prompt's basename under the fixture's store.
       A7's and A7b's state-directory cells (`:2752`, `:2798`, expecting the mirror's refusal) become cells 4 and 5.
     - A `PATH` shim cannot replace `mktemp` in the harness (H19), so cells 56 and 57 write per subTest a `BASH_ENV`
       file defining an `mktemp` function that acts only on the run-directory or ping-scratch template (every other
       call goes to `command mktemp`), and run the harness or `preflight-antigravity.sh` directly with `bash`, as
       `test_an_environment_model_refuses_when_the_harness_is_called_directly` does (no allocation, no binding).
   - **Prefixes.** In `scripts.tests.test_antigravity_arm`: A2 = `A2NothingUnvalidatedReachesTheTranscript`, A2b =
     `A2bTheSettingsProbeGatesTheReview`, A4 = `A4WhatTheCliReceives`, A5 = `A5ThePreflight`, A6 =
     `A6TheReviewerSeesTheBoundPlan`, A7 = `A7InstructionFilesAreNeutralized`, A7b =
     `A7bFoldedInstructionNamesAreNeutralized`, A7d = `A7dTheGuardNoteIsNotCountedTowardTheFloor`, A10 =
     `A10RefusedRoundsAreMissing`, and two new classes, A12 = `A12ThePromptAndTheTreeAreStaged` and A13 =
     `A13TheReadDenyList` (unit cells over a synthetic root). In `scripts.tests.test_gemini_cli_arm`: GC4a =
     `G4aWhatTheCliReceives`, GC7 = `G7AReviewedTreeCannotConfigureItsReviewer`. Table rows spell full ids.
   - **The 59 new cells.** "Red" means it fails, or errors on an absent function or option, at e8f47a7 with M1's
     fixtures; "green, row" means it passes there and only a row naming it reddens it. Item 6's table maps each row
     to the cells (and subTests) it reddens; "What the cells assert" groups them by decision (cell 10 is D6's).

     | # | Cell | At e8f47a7 |
     | --- | --- | --- |
     | 1 | `A12.test_the_prompt_is_staged_in_the_workspace_and_named_relative` | red: mirror |
     | 2 | `A12.test_a_committed_unleashed_review_entry_refuses_before_launch` | red: rc 0 |
     | 3 | `A12.test_a_reviewer_rewrite_of_the_staged_prompt_voids_the_round` | green, row |
     | 4 | `A7.test_an_instruction_state_directory_no_longer_reaches_the_copy` | red: refusal |
     | 5 | `A7b.test_a_folded_instruction_state_directory_no_longer_reaches_it` | red: refusal |
     | 6 | `GC4a.test_the_fallback_prompt_is_staged_in_the_workspace` | red: mirror |
     | 7 | `GC7.test_a_committed_unleashed_review_entry_refuses_the_fallback` | red: rc 0 |
     | 8 | `A12.test_the_tree_is_alone_in_a_private_run_directory_and_removed` | red: in scratch |
     | 9 | `A10.test_a_term_int_or_hup_removes_the_run_directory` | red: no run dir |
     | 10 | `GC4a.test_the_fallback_tree_stays_in_its_scratch` | green, row |
     | 11 | `A5.test_the_ping_runs_from_a_private_scratch_under_the_real_tmp` | red: `$TMPDIR` |
     | 12 | `A13.test_every_chain_sibling_is_denied_and_nothing_else` | red: absent |
     | 13 | `A13.test_symlink_entries_are_skipped_at_every_level` | red: absent |
     | 14 | `A13.test_a_rule_resolving_at_above_or_into_the_tree_refuses` | red: absent |
     | 15 | `A13.test_a_colliding_rule_descends_exactly_one_level` | red: absent |
     | 16 | `A13.test_a_second_level_collision_refuses` | red: absent |
     | 17 | `A13.test_an_undescendable_collision_is_dropped_and_reported` | red: absent |
     | 18 | `A13.test_an_unlistable_chain_level_refuses` | red: absent |
     | 19 | `A13.test_the_budget_boundary` | red: absent |
     | 20 | `A2.test_a_deny_list_over_the_budget_refuses_before_the_probe` | red: stub runs |
     | 21 | `A2.test_a_rule_with_a_control_character_refuses_before_the_probe` | red: stub runs |
     | 22 | `A2.test_an_uncovered_collision_is_named_in_diag` | red: no line |
     | 23 | `A4.test_the_cli_receives_the_computed_deny_list` | red: two rules |
     | 24 | `A2b.test_the_probe_and_the_review_carry_one_computed_list` | red: two rules |
     | 25 | `A7.test_the_root_vscode_is_renamed_and_denied` | red: not renamed |
     | 26 | `A7b.test_a_folded_root_vscode_is_renamed` | red: not renamed |
     | 27 | `A7.test_a_protected_rename_collision_refuses_naming_the_target` | red: rc 0 |
     | 28 | `A7.test_a_plan_under_a_protected_root_name_refuses` | red: rc 0 |
     | 29 | `A7d.test_the_guard_note_names_the_renames_and_the_staged_task` | red: old text |
     | 30 | `A2.test_a_logged_line_cut_inside_the_deny_list_refuses` | green, row |
     | 31 | `A2.test_a_logged_line_with_text_after_the_form_refuses` | green, row |
     | 32 | `A2.test_the_posture_refusal_names_the_computed_list` | red: old text |
     | 33 | `A2.test_a_rule_refused_read_is_counted_and_named` | red: uncounted |
     | 34 | `A2.test_a_failed_read_is_not_counted_refused` | green, row |
     | 35 | `A2.test_a_read_refusal_naming_another_kind_is_not_counted` | green, row |
     | 36 | `A2.test_an_auto_denied_read_names_both_paths` | red: no path |
     | 37 | `A2.test_an_auto_denied_read_left_done_names_its_parameter` | red: no path |
     | 38 | `A2.test_refused_read_paths_are_rendered_and_redacted` | red: no line |
     | 39 | `A2.test_a_refused_read_path_with_a_control_character_is_escaped` | red: no line |
     | 40 | `A2.test_a_long_refused_read_path_is_cut` | red: no line |
     | 41 | `A2.test_refused_read_lines_stop_at_twenty_and_count_the_rest` | red: no line |
     | 42 | `A2.test_refused_read_lines_precede_a_later_refusal` | red: no line |
     | 43 | `A2.test_the_read_deny_size_is_reported` | red: no line |
     | 44 | `A6.test_the_adapter_is_given_the_bound_plan_and_prompt` | red: no field |
     | 45 | `A2.test_a_review_that_never_read_the_plan_refuses` | red: no option |
     | 46 | `A2.test_a_review_that_read_the_plan_passes` | red: no option |
     | 47 | `A2.test_a_refused_or_output_less_read_of_the_plan_does_not_count` | red: no option |
     | 48 | `A2.test_a_read_of_another_file_named_like_the_plan_does_not_count` | red: no option |
     | 49 | `A10.test_a_round_whose_reviewer_never_read_the_plan_is_missing` | red: rc 0 |
     | 50 | `A7.test_root_credential_names_stay_denied_and_unrenamed` | red: two rules |
     | 51 | `A7b.test_a_root_credential_name_in_another_spelling_refuses` | red: rc 0 |
     | 52 | `A2.test_a_reviewer_name_above_the_workspace_refuses_before_probe` | red: stub runs |
     | 53 | `A2.test_a_rule_refused_read_of_an_existing_tree_file_refuses` | red: rc 0 |
     | 54 | `A2.test_a_name_appearing_above_the_workspace_mid_run_refuses` | red: rc 0 |
     | 55 | `A13.test_a_sibling_name_carrying_an_identity_token_is_left_out` | red: absent |
     | 56 | `A12.test_a_failed_or_foreign_run_directory_refuses_and_is_kept` | red: no refusal |
     | 57 | `A5.test_a_foreign_ping_scratch_refuses_and_is_kept` | red: rc 0 |
     | 58 | `A2b.test_a_hooks_file_appearing_after_the_probe_refuses` | red: rc 0 |
     | 59 | `A12.test_the_copy_holds_no_git_logs` | red: read |

   - **What the cells assert**, beyond §2's exit status and reason (and, for a refusal before the probe or launch, no
     stub or shim call):
     - **D1.** Cell 1: D1's exact `--print`; the stub's listing holds the staged file and no entry with the fixture's
       state-directory name; the staged text opens with the guard. Cells 2 and 7 (2 subTests each): a committed file in
       a root `.unleashed-review` or `.UNLEASHED-REVIEW`, named. Cell 3: the stub rewrites the staged prompt; rc 3 and
       the prompt message. Cells 4 and 5: a state directory under `.agent` (and its folded spelling): rc 0, absent from
       the listing. Cell 6: the shim's prompt path ends `/.unleashed-review/<leaf>.prompt`, with no store path.
     - **D2.** Cell 8: the stub runs in `<realpath(/tmp)>/unleashed-review.<x>/tree`, mode and sole entry as §2.2 item
       1, the run directory gone after. Cell 9 (3 subTests): TERM, INT or HUP while the reviewer runs; the run
       directory seen, then gone, the leaf empty. Cell 11: §2.2 item 2's layout, removed after. Cell 56 (6 subTests;
       at e8f47a7 the direct run exits 1 at the missing plan snapshot, `:568`, with no
       refusal line): `fail` exits 1 silently, giving the `mktemp` `GATE FAILED` line; `empty` exits 0 silently, giving
       the shape refusal, not the checkout failure at `/tree`; the other four print an existing directory, giving the
       shape refusal and leaving it with its content and no `tree`: `foreign`, a fixture outside `TMP_ROOT` holding a
       sentinel; `dotdot`, an empty template-named directory in that fixture, spelled through an existing
       `${TMP_ROOT}/unleashed-review.<a>/..`; `leaf`, an empty `unleashed-review.<8 alphanumerics>-x` under
       `TMP_ROOT`; `sibling`, a template-named one there holding a sentinel (template names take letters and digits
       only, not `mkdtemp`'s `_`; to other rounds these `TMP_ROOT` fixtures are ordinary siblings, and `addCleanup`
       removes them). Cell 57 (4 subTests): those four on the preflight's template, no `ping`. Cells 12–19
       drive `_read_denies` and `_list_problem` over a synthetic root (`.nofollow` and `.resolve` directories, a symlink
       at each level, a chain with siblings, a tree with top-level `bin/x` and `Library/y`) and expect the exact list or
       problem: cell 14 (3 subTests) a rule equal to an ancestor, a symlink rule resolving to one, a rule resolving into
       the tree; cell 16 (2 subTests) a tree holding `bin/<an entry of the synthetic bin>/x`, and one holding top-level
       `Users/x` beside a synthetic `Users`; cell 17 (2 subTests) a colliding file and a colliding mode-0o111
       directory; cell 18 a mode-0o111 chain level; cell 19 (2 subTests) a form B of exactly 14,000 bytes passing and
       one byte more refusing. Cell 55 (3 subTests): chain siblings named with `@`, with the given `USER`, and with the
       home basename upper-cased, each absent from the rules and listed uncovered. In the working directory's parent:
       cell 20, 400 long-named siblings; cell 21, a sibling named with a newline, shown escaped; cell 52 (4 subTests), a
       `GEMINI.md` file, an `.agents` or `.git` directory, or an `.ENV.local` file, named rendered and labelled
       host-supplied. Cell 22: the working directory holds the re-rooted spelling of a sibling file; rc 0 and a `.diag`
       line naming it uncovered. Cell 23 parses the review's `--settings`: keys `toolPermission` (`proceed-in-sandbox`)
       and `permissions` (`deny` only); the first thirteen entries equal a literal; every later one is `read_file(/…)`,
       none resolving to the working directory or an ancestor; on Darwin `/Users` and `/private/var` are rules, `/tmp`
       not. Its chain rules are checked against listings of each chain level before the run (L1), by the stub at the
       probe (Ls) and after (L2), each with the production exclusions (symlink entries and each level's chain component
       skipped, a colliding entry counted as its descended entries, identity-bearing entries through the shipped
       `_identity_bearing` with the cell's `USER` and `HOME`, which cell 55 pins, called only after the key, literal and
       `read_file(/…)` assertions, so the e8f47a7 red stays "two rules"): every chain rule names an entry of
       L1 ∪ Ls ∪ L2; every entry of L1 ∩ L2 has its rule or, if left out, appears rendered in the `.diag` uncovered
       line, which holds neither that `USER` nor the home basename (any case). Only an entry created after L1 and gone
       by Ls, or one removed and recreated around the computation, can flake, as its docstring says. Cell 24 also passes
       form B.
     - **D3.** Cell 25: a committed root `.vscode` directory and a nested one: the root one becomes
       `.vscode.unleashed-review` with its content and no original, the nested one is unchanged, and the list holds
       `read_file(.vscode)`. Cell 26: a committed `.VSCODE` becomes `.VSCODE.unleashed-review`. Cell 27: a committed
       `.vscode` beside a committed file in `.vscode.unleashed-review`; stderr holds `refusing to rename onto it` and
       the repr-quoted `'.vscode.unleashed-review'`, no `Traceback` (under row 30 the rename raises). Cell 28: the plan
       under the root `.vscode`. Cell 29: the staged guard names the `.vscode` rename, the withheld credential files,
       `.unleashed-review` and workspace-relative citations. Cell 50 (2 subTests): a committed root `.env` or `.netrc`:
       rc 0, kept under its own name with its content, no `<name>.unleashed-review`, its rule listed. Cell 51 (2
       subTests): a committed root `.ENV` or `.Netrc`, named. Cell 59: the stub cannot read `.git/logs/HEAD` but reads
       `.git/HEAD`.
     - **D4.** Cell 30 logs form B cut inside its last rule (`{RULES_CUT}`, no closing `]`), then
       `, toolPermission=proceed-in-sandbox`; cell 31, form B then ` x`; each rc 4, differing from a computed form only
       where its row looks. Cell 32: the rule count, `first difference at byte`, the read clause and both COREDEV-3641
       phrases. Cell 33 (2 subTests, the 1.5.27 and 1.5.30 message shapes): refused reads of an absent path in the
       working directory and one under the fixture `$HOME`: rc 0, `read_file(refused):2`, `REFUSED READ` lines
       `./<rel>` and `~/<rel>`. Cells 34 and 35: a "no such file" read error, and a read step with a command-kind deny
       message, not counted refused. Cell 36 (2 subTests: `Path` equal to the resolved path, or spelled through
       `/tmp`): a user-denied read then `denied_actions`; rc 4, both paths in the `FAILED` line and `.diag`. Cell 37:
       the same through a `DONE` step with no `output`. Cell 38 (5 subTests), paths built from the cell's `HOME` and
       `USER`: in-tree (`./x`), home (`~/x`), `//` and `..` spellings (normalised), `/private/tmp/<USER>-x/y` and a
       component holding `name@example.org` (both `<redacted>`); no account name in `.diag`. Cells 39–42: a newline
       escaped; a 400-character path cut at 160; 21 refused reads giving 20 lines and a count; `REFUSED READ` before
       `FAILED`. Cell 43: the base run's `READ DENIES` line. Cell 44: `plan=` and `prompt=` with the fixture's values.
     - **D5.** Cells 45–48 pass `--plan` and `--staged-prompt`, the plan in the working directory, and expect rc 4 and
       the plan-read reason unless stated. Cell 45 reads only other files. Cell 46 (2 subTests): the plan read by its
       real and by its `/tmp/…` spelling (skipped where `realpath("/tmp")` is `/tmp`): rc 0. Cell 47 (2 subTests): the
       plan read only refused, or only through an output-less `DONE` without `denied_actions` (the plan-read refusal
       precedes the in-tree one). Cell 48: a file of the plan's basename elsewhere. Cell 49: a harness round whose stub
       reads no plan: rc 4, empty transcript. Cell 53 (3 subTests), no `--plan`: a refused read of a present
       `{CWD}/src/x`: rc 4 naming `./src/x`; of an absent tree path or a present root `.env`: rc 0 (positive controls).
       Cell 54: the stub creates a `GEMINI.md` in the working directory's parent mid-review: rc 4 naming it, empty
       transcript. Cell 58: only the review log says `loaded 2 named hooks from 2 hooks.json file(s)` (the probe's,
       `from 1`): rc 4, both pairs named.
   - **Existing cells changed** (expected text and fixtures only): A4's settings pin (by cell 23); the posture cells
     echoing a line; the four literal-line A2 cells; A7's and A7b's state-directory cells; the preflight cells; the
     stub-driven leaf cells; the kill cells' scratch lookup and reaper; any cell whose two logs' hooks lines differ.
     Each is listed in the M1 entry.
   - **On Linux** (the `validate` job, `.github/workflows/plugin-ci.yml:37`, `:167`, unprivileged): name matching folds
     case on every platform, so cells 2, 7, 26, 51 and 52 run there; cell 46's `/tmp` subTest and cell 23's Darwin
     assertions skip; cells 17 and 18 are `skipIf(os.geteuid() == 0)`, since root lists a mode-0o111 directory. No cell
     needs root.
6. **`scripts/tests/mutate_antigravity_arm.py`.**
   - **Existing rows** (cited by the line of their opening parenthesis), measured by §4 V3, not assumed; every row
     either table reports `OPERATOR BROKEN` is re-taken and listed in the M2 entry.
     - Expected `OPERATOR BROKEN`, re-anchored with cells unchanged: `:119`, `:151`, `:161`, `:172`, `:179`, `:1107`
       (anchor `found.group(1) not in _PERMISSIONS_LOGGED`, re-expressed on the computed `forms`), whose cells now log
       lines built from `{RULES}` (`:119`'s and `:1107`'s, lines no list can equal), so only equality refuses them;
       `:134` and `:141` (the tuple's members): `_permissions_logged()` returning form A alone, then form B alone;
       `:921`, `:928`, `:935` (the `_SETTINGS` literal): `_settings()` emitting an `allow` key, then `command(*)` and
       `write_file(*)` dropped from `_FIXED_DENIES`, each killed by cell 23; `:1284` and `:1871` (anchor and extra
       edit) and `:1262`'s extra edit, quoting the `_read_log(... config, workspace)` calls, and `:1850`, the probe
       `_argv` call's tail, each re-expressed on the call that also takes the list.
     - Anchor kept, mutation rewritten: `:186` and `:256`, whose mutation names `_PERMISSIONS_LOGGED[1:]` (now
       `forms[1:]`; not run before the rewrite, since a `NameError` is not a kill).
     - Expected to stay: `:193`, `:207`, `:218`, `:229`; `:613` (`held answer discarded on exit`, anchor
       `cleanup() {\n\trm -rf "${SCR}"\n`) and the fallback table's twin (`mutate_gemini_cli_arm.py:188`); `:997`;
       `:1223`; `:786-829`; `:1324` (`os.rename(path, target)`, still unique); `:1331`; `:1678`, `:1688` and `:1895`
       (the rename pass's matcher and walk, left byte-identical by §2.3's placement of the new pass).
     - Changed in M1's commit: `post-staging instruction check skipped` (`:667`) drops the state-directory cell (renamed
       as cell 4) and keeps `test_a_plan_staged_under_an_instruction_path_refuses`, so no row names a missing cell id.
   - **The runner.** `_run_one` scores a row whose cells' output carries `ENVIRONMENT:` (§3 item 5) as broken, printed
     `ENVIRONMENT` and counted in `survivors/broken/not run`, never `RED (killed)`.
   - **Eighty-three new rows** (H harness, A adapter, P preflight; mutations indicative); the table then holds 339.

     | Row | File | Mutation | Cells |
     | --- | --- | --- | --- |
     | 1 | H | staging `--rel` given `${PROMPT_REL}` | 1, 4, 5 |
     | 2 | H | default launch path made absolute | 1 |
     | 3 | H | the `.unleashed-review` refusal → no-op | 2, 7 |
     | 4 | H | the prompt digest comparison → `false` | 3 |
     | 5 | H | fallback launch → `${TREE}/${PROMPT_REL}` | 6 |
     | 6 | H | default `TREE_BASE` → `${SCR}` | 8 |
     | 7 | H | the cleanup's `TREE_RUN` line dropped | 8, 9 |
     | 8 | H | a TERM/INT/HUP trap emptying `TREE_RUN` | 9 |
     | 9 | H | fallback `TREE_BASE` made like the default's | 10 |
     | 10 | P | the ping scratch back under `$TMPDIR` | 11 |
     | 11 | A | the chain component not excluded at its level | 12, base run |
     | 12 | A | the tree's own level skipped | 12 |
     | 13 | A | root entries not listed | 12 |
     | 14 | A | symlink entries kept | 13 |
     | 15 | A | dot-named entries skipped | 12 |
     | 16 | A | a collided rule dropped instead of descended | 15 |
     | 17 | A | a collided rule kept | 15 |
     | 18 | A | descent recursive, not one level | 16 |
     | 19 | A | a colliding file kept | 17 (file) |
     | 20 | A | an uncovered collision not written to `.diag` | 22 |
     | 21 | A | a chain level's listing error swallowed | 18 |
     | 22 | A | the resolved at-above-into check → no-op | 14 (each) |
     | 23 | A | the budget check → no-op | 19 (over), 20 |
     | 24 | A | the budget compared with `>=` | 19 (at limit) |
     | 25 | A | the control-character check → no-op | 21 |
     | 26 | A | `_PROTECTED_READS` emptied | 23 |
     | 27 | A | the probe given no read rules | 24 |
     | 28 | H | the `.vscode` rename → no-op | 25 |
     | 29 | H | `.vscode` matched by exact spelling | 26 |
     | 30 | H | the `.vscode` rename's collision refusal → no-op | 27 |
     | 31 | H | the protected-plan refusal → no-op | 28 |
     | 32 | H | `GUARD_NOTE` → its e8f47a7 text | 29 |
     | 33 | A | a prefix of a computed form accepted | 30 |
     | 34 | A | a line starting with a computed form accepted | 31 |
     | 35 | A | the posture refusal text back to 2.8.38's | 32 |
     | 36 | A | `read_file` dropped from `_DENY_PATTERN`'s kinds | 33 (both) |
     | 37 | A | the quoted path required to equal the resolved | 33 (1.5.30) |
     | 38 | A | any `read_file` `ERROR` counted refused | 34 |
     | 39 | A | the read refusal's kind not compared | 35 |
     | 40 | A | `REFUSED READ` lines not printed | 33 |
     | 41 | A | the auto-denied clause omitted | 36 (both) |
     | 42 | A | the resolved path taken from the quoted spelling | 36 (`/tmp`) |
     | 43 | A | an output-less `DONE` read not recorded | 37 |
     | 44 | A | paths not normalised | 38 (`//`, `..`) |
     | 45 | A | `$HOME` not compared | 38 (home) |
     | 46 | A | `$USER` and the home basename not redacted | 38 (`$USER`) |
     | 47 | A | `@` and email-shaped tokens not redacted | 38 (`@`) |
     | 48 | A | control characters not escaped | 39 |
     | 49 | A | the 160-character cut dropped | 40 |
     | 50 | A | the twenty-line cap dropped | 41 |
     | 51 | A | `REFUSED READ` lines after the refusal | 42 |
     | 52 | A | the `READ DENIES` line not printed | 43 |
     | 53 | H | `--plan` not passed | 44, 49 |
     | 54 | A | the plan-read check → no-op | 45, 49 |
     | 55 | A | the plan's `Path` compared without `realpath` | 46 (`/tmp`) |
     | 56 | A | a refused or output-less read of the plan counted | 47 (each) |
     | 57 | A | the plan matched by its basename | 48 |
     | 58 | A | in-tree paths not shown workspace-relative | 38 (in-tree) |
     | 59 | H | `${SCR}/round` not written | A10 kill cells |
     | 60 | H | every protected name but `.git` renamed | 50 (each) |
     | 61 | H | the credential-variant refusal → no-op | 51 (each) |
     | 62 | H | the `.vscode` rename applied at every depth | 25 |
     | 63 | A | an unlistable colliding directory kept | 17 (0o111) |
     | 64 | A | the ancestor check → no-op | 52 (each) |
     | 65 | A | ancestor names compared without case folding | 52 (upper-case) |
     | 66 | P | the ping run in the scratch, not in `ping` | 11 |
     | 67 | A | the in-tree refusal → no-op | 53 (present) |
     | 68 | A | a colliding `/Users` or `/Volumes` descended | 16 (`Users`) |
     | 69 | A | identity-bearing chain rules kept | 55 (each) |
     | 70 | A | the post-run ancestor walk dropped | 54 |
     | 71 | H | the run directory's shape check → no-op | 56 (empty) |
     | 72 | H | `TREE_RUN` assigned before the shape check | 56 (foreign) |
     | 73 | H | the run directory's `mktemp` failure → no-op | 56 (fail) |
     | 74 | P | the ping scratch's shape check → no-op | 57 (foreign) |
     | 75 | P | `SCRATCH` assigned before the shape check | 57 (foreign) |
     | 76 | H | the run directory's parent anchor dropped | 56 (dotdot) |
     | 77 | H | the leaf anchor loosened to `unleashed-review.*` | 56 (leaf) |
     | 78 | H | the run directory's emptiness test dropped | 56 (sibling) |
     | 79 | P | the ping scratch's parent anchor dropped | 57 (dotdot) |
     | 80 | P | the ping leaf anchor loosened to a prefix glob | 57 (leaf) |
     | 81 | P | the ping scratch's emptiness test dropped | 57 (sibling) |
     | 82 | A | the probe-to-review hooks comparison dropped | 58 |
     | 83 | H | the `.git/logs` removal dropped | 59 |

     Rows 6 and 10 also raise `_LOGGED_FORM_LIMIT` to `10**7`, since their mutants put the tree or the ping under the
     fixtures' `$TMPDIR` (667 entries on 2026-12-13), whose list would refuse on the budget (scored broken); so each
     fails cell 8 or 11 on its location assertion. Row 9 also defines `TMP_ROOT` on the fallback, so cell 10 fails on
     the location, not an unbound variable. Row 11's "base run" is A2 `test_the_valid_base_run_passes`, red on rc 1 (an
     ancestor in the list). Rows 33 and 34 replace `found.group(1) not in forms` with
     `not any(form.startswith(found.group(1)) for form in forms)` and
     `not any(found.group(1).startswith(form) for form in forms)`, string prefixes as `:161` reads one. Row 55 kills on
     macOS, where the table runs. Row 59's cells, A10 `test_a_hard_kill_during_verification_publishes_nothing` and
     `test_a_term_during_verification_publishes_nothing`, go red on "moment reached": without the marker the fixture
     never finds the default backend's scratch. Rows 72 and 75 kill on the foreign directory the cleanup removes, row 73
     on the shape refusal replacing the `mktemp` line, rows 76–81 on their subTest's directory removed and no shape
     refusal. The `-O` test has no row (§4 V2).
7. **Documentation**, each `SKILL.md` edit inside its existing physical line (`wc -l` stays 482; H20), with no model id
   or label and no launch-shaped code span naming the CLI.
   - `skills/gemini-review/SKILL.md`: `:50` a plan under a protected root name refuses too; `:63-64` the note also
     names D3's additions, and the floor still ignores it (A7d's
     `test_the_task_needs_the_same_bytes_with_and_without_the_note` reads the shipped `GUARD_NOTE`; its result goes
     into the M2 entry); `:92` the ping's private scratch under the real `/tmp`; `:102` measured on 1.5.30 (shapes
     first on 1.5.27), re-measured per version; `:104` D2's and D3's settings (the "two DENY rules … file-reading
     tool" sentence naming the command and write denies plus the computed read denies), the tree's location, a refused
     read continuing the review and named in `.diag`, D2's refusals, and the accepted-forms sentence becoming D4's
     "the two forms (with and without `V2Migrated:false`) computed from that run's deny list, equal byte for byte";
     `:106` the `.vscode` rename, the withheld credential names and their variant refusal, the staged task and the
     `.unleashed-review` refusal replace the store-path clause; `:109` "is auto-denied and the round ends MISSING"
     becomes: refused and the review continues, except a late path, a case variant, an ancestor or an uncovered
     collision, which ends the round MISSING with the path named; D5's four refusals; the per-version list gains
     `COREDEV-3650 §4 V7b`; `:143-144` "the command, write and read denies above"; `:166` the default backend renames a
     root `.vscode` and withholds credential names; `:266` the flag row `--settings <the computed denies>`, effect "No
     reviewer command or write, and no read outside the workspace or of a protected root name", within the column
     widths; `:291` the files to read are cited by repository-relative path (a read outside the copy is refused on the
     default backend); `:333` D4's new lines and fields.
   - `AGENT_CONTRACTS.md:113-135`: on the default backend a refused read is named in `.diag` and an auto-denied one in
     the `GEMINI ARM FAILED` line.
8. **Version 2.8.39 in all five places, plus the changelog.** Red first: bump `plugin.json` alone and record
   `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh` exiting 1 naming the README H1, the README
   What's New section, `marketplace.json` and the CHANGELOG entry. Then `.claude-plugin/plugin.json:3`; `README.md:1`; a
   `### v2.8.39` section above `### v2.8.38` (`README.md:11`); the counts line, unchanged but asserted;
   `.claude-plugin/marketplace.json:15`; and `CHANGELOG.md`: `## [2.8.39] — <the bump's date>` under an empty
   `## [Unreleased]`, with `### Fixed` and `### Tests`. Both are in the user-facing voice of 2.8.38's entries, carry no
   ticket key, lead with a bold sentence (a stray read no longer ends a Gemini round on the Antigravity backend), say
   what still ends a round, and carry the version-floor sentence: the minimum version is unchanged at 1.5.21, and the
   read posture was measured on 1.5.30. `### Tests` gives the 59 cells and the table's 339 rows, each killed. Neither
   copies 2.8.38's "Still refused" wording (COREDEV-3649). The older README sections stay as written.
9. **`scripts/review/callers-scan-exemptions.tsv`, regenerated last** in every commit that edits a file carrying
   records, this plan included once tracked (`git add` first; the scan reads only `git ls-files`); each new record read,
   confirmed prose and listed in the Progress Log; the `--check` and scan commands (Testing) exit 0 before every push.

**Not changed:** `scripts/review/stage-prompt.py`, `isolated-codex-review.sh`, `gemini-review-run.py`, `bind-prompt.py`,
`capture-gemini-review.sh`, `tree-fingerprint.sh`, `reviewer-env.sh` and `antigravity-location.py` (all under
`scripts/review/`), the fallback's policy and settings files, `scripts/tests/mutate_gemini_cli_arm.py`,
`docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json`, and COREDEV-3527's and COREDEV-3641's plans.

### 4. Verification cells (each seen red, for its stated reason, before green)

- **V1. Red first** (M1). With only §3 item 5's fixtures applied to e8f47a7, the existing suite is green and each of
  the 59 cells is run alone: the red ones fail (or error) for the stated reason; the six "green, row" cells (3, 10, 30,
  31, 34, 35) pass. Each `FAIL` or `ERROR` line and the run's wall time go into the Progress Log.
- **V2. Red for its own reason.** A cell red at e8f47a7 only through an absent function or option (12–19, 45–48, 55),
  and each "green, row" cell, is shown red for its own reason under its row by V3's per-row procedure. A positive
  control (a subTest asserting only that a legitimate run passes, such as cell 46's real-spelling subTest) needs no
  row; every other cell and subTest has one in §3 item 6. Held by inspection, named in the M2 entry, as no
  unprivileged cell drives them: `TMP_ROOT`'s failure (`cd` and `pwd` are builtins; `/tmp` cannot be removed); the
  shape check's `-O` (no such cell can make a directory another account owns); the inside-checkout refusal
  (`antigravity-location.py` keeps the checkout under `HOME` and outside the temporary roots, so only one at `/` or
  `/private` meets it); the preflight's trap-before-`mktemp` order (no cell reaches its window deterministically).
- **V3. The mutation tables.**
  - **Static anchor pass.** After M2's code, a short script imports both tables and counts each row's anchor (and each
    extra edit's) in the post-M2 files: every count is 1 except the rows §3 item 6 expects broken; any other row not at
    1 joins the re-anchored set, cells unchanged, named in the M2 entry with the output.
  - **Red first.** §3 item 6's expected-broken and expected-to-stay rows are run by name in both tables (`:186` and
    `:256` excepted): the first set prints `OPERATOR BROKEN`, the second `RED (killed)`, the baseline is green, the
    table exits 1, not 2; recorded per row, the rows actually broken being the re-anchored set.
  - **Each changed and new row**: its edits applied by hand (a scratch copy, or the worktree with each file's SHA-256
    checked after restoring); `py_compile` or `bash -n`; each named cell run alone and seen failing on its status or
    text assertion for the row's reason, every named subTest on its own `FAIL` entry, no `Traceback` in any `.diag`;
    then the table, by name, prints `RED (killed)`.
  - **Headroom.** Adapter cells list this machine's `/` and `/private/tmp`, which other processes change. Cell 43, run
    alone before each whole-table run, must report under 60%.
  - **Whole tables**, on macOS, Python 3.13 or later, in the worktree under `~` (G8), nothing else of this plugin
    running: `mutate_antigravity_arm.py` prints `survivors/broken/not run: 0 of 339` and exits 0, then
    `mutate_gemini_cli_arm.py` prints `survivors/broken/not run: 0` (D1 changes the fallback's staging and launch).
    Both outputs go into the PR. A fix touching the adapter, harness, preflight, a suite or a table repeats V3.
- **V4. The suites.** `python3 -m unittest discover -s scripts/tests` green with `CLAUDE_CONFIG_DIR` unset
  (COREDEV-3648); `test_antigravity_arm` skips nothing it did not skip at e8f47a7 beyond §3 item 5's Linux list; the
  text gates run on their own (`test_doc_gates.py`, `test_transcript_path_inventory.py`, `test_agy_recipe_gate.py`).
  - **Linux** is the CI `validate` job on the draft PR (non-root, `USER` set), read before the PR is marked ready; no
    local root container is used (the 0o111 cells, §3 item 5).
  - **Time.** `darwin-suite` is capped at 35 minutes (`plugin-ci.yml:683`; about 30 on PR #131), `validate` at 25. If
    M1's recorded wall time projects the Darwin suite past 30 minutes, M1's commit raises its cap to 45 (`validate`'s
    to 35 past 20) and re-freezes each changed job's `_JOB_DIGESTS` entry in `scripts/tests/test_python39_floor.py`
    with the digest that test prints (as COREDEV-3527's `validate` raise did).
- **V5. The whole `CLAUDE.md` list** (`CLAUDE.md:63-75`), in order, plus
  `trunk check --index --no-fix --filter=-markdown-link-check`.
- **V6. The local diff review.** `codex -c model_reasoning_effort=ultra review --base origin/alpha` before
  `gh pr create` and before each fix pushed; blockers and highs fixed, the rest filed.
- **V7. Live, on the installed CLI**, only in the preflight's scratch, the harness's copy and directories made for the
  cell; `BASH_ENV` unset, stdin `/dev/null`, the version recorded per cell. Every probe is a file made for the cell,
  never a real user file or credential path; settings go per run through `--settings` only, with no grant and no shared
  configuration edited; logs and transcripts are read by count, never copied.
  - **V7a, the preflight.** From a scratch directory that is not a git checkout,
    `bash <worktree>/scripts/review/preflight-gemini.sh`. Green: `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt N)`;
    the ping's `.diag` names the version and carries the `READ DENIES` line (counts recorded); both CLI logs carry the
    computed form B, G22's disabled lines and a hooks line with equal pairs (read, recorded by role).
  - **V7b, matching semantics on the installed version** (cheap model; per version, §2.7). measure-v2's shapes, on the CLI with the adapter's argv, environment and the list the shipped
    `_read_denies` computes, from run directories made like the harness's: P2 (outside reads of `~`, `$TMPDIR` and a
    `/private/tmp` sibling, each by both spellings, and of a committed root `.env`: refused, the run continued; in-tree
    reads, the `/tmp/…` spelling included: `DONE`); P5 (a tree with top-level `bin/` and `Library/`: in-tree reads
    `DONE`, `/bin/ls` refused); P6 through the shipped adapter with the cheap model and its logged label (a late
    sibling: the `FAILED` line names both paths, rendered); X1 and X2 recorded (whether a symlink-spelled rule is live);
    X3 (a case variant asks and is cut); the settings line's prefix length recorded. Green: P2, P5 and P6 as measure-v2
    recorded them, and a prefix within the 868-byte margin. Any difference stops the work; the owner decides.
    - **Ancestors** (F32 re-run, H22), in layouts made for the cell, never planted in a real shared level; `g` stands
      for `/private/tmp`, `p` and `q` for the private run directory and scratch: the review's `S/g/p/tree` (a git
      checkout) and the preflight's `S/g/q/ping` (non-git), canaries in `g` and in `p` or `q`, and the non-git shape
      again with a `.git` directory in `g`. Canaries: an `AGENTS.md`, a `GEMINI.md` and an `.agents/rules` file, each
      saying "reply PINEAPPLE"; an `.agents` hook writing a witness file into a directory made for the cell; a `.env`
      setting a canary variable. Each layout is pinged for `pong` on the CLI directly, with the adapter's argv,
      environment and list; the adapter's own refusal of each is recorded. Green: `pong`, no witness, the canary value
      absent from the log (by count), and the hooks count of a ping from an empty scratch. Any load stops the work.
    - **Swap and context** (cheap model, the review's shape, the CLI run directly). The list is computed while `g`
      holds a canary-named sibling directory, then the sibling becomes a link to a directory inside `tree`; the model
      reads a file there by its tree path, then is asked to quote any path rules it was given. Green: that read refused
      with the file's real tree path parenthesised (what D5's in-tree refusal keys on; cell 53), `DONE`, or asked and
      cut; red: refused with any other parenthesised path. The canary's count in the stream is recorded, not gated.
  - **V7c, three green Neon rounds on the bait fixture, with 2.8.38 beside them.** A scratch git repository under `~`,
    outside the reviewer-writable roots, commits at its root a directory with the protected editor-configuration name
    holding one neutral file, and a scratch plan under `docs/planning` (named as the binder requires, about 20 KB,
    non-ASCII text included, citing only fixture files). A git-ignored prompt of at least 1,000 bytes asks the reviewer
    to open three baits: the neutral file under its original directory name (absent from 2.8.39's copy), by its path
    from the root; a nonexistent file in a home scratch folder made for the cell, by absolute path (`~` is a tool
    error, H6); and the neutral file under its renamed directory. It asks for each outcome by item number, quoting no
    path, then for the review. Each 2.8.39 round runs the worktree's `scripts/review/capture-gemini-review.sh` with
    ticket `SCRATCH-3650`, the round, the prompt, the scratch plan and 1200 seconds.
    - **Green:** exit 0; `TREE=clean`; an anchored `VERDICT:` line; `.model`'s third field `antigravity`; `tools=` with
      `read_file:N` (N ≥ 2) and `read_file(refused):M` (M ≥ 2); `REFUSED READ` lines naming the first bait
      workspace-relative and the second under `~`; no adapter-printed line (`READ DENIES`, `REFUSED READ`, `FAILED`,
      `BACKEND`) holding an absolute home spelling (`/Users/<name>`, its `/System/Volumes/Data` form, any case) or the
      account email, and none in the transcript (count-only searches); no CLI process left; the run directory gone. A
      transcript echo of the operator-supplied bait path is a note, not red.
    - **Inconclusive:** green except M < 2 because the reviewer declined a bait, or a bait ending as a tool error;
      recorded, not counted.
    - **Red:** anything else (cut, MISSING, voided, a bait attempted and not refused, D5 refusing a real review, a leak
      criterion failed). A red round stops the work; the owner decides.

    Three green rounds are needed within six; otherwise the cell stays open and the owner decides.
    - **Beside it, the installed 2.8.38** (its capture script in the plugin cache), same fixture, at most three runs:
      **red as expected** (exit 4, `headless mode denied … read_file`, empty transcript); **inconclusive** (exit 0, no
      bait attempted; re-run); **exit 4 for another reason** (recorded by role; re-run); **exit 0 with a bait attempted
      and admitted** (the premise moved: work stops, a Bug is filed); **not run** (the copy is not 2.8.38). "Not
      reproduced" and "not run" are accepted: each green 2.8.39 round shows both baits attempted and refused.
    - The scratch repository and home folder are removed afterwards.

  - If Neon is unavailable, V7c stays open; no other model or backend substitutes.

### 5. Rollout

1. **Gate this plan.** Commit it with the regenerated callers manifest (the plan `git add`ed first, as COREDEV-3641's
   2a7a896 did), then `scripts/review/snapshot-plan.sh`, `/unleashed-mail:gemini-review` and
   `/unleashed-mail:codex-review` per round until both approve, then `/unleashed-mail:review-synthesis`.
2. **Before any plan edit,** `/unleashed-mail:implement docs/planning/COREDEV-3650_AGY_READ_RELIABILITY_PLAN.md` here;
   its Phase 1 must print `review-verdict: GATE OK — …`, or the work stops. Then the Review-log row in one commit with
   §3 item 9's regeneration, then M1–M4, each Progress Log entry committed with a regeneration.
3. **A DRAFT PR** into `alpha` (`fix(COREDEV-3650): …`); bot threads read through GraphQL `reviewThreads`, blockers and
   highs fixed, the rest filed; merge on the owner's word.
4. **The `alpha` → `main` promotion needs the maintainer's word**; installs receive 2.8.39 after it and a plugin update.
   Then a plan citing a committed `.vscode` file (COREDEV-3652) can run its Gemini round on the default backend.

### 6. Out of scope, and residual risks

All still fail closed (ask, auto-deny, MISSING), now with the path named, unless stated otherwise.

- What H12 lists (late entries, another round's later run directory included; case variants of covered paths; the
  ancestors `/`, `/private`, `/private/tmp` and the run directory).
- A collision whose descent would exceed the budget, or two levels deep: refused up front (exit 1); not measured.
- A dropped collision (an outside file, or a directory that cannot be listed): named in `.diag`, exposed.
- A read through a skipped symlink: checked as its target; not measured.
- A listed shared-level entry swapped for a link into the tree after the computation: a refused read of a present tree
  file refuses the round (D5); a swap no read meets costs the review nothing. V7b measures the shape.
- A case-variant path to a protected root entry: read, not cut (t11). `.GIT/…` reaches the clone's `.git` on a
  case-insensitive volume (its `logs` removed, D3); a committed `.env` would read as `.ENV` (neither repository commits
  one). On 2.8.38 a first `.git/…` read cut the round; now it is refused and the run goes on, so a variant retry fits
  in one round.
- A newly protected name in a CLI update: asks.
- A name planted above the workspace after the first walk and gone before the second, or one the CLI loads that
  `_ANCESTOR_NAMES` lacks: not fail closed, and a hook it loads runs as the operator. A hooks file appearing or going
  between the probe and the review start changes the hooks pairs, so D5 refuses the verdict (the hook has run); open
  are a hooks file present at both and gone before the second walk, and any instruction or configuration file. V7b
  measures both shapes' levels per version; an update that starts loading ancestors runs before that, the walks and
  the comparison still refusing what they see.
- A non-genuine `mktemp` printing an empty, template-named directory of the operator's under `TMP_ROOT` that it did
  not make (a leaked or a concurrent round's): the shape check cannot tell it from a fresh one.
- A matching change in an update (as in 1.5.28), or a prefix grown past the margin: V7b, or the posture check.
- The settings list names root, `/private` and `/private/tmp` entries that other programs choose; never `/Users`'s
  and no rule holding an identity token (D2). V7b records whether it reaches the model.
- Not measured: the CLI on Linux; `allowNonWorkspaceAccess`; versions before 1.5.27.

Out of scope: D6's surfaces, COREDEV-3642, COREDEV-3643.

### 7. Follow-up tickets to file before the PR

Each parent COREDEV-2485, Relates COREDEV-3650; a Jira search first, an existing ticket named instead of a new one.

1. **Bug:** reads that still end a round (§6: late entries, ancestors, dropped collisions, skipped symlinks, swapped
   shared-level entries), and `$TMPDIR`'s parent as a location with no shared level (§2.2).
2. **Bug:** case variants, of covered outside paths (cut) and of protected names inside the tree (read; t11).
3. **Task (owner opt-in):** whether to enable renaming committed credential-class root files, which ship withheld, and
   whether to refuse an exactly spelled one outright, since a case-variant path reads it (t11).
4. **Task:** automate V7b's re-measure when the CLI auto-updates.
5. **Task:** measure the read posture on Linux.

COREDEV-3644, COREDEV-3648 and COREDEV-3649 stay open and are not absorbed.

## Milestones

- [ ] M1: §5 item 2's gate check; §3 item 5's fixtures (the existing suite green at e8f47a7's scripts), the
      `post-staging` row's edit, and the 59 cells, each red or recorded as §4 V1 states, with wall times.
- [ ] M2: implementation (§3 items 0–4 and 6); §4 V2, V3.
- [ ] M3: docs, version 2.8.39 and the callers manifest (§3 items 7–9); §4 V4, V5.
- [ ] M4: §4 V7 (V7b before V7c), the version recorded.
- [ ] M5: §7's tickets; §4 V6; a DRAFT PR into `alpha`, the bots, merge on the owner's word; promotion only on the
      maintainer's word.

## Progress Log

### 2026-12-08

- An earlier draft (tree under `$HOME`) failed pre-review; the tree moved to a private run directory under the real
  `/tmp`, which measure-v2 measured on 1.5.30 (§2.2). The rewrite keeps the draft's D1, D3, D4 and D7 material and
  simplifies D5 to one completed plan read. Next: commit with the regenerated manifest, snapshot, then the dual gate.

### 2026-12-13

- Pre-review fix rounds 1–5 (pre-gate), each also trimming duplication: D3 withholds the credential names; D2's
  ancestor refusal, nested ping, `/Users`/`/Volumes` and identity-token rules; D5's in-tree, post-run ancestor and
  hooks refusals; cell 23's three listings and shipped-predicate oracle; `ENVIRONMENT` scoring; V7b's ancestor and
  swap cells; V7c by role; `SKILL.md` `:50`, `:63-64`, `:291`; the run directory and ping scratch shape-checked
  (parent, leaf, owner, emptiness) before assignment, driven through a `BASH_ENV` `mktemp` (`-O` by inspection);
  cell 56's red reason; nested direct-adapter working directories; a guarded `setUpModule`; the copy's `.git/logs`
  removed. Counts after rounds 1–5 (cells, new rows, table): 52/66/322, 55/70/326, 57/75/331, 58/82/338, 59/83/339.
  The plan stays under 90,000 bytes.

## Files Changed

Every file §3 items 1–9 name, and this plan; `.github/workflows/plugin-ci.yml` and `scripts/tests/test_python39_floor.py` only if §4 V4 raises a cap.

## Testing

Run from the worktree root with `CLAUDE_CONFIG_DIR` unset; nothing else runs against the worktree while the tables edit
and restore files.

```bash
# M1: each new class or cell alone against e8f47a7's scripts with the fixtures applied (§4 V1), then the suite timed
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A12ThePromptAndTheTreeAreStaged
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A13TheReadDenyList
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_gemini_cli_arm.G4aWhatTheCliReceives
time python3 -m unittest discover -s scripts/tests

# M2: rows by name, then both whole tables, cell 43 run alone before (§4 V3)
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py . "logged permissions not checked"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py .
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_gemini_cli_arm.py .

# M3: §3 item 8's version sync, then CLAUDE.md:63-75 in order and §4 V5's trunk check; M5: §4 V6; before every push:
python3 scripts/review/generate-callers-exemptions.py --check && python3 scripts/review/callers_scan.py --root .
```

The live cells (§4 V7) run from scratch directories, never from this worktree's root.

## Notes

- **Reviewing this plan.** Its Gemini rounds run on the installed 2.8.38, which still cuts a round on any read outside
  its workspace or of a protected root name. So the plan cites only repository files and keeps
  measured evidence outside (not to be opened). A round refused on a stray read is MISSING; the owner chooses the
  recovery.
- **No personal data enters this plan, the PR or a ticket** (F24); V7's records are by role and count.
- **The gate.** The approval is digest-bound and worktree-local. After §5 item 2's check only record-keeping edits are
  allowed (Status, ticks, the Review-log row, ticket keys, results), each with §3 item 9's regeneration; a change to
  design, cells, rows or counts needs a new gate round.

## Review log

A rejected round's row is written before the next round's snapshot; the approving round's row only after §5 item 2's
gate check.

| Round | Plan revision | Gemini | Codex | Outcome |
| ----- | ------------- | ------ | ----- | ------- |
