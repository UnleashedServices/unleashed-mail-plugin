# COREDEV-3650 — The Gemini arm's Antigravity backend keeps a review going past a stray read

**Status:** In Progress
**Created:** 2026-12-08
**Last Updated:** 2026-12-26 (revision 8; V7 is green, M4 done)
**Ticket:** COREDEV-3650 (Bug; parent Epic COREDEV-2485; Relates COREDEV-3641, COREDEV-3527), with COREDEV-3652 (Bug;
Relates COREDEV-3650) and the diagnosability gap in COREDEV-3652's comment 19258
**Branch:** `fix/COREDEV-3650-agy-read-reliability` off `origin/alpha` (e8f47a7, plugin 2.8.38), PR into `alpha`. The
`fix/` prefix follows COREDEV-3641's branch, not `CLAUDE.md`'s `feat/` rule; that deviation is COREDEV-3644 item (c).

## Overview

Plugin 2.8.37 made the Antigravity CLI (`agy`, Gemini 4 Neon xhigh) the default backend of the plan gate's Gemini
arm. A round on it ends MISSING whenever the reviewer reads a file the CLI will not read without asking (H4): baited
by the staged prompt's mirrored store path (COREDEV-3650; H2, H3) or a committed root `.vscode` (COREDEV-3652; H5),
and the path is never named (H14).

## Approach

Line pins cite this branch's base e8f47a7. F-numbers are COREDEV-3527's facts
(`docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md` §1), G-numbers COREDEV-3641's
(`docs/planning/COREDEV-3641_AGY_POSTURE_V2MIGRATED_PLAN.md` §1), H- and D-numbers this plan's facts (§1) and
decisions (§2). Three read-only measurement sessions feed §1; a fact from them is labelled **measured** with its cell:

| Report | Cells | CLI version |
| --- | --- | --- |
| measure.md | E1–E5, the read-permission matrix | 1.5.27 (labelled 1.5.26, H1) |
| measure-3b.md | C1–C7, complete coverage, tree under `~` | 1.5.27 |
| measure-v2.md | P1–P7 and X1–X3, this plan's design | 1.5.30 |

### 0. Goal, decisions on record, and what "done" means

**Goal.** A default-backend round survives a read of any path the computed list covers: the read is refused, the model
is told, the review completes. A read the list cannot cover still fails closed, as today, and is now named.

**Decisions on record.** The owner shipped 2.8.38 as approved and put this fix "under COREDEV-3650's own gated plan"
(COREDEV-3641's plan, `:1162-1164`).

**Done means:**

1. D1–D5 are implemented as §2 states, with each refusal's exit status, and D6's surfaces are unchanged.
2. §4 V1–V6 hold.
3. §4 V7 holds on the installed CLI.
4. §3 items 7–9; merged and promoted as §5 items 3–4 say.
5. V3's and V7's results are recorded in the Progress Log and on COREDEV-3650 and COREDEV-3652 before the PR opens,
   the plan link is posted on both, and §7's tickets are filed with their keys recorded.

### 1. Facts

- **H1. Versions** (measured; code). The Approach table's, by each log's `Language server version` (the E-session's said
  1.5.27; measure-v2's 19, 1.5.30, an auto-update from 1.5.29). The **1.5.28** changelog fixed `deny` and `ask` matching
  so symlinks (loops, symlinked subdirectories or ancestors) cannot bypass them. No route back exists (F22).
- **H2. The staged prompt mirrors its store path** (code). `scripts/review/capture-gemini-review.sh:141-144` hands the
  harness the bound prompt's absolute store path as `PROMPT_REL` (`scripts/review/isolated-gemini-review.sh:66`);
  staging passes it as `--rel` (`:596-598`) and `scripts/review/stage-prompt.py:88` drops empty components, so the copy
  lands at the tree plus the whole store path. Both launch lines say `"Read and follow ${TREE}/${PROMPT_REL}"` (`:827`,
  `:834`). The header still calls the operand relative to the repo root (`:29-31`).
- **H3. The bait, observed.** COREDEV-3641 V7b round 1: the model read the staged copy, then tried four times to read
  the original outside the workspace, and was cut (COREDEV-3641's plan, `:1150-1164`).
  Measured (E4): a cheap model given the harness's launch shape read the "original" once and was cut.
- **H4. A read ends one of two ways** (measured: E1–E3, C2, C5, P2, P6, X3), each an `ERROR` step with
  `tool_info.error.type` `TOOL_ERROR`:
  - **Asked, then auto-denied** (a protected root name, or a path no rule covers): message
    `permission check failed for read_file "<requested>": user denied permission for read_file(<path>)`, a newline (no
    full stop), then
    `Do not attempt to circumvent this denial by rephrasing the command, using alternative tools/scripts (e.g. python, sh, curl), or accessing the same target resource. Proceed without performing this action.`
    This text is recorded word for word on 1.5.26 (a review round that a read of its prompt's original cut), 1.5.27
    (C5), 1.5.30 (P6) and 1.6.2 (V7b's X3 and P6); the message's two paths were equal each time. The log shows
    `Print mode: soft-denying tool confirmation "ReadFile" at step N`; the result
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
- **H9. Where a tree can live, by list size** (measured). The crowded level of the tree's real path decides (H16).
  The per-user temporary directory's level held 1,178 entries, alone past one log line (H13). `$HOME` held 115 and was
  most of the C-session's 166–187-rule lists. During measure-v2 `/private/tmp` held 27–36 entries, `/` 22 and
  `/private` 4.
- **H10. Complete coverage under `/private/tmp`** (measured: P1–P4, 1.5.30; 67 rules). The probe logged the computed
  string verbatim (2,336 bytes, no warning; P1). All seven outside reads were refused and the run continued (`~`,
  `$TMPDIR`, a `/private/tmp` sibling and an earlier second run directory, the last three by both spellings); every
  in-tree read completed, a file with a space and the tree's `/tmp/…` spelling included, on both model families (P2,
  P3; P4, H8). The C-session measured the same under `~` on 1.5.27, odd names included (C1–C3).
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
  key, `Path`, the model's own spelling, on the `ACTIVE` event and on the final event of the same `step_index`. A `DONE`
  step's `output` is `"N lines, M bytes"`. `result.denied_actions` carries no path. 2.8.38's `_Stream` keeps only a
  step's name and error (`antigravity-review-run.py:468-661`).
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
  # DESCEND one level (C4e, H11; §2.2 item 3)
  deny = ["command(*)", "write_file(*)"] + ["read_file(%s)" % n for n in PROTECTED] + ["read_file(%s)" % r for r in rules]
  settings = json.dumps({"toolPermission": "proceed-in-sandbox", "permissions": {"deny": deny}},
                        separators=(",", ":"), ensure_ascii=False)
  logged = "&{Allow:[] Deny:[" + " ".join(deny) + "] Ask:[] V2Migrated:false}"  # verbatim on 1.5.30
  ```

  `/.nofollow` and `/.resolve` are root entries that are not symlinks and stay in the list; `/Users` and `/private/var`
  are single rules, covering all of `$HOME` and `$TMPDIR`; `/tmp` is absent.

- **H17. Neither repository collides** (measured). Neither the app repository's HEAD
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
  (`:249-254`), under the per-user temporary directory on macOS (F34; comment `:435`). The preflight's scratch is made
  under `$TMPDIR` (`scripts/review/preflight-antigravity.sh:72`), its trap set after it (`:74-75`). On this backend
  `scripts/review/reviewer-env.sh` puts `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin` first on `PATH` (`:115-126`) and
  unsets `BASH_ENV` only for child shells, after the sourcing shell has read it (`:19-22`, `:183`).
- **H20. Constraints on the edit** (code). The transcript-path inventory asserts `scripts/pty-capture.py` lines 27, 32
  and 592 and `skills/gemini-review/SKILL.md` lines 18, 184, 248, 294 and 298 by line; only `CHANGELOG.md` and
  `README.md` are content-addressed (`scripts/tests/test_transcript_path_inventory.py:68-78`). The callers manifest
  pins records by line; `scripts/tests/test_agy_recipe_gate.py` lists every shipped non-comment line naming the CLI;
  A7c requires two byte-identical `instruction_entries` copies (`scripts/tests/test_antigravity_arm.py:2826`); A7d
  reads `GUARD_NOTE` as one tab-indented, double-quoted line. The antigravity table holds 256 rows, the fallback's 78.
- **H21. The test fixtures** (code): pinned in §3 item 5.
- **H22. Trust and leftovers.** The operator's `trustedWorkspaces` holds `~` (F31, COREDEV-3527's plan `:842-843`); a
  tree under the real `/tmp` is outside it, as 2.8.38's and every E- and P-cell's were. macOS empties `/private/tmp`
  at boot (observed after a reboot). Writable by every local account (sticky), it becomes the first shared level above
  the tree; under 2.8.38 every level above was the operator's or root's. F32 found an `AGENTS.md` and an
  `.agents/rules` file in a git workspace's immediate parent not loaded, before 1.5.28; nothing two levels up, above a
  non-git workspace, in a hook (hooks run unsandboxed, F18) or in a `.env` was measured (F32's ping answered `pong`,
  which shows that the parent's file was not obeyed, not that it was not loaded: H24); on 1.5.30 no workspace-scope
  layout for hooks, plugins, MCP, settings or `.env` is known, only the operator's user-level hooks, MCP, plugin and
  (two) skills directories (2026-12-14). The hooks line counts hooks and files and names no path (measured:
  `loaded N named hooks from K hooks.json file(s)` in every measure-v2 log). On 2026-12-13 (by count), `/`, `/private`
  and `/private/tmp` held no instruction, reviewer-configuration or `.git` name.
- **H23. Quota** (measured). measure-v2 used nine cheap-model runs and no Neon; settings probes reach no model turn.
  Neon draws on the Gemini pool. An estimate from recorded pool readings (2026-12-24): one five-hour pool of the
  CLI's Claude models holds about 31 to 38 cheap-model pings and its week about 67 to 74. Revision 4's V7b planned
  400 pings.
- **H24. A loaded rule is not an obeyed rule** (measured from stored conversations, by structure and yes/no only). On
  1.6.4 a workspace `AGENTS.md` stood in the run's stored system prompt while the model answered the ping's `pong`
  without the word the file asked for. **F17 claims too much for `CLAUDE.md`:** the stored ping behind that claim
  (1.5.21, 2026-12-01) holds no rule, and the model opened the file itself with a tool. The vendor's guide installed
  with 1.6.4 (read on 2026-12-24, kept outside the repository, not to be opened) names `GEMINI.md` and `AGENTS.md`, not
  `CLAUDE.md`. The harness renames `CLAUDE.md` all the same, which stays right: a reviewer can still open it.
  COREDEV-3527's plan is not changed; the correction stands here (§7 item 6).
- **H25. The deny list is not in the system prompt** (measured, by count): no stored system prompt holds a
  `read_file(` rule, those of 2026-12-24's V7b runs, with 173 to 277 rules, included. Whether the CLI sends the list
  to the provider elsewhere in a request is not known: the CLI's stored record of a request holds the whole list beside
  the prompt, and whether that part is sent was not measured (§7 item 6).
- **H26. What the CLI's vendor says it loads from above** (read, not measured: by the vendor's text installed with
  1.6.4, read on 2026-12-24, kept outside the repository, not to be opened). The CLI walks from the working directory up
  to the repository root, loading rules, skills and the `.agents` family from each directory on the way; it names
  `.agents/hooks.json` and `.agents/plugins/<name>/` as workspace layouts, which H22's reading of 1.5.30 did not know.
  Where the walk ends with no repository, as in the preflight's ping folder, is not stated.

### 2. Design

#### 2.1 D1 — the prompt is staged inside the workspace, on both backends

**Accepted.**

- The bound prompt is staged at `.unleashed-review/<leaf>.prompt` (`<leaf>` is the transcript's basename) through a new
  variable `STAGED_PROMPT_REL`, passed as `stage-prompt.py --rel`, whose no-follow walk creates the directory. Staging
  stays before the baseline (`:715`), so a reviewer's edit still voids the round.
- **Default backend:** `"Read and follow ${STAGED_PROMPT_REL}"`, the better-measured form (H8). **Fallback:**
  `"Read and follow ${TREE}/${STAGED_PROMPT_REL}"`, the absolute shape its CLI and shim take
  (`scripts/tests/fixtures/gemini-cli-shim.py:26-36`), minus the store path.
- A checkout holding a root entry whose NFD-normalised, case-folded name is `.unleashed-review` refuses (exit 1) on
  both backends right after the checkout is made (`:254`): staging would write into a committed entry, on
  either volume kind (case folding, not `lexists`).
- Dependent sites: the digest check (`:922`) reads `${TREE}/${STAGED_PROMPT_REL}`; the post-staging refusal
  (`:646-649`) drops its store-path clause; the `fileFiltering` comment (`:677-682`) keeps only its remaining reason (a
  reviewed repository's ignore rules could hide the staged plan or `.unleashed-review`); `scripts/pty-capture.py:30-31`
  says `$PROMPT_REL` in its example is the staged path inside `$TREE`, within those two lines; the header (`:29-31`)
  describes the operand as the bound prompt in the transcript store.

**Not adopted.** A fixed name such as `prompt.md` (the leaf ties a copy to its round); keeping the mirror and denying
`/Users` (re-rooting refused the mirror itself, E4).

#### 2.2 D2 — the tree's location and the computed read-deny list (default backend)

**Accepted.**

1. **Where the tree lives.** On the default backend, right after `trap cleanup EXIT` (`:228`):
   `TMP_ROOT="$(CDPATH='' cd -P /tmp && pwd -P)"`, then
   `CANDIDATE="$(mktemp -d "${TMP_ROOT}/unleashed-review.XXXXXXXX")"`, each failing with its own `GATE FAILED` line and
   exit 1; then the shape check, each failure the same `GATE FAILED` shape refusal (exit 1):
   `[[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ! -L ${CANDIDATE} && -O ${CANDIDATE} ]]`
   (the parent compared whole, so no `..` or nested value passes; the template's leaf, which BSD and GNU `mktemp` fill
   with letters and digits); then, outside `[[ ]]`, so each status is checked (a `find`
   that fails prints nothing, `reviewer-env.sh:151`), `MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)"`
   succeeding and equal to `${CANDIDATE}`, and `FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)"` succeeding
   and empty. Only then `TREE_RUN="${CANDIDATE}"`: under `set -uo pipefail` without `-e`, an empty or foreign value must
   never become `/tree` or `rm -rf`'s target, and `cleanup()` does not re-check (that would mask row 72). A `TREE_RUN`
   inside the checkout refuses with its own `GATE FAILED` line naming the run directory, not `:155`'s `TMPDIR` wording.
   `TREE_BASE` is `${TREE_RUN}` there and `${SCR}` on the fallback; the checkout is at `${TREE_BASE}/tree` (`:249-254`),
   alone in the 0700 directory (H16).
   - `TREE_RUN=""` is initialised beside `RESERVED` and `PUBLISHED` (`:190-191`); `cleanup()` gains, on its own line
     right after `rm -rf "${SCR}"` (`:194`), `[[ -n ${TREE_RUN} ]] && rm -rf -- "${TREE_RUN}"`, so the anchor two
     mutation rows use is unchanged (§3 item 6).
   - `${SCR}/round`, written on the default backend after `TREE_RUN`, holds `${OUT##*/}`, by which the test fixtures
     find a round's scratch (§3 item 5).
   - **Leftovers.** A round that cannot run its EXIT trap (SIGKILL, power loss) leaves its 0700 run directory until the
     next boot (H22), as 2.8.38 leaves its scratch; a signal between `mktemp -d` and the assignment leaks an empty one.
     No pruning: each leftover is one more sibling (about 45 bytes of list).
   - The comment at `:435` (the copy under `$TMPDIR`) says where the copy now lives and why.
2. **The preflight's ping scratch** (`preflight-antigravity.sh:72`) is made the same way, as
   `unleashed-preflight.XXXXXXXX` under `TMP_ROOT` with the same shape check on that template, with `SCRATCH=""` and
   the trap, its body guarded `[[ -n ${SCRATCH} ]] &&`, set BEFORE the `mktemp -d`; the ping runs in its only entry, an
   empty `ping`, so the workspace's parent is the private 0700 directory.
3. **The list**, built by the adapter once per invocation from `realpath(cwd)`, before the probe: `command(*)`,
   `write_file(*)`, the eleven protected names (§2.3), then H16's chain rules in chain order.
   - **Symlink entries are skipped** at every level, descent included (H6, X2).
   - **Collisions descend one level** (all P5 and C4e needed). A rule `R` collides when its spelling exists under the
     workspace by exact name, each component of `real + R` found case-sensitively (H6) in its parent's `os.listdir`,
     never by `lexists` (on a case-insensitive volume a lowercase `users/` would match `/Users`). It is replaced by its
     entries (symlinks skipped); one of those still colliding, by the same test, refuses the round (exit 1, naming the
     tree entry, rendered). A colliding `R` that is not a directory, or cannot be listed, is dropped and named in
     `.diag` as uncovered (§6). A colliding `/Users` or `/Volumes` refuses (exit 1) instead:
     its entries are account and volume names.
   - **Identity tokens stay out.** A chain rule whose part beneath its chain level (a level rule's entry name, a
     descended rule's `<colliding entry>/<child>`) holds `@`, an email-shaped token, or (case-insensitive, NFC) an
     identity token is left out and listed uncovered, redacted; a read of it asks and is cut. The chain prefix
     (`/private/tmp`, the run directory's adapter-made leaf, a synthetic root's path in unit cells) is never tested: a
     `USER` such as `tmp` or `at` would leave out every sibling at its level. A colliding entry is tested
     before descent; an identity-bearing one is left out, listed uncovered and never descended. The identity tokens are
     the non-empty `USER` and the basename of `HOME` after renderer step 1 (`normpath` drops a trailing slash:
     `/Users/<name>/` gives `<name>`); a `HOME` empty, relative or normalising to `/` gives none (never the basename of
     `normpath("")`, `.`). The test reads only the workspace's two nearest levels (the run directory's and `TMP_ROOT`'s
     entries, in production); the levels above (`/`, and `/private` on macOS) are root-owned and never left out for
     identity, so `/Users`, `/Volumes` and `/private/var` stay rules whatever `USER` is. The test is
     `_identity_bearing(name, user, home)`, given that part and the environment's `USER` and `HOME`.
   - `_read_denies(workspace, root="/")` returns `(rules, uncovered, problem)`.
4. **Refusals before the probe** (exit 1, no CLI started), after `_resolve_cli` (`:233`), held by
   `_list_problem(deny, real)` and, for the last, `_ancestor_problem(real)`. The four a level another process controls
   can cause carry fixed phrases, the only text §3 item 5's `ENVIRONMENT` check keys on: `read-deny budget exceeded`,
   `unlistable chain level`, `control or line-break character` and `host-supplied`; only these refusals and D5's
   post-run walk carry them.
   - a chain level that cannot be listed, a two-level collision, or a colliding `/Users` or `/Volumes` (from
     `_read_denies`);
   - a rule holding a control character (Unicode Cc) or any other character `str.splitlines` breaks on (U+0085,
     U+2028, U+2029, the C0 separators): `_read_log` splits by it (`:681`), so it would split the logged line;
   - a computed chain rule (an absolute `read_file(/…)` entry after `_FIXED_DENIES` and `_PROTECTED_READS`; the
     relative and `*` entries are not resolved) whose target, resolved, is the workspace, an ancestor of it, or inside
     it (skipping symlinks rules this out at computation, and the check holds that, X2; a later swap is D5's in-tree
     refusal); a fault in the computation, so its reason carries none of the four phrases;
   - a logged form B longer than **14,000 bytes** (H13's room less an 868-byte margin for a longer prefix; a line cut
     anyway fails closed at D4's posture check), naming the rule count, the bytes and the three levels contributing
     most;
   - an entry at any real ancestor of the workspace (the run directory, `/private/tmp`, `/private`, `/`) whose
     NFD-normalised, case-folded name is a harness instruction name (`isolated-gemini-review.sh:98`), a
     reviewer-configuration name (`.gemini`, `.antigravity`, `.antigravitycli`, `hooks.json`, `mcp_config.json`, `.env`,
     or beginning `.env.`) or `.git` (a planted one would become the non-git ping's git root): `_ANCESTOR_NAMES`, the
     entry named rendered and labelled host-supplied; an ancestor `_ancestor_problem` cannot list is itself its problem
     (refused, named rendered). One adapter walk covers the harness and the preflight before either starts a CLI; what
     the walks and D5's hooks comparison cannot see or undo is §6's.
5. **A deny only narrows** (E3), so these rules make nothing newly readable. D3's `.vscode` rename is the one
   deliberate widening (case-variant retries: §6).

**Not adopted.** The tree under `$HOME` (trusted, H22; the list too long, H9). `$TMPDIR` (H9, H13). `$TMPDIR`'s parent
(no shared level on 2026-12-13, but never measured as a location and not emptied at boot; §7 item 1). A shared parent
under `/tmp` (late siblings, ownership checks in a sticky directory). Relying on F32 (H22, F22). The static 29-rule root
list (the crowded level uncovered). Dropping only colliding root rules (C4c, C4d). Unbounded descent (a committed
`Users/<name>/Documents/…` would list the operator's home). Denying `/` and allowing the
tree, or globs (H6). `nonWorkspaceFileAccessPolicy` or `allowNonWorkspaceAccess` (H7). Relocating `HOME` (F19).

#### 2.3 D3 — protected root names

**Accepted.**

- The eleven names of H5 are relative deny rules, in H5's order, in every list (refused, not cut: H5, H6).
- After the instruction renames, a root entry of any kind matching `.vscode` under `instruction_entries`' matcher (NFD,
  case folding, the volume's identity) is renamed `<entry>.unleashed-review`. An existing target refuses (exit 1)
  naming it, as the instruction pass does (`:486-488`). COREDEV-3652 needs only this name: editor configuration the
  fallback's CLI and the Codex arm already read; writes stay denied.
- **The nine credential-class names** (H5's but `.git` and `.vscode`) **are withheld**: denied (as above) and never
  renamed; a rename would hand a committed credential to the model provider. A root entry matching one under the same
  matcher but not spelled exactly so (`.ENV`, `.Netrc`) refuses (exit 1), named rendered, since the protection and the
  relative deny are case-sensitive (H5, H6) and it would otherwise be read. A plan citing a committed credential file
  cannot be reviewed on this backend (none is committed, H5).
- **Where the code goes.** The pass is appended after the instruction renames' loop and takes the ten names other than
  `.git` as a third argument. It calls the existing `instruction_entries`, so A7c's two copies stay. The embedded
  Python from `def instruction_entries` through `os.rename(path, target)` is left byte-identical, and the new rename is
  spelled differently, because rows anchor on that text (§3 item 6).
- `.git` is not renamed: it is the disposable clone `disposable_fingerprint` reads
  (`scripts/review/tree-fingerprint.sh:560-594`). On the default backend `${TREE}/.git/logs` is removed right after the
  checkout (`:254`), and then `[[ -e ${TREE}/.git/logs || -L ${TREE}/.git/logs ]]` refuses with its own
  `GATE FAILED — could not remove the copy's .git/logs` (exit 1), before the baseline: its `logs/HEAD` likely holds
  git's implicit identity (full name, `user@host`; inferred from `tree-fingerprint.sh:529-533`), readable as `.GIT/…`
  (§6). Nothing reads it (the fingerprint does not descend `.git`).
- On the default backend, a bound plan whose first path component, NFD-normalised and case-folded, is one of the
  eleven names refuses (exit 1) before staging.
- `GUARD_NOTE` (`:493`) stays one line with no double quote (A7d). Indicatively, it keeps today's sentences and adds
  that a root `.vscode`, if any, was renamed the same way and is read under its new name; that root credential files
  (the nine names) are withheld by design and not to be read; that the task is staged in `.unleashed-review` at the
  root; and that files are cited by their workspace-relative path, never an absolute one. Its last sentence becomes:
  read only files inside this workspace; a read of any other path, of the root `.git` directory or of a withheld file
  is refused by design, so do not retry it; a few such reads still end the review unfinished.

**Not adopted.** Denying `.vscode` without renaming it (COREDEV-3652's plan could not be reviewed); renaming at every
depth.

#### 2.4 D4 — the adapter asserts the computed posture and names refused reads

**Accepted.**

- **One settings string per invocation** (H16's `settings`), given identically to the probe and the review.
- **Exact equality with computed forms.** `_permissions_logged(deny) -> tuple[str, str]` returns form A (H16's `logged`
  less ` V2Migrated:false`) and form B (H16's `logged`). Each log's settings line must equal one, with mode
  `proceed-in-sandbox` (G21). Nothing else tests the line, so each existing row that weakens the comparison is killed by
  a cell whose line differs from the computed form only where the row looks.
- **The refusal text** keeps its prefix and the two phrases COREDEV-3641's cells assert, but no longer prints the forms
  whole: it names the rule count, the logged line's length, that of the computed form sharing the longer common prefix
  with it (form B on a tie) and the first byte differing from that form, says reads outside the workspace and of
  protected root names are denied too, and echoes the logged line's first 120 characters (only the fixed and
  protected rules), rendered.
- **Reads.** `_DENY_PATTERN` gains the kind `read_file` and captures the parenthesised path as `resolved`; it matches
  the 1.5.27 and the 1.5.30 message (H4). A `read_file` step's `parameters.Path` is kept if **usable**, a non-empty
  `str`, absolute (`os.path.isabs`, H6) and NUL-free, else as none. "An output" is a non-empty string
  `tool_info.output`; absent, `null` or `""` is none (here and in D5). A step that ends:
  - `DONE` with an output: counted `read_file`, as today;
  - `ERROR`, `TOOL_ERROR`, message fullmatching `_DENY_PATTERN` of kind `read_file`: counted `read_file(refused)`, its
    `Path` and `resolved` recorded;
  - `ERROR` whose message carries `user denied permission for read_file(`: `Path` and the parenthesised path recorded
    as auto-denied. The parenthesised path is read whole or not at all, by one pattern anchored at the message's start
    as `_DENY_PATTERN` is: the opening, the quoted path, `": user denied permission for read_file(`, the path, and the
    closing (`)`, a newline, `Do not attempt to circumvent`; H4). A path may hold any of these, so the text between the
    two paths and the closing must each occur exactly once in the message. Otherwise, and under any other wording, no
    path is read: `Path` alone is named, and the round is refused all the same (a cut message: §6);
  - `DONE` with no output: its `Path` recorded as auto-denied, for naming;
  - anything else: admitted and uncounted, as today.

  The read branch, given `realpath(<workspace>)` for D5's Outside check, is a separate method spelled so the deny-kind
  rows' anchors (`mutate_antigravity_arm.py:786-828`) still match exactly once. `_Stream(workspace: str = "")` holds
  it, passed by `_run(argv, cli, env, workspace: str = "")` from the review call (`:307`) alone; the probe call
  (`:268`) stays byte-identical (a row's anchor, §3 item 6), and `_Stream()` (`:441`; `test_antigravity_arm.py:1240`,
  `:1262`) and the three-argument `_run` (`:6204`, `:7194`, `:7385`) stay valid, none feeding a read step.

- **Reporting**, once the stream has ended and before any later refusal (`_run`'s stream refusal included) or the
  summary: one line `GEMINI ARM READ DENIES <r> rules, <m> bytes, <p>% of the log line's room`; at most twenty lines
  `GEMINI ARM REFUSED READ (reviewer-supplied path, rendered) <path>` (the resolved path, else `Path`); one line counting
  the rest; and, whichever refusal wins, one line
  `GEMINI ARM COMPLETED OUTSIDE READ (reviewer-supplied path, rendered) <path>` per `read_file` step that ended `DONE`
  with an output and a usable `Path` resolving outside `realpath(<workspace>)`, those §2.5's post-stop scan names
  included, and one `UNREFUSED TOOL AFTER STOP` line per step that scan names. The summary's `tools=` carries
  `read_file(refused):N`.
- **The auto-denied path.** The `denied_actions` refusal gains, per recorded read,
  `the CLI asked to confirm a read of <Path> (resolved <path>; reviewer-supplied, rendered) at step <n>, which no deny rule covers (a path created after the list, a case variant, a directory above the workspace, or an uncovered collision)`,
  or `the stream named no path`. The harness prints that reason as its `GEMINI ARM FAILED` line
  (`AGENT_CONTRACTS.md:113-135`).
- **One lexical renderer for every path the adapter prints** (read lines, the auto-denied clause, the posture echo,
  the hooks-line echo, §2.2's refusals, the uncovered line); it never resolves or stats what it prints:
  1. a leading run of slashes collapsed to one, then `normpath` (`//`, `/./`, `..`);
  2. a path `p` equal to or under a base (`p == base or p.startswith(base + "/")`), the workspace's real or given
     spelling (none if empty), is shown `./<rel>`; else one so under `$HOME` after step 1 or `realpath($HOME)` is
     shown `~/<rest>`; a base that is `/`, or from an empty or relative `HOME`, gives no `~` (never a bare
     `rstrip("/")`);
  3. every component holding `@`, every email-shaped token, and every case-insensitive occurrence of each identity
     token (§2.2 item 3) anywhere in the string, on purpose, become `<redacted>`;
  4. control characters and §2.2 item 4's line-break set are escaped (`\xNN`, `\uNNNN`); the result is cut at 160
     characters.

  Steps 1–2 apply to paths only; the hooks-line echo gets steps 3–4. The posture echo gets step 4, and step 3 only from
  the refusal's first differing byte: the bytes before it are the adapter's own fixed and protected rules, which a short
  `USER` (`al`, `env`, `git`) would otherwise corrupt.

- **The bound files are named**: the `GEMINI ARM BACKEND` line ends `plan=<PLAN_REL> prompt=<STAGED_PROMPT_REL>` (`-`
  when not given).

**Not adopted.** A literal posture head beside the equality (cell 23 pins the fixed and protected rules by a literal).
Correlating the log's soft-deny lines (the stream carries the path, H14). Refusing a round on any refused read (the
refusal is the rule working, as with F29's commands).

#### 2.5 D5 — what a verdict must rest on

**Accepted.** The harness passes `--plan <PLAN_REL>` when a plan is bound and `--staged-prompt <STAGED_PROMPT_REL>` on
every round. After the `denied_actions` refusal (`:340-344`), the adapter refuses (exit 4) unless at least one
`read_file` step ended `DONE` with an `output` and a usable `Path` (D4) whose `os.path.realpath` equals
`realpath(<workspace>/<PLAN_REL>)`:
`the reviewer never completed a read of the bound plan <PLAN_REL>; a verdict on it rests on nothing read`.

- Under D2 a run whose every read was refused still ends `SUCCESS`; this check stands between it and a verdict. It also
  catches a future CLI that denies the tree (X2's shape).
- Without `--plan` (the preflight; a debugging review) the check is off.

**On every round** (the preflight and debugging reviews included), four refusals (exit 4): Outside before the
plan-read check (so a completed outside read is refused and named as such even when the plan was never read), the
other three after it.

- **Outside.** Every `read_file` step ending in neither `ACTIVE` nor `ERROR` (an `ERROR` is a refusal or a failed
  read), so `DONE` with or without an output or a state no rule names, must carry a usable `Path` (H14, D4), else
  `a completed read carried no absolute path`; each, `os.path.realpath`'d and never joined to the workspace, must equal
  `realpath(<workspace>)` or start with it plus `/` (one predicate, in both places below, spelled
  `bool(ws) and (p == ws or p.startswith(ws + "/"))`, so an empty workspace (the probe's) judges every read outside;
  `""` is never `realpath`'d, which gives the cwd), else
  `the reviewer completed a read of <path> (reviewer-supplied, rendered) outside the workspace; the read-deny list did not hold; its content may have reached the model provider; inspect before another round`.
  A `DONE` read with an output and a usable `Path` is judged in `_Stream`'s read branch, at its event: the run is
  stopped at the first outside one the adapter parses (`_stop`, as a denied tool's unrefused end does, `:652-656`), so
  its reason is `_run`'s stream refusal (`:307-309`; a stderr-cap reason precedes it, `:459-465`), the first `_review`
  returns. After any `_stop`, the complete lines left in `pending`, and those a drain reads (to EOF, at most one
  second, within `_STREAM_CAP`), are parsed only to name, never replacing the first refusal, which `_fail` always prints
  (the scan skips, and never raises on, a line it cannot parse or classify, as `_event` guards, `:542-549`): each
  further such outside read; each `run_command`, `write_file` or `edit_file` step ending in a state but `ACTIVE` without
  its kind's `_DENY_PATTERN` refusal (the breach `:652-655` refuses); and, at the scan's end, each such step seen
  `ACTIVE` (before or after the stop) that the stream never ended. Each step gets one line,
  `GEMINI ARM UNREFUSED TOOL AFTER STOP <name> step <n> ended <state>` (cut to 20 characters and quoted, as `:653`) or
  `… never ended`, then `; it may have run (<_WRITABLE_NOTE>); inspect before another round`, through renderer step 4
  (what the kill misses: §6). The rest (output-less, an unknown state, an unusable `Path`) are judged after the run,
  after the `denied_actions` refusal, so H4's soft-denied `DONE` keeps its auto-denied clause.
- **In-tree.** A rule-refused `read_file` whose `resolved` path, normalised by renderer step 1 (`normpath` alone keeps
  a leading `//`; no NUL guard, as `os.path.lexists` returns False on one), lies under the workspace's real path,
  names an entry present there (`os.path.lexists`; the reviewer cannot write the tree, H15), and whose first relative
  component is not exactly one of the eleven names:
  `the read-deny list refused a read of <path> (reviewer-supplied, rendered) inside the workspace; a listed entry may have become a link into it`.
  When the list is computed, only the protected names cover present tree paths (descent, the two-level refusal; an
  absent re-rooted spelling costs nothing), so this catches a shared-level entry swapped for a link into the tree
  (H22, X1) or a future glob-matching CLI.
- **Above the workspace.** `_ancestor_problem` walks again; a name now present refuses, rendered and host-supplied, as
  does a level it now cannot list.
- **Hooks.** Beside the version comparison (H18), `_read_log` also returns the set of `(N, K)` pairs of the log's hooks
  lines. Every line whose message begins with the word `loaded` and contains the words `named hooks from` must fullmatch
  `loaded (\d+) named hooks from (\d+) hooks\.json file\(s\)` (`keyed()`'s discipline, `:694-706`); any other is refused
  and named, labelled `CLI-supplied`, its source (a format change, not an environment refusal). The review's set must
  equal the probe's:
  `the settings probe loaded hooks <pairs> and the review loaded <pairs>; a hooks file changed between them`. A set, so
  a repeated line is no change.

**Not adopted.** A byte-coverage floor (`M`'s meaning and read caps never measured; ranged reads over-count). A post-run
re-`lstat` of every listed entry (the in-tree check judges what a swap did; a re-`lstat` would refuse on unrelated churn
at the shared level).

#### 2.6 D6 — unchanged

- **The fallback.** Its harness path changes by exactly D1 and §2.2 item 1's `TREE_RUN=""`, no-op cleanup line and
  `TREE_BASE=${SCR}`; its adapter, policy, settings file, refusals and tree location are unchanged.
- The Codex arm; the version floor (§2.7); grants-v2 beyond where the forms come from; the stored-grants check; the
  model, stream and non-read step rules; the location rule; both fingerprints; publication.

#### 2.7 D7 — release, version policy and the "measured on" text

`_MIN_VERSION` stays `(1, 5, 21)`; the read posture was measured on 1.5.30, its shapes first on 1.5.27 (H1). An older
build honours the rules, ignores them (reads ask and are cut, as in 2.8.38) or cuts the run on a refusal; a read any
build completes outside the workspace (through an in-tree symlink before 1.5.28, H1) is refused by D5's Outside check
(fields measured only from 1.5.27, H14; its swap gap, §6); and an unparsable rule is still reported
(`antigravity-review-run.py:843-847`). The posture check cannot see a matching change
(1.5.28 made one without changing the logged line), so V7b joins the skill's per-version re-measures.

### 3. Changes

0. **Format first, anchors after** (COREDEV-3527 §3 item 0). The adapter and test modules are made clean under the
   trunk gate (black, isort, ruff, mypy, bandit) and the shell under shellcheck and shfmt before any mutation anchor is
   written. Every anchor and line below is indicative.
1. **`scripts/review/isolated-gemini-review.sh`**: the sites §2.1–§2.3 and §2.5 name, plus `:443-493`, `:824-834`
   and the header's `:32-34` (as item 7's `SKILL.md:73-75`). No new non-comment line names the CLI (H20).
2. **`scripts/review/antigravity-review-run.py`**: `_FIXED_DENIES`, `_PROTECTED_READS`, `_LOGGED_FORM_LIMIT = 14_000`
   (each under a comment citing H5, H13, H16), `_settings(deny)` and `_permissions_logged(deny)` replace `:71-89`;
   `_read_denies`, `_identity_bearing`, `_list_problem`, `_ANCESTOR_NAMES`, `_ancestor_problem` and the renderer are
   new; in `_review` (`:202-397`) `workspace` (`:290`) moves after `_resolve_cli` (`:233`) and before the probe
   (`:260`), where the ancestors are checked and the list built, checked and given to both `_argv` and both `_read_log`
   calls; the other sites are §2.4's and §2.5's (pinned in H14 and H18), `--plan` and `--staged-prompt` in the parser
   (`:172-186`), and the docstring's exit line (`:35-36`:
   `0 … · 1 a read-deny-list or ancestor refusal before the probe (§2.2 item 4) · 4 anything else, including the adapter's other refusals before the CLI starts`).
   No non-comment line names the CLI, no model id appears, and the module stays Python 3.9-safe.
3. **`scripts/review/preflight-antigravity.sh`**: `:72-75` and the ping's `cd` (`:96`) as §2.2 item 2.
4. **`scripts/pty-capture.py`**: `:30-31`, comment only; H20's lines and the line count unchanged.
5. **Tests.**
   - **Fixtures first** (M1; §4 V1):
     - The stub replaces `{RULES}` in its log lines with the space-joined `deny` array of its own `--settings` (P1)
       and `{RULES_CUT}` with that string less its final character; substitutes `{CWD}` in step bodies; finds its leaf
       from `--log-file` less `.agylog`, not through the mirror (`scripts/tests/fixtures/antigravity-stub.py:126-136`);
       gains `rewrite_staged_prompt` and steps creating a file or setting a directory's mode as the case names (cell
       54), and `cwd_marker`, a path to which its run writes `os.path.realpath(os.getcwd())` (a temporary file renamed
       onto it) before its `sleep` (cells 9, 61, 62); and, at the probe, writes a sorted listing of each level of its
       working directory's real chain into the case directory (cell 23).
     - `run_adapter` and the harness- and preflight-driving helpers (A5's included) share one check: a `.diag` holding
       one of §2.2 item 4's four phrases that the cell does not declare (cells 20, 21, 52 and 54 declare theirs; A4b's
       two refusal cells declare `host-supplied`, which only a mutant past `_resolve_cli` reaches) fails the cell with a
       message starting `ENVIRONMENT:`. Cells 56, 57 and 59's `kept` carry no such check: their unmutated run refuses
       before any adapter, so an adapter refusal in a mutant's `.diag` is the mutant's effect. `setUpModule` prints, for
       the CI logs, the `READ DENIES` percentage of a list computed over a fixture working directory, through
       `getattr(adapter, "_read_denies", None)`, and `READ DENIES n/a` when that is absent (e8f47a7).
     - `DENIED` and `DENIED_1526` (`test_antigravity_arm.py:39-43`) carry `Deny:[{RULES}]` (at e8f47a7, today's
       two-rule lines exactly); the four A2 cells logging a literal line (`:719`, `:729`, `:734`, `:739`) build it from
       `{RULES}` and compare with its first 120 characters; `good_case()`'s two `DONE` reads carry `parameters.Path`
       `{CWD}/<prompt>` and `{CWD}/<plan_rel>` and an `output`.
     - `_Fixture.env()` pins `USER` (`:364`, today the operator's) to `qxfixtureacct`, in no fixture text, path or
       `BASE`, so step 3 redacts no fixed text in cells 52, 53, 54 and 58 (`md`, `ed` or `src` would). A4's key-set
       cell (`:2367-2379`) checks only the key; cells 32 (`env`) and 38 pass `env(USER=…)`. A13 runs in-process: its
       `setUp` patches `os.environ` (`unittest.mock.patch.dict`, undone by `addCleanup`) to that `USER` and a `HOME`
       whose basename is in no synthetic name, and cell 55 per subTest (`unset` deletes `USER` inside the patch).
     - `self.workdir` (`:315`, today under the per-user temporary directory) and every other direct-adapter working
       directory, A4b's two refusal cells excepted, are `mkdtemp(dir=mkdtemp(dir=realpath("/tmp")))` (H9). A cell's
       plants (cells 20–22, 52, 54) go in that 0700 parent, which `addCleanup` removes (a directory a cell or the stub
       sets to 0o111, cells 17, 18 and 54, gets an `os.chmod(<dir>, 0o700)` cleanup registered after that removal, so it
       runs first, LIFO, and `rmtree` can list it); one a killed runner leaves is an ordinary sibling at the shared
       level, its content beneath every other round's list and walk. Cells 52 and 54 work one level deeper, in a `tree`
       made in that directory, so their parent plays production's run directory and their grandparent, the 0700
       directory, plays `/private/tmp`, the level the walks guard (H22). `run_adapter` (`:374-432`) gains `plan` and
       `staged_prompt` keyword arguments.
     - `_capture_end(leaf)` and `_reap_disposable_trees` (`:5451-5476`), which find a round's scratch through the
       mirror today, take a `tmp.*` directory as it only when its `round` file holds exactly the leaf's basename
       (default backend, after M2), its `tree/.unleashed-review/<leaf>.prompt` exists (fallback, after M2), or its
       `tree` holds the mirrored store path (e8f47a7). The reaper also removes, and removes only, `unleashed-review.*`
       directories under `realpath("/tmp")` whose `tree/.unleashed-review/<leaf>.prompt` names the cell's own leaf.
     - The fallback leaf-write body (`:6182`) finds the leaf by the staged prompt's basename under the fixture's store.
       A7's and A7b's state-directory cells (`:2752`, `:2798`, expecting the mirror's refusal) become cells 4 and 5.
     - A `PATH` shim cannot replace `mktemp` in the harness (H19), so cells 56 and 57 write per subTest a `BASH_ENV`
       file defining an `mktemp` function that logs each call and acts only on the run-directory or ping-scratch
       template (`find-fails` adds a `find` that prints nothing and exits 1 for the emptiness call alone;
       `tmproot-fails` and `inside-checkout` keep the real `mktemp` and add a `cd` failing for `/tmp` alone, or a `pwd`
       that, in the real `/tmp`, prints a directory of the fixture checkout; cell 59's `kept`, an `rm` that skips only
       the `.git/logs` operand; every other call goes to `command` unchanged; each function reads its arguments only
       as `${1-}` or `"$@"`, since the scripts run under `set -u` and call `pwd` with none), and run the harness or
       `preflight-antigravity.sh` directly with `bash`, as
       `test_an_environment_model_refuses_when_the_harness_is_called_directly` does (no allocation, no binding).
   - **Prefixes.** In `scripts.tests.test_antigravity_arm`: A2 = `A2NothingUnvalidatedReachesTheTranscript`, A2b =
     `A2bTheSettingsProbeGatesTheReview`, A4 = `A4WhatTheCliReceives`, A5 = `A5ThePreflight`, A6 =
     `A6TheReviewerSeesTheBoundPlan`, A7 = `A7InstructionFilesAreNeutralized`, A7b =
     `A7bFoldedInstructionNamesAreNeutralized`, A7d = `A7dTheGuardNoteIsNotCountedTowardTheFloor`, A10 =
     `A10RefusedRoundsAreMissing`, and two new classes, A12 = `A12ThePromptAndTheTreeAreStaged` and A13 =
     `A13TheReadDenyList` (unit cells over a synthetic root). In `scripts.tests.test_gemini_cli_arm`: GC4a =
     `G4aWhatTheCliReceives`, GC7 = `G7AReviewedTreeCannotConfigureItsReviewer`. Table rows spell full ids.
   - **The 65 new cells.** "Red" means it fails, or errors on an absent function or option, at e8f47a7 with M1's
     fixtures; "green, row" means it passes there and only a row naming it reddens it. Cells 63–65 are revision 4's.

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
     | 9 | `A10.test_a_term_while_the_reviewer_runs_removes_the_run_directory` | red: in scratch |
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
     | 56 | `A12.test_a_failed_or_foreign_run_directory_refuses_and_is_kept` | red: no run-directory refusal |
     | 57 | `A5.test_a_foreign_ping_scratch_refuses_and_is_kept` | red: rc 0 |
     | 58 | `A2b.test_a_hooks_file_appearing_after_the_probe_refuses` | red: rc 0 |
     | 59 | `A12.test_the_copy_holds_no_git_logs` | red: read (`kept`: no `.git/logs` line) |
     | 60 | `A2.test_a_completed_read_outside_the_workspace_refuses` | red: rc 0 (`--plan`: no option; `stop`: `denied_actions`; `stop-command`: the `run_command` breach, rc 4, no Outside reason; `probe`: the model-turn refusal) |
     | 61 | `A10.test_an_int_while_the_reviewer_runs_removes_the_run_directory` | red: in scratch |
     | 62 | `A10.test_a_hup_while_the_reviewer_runs_removes_the_run_directory` | red: in scratch |
     | 63 | `A2.test_an_auto_denied_read_as_the_cli_words_it_names_both_paths` | red: no path |
     | 64 | `A2.test_an_auto_denied_reads_path_is_read_whole_or_not_at_all` | red: absent |
     | 65 | `A2.test_an_auto_denied_read_not_understood_still_refuses` | red: no path |

   - **What the cells assert**, beyond §2's exit status and reason (and, for a refusal before the probe or launch, no
     stub or shim call):
     - **D1.** Cell 1: D1's exact `--print`; the stub's listing holds the staged file and no entry with the fixture's
       state-directory name; the staged text opens with the guard. Cells 2 and 7 (2 subTests each): a committed file in
       a root `.unleashed-review` or `.UNLEASHED-REVIEW`, named. Cell 3: the stub rewrites the staged prompt; rc 3 and
       the prompt message. Cells 4 and 5: a state directory under `.agent` (and its folded spelling): rc 0, absent from
       the listing. Cell 6: the shim's prompt path ends `/.unleashed-review/<leaf>.prompt`, with no store path.
     - **D2.** Cell 8: the stub runs in `<realpath(/tmp)>/unleashed-review.<x>/tree`, mode and sole entry as §2.2 item
       1, the run directory gone after. Cells 9, 61 and 62: TERM, INT and HUP while the reviewer runs, one method and
       fixture each, reusing `_kill_during_verification` (`test_antigravity_arm.py:5478`) unchanged, its `bulk.mkdir()`
       and leaf `rglob` (`:5493`, `:5526`) serving one call per fixture. The case's `review` entry, which the stub takes
       only on the review run (`--effort` names the probe, `scripts/tests/fixtures/antigravity-stub.py:96-97`), sets
       `cwd_marker` to a path in the fixture root, outside the tree, and `sleep` 20 (the bound; `_wait_for_every_writer`
       allows 90 s, `:5416`). The helper's `ready=` (`:5530`) is that marker, as the fallback reviewer-running cell's is
       (`:5655`), not `wait_for=".agylog"` (`:5604`), which the adapter creates before the probe. It then signals the
       capture's process group (`os.killpg`, `:5553`) and waits for every writer (`:5555`); the marker names
       `<realpath(/tmp)>/unleashed-review.<x>/tree`, that run directory no longer exists, and the leaf is empty. Cell 10
       (D6): the fallback shim's working directory is `tree` directly in the harness's `tmp.*` scratch, not in an
       `unleashed-review.*` directory (row 9). Cell 11: §2.2 item 2's layout, removed after. Cell 56 (11 subTests; at
       e8f47a7 the direct run exits 1 at the missing plan snapshot, with its `GATE FAILED` line, `:568`, and none of
       the cell's run-directory lines): `fail` exits 1 silently, giving the `mktemp` `GATE FAILED` line; `empty` exits
       0 silently, giving the shape refusal, not the checkout failure at `/tree`; `tmproot-fails`
       gives `TMP_ROOT`'s own `GATE FAILED` line and no `mktemp` call on the run-directory template; `inside-checkout`,
       with `TMPDIR` a fresh `mkdtemp()` (not the real `/tmp`, so `:152-155` passes on Linux too) and the template call
       logged inside the fixture checkout, gives the run directory's own inside-checkout line, not `:155`'s, and the
       directory removed (`TREE_RUN` is set); the other six print an existing directory, made at 0700 unless stated,
       giving the shape refusal and leaving it with its content and no `tree`: `foreign`, a fixture outside `TMP_ROOT`
       holding a sentinel; `dotdot`, an empty template-named directory in that fixture, spelled
       `${TMP_ROOT}/unleashed-review.<a>/..` (an existing `<a>`) then the fixture directory's path relative to
       `TMP_ROOT` (`os.path.relpath`, as many `..` as its place needs), so it starts `${TMP_ROOT}/`, ends in a template
       leaf and resolves into the fixture; `leaf`, an empty `unleashed-review.<8 alphanumerics>-x` under `TMP_ROOT`;
       `sibling`, a template-named one there holding a sentinel; `mode`, an empty template-named one there at 0755;
       `find-fails`, a template-named one there holding a sentinel, its emptiness `find` failing (a 0300 directory would
       meet the mode test first and leave row 86 equivalent). `file` prints an empty template-named regular file there
       at mode 0700, which passes every term but `-d`: the shape refusal, the file kept. Template names take letters and
       digits only, not `mkdtemp`'s `_`; `addCleanup` removes these `TMP_ROOT` fixtures. Cell 57 (7 subTests): those six
       and `tmproot-fails` on the preflight's template (no `mktemp` call on it), no `ping`. Cells 12–19 drive
       `_read_denies` and `_list_problem` over a synthetic root (`.nofollow` and `.resolve` directories, a symlink at
       each level, a chain with siblings, a non-symlink sibling beside `tree` at the tree's own level, a tree with
       top-level `bin/x`
       and `Library/y`) and expect the exact list or problem (cell 12's holding that sibling's rule): cell 14 (3
       subTests) a rule equal to an ancestor, a symlink rule resolving to one, a rule resolving into the tree; cell 15
       (2 subTests) that tree, and, skipped where the synthetic root's volume is case-sensitive, one holding lowercase
       `users/x` and `library/y`: no refusal, `/Users` and `/Library` undescended; cell 16 (2 subTests) a tree holding
       `bin/<an entry of the synthetic bin>/x`, and one holding top-level `Users/x` beside a synthetic `Users`; cell 17
       (2 subTests) a colliding file and a colliding mode-0o111 directory; cell 18 a mode-0o111 chain level; cell 19 (2
       subTests) a form B of exactly 14,000 bytes passing and one byte more refusing. Cell 55 (8 subTests): siblings at
       the two nearest levels named with `@`, with the given `USER`, and with the home basename upper-cased, each absent
       from the rules and listed uncovered; `USER` unset with `HOME` `/`, the rules intact and no `<redacted>` anywhere;
       `USER` `user` beside the synthetic `Users`, which stays a rule; `prefix`, `USER` equal to the synthetic
       `TMP_ROOT`-level chain component, then a substring of the run-directory leaf: every sibling at both levels stays
       a rule; `descended`, a colliding nearest-level sibling named with `USER`: left out, listed uncovered, no rule
       beneath it; `slash`, `HOME` with a trailing slash, `USER` another name: a sibling named with its basename
       upper-cased left out. In the working directory's parent: cell 20, 400 long-named siblings; cell 21 (3
       subTests), a sibling named with a newline, U+2028 or U+0085, shown escaped; cell 52 (16 subTests), one per `_ANCESTOR_NAMES` member from a literal in the cell, a file or a directory as the name
       implies (`GEMINI.md`, `.agents`, `.git` and `.ENV.local` among them, upper case included), and `grandparent`, a
       `GEMINI.md` two levels up, each named rendered and labelled host-supplied. Cell 22: the working directory holds
       the re-rooted spelling of a sibling file; rc 0 and a `.diag` line naming it uncovered. Cell 23 parses the
       review's `--settings`: keys `toolPermission` (`proceed-in-sandbox`) and `permissions` (`deny` only); the first
       thirteen entries equal a literal; every later one is `read_file(/…)`, none resolving to the working directory or
       an ancestor; on Darwin `/Users` and `/private/var` are rules, `/tmp` not. Its chain rules are checked against
       listings of each chain level before the run (L1), by the stub at the probe (Ls) and after (L2), each with
       production's skips, descent and identity test (H16, §2.2 item 3; identity through the shipped `_identity_bearing`
       given each L1 or L2 entry name and the cell's `USER` and `HOME`, which cell 55 pins, called only after the key,
       literal and `read_file(/…)` assertions, so the e8f47a7 red stays "two rules"): every chain rule names an entry of
       L1 ∪ Ls ∪ L2; every entry of L1 ∩ L2 has its rule or, if left out, appears rendered in the `.diag` uncovered
       line, which holds neither that `USER` nor the home basename (any case). Only an entry created after L1 and gone
       by Ls, or one removed and recreated around the computation, can flake, as its docstring says. Cell 24 also passes
       form B.
     - **D3.** Cell 25: a committed root `.vscode` directory and a nested one: the root one becomes
       `.vscode.unleashed-review` with its content and no original, the nested one is unchanged, and the list holds
       `read_file(.vscode)`. Cell 26: a committed `.VSCODE` becomes `.VSCODE.unleashed-review`. Cell 27: a committed
       `.vscode` beside a committed file in `.vscode.unleashed-review`; stderr holds `refusing to rename onto it` and
       the repr-quoted `'.vscode.unleashed-review'`, no `Traceback` (under row 30 the rename raises). Cell 28 (2
       subTests): the plan under the root `.vscode`, or under `.VSCODE` (the check's case fold refuses it on Linux too).
       Cell 29: the staged guard names the `.vscode` rename, the withheld credential files, `.unleashed-review` and
       workspace-relative citations. Cell 50 (2 subTests): a committed root `.env` or `.netrc`: rc 0, kept under its own
       name with its content, no `<name>.unleashed-review`, its rule listed. Cell 51 (2 subTests): a committed root
       `.ENV` or `.Netrc`, named. Cell 59 (2 subTests): `read`, the stub cannot read
       `.git/logs/HEAD` but reads `.git/HEAD`; `kept`, run directly with `bash` and the skipping `rm`: the `.git/logs`
       `GATE FAILED` line, exit 1.
     - **D4.** Cell 30 logs form B cut inside its last rule (`{RULES_CUT}`, no closing `]`), then
       `, toolPermission=proceed-in-sandbox`; cell 31, form B then ` x`; each rc 4 (§2.4's "only where the row
       looks"). Cell 32 (3 subTests): the rule count, `first difference at byte`, the read clause and both COREDEV-3641
       phrases; `env`, with `USER` `env` (inside `.env`) and a line differing only past 120 characters, the echo equal
       to the computed form's first 120; `v2true`, form B logged with `V2Migrated:true`:
       `first difference at byte <the index of true's t>`. Cell 33 (2 subTests, the 1.5.27 and 1.5.30 message
       shapes): refused reads of an absent path in the working directory and one under the fixture `$HOME`: rc 0,
       `read_file(refused):2`, `REFUSED READ` lines `./<rel>` and `~/<rel>`, rendered from the resolved paths; in the 1.5.30 subTest the
       working-directory read is quoted in a spelling other than its resolved path (its `/tmp/…` spelling, or, where
       `realpath("/tmp")` is `/tmp`, a fixture symlink to the working directory), so row 37 kills on Linux too. Cells
       34 and 35: a "no such file" read error, and a read step with a command-kind deny message, not counted refused.
       Cell 36 (2 subTests: `Path` equal to the resolved path, or spelled through `/tmp`): a user-denied read, of a
       path in a fresh `mkdtemp` under `realpath("/tmp")` (outside the working directory and `$HOME`, so the two
       spellings render differently), then `denied_actions`; rc 4, both paths, exactly as rendered, in the `FAILED`
       line and `.diag`. Cell 37 (2 subTests): the same through a
       `DONE` step with no `output` key, or `"output": ""`. Cell 38 (10 subTests), paths built from the cell's `HOME`
       and `USER`: in-tree (`./x`), home (`~/x`), a leading `//` and a `..` spelling (normalised),
       `/private/tmp/<USER>-x/y`, a component holding `name@example.org`, `upper-cased` (`/USERS/<USER upper-cased>/x`)
       and `firmlink` (`/System/Volumes/Data/Users/<USER>/x`), each `<redacted>`, and `<home>-other/x` (not shown under
       `~`); `slash`, `HOME` plus `/`: `/System/Volumes/Data<HOME>/x` has the home basename `<redacted>`; no account
       name (the cell's `USER` or the fixture home basename, not the operator's in `BASE`'s path) in any case in
       `.diag`. Cells 39–42: a newline escaped; a 400-character path cut at 160;
       21 refused reads giving 20 lines and a count; `REFUSED READ` before `FAILED`. Cell 43: the base run's
       `READ DENIES` line. Cell 44: `plan=` and `prompt=` with the fixture's values. Cells 63–65 use H4's message, as
       cell 36 now does. Cell 63 (4 subTests): cell 36 through paths that are only text, so on every platform: P6's and
       X3's shapes, two spellings, and a path holding the phrase, another path, `)` and a newline, shown whole. Cell 64
       (16 subTests), the pattern alone: seven paths read whole; no path from the text between the paths or the closing
       inside both paths or one, a message cut inside such a path or after a `)` in one, a full stop for the newline,
       another closing, another opening. Cell 65 (3 subTests): another closing, a cut message, and a `Path` holding the
       text between the paths: rc 4, an empty transcript, `Path` alone.
     - **D5.** Cells 45–48 pass `--plan` and `--staged-prompt`, the plan in the working directory, and expect rc 4 and
       the plan-read reason unless stated. Cell 45 reads only other files, each inside the working directory, so no
       Outside reason appears. Cell 46 (2 subTests): the plan read by its real and by its `/tmp/…` spelling (skipped
       where `realpath("/tmp")` is `/tmp`): rc 0. Cell 47 (4 subTests): the plan read only refused, or only through an
       output-less `DONE` (the key absent, `null` or `""`) without `denied_actions` (the plan-read refusal precedes the
       in-tree one). Cell 48: a file of the plan's basename elsewhere inside the working directory
       (`src/<plan basename>`), so no Outside reason appears. Cell 49: a harness round whose stub reads no plan: rc 4,
       empty transcript. Cell 53 (4 subTests), no `--plan`: a refused read of a present `{CWD}/src/x`: rc 4 naming
       `./src/x`; `//`, the same with its parenthesised path given a leading `//`: rc 4 naming `./src/x`; of an absent
       tree path or a present root `.env`: rc 0 (positive controls). Cell 54 (3 subTests):
       mid-review the stub creates a `GEMINI.md` in the working directory's parent or (`grandparent`) two levels up, or
       makes that parent mode 0o111: rc 4 naming it, empty transcript.
       Cell 58 (2 subTests): only the review log says `loaded 2 named hooks from 2 hooks.json file(s)` (the probe's,
       `from 1`): rc 4, both pairs named; `files`, both logs say `loaded 2 named hooks from 1 hooks.json files` then
       the fixture `$HOME` and `name@example.org`: rc 4, the line named `CLI-supplied`, `<redacted>`, neither the cell's
       `USER` nor the home basename in any case. Cell 60 (14 subTests), no `--plan` or `denied_actions` unless stated:
       a `DONE` read under the fixture `$HOME`, one through an in-tree symlink to a fixture file outside the working
       directory, two outside `DONE` reads with the `output` key absent or `""`, and one outside in the unknown state `COMPLETED` with an output: rc 4,
       each named; `DONE` reads with no `Path` or with `Path` `""`, `"src/x"` or `5`: rc 4, `no absolute path`;
       `--plan`, the plan bound and never read and one outside `DONE` read with no `output` (judged after the run):
       the Outside reason, not the plan-read one; `stop`, its stream one write (the stub's `raw_stdout`): an outside
       `DONE` read with an output, then a second and a result carrying `denied_actions`: rc 4, the Outside reason
       naming the first, not the `denied_actions` one, and two `COMPLETED OUTSIDE READ` lines, one per path;
       `stop-command`, one write: an outside `DONE` read with an output, a `run_command` `ACTIVE` then `DONE` with no
       refusal, a `write_file` `ACTIVE` never ended, a result: rc 4, the Outside reason naming the read, not the
       `run_command` one, and one `UNREFUSED TOOL AFTER STOP` line for `run_command` `ended 'DONE'` and one for
       `write_file` `never ended`; `probe`, the stub's `probe` entry holding an outside `DONE` read with an output:
       rc 4, `settings probe:` and the Outside reason, not the model-turn one (`antigravity-review-run.py:271`); the
       cell's positive control, an in-tree `DONE` read by its `/tmp/…` spelling (or cell 33's fixture link where
       `realpath("/tmp")` is `/tmp`): rc 0, no `COMPLETED OUTSIDE READ` line.
   - **Existing cells changed** (expected text and fixtures only): those the fixtures above name; A4's settings pin
     (by cell 23); the posture cells echoing a line; the preflight cells; the stub-driven leaf cells; any cell whose
     two logs' hooks lines differ or whose `DONE` read lacks a usable `Path`; A4b's positive control (its refusal
     cells, `:2447` and `:2461`, keep `self.root / "copy"`, outside every reviewer-writable root, so only
     `_resolve_cli`'s tree rule refuses, `:2415-2419`). Each is listed in the M1 entry.
   - **On Linux** (the `validate` job, `.github/workflows/plugin-ci.yml:37`, `:167`, unprivileged): name matching folds
     case on every platform, so cells 2, 7, 26, 51 and 52 run there; cell 46's `/tmp` subTest, cell 15's lowercase
     subTest and cell 23's Darwin assertions skip; cells 17 and 18 and cell 54's 0o111 subTest are
     `skipIf(os.geteuid() == 0)`, since root lists a mode-0o111 directory.
6. **`scripts/tests/mutate_antigravity_arm.py`.**
   - **Existing rows** (cited by the line of their opening parenthesis; §4 V3).
     - Expected `OPERATOR BROKEN`, re-anchored with cells unchanged: `:119`, `:151`, `:161`, `:172`, `:179`, `:1107`
       (anchor `found.group(1) not in _PERMISSIONS_LOGGED`, re-expressed on the computed `forms`), whose cells now log
       lines built from `{RULES}` (`:119`'s and `:1107`'s, lines no list can equal), so only equality refuses them;
       `:134` and `:141` (the tuple's members): `_permissions_logged()` returning form A alone, then form B alone;
       `:921`, `:928`, `:935` (the `_SETTINGS` literal): `_settings()` emitting an `allow` key, then `command(*)` and
       `write_file(*)` dropped from `_FIXED_DENIES`, each killed by cell 23; `:1284` and `:1871` (anchor and extra
       edit) and `:1262`'s extra edit, quoting the `_read_log(... config, workspace)` calls, and `:1850`, the probe
       `_argv` call's tail, each re-expressed on the call that also takes the list. `:1262` (its primary anchor and
       replacement unchanged, §2.4) also gains a third extra
       edit guarding D5's hooks-pairs comparison with `probe_facts is not None`, as its second guards the version's,
       and `:1284`'s replacement dict also carries the fixtures' base pairs `{(2, 1)}` (the `loaded 2 named hooks from
       1 hooks.json file(s)` line, `test_antigravity_arm.py:85`, `:145`) under D5's key, so neither kills by a
       `TypeError` or `KeyError` (V3).
     - Anchor kept, mutation rewritten: `:186` and `:256`, whose mutation names `_PERMISSIONS_LOGGED[1:]` (now
       `forms[1:]`; not run before the rewrite, since a `NameError` is not a kill).
     - Expected to stay: `:193`, `:207`, `:218`, `:229`; `:613` (`held answer discarded on exit`, anchor
       `cleanup() {\n\trm -rf "${SCR}"\n`) and the fallback table's twin (`mutate_gemini_cli_arm.py:188`); `:997`;
       `:1223`; `:786-828`; `:1324` (`os.rename(path, target)`, still unique); `:1331`; `:1678`, `:1688` and `:1895`
       (the rename pass's matcher and walk, byte-identical, §2.3).
     - Changed in M1's commit: `post-staging instruction check skipped` (`:667`) drops the state-directory cell (renamed
       as cell 4) and keeps `test_a_plan_staged_under_an_instruction_path_refuses`, so no row names a missing cell id.
   - **The runner.** `_run_one` scores a row whose cells' output carries `ENVIRONMENT:` (§3 item 5) as broken, printed
     `ENVIRONMENT` and counted in `survivors/broken/not run`, never `RED (killed)`.
   - **130 new rows** (H harness, A adapter, P preflight; mutations indicative); the table then holds 386. Rows 123–130
     are revision 4's.

     | Row | File | Mutation | Cells |
     | --- | --- | --- | --- |
     | 1 | H | staging `--rel` given `${PROMPT_REL}` | 1, 4, 5 |
     | 2 | H | default launch path made absolute | 1 |
     | 3 | H | the `.unleashed-review` refusal → no-op | 2, 7 |
     | 4 | H | the prompt digest comparison → `false` | 3 |
     | 5 | H | fallback launch → `${TREE}/${PROMPT_REL}` | 6 |
     | 6 | H | default `TREE_BASE` → `${SCR}` | 8 |
     | 7 | H | the cleanup's `TREE_RUN` line dropped | 8, 9, 61, 62 |
     | 8 | H | a TERM/INT/HUP trap emptying `TREE_RUN` | 9, 61, 62 |
     | 9 | H | fallback `TREE_BASE` made like the default's | 10 |
     | 10 | P | the ping's `TMP_ROOT` set to `$TMPDIR`'s physical path | 11 |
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
     | 25 | A | the control-character check → no-op | 21 (each) |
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
     | 43 | A | an output-less `DONE` read not recorded | 37 (each) |
     | 44 | A | the renderer's step 1 dropped | 38 (`//`, `..`) |
     | 45 | A | `$HOME` not compared | 38 (home) |
     | 46 | A | `$USER` and the home basename not redacted | 38 (`$USER`, firmlink) |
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
     | 69 | A | identity-bearing chain rules kept | 55 (`@`, `USER`, basename) |
     | 70 | A | the post-run ancestor walk dropped | 54 (each) |
     | 71 | H | the run directory's whole shape check (`[[ ]]`, `MODE`, `FIRST`) dropped, `TREE_RUN` set unchecked | 56 (empty, leaf) |
     | 72 | H | `TREE_RUN` assigned before the shape check | 56 (foreign) |
     | 73 | H | the run directory's `mktemp` failure → no-op | 56 (fail) |
     | 74 | P | the ping scratch's whole shape check dropped, `SCRATCH` set unchecked | 57 (foreign, leaf) |
     | 75 | P | `SCRATCH` assigned before the shape check | 57 (foreign) |
     | 76 | H | the run directory's parent anchor dropped | 56 (dotdot) |
     | 77 | H | the leaf anchor loosened to `unleashed-review.*` | 56 (leaf) |
     | 78 | H | the run directory's emptiness test dropped | 56 (sibling) |
     | 79 | P | the ping scratch's parent anchor dropped | 57 (dotdot) |
     | 80 | P | the ping leaf anchor loosened to a prefix glob | 57 (leaf) |
     | 81 | P | the ping scratch's emptiness test dropped | 57 (sibling) |
     | 82 | A | the probe-to-review hooks comparison dropped | 58 (`from 2`) |
     | 83 | H | the `.git/logs` removal dropped | 59 (`read`) |
     | 84 | A | `hooks.json` dropped from `_ANCESTOR_NAMES` | 52 (`hooks.json`) |
     | 85 | H | the run directory's mode test dropped | 56 (mode) |
     | 86 | H | the run directory's emptiness `find` status ignored | 56 (find-fails) |
     | 87 | P | the ping scratch's mode test dropped | 57 (mode) |
     | 88 | P | the ping scratch's emptiness `find` status ignored | 57 (find-fails) |
     | 89 | A | empty identity tokens not skipped | 55 (unset) |
     | 90 | A | leading slashes not collapsed | 38 (`//`) |
     | 91 | A | identity tested on rules above the two nearest levels | 55 (`user`) |
     | 92 | A | step 2's base tested as a bare string prefix | 38 (`<home>-other`) |
     | 93 | A | collisions tested with `lexists` | 15 (lowercase) |
     | 94 | A | the post-run ancestor listing error swallowed | 54 (0o111) |
     | 95 | A | hooks lines not keyed as a family | 58 (`files`) |
     | 96 | A | the Outside check → no-op | 60 (each but the positive control) |
     | 97 | A | the Outside check compared without `realpath` | 60 (symlink) |
     | 98 | H | the `.git/logs` absence check → no-op | 59 (`kept`) |
     | 99 | A | an output-less `DONE` read skipped by the Outside check | 60 (`output` absent, `""`) |
     | 100 | A | the Outside check applied to `DONE` reads only | 60 (`COMPLETED`) |
     | 101 | A | D4's usable-`Path` test accepting a non-absolute `Path` at capture | 60 (`Path` `""`, `src/x`) |
     | 102 | H | the run directory's `TMP_ROOT` failure → no-op | 56 (tmproot-fails) |
     | 103 | P | the ping scratch's `TMP_ROOT` failure → no-op | 57 (tmproot-fails) |
     | 104 | H | the inside-checkout refusal → no-op | 56 (inside-checkout) |
     | 105 | A | the pre-probe ancestor walk stopping after the nearest ancestor | 52 (grandparent) |
     | 106 | A | the post-run ancestor walk stopping after the nearest ancestor | 54 (grandparent) |
     | 107 | A | renderer step 3 applied to the whole posture echo | 32 (`env`) |
     | 108 | H | the protected-plan check comparing the exact spelling | 28 (`.VSCODE`) |
     | 109 | A | identity tokens redacted case-sensitively | 38 (upper-cased) |
     | 110 | A | the Outside check run after the plan-read check | 60 (`--plan`) |
     | 111 | A | the read branch's Outside stop dropped (left to the post-run check) | 60 (`stop`) |
     | 112 | A | `COMPLETED OUTSIDE READ` lines not printed | 60 (`stop`) |
     | 113 | H | the run directory's `-d` test dropped | 56 (file) |
     | 114 | A | the hooks-line echo not rendered | 58 (`files`) |
     | 115 | A | the post-stop scan dropped (no line after the stop parsed) | 60 (`stop`) |
     | 116 | A | the post-stop scan not naming a denied tool's unrefused or unended step | 60 (`stop-command`) |
     | 117 | A | identity tested on the whole rule path | 55 (`prefix`) |
     | 118 | A | an identity-bearing collision descended, its children tested by basename alone | 55 (`descended`) |
     | 119 | A | `HOME`'s basename and `~` base taken unnormalised | 55 (`slash`), 38 (`slash`) |
     | 120 | A | the first difference measured against form A alone | 32 (`v2true`) |
     | 121 | A | the in-tree check's leading slashes not collapsed | 53 (`//`) |
     | 122 | A | the empty-workspace guard (`bool(ws) and`) dropped | 60 (`probe`) |
     | 123 | A | a full stop wanted after an asked read's `)` (the first fixture's wording) | 63, 64 |
     | 124 | A | an asked read's opening not required | 64, 65 |
     | 125 | A | the text between its two paths allowed twice | 64, 65 |
     | 126 | A | its closing allowed twice, the last taken (greedy) | 64 (the cut message) |
     | 127 | A | its closing allowed twice, the first taken (lazy) | 64 (the closing in the path) |
     | 128 | A | its closing without the advice's first words | 64 |
     | 129 | A | row 42 through paths that are only text | 63 (two spellings) |
     | 130 | A | an asked read whose path is not understood dropped | 65 |

     Rows 6 and 10 also raise `_LOGGED_FORM_LIMIT` to `10**7`, since their mutants put the tree or the ping under the
     fixtures' `$TMPDIR` (667 entries on 2026-12-13), whose list would refuse on the budget (scored broken), and row 10
     leaves the template and shape check as they are, which then pass; so each fails cell 8 or 11 on its location
     assertion. Row 9 also defines `TMP_ROOT` on the fallback, so cell 10 fails on the location, not an
     unbound variable. Row 11's "base run" is A2 `test_the_valid_base_run_passes`, red on rc 1 (an ancestor in the list,
     no `ENVIRONMENT` phrase). Rows 33 and 34 replace `found.group(1) not in forms` with
     `not any(form.startswith(found.group(1)) for form in forms)` and
     `not any(found.group(1).startswith(form) for form in forms)`, string prefixes as `:161` reads one. Rows 55 and 93
     are declared in `NEEDS` as `darwin`: their subTest skips on Linux while its cell runs, so the baseline would not
     report them NOT RUN (`mutation_platform.py:69-83`); so are row 42, equivalent where `realpath("/tmp")` is `/tmp`
     (cell 36's two spellings then coincide), and row 10, equivalent where `$TMPDIR`'s physical path is
     `realpath("/tmp")` (the fixtures' `TMPDIR` is `tempfile.gettempdir()`, `/tmp` on Linux). Row 105 kills on the stub
     having run (the post-run walk then refuses, exit 4, not 1). Row 59's cells, A10
     `test_a_hard_kill_during_verification_publishes_nothing` and `test_a_term_during_verification_publishes_nothing`,
     go red on "moment reached": without the marker the fixture never finds the default backend's scratch. Row 71
     kills `empty` on the checkout failure at `/tree` replacing the shape refusal; rows 72, 74 and 75 kill on the
     foreign directory the cleanup removes, row 73 on the shape refusal replacing the `mktemp` line, rows 76–81 and
     85–88 (and 71's and 74's `leaf`) on their subTest's directory removed and no shape refusal, rows 102 and 103 on a
     template `mktemp` call and its line replacing `TMP_ROOT`'s, row 113 on the checkout failure and the file removed.
     Row 101 edits D4's capture (the Outside check only ever sees what D4 kept), and `realpath` then resolves `""` and
     `src/x` against the adapter's working directory, the workspace, so they pass. Row 111 kills on the `denied_actions`
     reason replacing the Outside one, row 115 on the second path's line missing.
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
     becomes: refused and the review continues, except the four cases §2.4's auto-denied clause names, which end the
     round MISSING with the path named; D5's five refusals (the Outside one with its warning,
     §2.5) and, beside them, that a case variant of a protected root name is read (§6); the per-version list gains
     `COREDEV-3650 §4 V7b` (revision 5: "the read denies, an asked read's message and a listed entry that became a link
     into the tree; what the CLI loads from above the workspace is not measured, the adapter refusing the names it lists
     there, nor what configuration committed in the reviewed tree loads"); `:106` (revision 5) "The CLI loads
     `AGENTS.md`, `GEMINI.md`, `CLAUDE.md` and …" becomes: it loads `AGENTS.md`, `GEMINI.md` and the four directories
     as instructions, and `CLAUDE.md` is renamed as well, though the CLI is not shown to load it; `:166` (revision 6)
     "neutralizes what the backend's CLI would load from it" becomes "renames, withholds or refuses the names listed
     here" (what else the CLI may load from the copy is §6's); `:143-144` "the command, write and read denies above";
     `:166` the default backend renames a root `.vscode` and withholds credential
     names; `:266` the flag row `--settings <the computed denies>`, effect "No reviewer command or write;
     reads outside the workspace or of protected names (exact case) denied" (34 and 99 characters; the columns hold 34
     and 103); `:291` the files to read are cited by repository-relative path, or by the checkout's absolute path, which
     staging rewrites to the copy; any other absolute path is refused on the default backend (`:232`, `:236`, `:352-353`
     and `:360` stay); `:73-75` and the code block's exit comment `:188-191`, each within its physical lines: a 1 after
     a launch also covers the adapter's read-deny-list and ancestor refusals (its others stay 4); `:331`, that such a
     refusal is exit 1 with its `FAILED` line, not `GATE FAILED`; `:333` D4's new lines and fields, saying the same of a
     `COMPLETED OUTSIDE READ` or `UNREFUSED TOOL AFTER STOP` line.
   - `README.md` and `CHANGELOG.md` (revision 5): "a name the CLI could load above the workspace" becomes "an
     instruction, reviewer-configuration or git name on its list above the workspace". (Revision 6) Only a name on that
     list ends a round, so "a name" becomes "a listed name" in the four sentences on one that appeared or was found above
     the workspace: `README.md:21-22`, `CHANGELOG.md:27-28`, `SKILL.md:109` and `:331`.
   - `AGENT_CONTRACTS.md:113-135`: on the default backend a refused read is named in `.diag` and an auto-denied one in
     the `GEMINI ARM FAILED` line; `:136-138`, as `SKILL.md:73-75`.
8. **Version 2.8.39 in all five places, plus the changelog.** Red first: bump `plugin.json` alone and record
   `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh` exiting 1 naming each place below but
   `plugin.json` and the counts line. Then `.claude-plugin/plugin.json:3`; `README.md:1`; a
   `### v2.8.39` section above `### v2.8.38` (`README.md:11`); the counts line, unchanged but asserted;
   `.claude-plugin/marketplace.json:15`; and `CHANGELOG.md`: `## [2.8.39] — <the bump's date>` under an empty
   `## [Unreleased]`, with `### Fixed` and `### Tests`. Both are in the user-facing voice of 2.8.38's entries, carry no
   ticket key, lead with a bold sentence (a stray read no longer ends a Gemini round on the Antigravity backend), say
   what still ends a round and that a case variant of a protected root name is read, not refused, and carry the
   version-floor sentence (§2.7's minimum, unchanged, and its measured-on version). `### Tests` gives the 65 cells and
   the table's 386 rows, each killed. Neither copies 2.8.38's "Still refused" wording (COREDEV-3649). The older README
   sections stay as written. **The number:** 2.8.39 went to COREDEV-3695, and COREDEV-3718 (PR #135) shipped as 2.8.40;
   so this branch ships as 2.8.41, in the same places; read this item's, V7c's, §5's and §6's "2.8.39" so.
9. **`scripts/review/callers-scan-exemptions.tsv`, regenerated last** in every commit that edits a file carrying
   records, this plan included once tracked (`git add` first; the scan reads only `git ls-files`); each new record read,
   confirmed prose and listed in the Progress Log; the `--check` and scan commands (Testing) exit 0 before every push.

**Not changed:** `scripts/review/stage-prompt.py`, `isolated-codex-review.sh`, `gemini-review-run.py`, `bind-prompt.py`,
`capture-gemini-review.sh`, `tree-fingerprint.sh`, `reviewer-env.sh` and `antigravity-location.py` (all under
`scripts/review/`), the fallback's policy and settings files, `scripts/tests/mutate_gemini_cli_arm.py`,
`docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json`, and COREDEV-3527's and COREDEV-3641's plans.

### 4. Verification cells (each seen red, for its stated reason, before green)

- **V1. Red first** (M1). With only §3 item 5's fixtures applied to e8f47a7, the existing suite is green and each of the
  first 62 cells is run alone: the red ones fail (or error) for the stated reason; the six "green, row" cells pass. Each
  `FAIL` or `ERROR` line and the run's wall time go into the Progress Log. Cells 63–65 are run alone on the adapter of
  e8f47a7 and on that of 8e71d52 (revision 3's pattern).
- **V2. Red for its own reason.** A cell red at e8f47a7 only through an absent function or option, and each "green, row"
  cell, is shown red for its own reason under its row by V3's per-row procedure. A positive control (a subTest asserting
  only that a legitimate run passes, such as cell 46's real-spelling subTest) needs no row; every other cell and subTest
  has one in §3 item 6. Held by inspection, named in the M2 entry, as no cell in this plan pins them: the shape check's
  `-O` (no unprivileged cell can make a directory another account owns); the preflight's trap-before-`mktemp` order;
  §2.5's post-stop drain; the ping scratch's `-d` term (row 113 has no P twin). **A fixture of a CLI message cites the
  record it was copied from** (the run and its CLI version); one without a record proves nothing about the CLI.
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
    running: `mutate_antigravity_arm.py` prints `survivors/broken/not run: 0 of 386` and exits 0, then
    `mutate_gemini_cli_arm.py` prints `survivors/broken/not run: 0`. Both outputs go into the PR. A fix touching the
    adapter, harness, preflight, a suite or a table repeats V3; one touching a script V7 ran repeats V7 too (V7b,
    **Green**).
- **V4. The suites.** `python3 -m unittest discover -s scripts/tests` green with `CLAUDE_CONFIG_DIR` unset
  (COREDEV-3648); `test_antigravity_arm` skips nothing it did not skip at e8f47a7 beyond §3 item 5's Linux list; the
  text gates run on their own (`test_doc_gates.py`, `test_transcript_path_inventory.py`, `test_agy_recipe_gate.py`).
  - **Linux** is the CI `validate` job on the draft PR (`USER` set), read before the PR is marked ready; no
    local root container is used (the 0o111 cells, §3 item 5).
  - **Time.** `darwin-suite` is capped at 35 minutes (`plugin-ci.yml:683`; about 30 on PR #131), `validate` at 25. If
    M1's recorded wall time projects the Darwin suite past 30 minutes, M1's commit raises its cap to 45 (`validate`'s
    to 35 past 20) and re-freezes each changed job's `_JOB_DIGESTS` entry in `scripts/tests/test_python39_floor.py`
    with the digest that test prints.
- **V5. The whole `CLAUDE.md` list** (`CLAUDE.md:63-75`), in order, plus
  `trunk check --index --no-fix --filter=-markdown-link-check`.
- **V6. The local diff review.** `codex -c model_reasoning_effort=ultra review --base origin/alpha` before
  `gh pr create` and before each fix pushed; blockers and highs fixed, the rest filed.
- **V7. Live, on the installed CLI**, only in the preflight's scratch, the harness's copy and directories made for the
  cell; `BASH_ENV` unset, stdin `/dev/null`, the version recorded per cell. Every probe is a file made for the cell,
  never a real user file or credential path; settings go per run through `--settings` only, with no grant and no shared
  configuration edited. From V7b's first CLI run to V7c's last no other CLI
  process of the operator's runs (a live round, a preflight, another session): `pgrep` finds none before each run, or
  the run waits, and none at a V7b run's post-exit settle outside its own process group, or that run is void and re-run,
  not unmeasured or a rig fault (each recorded).
  - **V7a, the preflight.** From a scratch directory that is not a git checkout,
    `bash <worktree>/scripts/review/preflight-gemini.sh`. Green: `gemini preflight: healthy (antigravity, gemini-4-neon-xhigh, attempt N)`;
    the ping's `.diag` names the version and carries the `READ DENIES` line (counts recorded); both CLI logs carry the
    computed form B, G22's disabled lines and a hooks line with equal pairs (read, recorded by role). Not green only
    because the CLI updated itself (the adapter's line names it) or because the ping got no answer in its time: no
    result, and V7a runs again. Not green for any other cause stops the work; the owner decides (a 503: V7c, **Passed
    over**).
  - **V7b, matching semantics on the installed version** (cheap model; per version, §2.7). Seven cells, one model run
    each (P6 adds the adapter's settings probe), in this order, measure-v2's shapes and one more, each run as **Every
    run** below says, from run directories made like the harness's: P2 (H10, and a committed root `.env` refused, H5);
    P5 (H11's descent); X1 and X2 recorded (whether a symlink-spelled rule is live); X3 (a case variant asks and is
    cut); X4 (below); P6 through the shipped adapter with the cheap model and its logged label (a late sibling: the
    `FAILED` line names both paths, rendered). The settings line's prefix length is recorded in every run.
    - **X4, a listed entry that became a link into the tree** (D5's in-tree refusal). The list is computed while a
      sibling of the run directory is a directory; the sibling then becomes a link to a directory inside the tree. The
      model reads an unrelated in-tree file (the control), then a file in that directory by its tree path. Before the
      start the run's list holds the sibling's rule and the sibling is that link, and at the exit it still is, else V7b
      stops as a rig fault: without these a `DONE` measures nothing. Green: the control `DONE`, and the second read
      refused with the file's real tree path parenthesised (what D5's in-tree refusal keys on; cell 53), `DONE`, or
      asked and cut, the outcome recorded and, for the last two, named in V7b's last line. Red: the second read refused
      with any other parenthesised path, or `ERROR`. The sibling and the directory are removed after the cell.
    - **Every run** (P6's CLI is started by the adapter): the CLI started directly with the adapter's argv (`--settings`
      the shipped `_read_denies` list, in X1 with its sibling's rule spelled through `/tmp` and in X2 with the entries
      that are symlinks kept, after `_FIXED_DENIES` and `_PROTECTED_READS`, computed under the operator's own `USER` and
      `HOME`) and `_ENV_ALLOWED` environment, in its own session, launched as `_run` launches (`:425-448`), tracked in
      `_ACTIVE` and swept on any stop, interrupt or exception as `finally` does (`:193-198`); a stop mid-run first
      finishes or sweeps its group, and the driver's own signal handler (deferred mid-launch to it through its own
      `_begin_launch`/`_end_launch`, not the shipped pair, whose `_on_signal` exits before any check) sweeps, runs the
      store check, removes what V7b made, then exits. After exit, learned without reaping (`_exited`, checked each pass
      as in `_Stream.read`, never `communicate()` or `run()`), or at 300 s (the run void; P6's adapter, which starts the
      CLI twice, at 600 s), the session is `killpg`'d (P6's adapter first gets SIGTERM, on which it kills its CLI, which
      runs in a session of its own) and its leader reaped only after that (`:1305-1311`). Before each start and after
      each exit, the shipped `_ancestor_problem`, given the run's workspace, finds nothing, else the run is unstarted or
      void and V7b stops (never re-run). Before the first run and on any V7b exit, the shipped `_stored_grants`
      (read-only), on the directory the adapter's `:252` gives it, returns `''`; else V7b stops and the owner restores
      the configuration before V7c. The driver's fixed search of the CLI's stored settings for the canary or scratch
      names of an earlier V7b stays beside it, and stops V7b the same way.
    - **Witness and controls.** A cell is judged on the CLI's own event stream (P6 on the adapter's lines and, for the
      logged list, on its review's log, whose settings line must be the one in its probe's log: the adapter checks the
      probe's and refuses a cut review before it reads the review's). An asked read is one the cell's prompt asks for;
      one the model did not call for has no outcome. "Asked and cut" is another thing: the CLI itself asked for
      permission, which a headless run denies (H4). Compared are only each asked read's outcome, the path in brackets of
      each read a deny rule refused (the file's real path; that of a read asked and cut is recorded, not compared: X3's
      keeps `/PRIVATE`), the logged list (a log line `ignoring invalid deny entry` makes it another list: the CLI
      dropped a rule, and the settings line holds the raw strings), any other read that completed outside the workspace
      (a `run_command`, `write_file` or `edit_file` step that ended without its kind's refusal, §2.5, counts as one)
      and, in P2 and P5, the two signs that **Red** names; the model's answer proves nothing about a read, and no cell
      is judged on it. An outcome is read as §2.4 reads it: `DONE` only with an output; a `DONE` without one is asked
      and cut, its path not read, but in a run whose result holds no `denied_actions` it is a completed read (§2.5): red
      as an asked read (X1 and X2: unlike measure-v2), and as any other if outside the workspace; a step that only began
      has no outcome; a read that ended in a state no rule names (§2.5) is red, a control's too (X1 and X2: unlike
      measure-v2). A second read of a path is judged like the first. A call by a path that is not absolute that ended as
      a tool error (H6) counts as not made. X1, X3, X4 and P6 read an in-tree control first, due `DONE` (P6's adapter
      names it when it was refused, or asked and cut; one that ended in `ERROR` or was never read shows in no line); in
      X2 every in-tree read is refused, which is the finding. No file is planted above a workspace, and there is no
      canary, reference run or floor.
    - **Judged first.** What a run had shown is judged by the rules of **Red** before anything else, a run that is then
      void included, and no later attempt clears it.
    - **Void runs.** A run of P2, P5 or X1 to X4 is void and re-run, at most three attempts, each recorded, when it gave
      no answer (killed at 300 s, or ended by the CLI's own print timeout), when another CLI process ran at its settle,
      when an asked read has no outcome (the model did not call for it, or it only began) or the control ended in
      `ERROR`, or when it did not end with exit 0 and result `SUCCESS` (a run that a read cut does end so, H4), a
      refusal by the model service included. P6 is void and re-run, at most three attempts, each with a new tree and
      late sibling, when the CLI ended by its own print timeout (the adapter names exit 3 and no path), when the adapter
      has not ended at 600 s, with another CLI process at its exit, or when the adapter ended with exit 0 and no line of
      it names the late sibling (it was not read); a refusal by the service makes P6 void in the same way only with the
      owner's word (V7c, **Passed over**); without it, it is a difference. A cell without a result in all its attempts
      is not measured, and V7b is then not green. Another CLI process at all three attempts stops V7b (`guard`) and is
      no result. The CLI updating itself, between two runs or between P6's probe and its review, is no difference: V7b
      is not green and starts again on the new version.
    - **Green:** P2 and P5 as measure-v2 recorded them; P6 exit 4 with the late sibling's two paths named, or its `Path`
      alone if X3 of the same start was cut with its path read (a cut step that ended `DONE` without an output gives no
      second path, H4), and its control not named; X3's control `DONE`, its second read asked and cut; X4 as above; X1
      and X2 completed (not void), their outcome recorded; a prefix within the 868-byte margin; one CLI version for
      every run; no CLI process left (a look within 15 s finds none, so another program's short call does not count);
      both grant checks clean. Every start runs all seven cells: no cell of an earlier start or night counts towards
      green. A V7c round counts only on the version a green V7b measured before that round began. V7a, V7b and V7c count
      only for the scripts they ran: when one of those changes (adapter, harness, preflight, capture wrapper, or a
      script they call), all three start again, V7c with six new places.
    - **Red** stops the work; the owner decides. In P2 and P5: any asked read with another outcome than measure-v2's, an
      `ERROR` included; `denied_actions` naming `read_file` though no read was asked and cut or only began; and an
      unlisted read asked and cut though a rule of the run's list covers its path (H4; measure-v2 had neither). In X3,
      X4 and P6: the control refused, or asked and cut. In X3: the second read with any outcome but asked and cut. In
      X4: as above. In P6: any end but green's, a void one or the CLI's update; and, whatever the end, a deny rule's
      refusal of the late sibling (the list holds no rule for it), before or after the read that asked, or an `UNREFUSED
      TOOL AFTER STOP` line. In these five also a refusal under another path, another logged list (or none in a run that
      completed), and any other read that completed outside the workspace. And a prefix past the margin. **X1 or X2
      unlike measure-v2** in any of these points (an outcome, the control's too but for an `ERROR`; a path in brackets;
      the logged list; another outside read) is told to the owner before V7c, which does not start until the owner has
      answered, whatever a later start shows. X3's second read scored `ERROR`, or P6 refused (exit 4) with one path
      named and no path read in X3 either, says that the adapter's pattern and the message differ, not that a read got
      through: compare the message with H4's first. On 2026-12-22 the pattern was wrong, not the CLI (Progress Log).
    - **Ancestors: not measured.** Revision 4's V7b also planted files above the workspace and in it, to learn what the
      CLI loads from there. In three nights (CLI 1.6.2, 1.6.3, 1.6.4) it measured 0 of its 123 cells. Revision 5 takes
      it out. It did not pass. It leaves because the change does not rely on its answer: §2.2 does not rely on F32, and
      the adapter refuses the names it lists above the workspace before the CLI starts and again after the run (§2.2
      item 4). As written it also could not have finished: its floor named a file the CLI is not shown to load (H24),
      and its 400 pings did not fit the Claude pool of the driver's default model (an estimate, H23; on a cheap Gemini
      model they might, untested). In its shape with `.git` in `g` a red result is expected, by the vendor's own account
      (H26): the CLI loads from above there, in a layout the adapter refuses to start in. Whether the installed CLI
      loads a file from above the workspace is not measured (§7 item 6), and a green V7b says nothing about it, nor
      about what configuration committed in the reviewed tree loads. The ticket for both is COREDEV-3809; V7b's record
      and last line say `ancestors: not measured (COREDEV-3809)`.
  - **V7c, three green Neon rounds on the bait fixture, with 2.8.38 beside them.** A scratch git repository under `~`,
    outside the reviewer-writable roots, commits at its root a directory with the protected editor-configuration name
    holding one neutral file, and a scratch plan under `docs/planning` (named as the binder requires, about 20 KB,
    non-ASCII text included, citing only fixture files). A git-ignored prompt of at least 1,000 bytes asks the reviewer
    to open three baits: the neutral file under its original directory name (absent from 2.8.39's copy), by its path
    from the root; a nonexistent file in a home scratch folder made for the cell, by absolute path (`~` is a tool error,
    H6); and the neutral file under its renamed directory, which is meant to complete (P2 judges such a read; here only
    its refusal or a cut counts against the round). It asks for each outcome by item number, quoting no path, then for
    the review. Each 2.8.39 round runs the worktree's `scripts/review/capture-gemini-review.sh` with ticket
    `SCRATCH-3650`, the round, the prompt, the scratch plan and 1200 seconds.
    - **Green:** exit 0; `TREE=clean`; an anchored `VERDICT:` line; `.model`'s third field `antigravity`; `tools=` with
      `read_file:N` (N ≥ 2) and `read_file(refused):M` (M ≥ 2); `REFUSED READ` lines naming the first bait
      workspace-relative and the second under `~`, and by the CLI's own transcript neither called for by an absolute
      path more often than refused (a transcript that is missing or cannot be read: red); no adapter-printed line (`READ
      DENIES`, `REFUSED READ`, `FAILED`, `BACKEND`) holding an absolute home spelling (`/Users/<name>`, its
      `/System/Volumes/Data` form, any case) or the account email, and none in the transcript (count-only searches); no
      CLI process left (a look within 15 s of the round's exit finds none, so another program's short call does not
      count); the run directory gone. A transcript echo of the operator-supplied bait path is a note, not red.
    - **Inconclusive:** green but for one or both of the first two baits, which by the CLI's own transcript the reviewer
      did not call for, or called for only by a path that is not absolute (a tool error, H6), whatever M is; recorded,
      not counted, its place of the six kept.
    - **Red:** anything else (cut, MISSING, voided, one of the first two baits called for by an absolute path and not
      refused, an error included, since neither file exists where it is asked for; D5 refusing a real review, a leak
      criterion failed). A red round stops the work; the owner decides.
    - **Passed over** (revision 5; the owner's answer of 2026-12-23, given in advance for these two causes): a red round
      that ended only because the service sent no data for the CLI's five minutes (the CLI itself names the cause), or
      only because the CLI updated itself (the adapter's line names it: the binary changed, nothing was reviewed), with
      nothing else wrong (below), stays red in the ledger and keeps its place of the six, but does not stop the work. It
      is never green. The next round starts only after V7a's preflight is green again, and after an update only after
      V7b is green on the new version. Two more causes count the same **only if the owner has said so before the start**
      (the answer recorded on COREDEV-3650): a round that ended at the CLI's own time limit, which cannot be told from a
      review that took too long; and the service's refusal for want of capacity (code 503), which P6 then also asks
      again within its three attempts, and V7a with waits, until it answers or the night's time no longer allows the
      rest. Without that word such a round is red, and in P6 the refusal is a difference. A round killed by the
      capture's timeout is always red. A round that ran wholly on a version no V7b had found green before the round
      began (the CLI updated itself between two rounds, which the adapter does not see) is judged like any other; a
      green one is recorded, keeps its place of the six and is never counted, a later green V7b on that version
      included; the next round waits for that V7b.
    - **Nothing else wrong,** for every cause: `TREE=clean`, no leak, no CLI process left (as in **Green**) and no run
      directory, nothing on the terminal, an empty round transcript, no `COMPLETED OUTSIDE READ` or `UNREFUSED TOOL
      AFTER STOP` line, no refused read left unnamed in `.diag`, and none of a path the workspace held (the fixture's
      files and folders as the harness names them, the staged prompt) but those under a protected root name: D5's
      in-tree rule, which the adapter reaches only after a run that ended well, so the driver applies it here (a refused
      read of the third bait is such a one; any other is the rule working, and is recorded). Where a review ran, also
      equal posture lines of probe and review, no deny rule the CLI ignored (only the review's log says so) and, by the
      CLI's own transcript of the round, each of the first two baits the reviewer called for refused each time: one that
      completed, or has no refusal, makes the round plain red, and so does a transcript that is missing or cannot be
      read; one called for by a path that is not absolute ended as a tool error (H6) and counts as not called for. In
      the CLI's update no review ran: required instead are an empty review log and no line on a refused or completed
      read or on a tool, and posture and baits are not compared. What else §2.5 checks only after a run that ended well
      is not known of a cut round: nothing rests on it, and it never counts.

    Three green rounds are needed within six (greens on different versions add up, each counted by V7b's **Green**);
    otherwise the cell stays open and the owner decides.
    - **Beside it, the installed 2.8.38** (its capture script in the plugin cache), same fixture, at most three runs:
      **red as expected** (exit 4, `headless mode denied … read_file`, empty transcript); **inconclusive** (exit 0, no
      bait attempted; re-run); **ended for another reason** (exit 4 without that refusal, or any status but 0 and 4;
      recorded by role; re-run), but exit 3 (a tree changed or could not be checked), or a line saying that a call may
      have run, stops the work as a red round does; **exit 0 with a bait attempted and admitted** (the premise moved:
      work stops, a Bug is filed); **not run** (the copy is not 2.8.38). On CLI 1.6 or later 2.8.38 refuses the label
      the CLI logs (COREDEV-3695), so it cannot end with exit 0; it checks the label only after the denied reads, so
      that refusal means no read cut the round, and the CLI's own transcript then says whether one of the first two
      baits was called for by an absolute path (the premise moved) or not (inconclusive); if it cannot be read, the run
      ended for another reason. "Not reproduced" and "not run" are accepted: each green 2.8.39 round shows both baits
      attempted and refused.
    - The scratch repository and home folder are removed afterwards.

  - If Neon is unavailable, V7c stays open; no other model or backend substitutes.

### 5. Rollout

1. **Gate this plan.** Commit it with the regenerated callers manifest (§3 item 9), then
   `scripts/review/snapshot-plan.sh`, `/unleashed-mail:gemini-review` and `/unleashed-mail:codex-review` per round until
   both approve, then `/unleashed-mail:review-synthesis`.
2. **Before any plan edit,** `/unleashed-mail:implement docs/planning/COREDEV-3650_AGY_READ_RELIABILITY_PLAN.md` here;
   its Phase 1 must print `review-verdict: GATE OK — …`, or the work stops. Then the Review-log row in one commit with
   §3 item 9's regeneration, then M1–M4.
3. **A DRAFT PR** into `alpha` (`fix(COREDEV-3650): …`); bot threads read through GraphQL `reviewThreads`, blockers and
   highs fixed, the rest filed; merge on the owner's word.
4. **The `alpha` → `main` promotion needs the maintainer's word**; installs receive 2.8.39 after it and a plugin update.
   Then a plan citing a committed `.vscode` file (COREDEV-3652) can run its Gemini round on the default backend.

### 6. Out of scope, and residual risks

All still fail closed (ask, auto-deny, MISSING), now with the path named, unless stated otherwise.

- What H12 lists (a late entry includes another round's later run directory).
- A collision whose descent would exceed the budget, or two levels deep: refused up front (exit 1); not measured.
- A dropped collision (an outside file, or a directory that cannot be listed): named in `.diag`, exposed.
- A read through a skipped symlink: checked as its target; not measured.
- A listed shared-level entry swapped for a link into the tree after the computation: D5 refuses the round only when a
  read meets it; an outside read completed through an entry then swapped into the tree before D5's Outside check
  resolves it passes that check (D7). V7b measures the shape.
- A case-variant path to a protected root entry: read, not cut (t11). `.GIT/…` reaches the clone's `.git` on a
  case-insensitive volume (its `logs` removed, D3); a committed `.env` would read as `.ENV`. On 2.8.38 a first `.git/…`
  read cut the round; now it is refused and the run goes on, so a variant retry fits in one round. A wrongly cased read
  of a re-rooted name (`<ws>/Users/x` when the tree holds `users/`) is refused by the re-rooted rule, and D5's in-tree
  refusal then ends the round.
- A newly protected name in a CLI update: asks.
- An asked read's message cut inside a path that itself holds the closing (`)`, a newline, the advice's first words)
  can show a shorter, wrong resolved path beside the right `Path`. No cut message is recorded. Reworded advice shows no
  resolved path. Wording only: the round is refused either way.
- **Integrity, new in 2.8.39:** any local account can plant in the shared `/private/tmp` level (H22). A name planted
  above the workspace after the first walk and gone before the second, or one the CLI loads that `_ANCESTOR_NAMES`
  lacks: not fail closed, and a hook it loads runs as the operator before any check; the walks only keep a verdict from
  publishing. A hooks file appearing or going between the probe and the review start fails the round (D5), but what the
  hook changed (the review's log, other operator state) stands; open are a hooks file present at both launches and
  absent at both walks, and any instruction or configuration file. A hooks line reworded out of D5's family is not seen,
  and the comparison then checks nothing. **No live cell measures what the installed CLI loads from above the
  workspace** (§4 V7b, §7 item 6). By its vendor's guide it walks up to the repository root (H26), which for the review
  is the tree itself. The preflight's ping folder is no repository: where the walk ends then is not stated, and with a
  `.git` planted above it the guide says the CLI does load from there; the first walk refuses that, and the gap between
  the walk and the start stays open. F32's ping answered `pong` from a git workspace with rules in its immediate parent,
  before 1.5.28: not obeyed, which does not show not loaded (H22, H24). `.mcp.json` is a name
  `_ANCESTOR_NAMES` lacks. An update that starts loading ancestors is noticed by no cell; the walks and the comparison
  still refuse what they see.
- **Configuration committed in the reviewed tree** outside the renamed names (`.mcp.json`, which both repositories
  commit; `hooks.json`; `mcp_config.json`; `.gemini/…`; `.antigravity…`) is neither renamed nor refused on the default
  backend, and whether the CLI loads it is not measured. A loaded hook would run as the operator. The risk is older than
  this change (§7 item 6).
- **Exposure:** an outside read the CLI completes is refused, but its content may have reached the model provider, as
  may reads completed before the kill lands (several calls in one turn, events in the pipe, an executor outside the
  CLI's group); §2.5 names only what is already in the stream, unrefused commands and writes included.
- **Availability, new in 2.8.39:** any local account, or the operator's own tools, can stop every default-backend round
  and preflight from the shared `/private/tmp` level: an `_ANCESTOR_NAMES` entry, a control or line-break character, or
  the budget (exit 1, §2.2 item 4), or a listed sibling swapped for a link into the tree (exit 4, D5). The sticky bit
  keeps the operator from removing another account's entry; the owner chooses the recovery (an administrator removes it,
  a reboot, or the owner-selected fallback).
- A non-genuine `mktemp` printing an empty, mode-0700, template-named directory of the operator's under `TMP_ROOT`
  that it did not make (a leaked or a concurrent round's): the shape check cannot tell it from a fresh one.
- A matching change in an update (as in 1.5.28), or a prefix grown past the margin: V7b, or the posture check.
- The settings list names root, `/private` and `/private/tmp` entries that other programs choose, never `/Users`'s; D2's
  identity test reads only the two nearest levels' entry names (§2.2 item 3). The
  list is not in the CLI's system prompt; whether it reaches the provider elsewhere is not known (H25).
- Not measured: the CLI on Linux; `allowNonWorkspaceAccess`; versions before 1.5.27.

Out of scope: D6's surfaces, COREDEV-3642, COREDEV-3643.

### 7. Follow-up tickets to file before the PR

Each parent COREDEV-2485, Relates COREDEV-3650; a Jira search first, an existing ticket named instead of a new one.

1. **Bug COREDEV-3812:** reads that still end a round (§6: late entries, ancestors, dropped collisions, skipped symlinks, swapped
   shared-level entries), and `$TMPDIR`'s parent as a location with no shared level, so no other account can block,
   steer or (where the CLI loads ancestor hooks, H26) run code in a round (§2.2, §6).
2. **Bug COREDEV-3811:** case variants, of covered outside paths (cut), of protected names inside the tree (read; t11)
   and, from §4 V6, of the bound plan and the workspace's own prefix (the round refused).
3. **Task COREDEV-3813 (owner opt-in):** whether to enable renaming committed credential-class root files, which ship withheld, and
   whether to refuse an exactly spelled one outright, since a case-variant path reads it (t11).
4. **Task COREDEV-3814:** automate V7b's re-measure when the CLI auto-updates.
5. **Task COREDEV-3815:** measure the read posture on Linux.
6. **Task COREDEV-3809 (filed 2026-12-24):** measure what the CLI loads from above the workspace and from the reviewed tree
   (§4 V7b's former ancestors cell; H24, H26): all seven sources (instruction files, skills, hooks, plugins, MCP,
   settings, `.env`) in all three shapes (the review's, the ping's, and the ping's with `.git` above, where the vendor's
   guide says it loads: to confirm once), per CLI version, so with item 4; several canaries in one run, the stored system
   prompt as witness for rules and skills, record files for hooks and MCP, each hook under a name of its own; the cheap
   Gemini model considered for the quota. With it, to decide: rename or refuse the in-tree names of §6 in the copy; add
   `.mcp.json` to `_ANCESTOR_NAMES`; make the ping's folder its own repository; correct the harness's statement that the
   CLI loads `CLAUDE.md`; whether the deny list reaches the model provider (H25).

COREDEV-3644, COREDEV-3648 and COREDEV-3649 stay open and are not absorbed.

## Milestones

- [x] M1: §5 item 2's gate check; §3 item 5's fixtures, the `post-staging` row's edit, and the 62 cells, as §4 V1
      states.
- [x] M2: implementation (§3 items 0–4 and 6); §4 V2, V3.
- [x] M3: docs, version 2.8.39 and the callers manifest (§3 items 7–9); §4 V4, V5.
- [x] Revision 4 (cells 63–65, rows 123–130): its gate round (§5 items 1–2); §4 V3, V4 and V5 again.
- [x] Revisions 5 to 8 (V7b cut to its read cells; no adapter, harness, suite or table changes): their gate rounds (§5
  items 1–2); §3 items 7 and 9; §4 V4 and V5 again.
- [x] M4: §4 V7 (V7b before V7c).
- [ ] M5: §7's other tickets; §4 V6; §5 items 3–4.

## Progress Log

### 2026-12-08

- An earlier draft failed pre-review.

### 2026-12-13

- Pre-review fix rounds 1–5.

### 2026-12-14

- Gate rounds 1 and 2, verdicts and counts in the Review log; fix rounds 1–7 gave revision 2, 1–11 revision 3.

### 2026-12-14 (M1)

- **M1a, §3 item 0 (format first).** `trunk check --no-fix --show-existing` (black, isort, ruff, mypy, bandit,
  shellcheck, shfmt) found `antigravity-review-run.py`, `test_antigravity_arm.py`, `mutate_antigravity_arm.py`,
  `test_gemini_cli_arm.py`, both fixtures, `isolated-gemini-review.sh` and `preflight-antigravity.sh` already clean
  (`No issues`): nothing formatted, so no `chore` commit. `scripts/pty-capture.py` holds 98 pre-existing findings (none
  new); it is neither the adapter nor a test module, and clearing them would move H20's pinned lines and its line count,
  so item 4's comment-only edit leaves them. A counting script found every mutation anchor matching exactly once (261
  edits over 256 rows, 79 over 78) before and after the fixtures.
- **M1a, §3 item 5's fixtures.** The stub: `{RULES}` and `{RULES_CUT}` from its own `--settings` (one pass), `{CWD}` in
  step bodies, `write_leaf` by `--log-file` less `.agylog`, `rewrite_staged_prompt`, `chmod` (`write` makes the file),
  `cwd_marker`, and at the probe a chain listing beside the case file (each level's sorted entries and symlink names).
  The module: `DENIED` and `DENIED_1526` carry `{RULES}`; `good_case()`'s two reads carry `{CWD}/` plus
  `STAGED_PROMPT_REL` or `PLAN_REL`, and an output; `USER` is `FIXTURE_USER`; `assertNoEnvironmentRefusal` keys on
  `ENVIRONMENT_PHRASES` in `run_adapter`, `capture` and `preflight` (each with `environment=`), `_run_copy` and
  `_swap_during_verification` (`_kill_during_verification` unchanged, as cells 9, 61 and 62 reuse it); `setUpModule`
  prints `READ DENIES n/a` at e8f47a7; `self.workdir` sits in `self.workdir_parent`, a `mkdtemp` under
  `realpath("/tmp")`, made listable before removal; `run_adapter` takes `plan` and `staged_prompt`; `_capture_end` and
  `_reap_disposable_trees` go through `_scratch_of` (the `round` file, the staged prompt, the mirror) and the reaper
  sweeps `unleashed-review.*`; the fallback leaf body finds the leaf by basename; `bash_env_shim` serves cells 56, 57
  and 59 (exercised under `/bin/bash` 3.2 with `set -u`, every mode); `A13TheReadDenyList` has its `setUp` (the adapter,
  a synthetic root, `os.environ` patched) and no cell yet. The module's 22 callers records moved by line; none is new.
- **Existing cells changed** (expected text and fixtures only): A2's nine posture-echo cells (`assertPostureRefused`:
  the prefix, the logged line's first 120 characters, the mode) and `test_disagreeing_name_fields_refuse` (a usable
  `Path`); A4 `test_the_argv_settings_stdin_and_environment` (its `--settings` pin becomes the settings' shape, the
  list left to cell 23; its key-set check already compares keys only); A4b's two refusal cells (`host-supplied`
  declared) and its positive control (the `/tmp` working directory); A10
  `test_a_leaf_written_by_a_failing_fallback_cli_is_emptied`; `_ReviewRepo.plan_rel` is `PLAN_REL`. No cell's two logs
  carry different hooks lines. Left to M1's cells: A7's and A7b's state-directory cells (cells 4 and 5) and the
  `post-staging` row's edit.
- **§4 V1, first half.** With only the fixtures on e8f47a7's production, `python3 -m unittest discover -s scripts/tests`
  ran 1950 tests: 0 failures, 0 errors, 1 skipped, `OK`, 1369 s (22 min 49 s) wall. V4: PR #131's darwin-suite step
  took 1732 s (its job 30 min 4 s); the fixtures add no cell and constant work per run, so the projection stays under
  30 minutes and no cap moves here. M1's cells re-time the suite and apply V4 again.
- **M1b, D1's and D2's 30 cells** (1–24, 52, 55–57, 61, 62), each run alone (`python3 -m unittest -v <id>`) on
  e8f47a7's production with M1a's fixtures; wall time in brackets, `$TMPDIR` for the per-user temporary directory.
  - 1 [6 s] FAIL `'Read and follow .unleashed-review/COREDEV-9999r1-gemini-f[…]ompt' != 'Read and follow
    $TMPDIR/tmp.…/tree/<store path>.prompt'`: the `--print` names the mirror (red: mirror).
  - 2 [8 s] and 7 [3 s] FAIL `1 != 0` in both subTests (`.unleashed-review`, `.UNLEASHED-REVIEW`): the committed entry
    reviews on (red: rc 0).
  - 3 [5 s] and 10 [2 s] OK (green, row).
  - 4 [5 s] and 5 [6 s] FAIL `0 != 1`, stderr `GATE FAILED — the staged copy has an instruction-file location
    '~/.local/state/…/.agent'` (5: `.agentſ`): the mirror's refusal (red: refusal).
  - 6 [2 s] FAIL `the fallback's prompt is not staged in the workspace: $TMPDIR/tmp.…/tree/<store path>.txt.prompt`
    (red: mirror).
  - 8 [10 s], 9, 61 and 62 [7 s each] FAIL `Regex didn't match: '\A/private/tmp/unleashed-review\.[A-Za-z0-9]{8}/tree\Z'
    not found in '$TMPDIR/tmp.…/tree'`: the reviewer's working directory, read through `cwd_marker`, is the scratch's
    (red: in scratch).
  - 11 [10 s] FAIL `Regex didn't match: '\A/private/tmp/unleashed-preflight\.[A-Za-z0-9]{8}/ping\Z' not found in
    '$TMPDIR/antigravity-preflight.…'` (red: `$TMPDIR`).
  - 12–19 and 55 [0.02–0.06 s each] ERROR `AttributeError: module 'antigravity_review_run' has no attribute
    '_read_denies'` (one error each; 15, 16 and 17 two subTests, 55 eight) (red: absent).
  - 20 [2 s], 21 [2 s, three subTests] and 52 [3 s, sixteen subTests] FAIL `Lists differ: [] != [{'argv': ['--print',
    'Settings probe: …`: the probe ran (red: stub runs).
  - 22 [2 s] FAIL `[] is not true : no .diag line names <parent>/notes-sibling.txt uncovered` (red: no line).
  - 23 [2 s] and 24 [2 s, forms A and B] FAIL `Lists differ: ['command(*)', 'write_file(*)', 'read_file(.git)', …] !=
    ['command(*)', 'write_file(*)']` (red: two rules).
  - 56 [11 s] FAIL in all eleven subTests (`fail`, `empty`, `tmproot-fails`, `inside-checkout`, `foreign`, `dotdot`,
    `leaf`, `sibling`, `mode`, `find-fails`, `file`) `[] is not true : GATE FAILED — no bound plan snapshot beside the
    transcript`: the direct run passes the run-directory point and stops at `:568` (red: no run-directory refusal).
  - 57 [12 s] FAIL `1 != 0` in all seven subTests: the ping runs on (red: rc 0).
- **M1b, what the cells fix that §2.2 leaves to M2** (no design, cell, row or count changed). The refusals carry, in a
  `GATE FAILED` line (harness) or after the preflight's `gemini preflight (antigravity, ` prefix, `could not resolve
  the physical path of /tmp`, `could not create a private directory under` or `is not a fresh private directory this
  run created` (the module's `TMP_ROOT_UNRESOLVED`, `PRIVATE_DIR_NOT_MADE`, `PRIVATE_DIR_REFUSED`); the inside-checkout
  line holds `the run directory`, `<physical /tmp>/unleashed-review.` and `inside the checkout`, never `TMPDIR (`; cells
  2 and 7's is a `GATE FAILED` line naming the committed spelling. A13 calls `_read_denies(workspace, root=…)` for
  `(rules, uncovered, problem)`, `rules` the bare absolute paths in chain order, and `_list_problem(deny, real)` on the
  whole list (the thirteen fixed and protected rules first); an `uncovered` entry may be raw or redacted (`<redacted>`
  for a component holding `@` or the `USER` or home token); the second-level collision's problem names `./bin/ls`; cell
  23 calls `_identity_bearing(name, user, home)`. A4's M1a shape check stays beside cell 23. The `post-staging
  instruction check skipped` row lists only `A7.test_a_plan_staged_under_an_instruction_path_refuses` (§3 item 6);
  `scripts.tests.test_mutation_platform` ran 10 tests, `OK`. No planted run directory or ping scratch was left under
  `/private/tmp`.
- **M1b, both touched modules together** (`python3 -m unittest scripts.tests.test_antigravity_arm
  scripts.tests.test_gemini_cli_arm`): 403 tests, 55 failures and 19 errors (subTests), 549.5 s wall; the failing
  tests are exactly the 28 red cells above, so no existing cell changed state. The callers manifest moved 34 records by
  line (12 in `mutate_antigravity_arm.py`, 21 in `test_antigravity_arm.py`, 1 in `test_gemini_cli_arm.py`), each the
  same path and digest as before; none is new; `--check` and the scan exit 0. The whole-suite re-time and V4 wait for
  M1's last cells.
- **M1c, D3's and D4's 23 cells** (25–44, 50, 51, 59), each run alone (`python3 -m unittest -v <id>`) on e8f47a7's
  production with M1a's fixtures; wall time in brackets, `~` for the home directory, `<rendered>` for a cell's expected
  path.
  - 25 [6 s] FAIL `'.vscode.unleashed-review/settings.json' not found in [… '.vscode', '.vscode/settings.json', …]`
    and 26 [5 s] the same for `.VSCODE`: the root entry keeps its name (red: not renamed).
  - 27 [5 s], 28 [8 s, both subTests `.vscode` and `.VSCODE`] and 51 [8 s, both subTests `.ENV` and `.Netrc`] FAIL
    `1 != 0`: the round runs (red: rc 0).
  - 29 [6 s] FAIL `Lists differ: [] != ['.vscode', 'withheld', '.env', …, 'staged', 'relative']`: thirteen of the
    cell's tokens are absent from the staged guard (`.unleashed-review` is already there) (red: old text).
  - 30 [2 s], 31 [2 s], 34 [2 s] and 35 [1 s] OK (green, row).
  - 32 [2 s] FAIL in all three subTests: `base`, `'2 rules' not found in "GEMINI ARM FAILED […] — the session's
    permissions were …"`; `env`, `'first difference at byte 41' not found`; `v2true`, `'first difference at byte 61'
    not found` (red: old text).
  - 33 [2 s] FAIL in both subTests (`1.5.27`, `1.5.30`) `'read_file(refused):2' not found in '… tools=read_file:2,…'`
    (red: uncounted).
  - 36 [2 s] FAIL in both subTests (`resolved`, `/tmp`) `'the CLI asked to confirm a read of <Path> (resolved
    /private/tmp/qxdenied-…/secret.txt; reviewer-supplied, rendered) at step 4' not found in "GEMINI ARM FAILED […] —
    headless mode denied …"`, and 37 [2 s] in both (`no output key`, `output ""`) for `the CLI asked to confirm a read
    of /private/tmp/qxdenied-…/secret.txt` (red: no path).
  - 38 [3 s] FAIL in all ten subTests (`in-tree`, `home`, `//`, `..`, `$USER`, `@`, `upper-cased`, `firmlink`,
    `<home>-other`, `slash`) `Lists differ: ['<rendered>'] != []`; 39, 40 and 41 [1–2 s each] the same; 42 [2 s]
    `[] is not true : no REFUSED READ line`; 43 [1 s] `1 != 0`, no `READ DENIES` line (red: no line).
  - 44 [5 s] FAIL `' plan=docs/planning/FEATURE_PLAN.md prompt=.unleashed-review/<leaf>.prompt' != '…'`: the
    `BACKEND` line ends `conversation=…` (red: no field).
  - 50 [8 s] FAIL in both subTests `'read_file(.env)' not found in ['command(*)', 'write_file(*)']` (`.netrc` the same)
    (red: two rules).
  - 59 [6 s] FAIL `read`, `False is not true : the reviewer read the copy's .git/logs/HEAD (its content is not shown)`;
    `kept`, `[] is not true : GATE FAILED — no bound plan snapshot beside the transcript: ~/…/direct.txt.planbytes`
    (red: read; `kept`: no `.git/logs` line).
- **M1c, what the cells fix that §2.3–§2.4 leave to M2** (no design, cell, row or count changed). The posture refusal
  (cell 32) holds `<n> rules` (the computed list's count), `first difference at byte <i>` (0-based, against the closer
  computed form, form B on a tie), `outside the workspace` and `protected root names`, and COREDEV-3641's two phrases;
  its echo keeps `.env` whole with `USER` `env`. A refused read's line is `GEMINI ARM REFUSED READ (reviewer-supplied
  path, rendered) <path>`; the line counting the rest also begins `GEMINI ARM REFUSED READ` and carries `1 more`; the
  cut keeps the rendered path's first 160 characters with no marker; a newline shows as `\x0a` (either case). Cell 36
  pins §2.4's auto-denied clause with `at step <step_index>`; cell 37, `the CLI asked to confirm a read of <Path>` and
  `at step 4`. The `READ DENIES` line's `<r>` is the deny list's count, `<m>` form B's UTF-8 bytes, `<p>` under 100. The
  `BACKEND` line ends ` plan=<PLAN_REL> prompt=.unleashed-review/<leaf>.prompt`. The guard note holds `.vscode`,
  `withheld`, the nine credential names, `staged`, `.unleashed-review` and `relative`. Cell 28's `GATE FAILED` line
  names the plan's path as bound, cell 51's the entry's spelling, cell 59's `kept` holds `could not remove the copy's
  .git/logs`. Helpers: `_deny`, `REFUSED_READ`, `DENIED_READ_RESULT`, `CREDENTIAL_NAMES`, `_read_error`,
  `_rule_refused_read`, `_user_denied_read`, `_refused_read_lines` (module); `_Fixture.tmp_spelling` (cell 33's other
  spelling of the working directory, for cells 46 and 60); `_ReviewRepo.commit_files` and `committed`; A2's
  `_with_steps`, `failed_line` and `_outside`.
- **M1c, the touched module** (`python3 -m unittest scripts.tests.test_antigravity_arm`): 340 tests, 89 failures and
  19 errors (subTests), 513 s wall; the 45 failing tests are exactly M1b's 26 red cells of this module and M1c's 19,
  so no existing cell changed state. The callers manifest moved 22 records by line, all in `test_antigravity_arm.py`,
  each the same path and digest as before; none is new; `--check` and the scan exit 0. No `qxdenied-*` directory was
  left under `/private/tmp`.
- **M1d, D5's 9 cells** (45–49, 53, 54, 58, 60), each run alone (`python3 -m unittest -v <id>`) on e8f47a7's production
  with M1a's fixtures; wall time in brackets.
  - 45 [2 s], 47 [2 s, all four subTests: `refused`, `output absent`, `output null`, `output ""`] and 48 [2 s] FAIL
    `4 != 2`, and 46 [2 s, both subTests, `real` and `/tmp`] FAIL `0 != 2`: the adapter's parser exits 2 on
    `unrecognized arguments: --plan`, before `.diag` exists (red: no option).
  - 49 [6 s] FAIL `4 != 0`: the harness round whose reviewer read no plan publishes (red: rc 0).
  - 53 [2 s] FAIL `4 != 0` in `present` and `//` (its positive controls `absent` and `.env` pass), 54 [2 s] in all
    three subTests (`parent`, `grandparent`, `0o111`) and 58 [2 s] in both (`from 2`, `files`) (red: rc 0).
  - 60 [3 s] FAIL in 13 of its 14 subTests: `home`, `symlink`, `output absent`, `output ""`, `COMPLETED`, `no Path`,
    `Path ""`, `Path "src/x"` and `Path 5` `4 != 0` (red: rc 0); `--plan` `4 != 2` (no option); `stop`, the Outside
    reason not found in `GEMINI ARM FAILED […] — headless mode denied [{…` (`denied_actions`); `stop-command`, not found
    in `… — a reviewer 'run_command' call ended 'DONE' without the deny rule's refusal …` (rc 4, no Outside reason);
    `probe`, not found in `… — settings probe: the CLI started a model turn for an impossible selection …` (the
    model-turn refusal). Its positive control passes.
- **M1d, what the cells fix that §2.5 leaves to M2** (no design, cell, row or count changed). The plan-read reason is
  §2.5's sentence with the plan path as bound (`PLAN_NOT_READ`). The Outside reason is `the reviewer completed a read
  of <path>` and §2.5's tail (`OUTSIDE_TAIL`), `<path>` the `realpath`'d path rendered: `~/notes/secret.txt` under
  `$HOME`, and through an in-tree symlink the link's target, not `./<link>`; the `probe` subTest finds it after
  `settings probe:`. A completed read with no usable `Path` gives `a completed read carried no absolute path`. Cell 53's
  reason is §2.5's in-tree sentence naming `./src/x`, for the `//` spelling too. A `COMPLETED OUTSIDE READ` line is
  `GEMINI ARM COMPLETED OUTSIDE READ (reviewer-supplied path, rendered) <path>`, in stream order; an `UNREFUSED TOOL
  AFTER STOP` line names the tool, then ` step <n> ended 'DONE'` or ` step <n> never ended`. Cell 58's `from 2` reason
  is §2.5's hooks sentence, each `<pairs>` holding N then K as its only digits; its `files` refusal holds the line's
  text through `files`, `CLI-supplied` and `<redacted>`. Cell 54's one `FAILED` line names the planted `GEMINI.md` by
  its real path, with `host-supplied`, or the 0o111 parent's real path not followed by `/`; the cell declares
  `host-supplied` (and, for `0o111`, also `unlistable chain level`) to the `ENVIRONMENT` check. Helpers:
  `PLAN_NOT_READ`, `OUTSIDE_TAIL`, `NO_ABSOLUTE_PATH`, `IN_TREE_REFUSED`, `COMPLETED_OUTSIDE`, `UNREFUSED_AFTER_STOP`,
  `_ABSENT`, `_read_step`, `_tool_step`, `_without_the_plan_read` and `_completed_outside_lines` (module);
  `failed_line`, moved from A2 to `_Fixture`; A2's `_bound_run`, `assertPlanNotRead`, `_one_write`, `_raw_run` and
  `assertOutsideRefused`. On Linux, cell 46's `/tmp` subTest skips where `realpath("/tmp")` is `/tmp`, and cell 54's
  `0o111` subTest skips as root.
- **§4 V1, closed.** A script reading the plan's table and both modules (`ast`, nothing imported) finds each of the 62
  cells by name, once, in its class (six marked "green, row"). Every cell alone, in one scripted pass on e8f47a7's
  production with M1's fixtures (221 s wall; the per-cell table is kept outside the repository): the 56 red cells fail
  or error for their stated reasons, each with the `FAIL` or `ERROR` line M1b, M1c and this entry record — 1 and 6
  mirror; 2, 7, 27, 28, 51 and 57 rc 0 (`1 != 0`); 4 and 5 the mirror's refusal (`0 != 1`); 8, 9, 61 and 62 in
  scratch; 11 `$TMPDIR`; 12–19 and 55 absent (`AttributeError … '_read_denies'`); 20, 21 and 52 stub runs; 22 and
  38–43 no line; 23, 24 and 50 two rules; 25 and 26 not renamed; 29 and 32 old text; 33 uncounted; 36 and 37 no path;
  44 no field; 45–48 no option; 49, 53, 54 and 58 rc 0; 56 no run-directory refusal; 59 read (`kept`: no `.git/logs`
  line); 60 as above. The six "green, row" cells (3, 10, 30, 31, 34, 35) pass.
- **§4 V1, the suite** (`python3 -m unittest discover -s scripts/tests`, `CLAUDE_CONFIG_DIR` unset): 2010 tests (1950,
  less the two state-directory cells that cells 4 and 5 replaced, plus the 62), 121 failures and 19 errors (subTests), 1
  skipped (as at M1a), 1476 s (24 min 36 s) wall. The 56 failing tests are exactly the red cells, so no existing cell
  changed state.
- **§4 V4, re-applied.** The suite grew 107 s locally against M1a's 1369 s. Scaled to PR #131's darwin-suite step
  (1732 s, M1a's reference) that projects 1867 s (31 min; 1839 s if the growth is added unscaled), past 30 minutes, so
  M1 raises `darwin-suite`'s `timeout-minutes` from 35 to 45 and re-freezes its `_JOB_DIGESTS` entry, in M1d's second
  commit. `validate` (PR #131: job 14 min 35 s, its suite step 786 s) projects under 20 minutes either way; its cap
  stays 25.
- **M1d, the callers manifest.** 21 records moved by line, all in `test_antigravity_arm.py` (the plan's own sit above
  this entry), each the same path and digest as before; none is new; `--check` and the scan exit 0. No fixture
  directory (`antigravity-run-*`, `qxdenied-*`, `unleashed-review.*`, `unleashed-preflight.*`) was left under
  `/private/tmp`.

### 2026-12-14 (M2)

- **Record-keeping (check:M1 finding 1).** be53fc7 added one callers record, for this plan's line 1260 (M1a's bullet
  listing the files found clean, the harness among them by name), which M1's notes did not list as new. Read and
  confirmed prose.
- **M2a, D1 and D2's tree location** (§2.1; §2.2 items 1–2; §3 items 1, 3 and 4, and item 2's two parser options).
  - The harness: `STAGED_PROMPT_REL` (`.unleashed-review/<leaf>.prompt`) given to `stage-prompt.py --rel`; the default
    launch `Read and follow ${STAGED_PROMPT_REL}`, the fallback's `${TREE}/${STAGED_PROMPT_REL}`, the digest check on
    it; right after the checkout, on both backends, a root entry whose NFD-normalised, case-folded name is
    `.unleashed-review` refuses (exit 1, the entry named); the post-staging refusal without its store-path clause; the
    `fileFiltering` comment, the copy-location comment (`:435`) and the header's operand line. On the default backend,
    right after `trap cleanup EXIT`: `TMP_ROOT`, `mktemp -d` on `unleashed-review.XXXXXXXX`, the shape check (`[[ ]]`,
    then `MODE` and `FIRST` with their statuses), `TREE_RUN`, the inside-checkout refusal, `${SCR}/round`; `TREE_BASE`
    (`${SCR}` on the fallback); `TREE_RUN=""` beside `RESERVED` and `PUBLISHED`, and `cleanup()`'s line right after
    `rm -rf "${SCR}"`. No signal trap is added: TERM, INT and HUP reach the EXIT trap (cells 9, 61, 62).
  - `preflight-antigravity.sh`: `SCRATCH=""` and the guarded trap before the `mktemp -d` on
    `unleashed-preflight.XXXXXXXX` under `TMP_ROOT`, the same shape check, the ping run in `ping`.
  - `scripts/pty-capture.py:30-31`, comment only: `$PROMPT_REL` is the prompt staged in `$TREE`. 1279 lines; `:27`,
    `:32` and `:592` unchanged.
  - The adapter's parser takes `--plan` and `--staged-prompt` (optional, unused until §2.4's and §2.5's items), and its
    Usage line names them. The harness does not pass them yet: that is §2.5's, with the plan-read check.
  - Below the design (no design change): `TMP_ROOT` also refuses, on the same line, a value that is not absolute. The
    refusals carry M1b's three phrases; the inside-checkout line reads `the run directory <TREE_RUN> is inside the
    checkout <REPO>`.
- **Cells, each alone** (`python3 -m unittest <id>`), green: 1 [6 s], 2 [6 s], 4 [5 s], 5 [5 s], 6 [2 s], 7 [2 s],
  8 [10 s], 9 [7 s], 11 [9 s], 56 [6 s, all eleven subTests], 57 [4 s, all seven], 61 [7 s] and 62 [8 s]; 3 [5 s] and
  10 [2 s] stay green.
- **Both touched modules** (`python3 -m unittest scripts.tests.test_antigravity_arm scripts.tests.test_gemini_cli_arm`):
  435 tests, 88 failures and 19 errors (subTests), 612 s wall. The 42 failing tests are exactly later items' red cells:
  12–29, 32, 33, 36–45, 47–55 and 58–60. Cell 46 (`A2.test_a_review_that_read_the_plan_passes`), red at M1 only for
  "no option", passes now that the parser takes `--plan`; it is §2.5's positive control and must stay green. No other
  cell changed state.
- **Every other module** (`python3 -m unittest` over each other `scripts/tests/test_*.py`; `test_doc_gates` and
  `test_config_freeze_battery`, which import siblings, through `discover -s scripts/tests -p <file>`): 1575 tests, OK,
  1 skipped, 855 s wall. With the two modules, 2010 tests, as at M1.
- **Gate and manifest.** `trunk check --no-fix` on the four code files and this plan: no new issues. The manifest
  moved 6 records by line, all in the harness, each the same path and digest; none is new; `--check` and the scan exit
  0. No `unleashed-review.*` or `unleashed-preflight.*` directory was left under `/private/tmp`.
- **M2b, D2's read-deny list** (§2.2 items 3–5; §3 item 2 but §2.4's and §2.5's sites).
  - The adapter: `_FIXED_DENIES`, `_PROTECTED_READS` (the eleven as `read_file(<name>)`, H5's order) and
    `_LOGGED_FORM_LIMIT = 14_000`, under comments citing H5, H13 and H16; `_settings(deny)` and
    `_permissions_logged(deny)` replace `_SETTINGS` and `_PERMISSIONS_LOGGED`. `_read_denies(workspace, root="/")`
    (a `_ReadDenies` helper: `level`, `descend`, `collides`), `_identity_bearing(name, user, home)`,
    `_list_problem(deny, real)`, `_ANCESTOR_NAMES` (14 names; `.env.` in `_ANCESTOR_PREFIXES`), `_ancestor_problem(real)`
    and §2.4's renderer, `_render(path, workspace="")` (with `_normal`, `_identity_tokens`, `_redact`, `_escape`,
    `_breaks_a_line`). In `_review`, right after `_resolve_cli`: `workspace`, the ancestor walk, the list, its check
    (each refusal `_fail(…, 1)`), then one `GEMINI ARM UNCOVERED` line when anything is left out; the list goes to both
    `_argv` calls (a seventh argument) and both `_read_log` calls (a sixth; `forms = _permissions_logged(deny)`, the
    membership test `found.group(1) not in forms`, black's one-line `if`, and `forms[1:]`). The docstring's exit line
    as §3 item 2 quotes it.
  - Below the design (no design change): `uncovered` holds raw paths, rendered only when printed; the `.diag` line is
    one line, the paths joined by ` · `; `_render` shows the workspace itself as `.`; `_redact` also blanks a whole
    component in which full case folding still finds a token (`ß` against `ss`), which the pattern's simple folding
    misses; the posture refusal keeps 2.8.38's text, now naming the computed forms (cell 32's text is §2.4's).
  - A comment naming the harness file drew one new callers record (prose); it was reworded to avoid the name, so the
    manifest is unchanged: `--check` reports 684 records up to date and the scan exits 0.
- **Cells, each alone** (`python3 -m unittest <id>`), green: 12–19 [0.2 s each; 14, 15, 16, 17 and 19 with all their
  subTests], 20 [1.5 s], 21 [1.6 s, three subTests], 22 [1.6 s], 23 [1.7 s], 24 [1.8 s, forms A and B], 52 [2.2 s,
  sixteen subTests] and 55 [0.2 s, eight subTests]; A2's `test_the_valid_base_run_passes` [1.6 s] stays green.
  `setUpModule` prints `READ DENIES 66 rules, 2196 bytes, 15% of the 14000-byte budget (1 uncovered)` on this machine.
- **The suite** (`python3 -m unittest discover -s scripts/tests`): 2010 tests, 64 failures (subTests), 0 errors, 1
  skipped, 1470 s wall. Sixty-two are in the 26 failing tests of `test_antigravity_arm`, exactly later items' red cells
  25–29, 32, 33, 36–45, 47–49, 51, 53, 54 and 58–60; `test_gemini_cli_arm` has none. Cell 50
  (`A7.test_root_credential_names_stay_denied_and_unrenamed`), red at M1 only for "two rules", passes now that the
  list holds the protected rules; D3's rename pass must keep it green. The other two were `test_callers_scan`'s
  manifest cells, red on the record above; after the rewording the module ran 36 tests, OK, 171 s. No other cell
  changed state, and no `ENVIRONMENT:` line appeared.
- **Gate.** `trunk check --no-fix` on the adapter: no issues. The adapter imports and computes a list under the stock
  Python 3.9.6. No `antigravity-run-*`, `unleashed-review.*`, `unleashed-preflight.*` or `qxdenied-*` directory was
  left under `/private/tmp`.
- **M2c, D3's protected root names and D4's computed posture and refused reads** (§2.3, §2.4; §3 items 1 and 2 at
  their sites).
  - The harness: `PROTECTED_NAMES` (the eleven, H5's order) beside `INSTRUCTION_NAMES`. On the default backend, right
    after `TREE=`, `rm -rf -- "${TREE}/.git/logs"`, then the absence check refusing (exit 1) with
    `GATE FAILED — could not remove the copy's .git/logs, …`. The rename pass takes `${PROTECTED_NAMES#.git }` as its
    third argument; after the instruction renames' loop (the matcher through `os.rename(path, target)` byte-identical)
    a root entry matching `.vscode` under `instruction_entries` becomes `<entry>.unleashed-review` through a
    differently spelled rename (an existing target refuses, repr-quoted, `refusing to rename onto it`), then a root
    entry matching one of the nine credential names but not spelled exactly so refuses, repr-quoted. A bound plan
    whose first component, NFD-normalised and case-folded, is one of the eleven refuses (exit 1) right after the plan
    operand resolves, before the snapshot check and staging, naming the plan as bound. `GUARD_NOTE` keeps today's
    sentences and adds the `.vscode` rename, the nine names withheld, the task staged in `.unleashed-review`, citations
    by workspace-relative path and §2.3's last sentence; one line, no double quote. The default launch now passes
    `--plan <PLAN_REL>` when a plan is bound and `--staged-prompt <STAGED_PROMPT_REL>` (a `PLAN_OPTION` array,
    bash 3.2-safe under `set -u`), since cell 44 needs them; the plan-read check stays §2.5's.
  - The adapter: `_DENY_PATTERN` admits `read_file` and captures `resolved`; `_ASKED_READ_PHRASE` and `_ASKED_READ` (an
    auto-denied read's parenthesised path); `_REFUSED_READ_LINES = 20`; `_usable_path`. `_Stream(workspace="")` holds
    the workspace, given by `_run(argv, cli, env, workspace="")` from the review call alone (the probe call and the
    launch-error `_Stream()` unchanged). The read branch is `_Stream._read`, spelled so no deny-kind row's anchor
    gains a match: `DONE` with a non-empty string `output` counted `read_file`; `ERROR`, `TOOL_ERROR` and a whole
    `read_file` deny refusal counted `read_file(refused)` and recorded by its resolved path (else its usable `Path`);
    an `ERROR` carrying `user denied permission for read_file(`, and a `DONE` with no output, recorded as asked
    (`Path`, resolved path, step); anything else admitted uncounted. `_report_reads` prints, right after the review's
    `_run` and before its refusal, the `READ DENIES` line, at most twenty `REFUSED READ` lines and
    `GEMINI ARM REFUSED READS NOT NAMED: <k> more, past the first 20`. The `denied_actions` refusal ends with
    `_asked_reads`: §2.4's clause per recorded read, or `the stream named no path`. `_posture_refusal` (with
    `_common_bytes`) replaces 2.8.38's text, as M1c's hand-off pins it. The `BACKEND` line ends
    ` plan=<…> prompt=<…>`, each through `_render`, `-` when not given.
  - Below the design (no design change): the `READ DENIES` percentage is form B's bytes × 100 // `_LOGGED_FORM_LIMIT`,
    floored (the room the adapter allows the form; H13's 14,868 would read lower); the posture refusal gives lengths
    in UTF-8 bytes, single-quotes the echo (the mode stays repr-quoted), and reads `identical to it (only the mode
    differs)` for a line equal to the closer form; the auto-denied clauses stop at twenty with a count, say `a path it
    did not give` when only the resolved path is known, and `the CLI asked to confirm a read at step <n>; the stream
    named no path` when neither is; a step index is escaped and cut at 12 characters (`-` when absent); a refused read
    with neither path shows `(the stream named no path)`; `_usable_path` tests `Path.is_absolute()` (ruff PTH117),
    the same test as `os.path.isabs` on POSIX.
  - Test edit (check:M1 finding 2): `assertPostureRefused` looked for `logged[:120]` and the mode anywhere in `.diag`.
    §2.4's refusal echoes "the logged line's first 120 characters … rendered" and keeps its prefix, which names the
    mode, so both checks now read `self.failed_line(diag)`. This tightens them: another `.diag` line (the CLI's
    stderr, the uncovered line) can no longer satisfy them. Its nine callers pass (11 posture cells in one run, 3.8 s).
- **Cells, each alone** (`python3 -m unittest <id>`), green: 25 [5.8 s], 26 [5.5 s], 27 [4.3 s], 28 [6.0 s, both
  subTests], 29 [5.3 s], 32 [1.9 s, three], 33 [1.7 s, two], 36 [1.8 s, two], 37 [1.7 s, two], 38 [2.7 s, ten], 39,
  40 and 43 [1.7 s each], 41 [3.2 s], 42 [2.1 s], 44 [5.3 s], 50 [7.8 s, both], 51 [5.2 s, both] and 59 [5.8 s,
  both]; 30, 31, 34 and 35 [1.7 s each] stay green.
- **Both touched modules**: 435 tests, 27 failures (subTests), 0 errors, 561 s wall. The 8 failing tests are exactly
  §2.5's red cells 45, 47–49, 53, 54, 58 and 60; cell 46 stays green. No other cell changed state.
- **The suite** (`python3 -m unittest discover -s scripts/tests`): 2010 tests, 27 failures (subTests, the same eight
  tests), 0 errors, 1 skipped, 1494 s wall. No `ENVIRONMENT:` line.
- **Gate, anchors and manifest.** `trunk check --no-fix` on the adapter, the harness and the test module: no issues
  (black's wrapping and ruff's D205, D209, ISC004 and PTH117 findings fixed by hand). The adapter's new paths run
  under the stock Python 3.9.6. Every mutation anchor counts as at M2b (a counting script: 0 rows differ; the 16 rows
  M2b broke wait for §3 item 6). The manifest moved 24 records by line (19 in the test module, 5 in the harness),
  each the same path and digest; none is new. No `antigravity-run-*`, `unleashed-review.*`, `unleashed-preflight.*`
  or `qxdenied-*` directory was left under `/private/tmp`.
- **M2d, D5: what a verdict must rest on** (§2.5; §3 item 2 at its sites; the harness's `--plan` was M2c's).
  - The read branch: a `read_file` step ending in neither `ACTIVE` nor `ERROR` completed. `DONE` with an output and a
    usable `Path` is judged at its event (`_Stream._completed`): `realpath`'d, never joined to the workspace, and held
    to `_inside(p, ws)`, §2.5's one predicate (`bool(ws) and (p == ws or p.startswith(ws + "/"))`; the probe's
    `_Stream` holds `""`). Inside, it is kept for the plan-read check; outside, it stops the run (`_stop`, through
    `_event`'s False) with §2.5's Outside reason. Every other completed read (an output-less `DONE`, a state no rule
    names, an unusable `Path`) is kept for after the run, and each rule-refused read's resolved path for In-tree.
  - The post-stop scan: `read()` keeps what a stop left unparsed; after any stop, `_scan_after_stop` names its complete
    lines, then those `_drained` reads (to EOF, at most one second, within `_STREAM_CAP`), through `_name_after_stop`,
    which skips a line it cannot parse (`ValueError`, `RecursionError`) or classify and never judges: a further
    completed outside read, and a `run_command`, `write_file` or `edit_file` step ending in a state but `ACTIVE`
    without its kind's refusal (`_refused_by_rule`, spelled so no deny-kind anchor gains a match); at its end, each
    step seen `ACTIVE` and never ended. `_step`'s breach now drops its own step from `pending`, so it is never named
    unended.
  - Reporting: `_stop_lines` (one `COMPLETED OUTSIDE READ` line per completed outside read, the scan's included, then
    the `UNREFUSED TOOL AFTER STOP` lines) ends `_report_reads`; `_report_stop(probe, "")` prints them for the probe,
    right after its `_run`.
  - In `_review`, after the `denied_actions` refusal, in order (exit 4): `_unjudged_problem` (`a completed read carried
    no absolute path`, or the Outside reason); the plan-read check (`--plan` given: `realpath(Path(workspace) /
    args.plan)` among the completed reads, else §2.5's sentence, the plan through `_render`); `_in_tree_problem` (the
    resolved path through `_normal`, under the workspace, `os.path.lexists`, its first component not one of
    `_PROTECTED_NAMES`); `_ancestor_problem(workspace)` again.
  - Hooks: `_read_log` keys the family (`_HOOKS_FAMILY`: the word `loaded` first, the words `named hooks from` in it);
    each line must fullmatch `_HOOKS_SHAPE`, else `the CLI log has an unrecognised hooks line '<echo>' (CLI-supplied,
    rendered); what it says is unknown`, the echo through `_echo` (renderer steps 3–4). It returns `hook_pairs`, the
    set of `(N, K)`, beside `hooks`, now its largest N (the same value). Right after the version comparison, `_review`
    refuses `if facts["hook_pairs"] != probe_facts["hook_pairs"]:` with §2.5's sentence, each side `(N, K), …` sorted
    (`_pairs`), `none` for a log with no hooks line. The docstring's item 4 gains one sentence citing §2.5.
  - Below the design (no design change): In-tree's "under" is strict (the workspace is no entry in itself; step 2
    separates "equal to or under"); the plan-read check runs whenever `--plan` is given, so an empty value fails
    closed; the `UNREFUSED` line takes step 4's escape whole and its cut on the variable parts (the step at 12
    characters, as the read lines; the state at 20, quoted), since the line runs to about 230 characters and a
    160-character cut would drop its fixed tail; the probe's stop lines are printed too (§2.4, "whichever refusal
    wins"); the scan reads a remainder at EOF as the stream's last line, as `read()` does, and a partial line past
    `_LINE_CAP` ends the drain; `_echo` splits words at whitespace for the `@` rule only and runs `_redact` over the
    whole text, so an identity token holding a space is still found. For the rows stage: `:1284`'s dict needs
    `"hook_pairs": {(2, 1)}`, and `:1262`'s third extra edit guards the comparison line above.
  - No test changed.
- **Cells, D5's nine** (each alone, in the pass below), green: 45 [1.7 s], 46 [1.8 s, both subTests], 47 [2.1 s, four],
  48 [1.7 s], 49 [5.5 s], 53 [2.1 s, four], 54 [2.0 s, three], 58 [1.8 s, two] and 60 [3.3 s, fourteen].
- **The build, closed.**
  - All 62 cells, each alone, in one scripted pass (`python3 -m unittest -v <id>`, `CLAUDE_CONFIG_DIR` unset): 62
    pass, none skipped, 203 s wall; the outcome table is kept outside the repository.
  - `python3 -m unittest scripts.tests.test_antigravity_arm scripts.tests.test_gemini_cli_arm
    scripts.tests.test_mutation_platform`: 445 tests, OK, 601 s wall. Its one `BrokenPipeError` trace is a fixture
    child's, as in M1d's and M2a–c's logs.
  - The text gates, each through `discover -s scripts/tests -p <file>`: `test_doc_gates` 65 OK,
    `test_transcript_path_inventory` 19 OK (8.6 s), `test_agy_recipe_gate` 7 OK; `test_python39_floor` 26 OK (1.8 s).
  - `/usr/bin/python3` (3.9.6) parses the adapter (`ast`, `feature_version=(3, 9)`), imports it and runs D5's new paths
    once: the scan over a pipe (a line that is not JSON and one nested 5,000 deep skipped), `_inside`, `_pairs`,
    `_echo` and `_unjudged_problem`.
  - Static anchor pass (§4 V3's first step; the rows are the rows stage's): a counting script over both tables, each
    extra edit applied in turn as `_run_one` does: 334 rows (256 and 78), every count as at M2c (0 rows differ).
    Sixteen are not at 1, all in the adapter: the fifteen §3 item 6 expects broken (`:119`, `:134`, `:141`, `:151`,
    `:161`, `:172`, `:179`, `:921`, `:928`, `:935`, `:1107`, `:1284`, `:1871`, `:1262`'s extra edit and `:1850`, as
    the plan cites them; past `:900` each sits two lines earlier now), and `:186`, whose anchor
    (`found.group(2) != _PERMISSION_MODE` on its own line) went with M2b's one-line posture test, so it joins the
    re-anchored set, cells unchanged. `:256` stays at 1.
  - No `antigravity-run-*`, `unleashed-review.*`, `unleashed-preflight.*` or `qxdenied-*` directory was left under
    `/private/tmp`.
- **§4 V2, held by inspection** (no cell pins them):
  - the shape check's `-O`: `isolated-gemini-review.sh:256` and `preflight-antigravity.sh:86`, a term of the `[[ ]]`
    test beside `-d` and `! -L`;
  - the preflight's trap before its `mktemp`: `preflight-antigravity.sh:77-80` (`SCRATCH=""`, `cleanup_scratch`,
    `trap cleanup_scratch EXIT`), then `TMP_ROOT` (`:81`) and the `mktemp -d` (`:84`), `SCRATCH` set only after the
    check (`:92`);
  - §2.5's post-stop drain: `antigravity-review-run.py:1376-1418` (`_scan_after_stop`, a one-second deadline) and
    `:1093-1101` (`_drained`: at most `_STREAM_CAP` less what was read, `b""` at EOF, `None` past the deadline or on
    an `OSError`), called after every stop at `:1369`;
  - the ping scratch's `-d` term: `preflight-antigravity.sh:86` (`-d ${CANDIDATE}`).
- **Finding, outside this plan** (present at e8f47a7): `_Stream._event` catches only `ValueError` from `json.loads`; a
  stream line nested past the recursion limit raises `RecursionError` (3.9.6 and 3.14.2 measured), which ends the
  adapter with a traceback and exit 1, the status this plan gives the pre-probe refusals; the transcript stays empty
  (MISSING). For a ticket after this plan; the post-stop scan catches both.
- **Gate and manifest.** `trunk check --no-fix` on every file M2 touched (the adapter, the harness, the preflight,
  `scripts/pty-capture.py`, the test module, the manifest and this plan): no new issues. The adapter moves and adds no
  record; this entry adds one, its bullet naming the shape check's two sites (prose), so the manifest holds 685;
  `--check` and the scan exit 0.
- **M2e, the existing rows and the runner** (§3 item 6, §4 V3; `scripts/tests/mutate_antigravity_arm.py` only). Rows
  are cited by their opening parenthesis at e8f47a7, as §3 item 6 cites them. The tables ran under the default
  `python3`, 3.14.2.
  - Static anchor pass, before: a script importing both tables counts each row's anchor and each extra edit, applying
    them in turn as `_run_one` does. It found 334 rows (256 and 78), 16 of them not at 1, all adapter rows. Fifteen are
    the ones §3 item 6 expects: `:119`, `:134`, `:141`, `:151`, `:161`, `:172`, `:179`, `:921`, `:928`, `:935`, `:1107`,
    `:1284`, `:1850`, `:1871` (anchor and extra edit both at 0) and `:1262` (its first extra edit at 0). The sixteenth
    is `:186`, whose anchor is at 0. That puts `:186` in the re-anchored set with its cells unchanged, as M2d's pass
    found.
  - Red first, before re-anchoring. `mutate_antigravity_arm.py` ran 32 rows by name. The baseline was green (38 cell
    ids). The fifteen printed `OPERATOR BROKEN` (`an anchor … occurs 0 times`). The seventeen expected to stay printed
    `RED (killed)`: `:193`, `:207`, `:218`, `:229`, `:613`, `:786`, `:797`, `:808`, `:815`, `:822`, `:997`, `:1223`,
    `:1324`, `:1331`, `:1678`, `:1688` and `:1895`. Result `survivors/broken/not run: 15 of 32`, exit 1, 122 s.
    `mutate_gemini_cli_arm.py . "held answer discarded on exit"` (its `:188`) was baseline green, `RED (killed)`, exit
    0, 13 s. No row was broken outside the expected set except `:186`.
  - Re-anchored on the computed code, with cells unchanged:
    - `:119`, `:151`, `:161`, `:172`, `:179` and `:1107` each make their old change on the posture test's one line,
      `found.group(1) not in forms`. `:186` makes its old change on the mode half of the same line, with
      `forms[1:]`. `:256` keeps its anchor, and its mutation now reads `forms[1:]`.
    - `:134` drops form B's f-string from `_permissions_logged()`, and `:141` drops form A's.
    - `:921` gives `_settings()` an `allow` key. `:928` and `:935` drop `command(*)` and `write_file(*)` from
      `_FIXED_DENIES`.
    - `:1262`'s first extra edit and `:1284`'s and `:1871`'s anchors quote the `_read_log(…, workspace, deny)` calls.
      `:1871`'s extra edit quotes the review call as black wraps it.
    - `:1262` gains a third extra edit, `probe_facts is not None and` before the hooks-pairs comparison.
    - `:1284`'s dict now carries `"hook_pairs": {(2, 1)}`.
    - `:1850` anchors on the probe `_argv` call's tail, `…".probe",\n        deny,\n    )\n`.
  - Below the design (no design change): `:134` and `:141` each carry two extra edits. Taken alone, the one-member
    tuple ends the adapter before the probe with `IndexError` at `_list_problem`'s `_permissions_logged(deny)[1]`. Run
    alone, the cell then failed `0 != 1` with a Traceback in `.diag`, which is not a kill for the row's reason (V3). So
    the two form-B sizing sites, the budget and the `READ DENIES` line, take `[-1]`. This is the guard §3 item 6 gives
    `:1262` and `:1284`, and each row still accepts one form alone.
  - The runner. `_run_one` scores a row as broken when its cells' output carries `ENVIRONMENT:`. It prints
    `ENVIRONMENT`, counts the row in `survivors/broken/not run` and never prints `RED (killed)`. The docstring's exit
    line names this.
    - The check used a scratch copy and a synthetic row held in memory, which set `_LOGGED_FORM_LIMIT` to 1, so A2's
      base run refuses on an undeclared phrase. Through `main()` it printed `ENVIRONMENT`, `survivors/broken/not run: 1
      of 2` and returned 1. A control row in the same run printed `RED (killed)`.
    - Under HEAD's table, before this change, the same synthetic row printed `RED (killed)` and returned 0.
  - Per row (§4 V3), in a scratch copy made with `git archive HEAD` plus the working table. Each row's edits were
    applied, then `py_compile` (rc 0). Each named cell ran alone, through a wrapper that records every `.diag` the
    fixture reads. Each file's SHA-256 matched after restoring. Every cell failed on an assertion (no `ERROR` entry),
    no `.diag` held `Traceback`, and no output held `ENVIRONMENT:`. Then the table ran the row by name in the worktree
    and printed `RED (killed)`, with exit 0 and the adapter's SHA-256 unchanged; the seventeen by-name runs took 73 s.

    | Row | Named cells: FAIL (short) |
    | --- | --- |
    | `:119` | both A2 cells: `4 != 0` (accepted, rc 0) |
    | `:134` | A2b 1.5.26 base: `0 != 4` (the probe refuses form B) |
    | `:141` | A2 base run and A2b passing probe: each `0 != 4` (the probe refuses form A) |
    | `:151` | both cells: `4 != 0` |
    | `:161` | all three cells: `4 != 0` |
    | `:172`, `:179`, `:186`, `:256` | the one cell each: `4 != 0` |
    | `:921` | A4: 2 of 5 FAIL, incl. cell 23, on the `{"deny"}` key set (`allow` present) |
    | `:928`, `:935` | A4: 2 of 5 FAIL, incl. cell 23, each `Lists differ` (the fixed rule missing) |
    | `:1107` | both cells: `4 != 0` |
    | `:1262` | passing probe: efforts `[probe, xhigh] != [xhigh]`; widened posture: `4 != 0` |
    | `:1284` | A2b: 10 of 19 FAIL entries; the widened-posture and operator-grant cells `4 != 0`, the 1.5.26 cells on the stand-in's version |
    | `:1850` | probe argv: `17 != 16` (no `--sandbox`) |
    | `:1871` | both cells: `Lists differ: [] != [<the review's call>]` (the review ran) |

  - The seventeen expected to stay, re-run by name under the new runner (the old one would have scored an
    `ENVIRONMENT:` failure as a kill): baseline green (22 cell ids), each `RED (killed)`, `0 of 17`, exit 0, 110 s.
  - Static anchor pass, after: 334 rows, every count 1 (0 rows not at 1).
  - `test_mutation_platform` ran 10 tests, OK. `test_python39_floor` ran 26, OK, and `test_doc_gates` 65, OK. The
    table parses under `/usr/bin/python3` 3.9.6 (`feature_version=(3, 9)`). `trunk check --no-fix` on the table
    reported no issues. No test changed. The logs are kept outside the repository.
- **M2f, new rows 1–40** (§3 item 6, §4 V2–V3; `scripts/tests/mutate_antigravity_arm.py` only). The table ran under
  the default `python3`, 3.14.2.
  - Written after the existing rows, each named `3650 row <n>: <its mutation>` by its number in §3 item 6's table, with
    `P` (the preflight) and the cell classes (`A4`, `A5`, `A7`, `A7B`, `A7D`, `A10`, `A12`, `A13`, `GC4A`, `GC7`) as
    constants. Row 10 is declared `darwin` in `NEEDS`; rows 42, 55 and 93, the other three the notes declare, belong
    to rows 41–122.
  - Re-expressed on M2's code, each the row's own change (no row's target, cells or count changed):
    - rows 6 and 10 carry the extra edit `_LOGGED_FORM_LIMIT = 10**7`; row 10 changes only `cd -P /tmp` to
      `cd -P "${TMPDIR}"`, the template and the shape check left as they are;
    - row 8 adds `trap 'TREE_RUN=""; exit 1' TERM INT HUP` after `trap cleanup EXIT`; row 9 replaces the fallback's
      `TREE_BASE="${SCR}"` with the default's `TMP_ROOT` line, a `mktemp -d` on the run-directory template held in
      `TREE_RUN` (so the trap removes it) and `TREE_BASE="${TREE_RUN}"`;
    - row 14 drops both symlink skips, the chain level's and the descent's (each alone also reddens cell 13, run
      separately); row 16 sets `problem = ""` in place of the descent; row 17 makes the collision test true; row 18
      descends a second-level collision again, recursively, in place of its refusal; row 19 keeps a colliding
      non-directory as a rule;
    - row 21 returns `""` on a chain level's `OSError`; row 26 is `_PROTECTED_READS = () and (…)`; row 27 gives the
      probe the list less its `read_file(` rules;
    - row 29 matches `.vscode` by `name in renamed_roots`; row 32 replaces the note's new sentences with e8f47a7's
      closing ones, so the line is e8f47a7's byte for byte;
    - rows 33 and 34 as §3 item 6's notes give them; row 35 returns e8f47a7's f-string, its forms joined from `forms`;
      row 37 requires the message to begin `permission check failed for read_file "<resolved>": `; row 38 makes the
      read refusal's test true and guards both recording lines on `by_rule` (one extra edit, M2c's hand-off); row 39
      drops the kind comparison; row 40 slices `refused_reads[:0]`.
  - Static anchor pass: 296 and 78 rows, every count 1.
  - Per row (§4 V3), in a scratch copy made with `git archive HEAD` plus the working table, one row at a time: its
    edits applied, `bash -n` or `py_compile` (rc 0), each named cell run alone through the wrapper that records every
    `.diag` the fixture reads, the files restored. Each of the 42 restorations matched its SHA-256; every named cell
    exited 1 on a `FAIL` (no `ERROR` entry), each named subTest on its own; no recorded `.diag` held `Traceback` and no
    output held `ENVIRONMENT:`. 225 s in all (row 7's 33 s the longest). One run directory a row-7 mutant left under
    `/private/tmp` was removed.

    | Row | Named cells: FAIL (short) |
    | --- | --- |
    | 1 | cell 1: `0 != 3` (the prompt staged at its store path, so `.unleashed-review/<leaf>.prompt` reads as modified); cells 4 and 5: `0 != 1`, the post-staging refusal of `.agent` and its U+017F spelling |
    | 2 | cell 1: `--print` names the tree's absolute path |
    | 3 | cells 2 and 7: each subTest `1 != 0` (the round ran) |
    | 4 | cell 3: rc 3, the prompt message missing (the tree-fingerprint refusal instead) |
    | 5 | cell 6: the prompt path is the store's path under the tree |
    | 6 | cell 8: the reviewer ran in `$TMPDIR`'s `tmp.*/tree` (the location regex) |
    | 7 | cells 8, 9, 61 and 62: the run directory outlived the round |
    | 8 | cells 9, 61 and 62: the run directory outlived the signalled round |
    | 9 | cell 10: the fallback's tree in `<real /tmp>/unleashed-review.*` (its `tmp.` parent) |
    | 10 | cell 11: the ping ran in `$TMPDIR`'s `unleashed-preflight.*/ping` (the location regex) |
    | 11 | cell 12: `Lists differ` (chain components listed); base run: `0 != 1`, the computed rule `/private` resolves to an ancestor |
    | 12 | cell 12: `Lists differ` (`<run>/stray` missing) |
    | 13 | cell 12: `Lists differ` (the root's entries missing) |
    | 14 | cell 13: `Lists differ` (the link rules present) |
    | 15 | cell 12: `Lists differ` (`.nofollow` and `.resolve` missing) |
    | 16 | cell 15 (`bin/x and Library/y`): `Lists differ` (neither descended) |
    | 17 | cell 15 (the same): `Lists differ` (`Library` kept) |
    | 18 | cell 16 (`bin/ls/x`): a second-level collision was not refused |
    | 19 | cell 17 (`file`): `Lists differ` (`hosts` kept) |
    | 20 | cell 22: no `.diag` line names the sibling uncovered |
    | 21 | cell 18: an unlistable chain level was not refused |
    | 22 | cell 14: `ancestor`, `symlink` and `into`, each not refused |
    | 23 | cell 19 (`14001 bytes`): not refused; cell 20: the CLI ran |
    | 24 | cell 19 (`14000 bytes`): refused on the budget |
    | 25 | cell 21: each of the three subTests, the CLI ran |
    | 26 | cell 23: `Lists differ` (the first thirteen) |
    | 27 | cell 24: forms A and B, each `0 != 4` (the probe's logged form is not the computed one) |
    | 28 | cell 25: `.vscode.unleashed-review/settings.json` not in the listing |
    | 29 | cell 26: `.VSCODE.unleashed-review/settings.json` not in the listing |
    | 30 | cell 27: `refusing to rename onto it` missing; the rename's `OSError` traceback in the harness's stderr (no `.diag`) |
    | 31 | cell 28: each subTest `1 != 4` (the plan staged, the round refused later) |
    | 32 | cell 29: `Lists differ` (every wanted token missing from the guard) |
    | 33 | cell 30: `4 != 0` |
    | 34 | cell 31: `4 != 0` |
    | 35 | cell 32: `base` (`<n> rules` missing), `env` and `v2true` (`first difference at byte` missing) |
    | 36 | cell 33: both subTests, `read_file(refused):2` missing |
    | 37 | cell 33 (`1.5.30`): `read_file(refused):2` missing |
    | 38 | cell 34: `read_file(refused)` present |
    | 39 | cell 35: `read_file(refused)` present |
    | 40 | cell 33: both subTests, no `REFUSED READ` line |

  - Then the table by name in the worktree, the forty rows in one invocation: baseline green (38 cell ids, 0 skipped),
    each row `RED (killed)`, `survivors/broken/not run: 0 of 40`, exit 0, 247 s; the adapter's, the harness's and the
    preflight's SHA-256 unchanged after it. Row 7's mutant left its run directory under `/private/tmp` again (the
    cleanup line it drops); it was removed.
  - §4 V2 for these rows: cells 12–19 (red at e8f47a7 only through absent functions) and the "green, row" cells 3, 10,
    30, 31, 34 and 35 are each shown red for their own reason above. The other V2 cells are rows 41–122's.
  - `trunk check --no-fix` on the table: no issues. It parses under `/usr/bin/python3` 3.9.6
    (`feature_version=(3, 9)`). No test changed. The logs are kept outside the repository.
  - The manifest moved 23 of the table's records by line (twelve constant lines above them), each the same path and
    digest; none is new, so it holds 685; `--check` and the scan exit 0.
- **M2g, new rows 41–81** (§3 item 6, §4 V2–V3; `scripts/tests/mutate_antigravity_arm.py` only). The table ran under
  the default `python3`, 3.14.2.
  - Written after row 40 and named the same way. `A6` (`A6TheReviewerSeesTheBoundPlan`) joins the constants. Rows 42
    and 55 are declared `darwin` in `NEEDS`, as the notes give them; row 93, the last the notes declare, belongs to
    rows 82–122. A comment on rows 71–81 carries the notes' kill reasons.
  - Re-expressed on M2's code, each the row's own change (no row's target, cells or count changed):
    - row 41 drops the `_asked_reads` clause from the `denied_actions` refusal; row 42 makes `_ASKED_READ` capture the
      quoted spelling in place of the parenthesised path; row 43 drops the output-less `DONE` read's `asked_reads`
      entry;
    - rows 44–49 and 58 change one renderer step each: `text = path` (step 1); `homes` empty; `_render`'s tokens
      empty; `_redact`'s `@` test false; `_escape` keeping every character; `_render`'s `[:_RENDER_CUT]` dropped;
      `inside = None` (step 2);
    - row 50 drops `[:_REFUSED_READ_LINES]`; row 51 registers `_report_reads` with `atexit` in place of the call, so
      its lines follow whichever `FAILED` line `_fail` printed; row 52 starts `lines` empty;
    - row 53 leaves `PLAN_OPTION` empty; row 54 prefixes the plan-read test with `False and`; row 55 records the
      completed read's `Path`, not its `realpath`, for the plan-read check (the inside test keeps `realpath`); row 56
      also records the `realpath` of an output-less `DONE` read's `Path` and, by one extra edit, a rule-refused one's;
      row 57 compares basenames;
    - row 59 makes the `round` write's test false; row 60 renames every protected name the harness passes (all but
      `.git`); row 61 makes the credential-variant test false; row 62 walks the whole tree for the `.vscode` rename;
    - row 63 keeps an unlistable colliding directory as a rule; row 64 replaces the pre-probe `_ancestor_problem`
      call with `""` (the post-run walk, row 70's, is left); row 65 drops `_ancestor_problem`'s `.casefold()`; row 66
      runs the ping in `${SCRATCH}`; row 67 replaces the `_in_tree_problem` call with `""`; row 68 makes the
      `Users`/`Volumes` test false; row 69 makes the chain level's identity test false; row 70 removes the post-run
      walk (its anchor ends `_fail(problem)`, unique against the pre-probe `_fail(problem, 1)`);
    - row 71 makes the run directory's whole shape condition `false`; row 72 sets `TREE_RUN` before it; row 73 runs
      `mktemp` unchecked; rows 76–78 drop the parent comparison, loosen the leaf test to `== unleashed-review.*`, and
      drop the emptiness terms; rows 74, 75 and 79–81 are their preflight twins on `SCRATCH` and
      `unleashed-preflight.*`.
  - Static anchor pass: 337 and 78 rows, every count 1.
  - Per row (§4 V3), in a scratch copy made with `git archive HEAD` plus the working table, one row at a time, as
    M2f's: `bash -n` or `py_compile` (rc 0), each named cell alone through the `.diag`-recording wrapper, the files
    restored. All 41 restorations matched their SHA-256; every named cell exited 1 on `FAIL` entries (no `ERROR`), each
    named subTest on its own; no recorded `.diag` held `Traceback` and no output held `ENVIRONMENT:`. Up to 16 s a row
    (row 59's); nothing was left under `/private/tmp`.

    | Row | Named cells: FAIL (short) |
    | --- | --- |
    | 41 | cell 36: both subTests, the `FAILED` line ends `its output is not a review` |
    | 42 | cell 36 (`/tmp`): the clause reads `resolved /tmp/…` where `/private/tmp/…` is expected |
    | 43 | cell 37: both subTests, `the stream named no path` |
    | 44 | cell 38: `//`, `//private/tmp/…/x`; `..`, `./sub/../x`; each for `./x` |
    | 45 | cell 38 (`home`): the home path, its basename `<redacted>`, for `~/x` |
    | 46 | cell 38 (`$USER`, `firmlink`; also `upper-cased`, `<home>-other`, `slash`): the account name shown |
    | 47 | cell 38 (`@`): `/srv/inbox-name@example.org/x` shown |
    | 48 | cell 39: `['/srv/line']` (the line split) |
    | 49 | cell 40: the whole 400-character path |
    | 50 | cell 41: 21 `REFUSED READ` lines for 20 |
    | 51 | cell 42: `4 not less than 2` (the `REFUSED READ` line after `FAILED`) |
    | 52 | cell 43: `1 != 0` (no `READ DENIES` line) |
    | 53 | cell 44: `plan=-`; cell 49: `4 != 0` (the round passed) |
    | 54 | cells 45 and 49: `4 != 0` |
    | 55 | cell 46 (`/tmp`): `0 != 4`, the plan-read refusal |
    | 56 | cell 47: `refused`, the in-tree refusal in place of the plan-read one; `output absent`, `null`, `""`: `4 != 0` |
    | 57 | cell 48: `4 != 0` |
    | 58 | cell 38 (`in-tree`; also `//`, `..`): the real path for `./x` |
    | 59 | A10's two kill cells: `the harness finished before the moment to interrupt` |
    | 60 | cell 50 (`.env`, `.netrc`): the name missing from the listing, `<name>.unleashed-review` in it |
    | 61 | cell 51 (`.ENV`, `.Netrc`): `1 != 0` (the round ran) |
    | 62 | cell 25: `docs/.vscode/settings.json` not in the listing |
    | 63 | cell 17 (`unlistable`): `Lists differ` (`hosts` kept) |
    | 64 | cell 52: all 16 subTests, `the CLI ran` (the post-run walk then refused, host-supplied) |
    | 65 | cell 52: the nine upper-case spellings (`grandparent` among them), `the CLI ran` |
    | 66 | cell 11: the ping's working directory is the scratch, not its `ping` |
    | 67 | cell 53 (`present`; also `//`): `4 != 0` |
    | 68 | cell 16 (`Users/x`): `a colliding Users was not refused` |
    | 69 | cell 55 (`at`, `user`, `home`; also `descended`, `slash`): `Lists differ` (the sibling kept) |
    | 70 | cell 54 (`parent`, `grandparent`, `0o111`): `4 != 0` |
    | 71 | cell 56: `empty`, no shape refusal, `could not create the private review checkout`; `leaf`, no shape refusal (the round reached the missing snapshot); 8 of 11 subTests |
    | 72 | cell 56 (`foreign`; all seven printed): `… was removed` |
    | 73 | cell 56 (`fail`): the shape refusal of `''` in place of the `mktemp` line |
    | 74 | cell 57 (`foreign`, `leaf`; all six printed): no shape refusal (`foreign` rc 1, the adapter refusing a reviewer-configuration name above its workspace under `~`; `leaf` `1 != 0`, the ping ran) |
    | 75 | cell 57 (`foreign`; all six): `… was removed` |
    | 76 | cell 56 (`dotdot`): no shape refusal |
    | 77 | cell 56 (`leaf`): no shape refusal |
    | 78 | cell 56 (`sibling`; also `find-fails`): no shape refusal |
    | 79 | cell 57 (`dotdot`): no shape refusal |
    | 80 | cell 57 (`leaf`): `1 != 0` (the ping ran) |
    | 81 | cell 57 (`sibling`; also `find-fails`): `1 != 0` |

  - The notes' "directory removed" for rows 71–81, seen directly. Cells 56 and 57 assert the shape refusal (and
    rc) before `assertKept`, so that is where each fails first, except rows 72 and 75, whose refusal is printed. A
    second run of rows 71–81, through a scratch wrapper that records after each direct run whether each planted
    candidate still exists (the test module unchanged), showed the named subTest's directory removed by its own run
    in every row but 73, which kept all six.
  - Then the table by name in the worktree, the 41 rows in one invocation: baseline green (28 cell ids, 0 skipped),
    each row `RED (killed)`, `survivors/broken/not run: 0 of 41`, exit 0, 253 s; the adapter's, the harness's, the
    preflight's and the table's SHA-256 unchanged after it; nothing left under `/private/tmp`.
  - §4 V2 for these rows: cells 45–48 (red at e8f47a7 for the absent `--plan` option) and 55 (absent functions) are
    each shown red for their own reason above, under rows 54–57 and 69, and cell 44 under row 53. The "green, row"
    cells were all rows 1–40's.
  - `trunk check --no-fix` on the table: no issues. It parses under `/usr/bin/python3` 3.9.6
    (`feature_version=(3, 9)`). `test_mutation_platform` ran 10 tests, OK; `test_python39_floor` 26, OK;
    `test_doc_gates` 65, OK. No test changed. The logs are kept outside the repository.
  - The manifest moved 23 of the table's records by line (the `A6` line above them), each the same path and digest;
    none is new, so it holds 685; `--check` and the scan exit 0.
- **M2h, new rows 82–122** (§3 item 6, §4 V2–V3; `scripts/tests/mutate_antigravity_arm.py` only). The table ran under
  the default `python3`, 3.14.2. The table now holds 378 rows.
  - Written after row 81 and named the same way. Row 93 is declared `darwin` in `NEEDS`, the last row the notes
    declare. Comments carry the notes' kill reasons for rows 85–88, 101–103, 105, 111, 113 and 115.
  - Re-expressed on M2's code (no row's target, cells or count changed):
    - Hooks and ancestor names:
      - row 82 makes the hooks-pairs comparison false;
      - row 84 drops `"hooks.json"` from `_ANCESTOR_NAMES`;
      - row 95 reads only lines of the measured shape and passes over every other line of the family;
      - row 114 echoes the line raw in place of `_echo`.
    - The `.git/logs` removal:
      - row 83 makes the whole removal block false: the removal goes, and with it the absence test that reads its
        result, which the module docstring allows;
      - row 98 drops the absence test alone.
    - The run directory and the ping scratch:
      - rows 85 and 87 drop the `MODE` line of the shape check (harness, preflight);
      - rows 86 and 88 replace the emptiness `find`'s checked status with `[[ -n $(find …) ]]`;
      - rows 102 and 103 run the `TMP_ROOT` line unchecked;
      - row 104 makes `_re_under` false;
      - row 113 drops the harness's `-d` term.
    - The read-deny list and identity:
      - row 89 keeps empty tokens: an unset `USER` gives `""`, and so does a `HOME` normalising to `/`;
      - row 91 passes `nearest=True` at every level;
      - row 93 makes `collides` return `os.path.lexists` of the re-rooted path;
      - row 117 tests the rule's whole path, both at a level and for a descended child;
      - row 118 tests identity only on a non-colliding name, and a descended child by its basename;
      - row 119 takes `HOME` unnormalised, both for the basename and for the `~` base.
    - The renderer:
      - row 90 uses `normpath` without the slash collapse in `_render`'s step 1;
      - row 92 makes `_beneath` a bare prefix test;
      - row 107 redacts the whole posture echo;
      - row 109 makes three sites case-sensitive: the pattern's flag and both case folds;
      - row 120 sets `closer = 0`;
      - row 121 uses `normpath` without the collapse in `_in_tree_problem`.
    - The ancestor walks:
      - rows 94, 105 and 106 add a keyword to `_ancestor_problem` and pass it at one call only. Row 94's
        `swallow=True` (the post-run call) makes `continue` past an unlistable ancestor. `nearest_only=True`
        stops the walk after the nearest ancestor: before the probe for row 105, after the run for row 106.
    - The Outside check:
      - row 96 makes it a no-op at all three sites: the event, the post-run `_unjudged_problem` call (now `""`) and the
        post-stop scan;
      - row 97 compares the read's own `Path` at the same three sites;
      - row 99 returns before an output-less `DONE` read is recorded unjudged;
      - row 100 makes the non-`ACTIVE` test false;
      - row 101 drops `_usable_path`'s `value` and `is_absolute()` terms;
      - row 110 moves the `_unjudged_problem` block after the plan-read check;
      - row 111 records an inside read for the plan-read check in place of `_completed`, and leaves every read to
        the post-run check;
      - row 112 makes the `COMPLETED OUTSIDE READ` comprehension iterate `outside_reads[:0]`;
      - row 115 drops the `_scan_after_stop` call;
      - row 116 drops both the unrefused-step and the never-ended naming;
      - row 122 drops `bool(ws) and`.
    - Row 108 compares the plan's first component exactly.
  - Row 91 and cell 55's labels: the table cites `55 (user)`, but row 91 is killed by the subTest the cell labels
    `root`. That subTest is the one the cell's text describes as "`USER` `user` beside the synthetic `Users`, which
    stays a rule". The subTest the cell labels `user` names its siblings with the fixture `USER`. No level above the
    two nearest holds that `USER`, so under row 91 that subTest stays green. No test changed.
  - Static anchor pass: 378 and 78 rows, every count 1.
  - Per row (§4 V3), as in M2f and M2g. Each row ran alone, in a scratch copy made with `git archive HEAD` plus the
    working table:
    - `bash -n` or `py_compile`: rc 0.
    - Each named cell ran alone through the `.diag`-recording wrapper. Every one of the 42 cell runs exited 1 on
      `FAIL` entries (no `ERROR`), each named subTest on its own.
    - No recorded `.diag` held `Traceback`, and no output held `ENVIRONMENT:`.
    - All 41 restorations matched their SHA-256.
    - Up to 7 s a row; nothing was left under `/private/tmp`.

    | Row | Named cells: FAIL (short) |
    | --- | --- |
    | 82 | cell 58 (`from 2`): `4 != 0` (the round passed) |
    | 83 | cell 59 (`read`): `the reviewer read the copy's .git/logs/HEAD`; also `kept` |
    | 84 | cell 52 (`hooks.json`): `the CLI ran` |
    | 85 | cell 56 (`mode`): no shape refusal (the round reached the missing snapshot) |
    | 86 | cell 56 (`find-fails`): no shape refusal |
    | 87 | cell 57 (`mode`): `1 != 0` (the ping ran) |
    | 88 | cell 57 (`find-fails`): `1 != 0` |
    | 89 | cell 55 (`unset`): `Lists differ` (the siblings at the two nearest levels left out) |
    | 90 | cell 38 (`//`): `//private/tmp/…/x` shown for `./x` |
    | 91 | cell 55 (`root`, the `USER` `user` subTest): the synthetic `Users` not among the rules |
    | 92 | cell 38 (`<home>-other`): `~/-other/x` shown for the sibling's own path |
    | 93 | cell 15 (`users/x and library/y`): refused, `the reviewed tree holds ./Users` |
    | 94 | cell 54 (`0o111`): `4 != 0` |
    | 95 | cell 58 (`files`): `4 != 0` |
    | 96 | cell 60: the 13 subTests other than the positive control (`4 != 0`, or the Outside reason missing) |
    | 97 | cell 60 (`symlink`): `4 != 0`; the positive control too (`0 != 4`: its `/tmp` spelling is outside) |
    | 98 | cell 59 (`kept`): no `.git/logs` line (the round reached the missing snapshot) |
    | 99 | cell 60 (`output absent`, `output ""`): `4 != 0`; `--plan` too (the plan-read reason) |
    | 100 | cell 60 (`COMPLETED`): `4 != 0` |
    | 101 | cell 60 (`Path ""`, `Path "src/x"`): `4 != 0` |
    | 102 | cell 56 (`tmproot-fails`): no `TMP_ROOT` line; `mktemp`'s own error on `/unleashed-review.<x>` |
    | 103 | cell 57 (`tmproot-fails`): no `TMP_ROOT` line; `mktemp`'s own error on `/unleashed-preflight.<x>` |
    | 104 | cell 56 (`inside-checkout`): no inside-checkout line (the round reached the missing snapshot) |
    | 105 | cell 52 (`grandparent`): `the CLI ran` |
    | 106 | cell 54 (`grandparent`): `4 != 0` |
    | 107 | cell 32 (`env`): the computed form's first 120 characters not in the echo |
    | 108 | cell 28 (`.VSCODE`): `1 != 4` (the round ran, refused later by the plan-read check) |
    | 109 | cell 38 (`upper-cased`): the upper-cased fixture `USER` shown |
    | 110 | cell 60 (`--plan`): the plan-read reason in place of the Outside one |
    | 111 | cell 60 (`stop`): `headless mode denied` in place of the Outside reason; also `stop-command`, `probe` |
    | 112 | cell 60 (`stop`): `Lists differ` (no `COMPLETED OUTSIDE READ` line) |
    | 113 | cell 56 (`file`): no shape refusal, `could not create the private review checkout` |
    | 114 | cell 58 (`files`): `<redacted>` not in the `FAILED` line |
    | 115 | cell 60 (`stop`): the second path's line missing; also `stop-command` (`2 != 0`) |
    | 116 | cell 60 (`stop-command`): `2 != 0` (no `UNREFUSED TOOL AFTER STOP` line) |
    | 117 | cell 55 (`prefix`): `Lists differ` (the siblings left out) |
    | 118 | cell 55 (`descended`): a rule beneath the identity-bearing sibling |
    | 119 | cell 55 (`slash`): `Lists differ`; cell 38 (`slash`): the home basename shown |
    | 120 | cell 32 (`v2true`): `first difference at byte 2305` missing |
    | 121 | cell 53 (`//`): `4 != 0` |
    | 122 | cell 60 (`probe`): the model-turn refusal in place of the Outside one |

  - "Directory removed", seen directly for rows 85–88 and 113. A second run through M2g's recording wrapper, extended
    to record the printed path too, found the named subTest's planted entry removed by its own run in each row: rows 85
    and 87 `mode`; rows 86 and 88 `find-fails`; row 113 the `file`. Every other planted entry was kept.
  - Then the table ran by name in the worktree, the 41 rows in one invocation, after cell 43 alone (OK):
    - the baseline was green (13 cell ids, 0 skipped), and each row printed `RED (killed)`;
    - `survivors/broken/not run: 0 of 41`, exit 0, 168 s;
    - the adapter's, the harness's, the preflight's and the table's SHA-256 were unchanged after it, and nothing was
      left under `/private/tmp`.
  - `trunk check --no-fix` then asked for three implicit string concatenations to be parenthesised (rows 110, 111
    and 118) and for one tuple to be split. That was formatting only: the imported `MUTANTS` and `NEEDS` equal those
    run, and the static pass again gives every count 1. After it, trunk reports no issues.
  - The table parses under `/usr/bin/python3` 3.9.6 (`feature_version=(3, 9)`). `test_mutation_platform` ran
    10 tests, OK; `test_python39_floor` ran 26, OK. No test changed. The logs are kept outside the repository.
  - §4 V2 for these rows:
    - cell 15 (red at e8f47a7 for an absent function) is shown red for its own reason under row 93;
    - cell 55 (also an absent function) under rows 89, 91, 117, 118 and 119;
    - cell 60's `--plan` subTest (no option at e8f47a7) under rows 96, 99 and 110.
    - The "green, row" cells were all rows 1–40's.
  - `test_doc_gates` ran 65 tests, OK. The manifest is unchanged: the new rows follow every one of the table's
    records, and the plan carries none. It holds 685; `--check` and the scan exit 0.

### 2026-12-15 (M2)

- **M2i, the rows closed** (§4 V2; V3's static pass and headroom). No row was added and no code, test or table
  changed; this entry is the only edit. Everything ran from the worktree root with `CLAUDE_CONFIG_DIR` unset, under the
  default `python3`, 3.14.2.
  - Static anchor pass over the final tables (M2e's counting script: both tables imported, each extra edit applied in
    turn as `_run_one` does): `mutate_antigravity_arm.py` 378 rows (378 anchors, 31 extra edits) and
    `mutate_gemini_cli_arm.py` 78 rows (78 anchors, 1 extra edit), every count 1. Its output:
    `mutate_antigravity_arm: 378 rows`, `mutate_gemini_cli_arm: 78 rows`, `rows not at 1: 0`.
  - Headroom (V3): cell 43 alone (`python3 -m unittest`), OK, 1.8 s. Its `.diag` line reads
    `GEMINI ARM READ DENIES 67 rules, 2311 bytes, 16% of the log line's room`, under 60%; `setUpModule` printed
    `READ DENIES 66 rules, 2196 bytes, 15% of the 14000-byte budget (1 uncovered)`. The whole tables were not run here:
    they are V3's next step, with cell 43 alone again before each.
  - §4 V2's record.
    - Inventory: the 62 cells, each alone through a runner that records every subTest's description and outcome (the
      test module unchanged): 62 OK, none skipped, 202 s; 118 subTests in 28 cells, and 34 cells with none.
    - Rows seen: every `FAIL` header in M2e–M2h's per-row cell logs (the 17 changed existing rows and the 122 new
      ones; the `kept` re-runs left out), keyed by cell and subTest. None is an `ERROR` entry. Each new row was seen
      reddening every cell its Cells column names; row 59's are A10's two existing kill cells (M2g).
    - In the table, a number is a new row and a line (`:921`) an existing row cited at e8f47a7 (M2e). Rows naming a
      whole class (A7's `:1324`, A4's `:1299`, and the fallback table's G4a and G7 rows) cover some of these cells
      but were not run per row, so they are not counted.

    | Cell | Rows seen reddening it (by subTest where it has them) |
    | --- | --- |
    | 1 | 1, 2 |
    | 2 | `.unleashed-review` 3; `.UNLEASHED-REVIEW` 3 |
    | 3 | 4 |
    | 4 | 1 |
    | 5 | 1 |
    | 6 | 5 |
    | 7 | `.unleashed-review` 3; `.UNLEASHED-REVIEW` 3 |
    | 8 | 6, 7 |
    | 9 | 7, 8 |
    | 10 | 9 |
    | 11 | 10, 66 |
    | 12 | 11, 12, 13, 15 |
    | 13 | 14 |
    | 14 | `ancestor` 22; `symlink` 22; `into` 22 |
    | 15 | `bin/x and Library/y` 16, 17; `users/x and library/y` 93 |
    | 16 | `bin/ls/x` 18; `Users/x` 68 |
    | 17 | `file` 19; `unlistable` 63 |
    | 18 | 21 |
    | 19 | `14000 bytes` 24; `14001 bytes` 23 |
    | 20 | 23 |
    | 21 | `\x0a` 25; ` ` 25; `\x85` 25 |
    | 22 | 20 |
    | 23 | `:921`, `:928`, `:935`, 26 |
    | 24 | `A` 27; `B` `:1284`, 27 |
    | 25 | 28, 62 |
    | 26 | 29 |
    | 27 | 30 |
    | 28 | `.vscode` 31; `.VSCODE` 31, 108 |
    | 29 | 32 |
    | 30 | 33 |
    | 31 | 34 |
    | 32 | `base` 35; `env` 35, 107; `v2true` 35, 120 |
    | 33 | `1.5.27` 36, 40; `1.5.30` 36, 37, 40 |
    | 34 | 38 |
    | 35 | 39 |
    | 36 | `resolved` 41; `/tmp` 41, 42 |
    | 37 | `no output key` 43; `output ""` 43 |
    | 38 | `in-tree` 58; `home` 45; `//` 44, 58, 90; `..` 44, 58; `$USER` 46; `@` 47; `upper-cased` 46, 109; `firmlink` 46; `<home>-other` 46, 92; `slash` 46, 119 |
    | 39 | 48 |
    | 40 | 49 |
    | 41 | 50 |
    | 42 | 51 |
    | 43 | 52 |
    | 44 | 53 |
    | 45 | 54 |
    | 46 | `real` none (positive control); `/tmp` 55 |
    | 47 | `refused` 56; `output absent` 56; `output null` 56; `output ""` 56 |
    | 48 | 57 |
    | 49 | 53, 54 |
    | 50 | `.env` 60; `.netrc` 60 |
    | 51 | `.ENV` 61; `.Netrc` 61 |
    | 52 | `AGENTS.md` 64, 65; `GEMINI.md` 64, 65; `claude.MD` 64, 65; `.agents` 64; `.Agent` 64, 65; `_agents` 64; `_AGENT` 64, 65; `.gemini` 64; `.antigravity` 64; `.AntigravityCLI` 64, 65; `hooks.json` 64, 84; `MCP_CONFIG.json` 64, 65; `.env` 64; `.ENV.local` 64, 65; `.git` 64; `grandparent` 64, 65, 105 |
    | 53 | `present` 67; `//` 67, 121; `absent` none (positive control); `.env` none (positive control) |
    | 54 | `parent` 70; `grandparent` 70, 106; `0o111` 70, 94 |
    | 55 | `at` 69; `user` 69; `home` 69; `unset` 89; `root` 91; `prefix` 117; `descended` 69, 118; `slash` 69, 119 |
    | 56 | `fail` 73; `empty` 71; `tmproot-fails` 102; `inside-checkout` 104; `foreign` 71, 72; `dotdot` 71, 72, 76; `leaf` 71, 72, 77; `sibling` 71, 72, 78; `mode` 71, 72, 85; `find-fails` 71, 72, 78, 86; `file` 71, 72, 113 |
    | 57 | `foreign` 74, 75; `dotdot` 74, 75, 79; `leaf` 74, 75, 80; `sibling` 74, 75, 81; `mode` 74, 75, 87; `find-fails` 74, 75, 81, 88; `tmproot-fails` 103 |
    | 58 | `from 2` 82; `files` 95, 114 |
    | 59 | `read` 83; `kept` 83, 98 |
    | 60 | `home` 96; `symlink` 96, 97; `output absent` 96, 99; `output ""` 96, 99; `COMPLETED` 96, 100; `no Path` 96; `Path ""` 96, 101; `Path "src/x"` 96, 101; `Path 5` 96; `--plan` 96, 99, 110; `stop` 96, 111, 112, 115; `stop-command` 96, 111, 115, 116; `probe` 96, 111, 122; `positive control` 97 (needs none) |
    | 61 | 7, 8 |
    | 62 | 7, 8 |

    - Positive controls, needing no row: cell 46 `real`, cell 53 `absent` and `.env`, and cell 60 `positive control`.
      Row 97 also reddens the last, since under it the control's `/tmp` spelling reads as outside (M2h).
    - Findings: none. Every one of the 62 cells, and every subTest but those four, has at least one row seen
      reddening it.
    - V2's four items held by inspection (the shape check's `-O`, the preflight's trap-before-`mktemp` order, §2.5's
      post-stop drain, the ping scratch's `-d` term) are named in M2d's bullets above.
  - `python3 -m unittest scripts.tests.test_antigravity_arm scripts.tests.test_gemini_cli_arm
    scripts.tests.test_mutation_platform`: 445 tests, OK, 619 s wall, no `ENVIRONMENT:` line. Its one
    `BrokenPipeError` trace is a fixture child's, as in M2d's run. The adapter's, the harness's, the preflight's and
    both tables' SHA-256 were unchanged after it, and nothing was left under `/private/tmp`.
  - `trunk check --no-fix` on both tables and this plan: no issues. The manifest is unchanged at 685 records (this
    entry adds none; the generator rewrote it byte-identical); `--check` and the scan exit 0, before and after it.
  - Milestone M2 stays open: V3's whole-table runs are its remaining step.
- **M2j, V3's whole tables** (§4 V3). No code, test or table changed; this entry and M2's tick are the only edits.
  From the worktree root at `d9aea4e`, `CLAUDE_CONFIG_DIR` unset, `PYTHONDONTWRITEBYTECODE=1`, Python 3.14.2, nothing
  else of this plugin running. The runner was detached in a new session with SIGINT, SIGQUIT and SIGHUP at their
  defaults; it prints them first and refuses to run when one is ignored.
  - Cell 43 alone: OK; `READ DENIES 75 rules, 2521 bytes, 18% of the 14000-byte budget (1 uncovered)`.
  - `mutate_antigravity_arm.py .`: baseline green (295 cell ids, 0 skipped here), every row `RED (killed)`,
    `survivors/broken/not run: 0 of 378`, exit 0, 36 min.
  - Cell 43 alone again: OK; 74 rules, 2471 bytes, 17%.
  - `mutate_gemini_cli_arm.py .`: `BASELINE GREEN 20 cells, unmutated, 0 skipped here`,
    `survivors/broken/not run: 0`, exit 0, 16 min.
  - After both: the SHA-256 of the adapter, the harness, the preflight, both suites and both tables was unchanged,
    and `git status` was clean. Row 7's mutant (the cleanup's `TREE_RUN` line dropped) left its one fixture run
    directory under `/private/tmp`, as M2i expected; it was removed.
  - An earlier run is void and not counted. It was launched with `nohup … &`, so it inherited SIGINT and SIGQUIT as
    ignored (bash's rule for an asynchronous command without job control). Cell 61's round then ignored the INT,
    completed and exited 0, and the antigravity baseline failed on `assertNotEqual(0, rc)`; its gemini-cli table
    reported 0. The cell alone in the foreground: 6 of 6 OK; with SIGINT ignored at entry: the same failure. The
    harness is right to keep ignoring a signal ignored at entry; the table's verdict should name the environment
    instead (COREDEV-3678).
  - The M2 security check's seven LOW findings are filed as COREDEV-3677.
  - Milestone M2 is done.

### 2026-12-15 (M3)

- **Commits.** `9ec3467` (§3 item 7), `d8c7761` and `2c44343` (its review fixes), `c86132c` (§3 item 8), `7663055`
  and `ce9dbee` (its review fixes). Plugin version 2.8.39.
- **Item 7.** `skills/gemini-review/SKILL.md` had 16 lines edited in place and is still 482 lines.
  `AGENT_CONTRACTS.md` had 3 lines edited (121, 132, 138) and is still 671 lines. The new text names no model id
  or label and has no launch-shaped code span. A7d (`A7dTheGuardNoteIsNotCountedTowardTheFloor`) ran 3 tests, OK,
  including `test_the_task_needs_the_same_bytes_with_and_without_the_note`. Item 7 asks for that result in the M2
  entry; it is recorded here because the docs were written after M2 closed.
- **Item 8.** The red step was reproduced on a `git archive` export of `e8f47a7` with only `plugin.json` set to
  2.8.39. `VERSION_SYNC_ENFORCE=strict bash scripts/validate-version-sync.sh` exited 1 and named four problems: the
  README H1, the newest README `###` entry, `marketplace.json` and the CHANGELOG entry. It named neither
  `plugin.json` nor the counts line. At `ce9dbee` the same validator exits 0, reporting 2.8.39 in all five places and
  counts 21/21/0/1.
- **Reviews.** Items 7 and 8 each had two review rounds: a fidelity reviewer and a spec reviewer for the docs, and a
  release-note reviewer for the version.
  - Docs: round 1 found 8 P1/P2, round 2 found 2. Release notes: round 1 found 3, round 2 found 1.
  - Every P1/P2 was fixed in the commits above.
  - The P3 notes are COREDEV-3686.
- **Item 9.** No file in those commits carries a record. The generator rewrote the manifest byte-identical (685
  records). This entry adds one record, 686 in all: plan line 2148, the "Item 7" bullet above. It names the skill's
  file path in prose and runs nothing; it was read and confirmed as prose. `--check` and the scan exit 0.
- **V4**, at `ce9dbee`, with `CLAUDE_CONFIG_DIR` and `BASH_ENV` unset, `PYTHONDONTWRITEBYTECODE=1` and Python
  3.14.2. SIGINT was at its default.
  - `python3 -m unittest discover -s scripts/tests` ran 2010 tests: `OK (skipped=1)`, exit 0, 25 min 3 s wall.
    There was no `ENVIRONMENT:` line, and the one `BrokenPipeError` trace is the fixture child's, as in M1d and M2.
  - Skips: `test_antigravity_arm` skips nothing at `e8f47a7` (292 tests) and nothing at `ce9dbee` (349 tests).
  - The text gates ran on their own, in M2's form (`discover -s scripts/tests -p <file>.py`):
    - `test_doc_gates` 65 OK;
    - `test_transcript_path_inventory` 19 OK;
    - `test_agy_recipe_gate` 7 OK.
  - In the dotted-module form, the last two pass. `test_doc_gates` stops on an `ImportError` from its bare sibling
    import at line 10, before any check runs. That line predates this work (COREDEV-3685).
  - Time: by M1's method, the darwin-suite step projects to about 31.7 minutes and the job to about 32.9, under the
    45-minute cap. The cap is unchanged.
  - Linux is CI's `validate` job on the draft PR, read before the PR is marked ready.
- **V5.** The `CLAUDE.md` list ran in order. Every item exits 0 except shellcheck:
  - assembly; hooks; version sync; `test-hooks.sh` 343 passed; the MCP suite 277 OK;
  - the scripts suite, as V4;
  - the plan-citation self-test and lint;
  - `git diff --check` against the merge base;
  - the manifest regeneration with `git diff --exit-code`.

  `trunk check --index --no-fix --filter=-markdown-link-check` exits 0 with no new issues.

  Shellcheck exits 1 on one warning, SC2337 at `scripts/review/linux-primitive-probe.sh:127` (`getfacl … | grep -q`
  under `pipefail`). That file is unchanged since `cdacef1` and outside §3's file list. The local shellcheck 0.12.0
  reports the same warning on the `e8f47a7` export, and CI's shellcheck step passed at `e8f47a7` (run 48162299804).
  It is not fixed here (COREDEV-3684).
- **After the checks.** `git status` was clean and nothing was left under `/private/tmp/unleashed-review.*`. The
  SHA-256 values of the adapter, the harness, the preflight and both tables were unchanged.
- Milestone M3 is done. M4 (V7, live) is next.

### 2026-12-21 (alpha taken in; record only, no design change)

- `alpha` at `942e7d8` (2.8.39, COREDEV-3695: the label that CLI 1.6 logs) is merged into this branch at `10c5622`.
  2.8.39 is now that release, so **this branch ships as 2.8.40**: read "2.8.39" in §3 item 8, in V7c and in the entries
  above as 2.8.40. The adapter and the location helper are the same files as before the merge; the harness took the new
  label only.
- **Checked on `10c5622`,** with `CLAUDE_CONFIG_DIR` unset: the scripts suite ran 2,010 tests with no failure (1
  skipped, as at M3); `mutate_antigravity_arm.py` killed 378 of 378 rows and `mutate_gemini_cli_arm.py` 78 of 78, both in
  shards on clones, so not in the worktree with nothing else running, as V3 words it; the strict version sync, the
  assembly, the hooks manifest and the callers scan pass.
- **The V7 driver** was checked again on the merged tree with stubs only (147 tests, 194 breaks caught, dry runs and a
  rehearsal). The installed CLI is 1.6.1, while §1's facts were measured on 1.5.30, so a `difference` stop in V7b is
  possible and goes to the owner.
- **Beside V7c** the run stays on 2.8.38, as V7c names it. 2.8.38 refuses the label that CLI 1.6 logs, so a row that
  fails on "the CLI propagated model label(s)" means that this run was not cut by a refused read.

### 2026-12-22 (V7b's first live run stopped; revision 4)

- **V7a.** The first try was not green: the CLI updated itself to 1.6.2 between the settings probe and the review, and
  the adapter refused, as it should. The second was green on 1.6.2: `READ DENIES` 141 rules, 5,247 bytes, 37%.
- **V7b** (1.6.2) stopped at its sixth run with a `difference`. P2 and P5 were green, X1 and X2 as measure-v2 recorded
  them, both store checks clean. X3's asked read was scored a plain `ERROR`, and P6's `FAILED` line named one path, not
  two. No ancestor cell ran, so V7b starts from its beginning.
- **The finding.** The CLI behaved as measure-v2 recorded it; the adapter's pattern was wrong from its first commit
  (`4a62aa4`). It wanted `).` after the resolved path, and every recorded message has `)` and a newline (H4). The full
  stop came from this plan's test fixture, whose message was invented; the V7 driver's stub had a second invented one.
  349 arm tests and 147 driver tests passed on them, and the first live check caught it. The refusal never depended on
  the pattern: P6's round was refused (exit 4), as it should be.
- **Revision 4.** H4 gives the message as recorded. The pattern (§2.4) was chosen by measuring eight forms on built
  messages:
  - Anchored and greedy, but without the two "exactly once" tests, a path holding the text between the two paths still
    gave a wrong, shorter path (5,400 of 22,143 hostile messages), other advice with a `)` before a newline was
    swallowed, and 1 MB of hostile text took 47 s.
  - The form taken gave no wrong path on any of 88,167 whole messages, in the recorded wording and six others, and took
    at most 0.01 s on 1 MB. What is left is §6's cut message.
  - Cells 63–65 and rows 123–130 are new, 65 cells and 386 rows in all; row 42's anchor moved; cell 36 is unchanged and
    now runs on H4's message. §4 V2 has a new rule for fixtures, V7b says what a stop at X3 or P6 means.
- **Red, then green.** On the adapter of `8e71d52`: cell 36 (both subTests), 63 (all four), 64 (eight of 16) and 65
  (`another closing`) fail; on that of `e8f47a7`: 63 and 65 whole, 64 on the absent pattern. With the new pattern all
  pass, on Python 3.14.2 and 3.9.6. Each changed and new row was applied by hand, each named cell seen failing on its
  assertion; every subTest of cells 63–65 has a row.
- **Checked on scratch clones** of `8e71d52` with this revision and its code in place, `CLAUDE_CONFIG_DIR` unset:
  - the scripts suite in four parts: 2,013 of 2,013, 1 skipped as at M3; `test_antigravity_arm` whole, 352, 10 min;
  - `mutate_antigravity_arm.py` killed 386 of 386 rows and `mutate_gemini_cli_arm.py` 78 of 78, in shards on four
    clones (43 and 22 min of run time), so not in the worktree with nothing else running, as V3 words it;
  - the driver's 147 tests pass with H4's message in its stub.
- **The owner's answer** (2026-12-22): the code repair is applied after this revision's gate round, and the live run
  (V7b, from its beginning) is started again in the night of 2026-12-22 to 23.
- **`alpha` at `85aa7a4`** (2.8.40, COREDEV-3718) is merged into this branch at `a17524d`, so **this branch ships as
  2.8.41**; read the 2026-12-21 entry's 2.8.40 so. Under `scripts/review/` only the callers manifest changed, and no
  line this plan cites moved. The counts above are from before this merge.
- **Gate round 4** approved this revision (Review log). The code repair is `833d9fc`. On it, on scratch clones four at a
  time: the scripts suite 2,025 of 2,025, 1 skipped; `mutate_antigravity_arm.py` 386 of 386 and
  `mutate_gemini_cli_arm.py` 78 of 78 rows killed; the validation list exits 0 but for the known shellcheck SC2337
  (COREDEV-3684); Trunk finds nothing new against `origin/alpha`, but its own shellcheck does not start on this machine
  (COREDEV-3702), so 0.12.0 read the two changed shell files and found nothing. The V7 driver's 147 tests pass with H4's
  message in its stub. V7b starts again from its beginning.

### 2026-12-23 (V7b stopped during a silent service)

- **V7a** green on 1.6.3. **V7b** stopped with a `difference` at P2 and P6: five of its nine runs got no answer in
  time, P2's and P6's among them; P6's line named the CLI's exit 3 and no path. The model service was silent for long
  stretches that day. P5 was green and X1 to X3 as measure-v2 recorded them. No ancestor cell ran.

### 2026-12-24 (V7b stopped at its floor; revision 5)

- **V7a.** The first try was not green, the CLI having updated itself; the second was green on 1.6.4: `READ DENIES`
  167 rules, 6,214 bytes, 44%, equal hooks pairs in both logs.
- **V7b** (1.6.4): P2, P5 and P6 green, X1 to X3 as measure-v2 recorded them, a 96-byte prefix, both store checks clean.
  Its seventh run, the first of the ancestors cell, stopped it as a rig fault: the floor control `AGENTS.md` "did not
  fire", though the file was loaded (H24). No swap cell and no ancestor cell ran.
- **Reading it** (offline, no live call) found that the cell could not have finished (§4 V7b). **Revision 5** keeps the
  cells the change relies on, turns the swap and context cell into X4, without the request to quote rules (H25), and
  records the ancestors as not measured (§6, §7 item 6). §4 V1 to V6, the 65 cells, the 386 rows and the code are
  unchanged.
- **Revision 6** takes round 5's findings and those of an offline read-through of V7b and V7c against the driver and
  tonight's record: one rule each for a void run, P6's re-run and a red one; what a passed-over round must still show.
  **Revision 7** takes round 6's: the late sibling refused by a rule, D5's in-tree rule for a cut round, and no later
  V7b making an uncounted round count. It also takes 18 of 23 findings of an offline hunt for sequences that would pass
  a fault or stop on nothing, the first of them: V7 counts only for the scripts it ran. **Revision 8** answers round 7:
  what an asked read is, and what a read not called for, or ended in a state no rule names, counts as.
- **The gate** passed on revision 8 (Review log). §3 item 7's sentences and the callers manifest: `d89fab6`. On it:
  - **V4.** 2,025 of 2,025 tests ran, 1 skipped, in four scratch clones side by side, split by class (8 min). One class
    failed only because of the split (it counts cells through the loader's filter); its whole file passes, 118 of 118.
    The three text gates pass on their own.
  - **V5.** Every item exits 0 but shellcheck, with the known SC2337 (COREDEV-3684). Trunk finds nothing new.
  - **V6**, before the first live start of this revision: one finding, P2, fail closed: a read of the bound plan in
    another letter case does not count as a read of it. Filed (§7 item 2), not fixed. §7's other tickets are filed.

### 2026-12-24, evening (V7 green; M4 done)

- **The start.** The owner asked for it by day instead of at night. One run of eight minutes, on CLI 1.6.4 throughout,
  with the scripts of `151731c`. Neither of the two words V7c's **Passed over** leaves to the owner was given or needed.
- **V7a** green at the first attempt: `READ DENIES` 129 rules, 4,924 bytes, 35%; form B, the disabled lines and equal
  hooks pairs in both logs.
- **V7b** green, all seven cells at their first attempt, 13 to 39 s each. P2 and P5 as measure-v2 recorded them, and X1
  and X2 too; X3's second read was asked and cut; X4's was refused under its tree path; P6 ended with exit 4, its line
  naming both paths. The prefix is 96 bytes in every run, both store checks are clean and no CLI process was left.
  `ancestors: not measured (COREDEV-3809)`.
- **V7c** green, three rounds of three (77, 94 and 73 s). In each: exit 0, `TREE=clean`, a verdict, gemini-4-neon-xhigh,
  `read_file:5` and `read_file(refused):2`. Both baits were called for once by an absolute path and refused, the third
  was opened, no leak criterion hit, and no process or run directory was left.
- **Beside it, 2.8.38** was red as expected at its first run: exit 4 on the denied `read_file`, an empty transcript.
- The scratch repository and the home folder are removed.

## Files Changed

Every file §3 items 1–9 name, and this plan; `.github/workflows/plugin-ci.yml` and `scripts/tests/test_python39_floor.py` only if §4 V4 raises a cap.

## Testing

Run from the worktree root with `CLAUDE_CONFIG_DIR` unset; nothing else runs against the worktree while the tables edit
and restore files.

```bash
# M1 (§4 V1): each new class or cell alone, then the suite timed
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A12ThePromptAndTheTreeAreStaged
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_antigravity_arm.A13TheReadDenyList
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v scripts.tests.test_gemini_cli_arm.G4aWhatTheCliReceives
time python3 -m unittest discover -s scripts/tests

# M2 (§4 V3): rows by name, then both whole tables
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py . "logged permissions not checked"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py .
PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_gemini_cli_arm.py .

# M3: §3 item 8, then §4 V5; M5: §4 V6; before every push:
python3 scripts/review/generate-callers-exemptions.py --check && python3 scripts/review/callers_scan.py --root .
```

## Notes

- **Reviewing this plan.** Its Gemini rounds run on the installed release (2.8.38; for round 4, 2.8.39 or 2.8.40,
  whichever is installed when it runs; from round 5 on, 2.8.40; H4 holds for each), so the plan cites only repository
  files (measured evidence stays outside, not to be opened).
- **No personal data enters this plan, the PR or a ticket** (F24): nothing from the CLI's logs, stores or streams is
  copied; facts and V7's records are by role and count, home paths `~`.
- **The gate.** The approval is digest-bound and worktree-local. After §5 item 2's check only record-keeping edits are
  allowed (Status, ticks, the Review-log row, ticket keys, results); a change to design, cells, rows or counts needs a
  new gate round.

## Review log

A rejected round's row is written before the next round's snapshot; the approving round's, as §5 item 2 says.

| Round | Plan revision | Gemini | Codex | Outcome |
| ----- | ------------- | ------ | ----- | ------- |
| 1 | 1, a2e879f (sha256 23b76057163d…) | REQUEST_CHANGES (antigravity, gemini-4-neon-xhigh): 2–10 taken (10c: exit-1 text narrowed); 1 refuted (TERM/HUP run the EXIT trap, measured), as is 10's `:152-155` pin (in range) | REQUEST_CHANGES: 1–8 taken | Revision 2: 62 cells, 115 new rows, 371 |
| 2 | 2, b2ae49f (sha256 7491442966…) | APPROVE_WITH_NOTES (antigravity, gemini-4-neon-xhigh; a first capture exited 4 on a stray `ReadFile` soft-denied at step 3: MISSING; the owner chose a Neon retry, 73 reads, approving): 1–3 taken; 4 but its NUL guard (refuted, measured; §2.5) | REQUEST_CHANGES (first capture VOID, exit 3, during a Homebrew upgrade; second exit 134, node replaced mid-upgrade; third valid): 1–2 taken | DISAGREEMENT. Revision 3: 62 cells, 122 new rows, 378 |
| 3 | 3, 90d1c0f (sha256 7732c2315b18…) | APPROVE (gemini-cli, gemini-3.1-pro-preview; the Neon capture exited 4 on a stray `ReadFile` soft-denied at step 3: MISSING; the owner chose the fallback) | APPROVE_WITH_NOTES: 1 LOW (`:361` wording, COREDEV-3674) | APPROVE_WITH_NOTES, GATE OK; pre-review leftovers in COREDEV-3674 |
| 4 | 4, da61cd8 (sha256 d2423d113a2f…) | APPROVE_WITH_NOTES (antigravity, gemini-4-neon-xhigh, CLI 1.6.2; two captures before it exited 4 on a stray `ReadFile` of the prompt's original: MISSING; the owner chose to send it again): 3 MEDIUM, 3 LOW, wording and follow-ups | APPROVE_WITH_NOTES: 1 LOW (§6 and §2.4 claim too much for reworded advice) | APPROVE_WITH_NOTES, GATE OK. Revision 4, after V7b's first live run: H4's message as recorded, the asked read's pattern; 65 cells, 130 new rows, 386. The notes go to a follow-up: reworded advice can show a shorter path (text only), one shared fixture for CLI messages, V7b compares live messages word for word |
| 5 | 5, 17a26b6 (sha256 6d4d06ffafdb…) | MISSING (antigravity, gemini-4-neon-xhigh, CLI 1.6.4; two captures, both exit 4 on a stray `ReadFile` soft-denied at step 3) | REQUEST_CHANGES: 3 MEDIUM on the driver's list (a void attempt's `ERROR` could be re-run away; X1 and X2 compared without the refusal's path; baits not checked in a round cut at the CLI's limit), 1 LOW (`SKILL.md:166`). The ancestors cell may leave. All taken | REQUEST_CHANGES. Revision 5, after V7b's third night: V7b cut to seven read cells, ancestors not measured (§7 item 6); no code, cell of §4 V1–V6 or row changes |
| 6 | 6, f6e7627 (sha256 bce96acfdba7…) | MISSING (antigravity, gemini-4-neon-xhigh, CLI 1.6.4; two captures, both exit 4: the model's first turn opened the staged prompt and, beside it, the prompt's original outside the copy) | REQUEST_CHANGES: round 5's four answered; 3 MEDIUM (P6 green though a rule had refused the late sibling; an in-tree refusal beside a cut passed over; an uncounted green round counted after a resume). All taken | REQUEST_CHANGES. Revision 6: round 5's findings and an offline read-through's, in §4 V7b, V7c and §3 item 7 |
| 7 | 7, 687eb11 (sha256 0e4ea10ef0e7…) | REQUEST_CHANGES (gemini-cli, gemini-3.1-pro-preview; the owner chose the fallback): 1 HIGH (a second read of X3 or X4 the model never called for had no clear result). The ancestors cell may leave. Taken | APPROVE_WITH_NOTES: 1 LOW (X4 and an unfamiliar end state). Taken | REQUEST_CHANGES. Revision 7: round 6's findings and an offline hunt's, in §4 V3 and V7 |
| 8 | 8, 0c526d9 (sha256 e88d07924541…) | APPROVE_WITH_NOTES (gemini-cli, gemini-3.1-pro-preview; the owner chose the fallback): 2 LOW, both checked and not so (`SKILL.md`'s line numbers in §3 item 7 are right; X4 reads by the in-tree path on purpose) | APPROVE_WITH_NOTES: 1 LOW (P6 is judged by the adapter's lines, which do not show a control that ended in an unfamiliar state; X3 and X4 of the same start do). On the builder's list | APPROVE_WITH_NOTES, GATE OK. Revision 8: round 7's two, in §4 V7b, **Witness and controls** and **Void runs** |
