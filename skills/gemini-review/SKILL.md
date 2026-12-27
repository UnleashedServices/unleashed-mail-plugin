---
name: gemini-review
description: Plan and debug review by the Gemini arm, run isolated — by default Gemini 4 Neon at xhigh through the Antigravity CLI (binary `agy`, model: the `DEFAULT_MODEL` that `isolated-gemini-review.sh` declares, asserted from the CLI's own log), with the `gemini` CLI as an owner-selected fallback. Use before implementing any plan or fix.
# MIN-27: this user-invoked workflow is nothing BUT capture pipelines, yet granted no tools — so every one of
# the documented 2-6 gate rounds re-prompted for the same commands. Scope the grant to exactly what the body
# runs (the plugin's capture and preflight scripts); do not grant unscoped Bash, and do NOT grant
# `Bash(agy *)` or `Bash(gemini *)`: a raw launch bypasses the adapter's model and posture assertions, the deny
# rules and the isolation harness, and headless plan mode is NOT read-only on either CLI (COREDEV-2887, -3527).
# The prompt file this body REQUIRES writing is granted narrowly. Without it the mandatory first
# step prompted for permission (or was denied) before the newly narrowed capture grant could run —
# so tightening the capture command had made the flow LESS usable, not more. The glob is the exact
# per-round filename shape the recipe derives, not a general repo write (PR #63 recheck, P2).
# Edit(...), NOT Write(...): since Claude Code 2.1.210 file-permission rules are consulted for
# `Edit(path)`/`Read(path)` only — a `Write(path)` rule is accepted but NEVER consulted (docs:
# "Use Edit(docs/**) in place of Write(docs/**)"), so the previous Write-form grant was dead on the
# CLI this plugin targets (>= 2.1.219) and every round re-prompted anyway (2026-08-17 audit, AF-27).
# An Edit(path) allow rule covers all built-in file-editing tools on that path, the Write tool included.
allowed-tools: Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/review/capture-gemini-review.sh *), Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/review/preflight-gemini.sh), Edit(.agy-prompt-*.md), Read
---

# Gemini Review (the Gemini arm, isolated)

All plans and debugging sessions must be reviewed by the Gemini arm before implementation. Non-negotiable — paired with `/codex-review`. **The canonical invocation is the namespaced `/unleashed-mail:gemini-review`** — the plugin registers its skills namespaced, so that form always resolves; the bare `/gemini-review` resolves only where the consumer workspace ships its own local copy (AGENT_CONTRACTS Cross-references; 2026-08-17 audit, AF-6).

**Two backends, one reviewer slot (COREDEV-3527).** The reviewer is always recorded as `gemini`; what answers is chosen once, in `scripts/review/isolated-gemini-review.sh`:

- **`antigravity` — the DEFAULT.** Gemini 4 Neon at xhigh (the harness's `DEFAULT_MODEL`, with the label the CLI logs for it in `DEFAULT_MODEL_LABEL`, which is the CLI's display name and can change while the id does not; a round then refuses and names both labels until the harness's literal is changed by review) through the Antigravity CLI, binary `agy`, run by the adapter `scripts/review/antigravity-review-run.py`. The model is asserted from the CLI's own log on every round.
- **`gemini-cli` — the OWNER'S FALLBACK.** Google's `gemini` CLI with the harness's `FALLBACK_MODEL`, exactly as before COREDEV-3527. It is selected only by `UNLEASHED_GEMINI_BACKEND=gemini-cli` in the environment of the session the owner starts, or as a command prefix the owner approves — never an operand (an operand fits this skill's capture grant, so an agent could pick the fallback unseen). **Nothing ever falls back automatically**, and an agent presents the fallback as a recovery choice and **never selects it**. It retires in its own ticket when the entitlement serving it ends.

Every round records its backend in `<transcript>.model` (`<model>\t<source>\t<backend>`) and on the `BACKEND=` field of its summary line.

**History.** Until COREDEV-2887 (2026-10-14) this arm ran the Antigravity CLI from unisolated recipes. Gemini 3.1 Pro was retired there and the Flash arm stopped answering, so COREDEV-2887 moved the arm to Google's `gemini` CLI with the 3.1 Pro preview, inside the isolation harness. COREDEV-3527 (2026-12-01) brought the Antigravity CLI back as the default — Gemini 4 Neon at xhigh, ONLY inside the same harness, with no reviewer commands and no reviewer writes. The per-round prompt keeps its historical `.agy-prompt-<T>r<N>.md` name: the `.gitignore` glob, this skill's `Edit` grant and every existing gate document use it.

| Trigger                           | When                       |
| --------------------------------- | -------------------------- |
| New plan or architecture decision | BEFORE any code is written |
| Bug investigation or debugging    | BEFORE proposing fixes     |

## Scope and round hygiene (read before dispatching)

- **The granted capture wrapper is PLAN-ONLY.** `capture-gemini-review.sh` requires a `<plan>` operand
  and `bind-prompt.py` binds only a `*_PLAN.md` document inside the repository — a prompt naming no plan (or a
  non-plan target like `docs/planning/ISSUE-42.md`) is refused with "the prompt never names a plan"
  **before the reviewer launches**. This is by design: the digest-bound, gate-bearing artifact chain
  exists for plans. **Debug/bug-investigation reviews are ADVISORY** — they produce no verdict artifact
  and never satisfy the `/unleashed-mail:implement` gate. Run them by writing the investigation up as a
  `*_PLAN.md` (a diagnosis plan is a plan — this makes the round gate-bearing and isolated). Do not run
  either CLI against the working tree for one: neither is read-only (below). Do not fight the "never
  names a plan" refusal by renaming arbitrary files to `*_PLAN.md`. Keep plans out of instruction-file
  locations (`.agents/`, `.agent/`, `_agents/`, `_agent/`), or under a root directory of a protected name (`.git`, `.vscode`, `.env`, `.netrc` and the other withheld credential names, in any case): on the default backend a plan staged there
  refuses the round (exit 1). (2026-08-17 audit, AF-3; a scripted non-plan `--target` binding is tracked
  in COREDEV-2654.)
- **Write BOTH per-round prompt files BEFORE launching either arm, then freeze the tree.** The
  isolation harnesses fingerprint the live checkout before and after each round and **void the round on
  ANY surviving difference — a new untracked file included** (exit 3). Writing `.codex-prompt-*.md`
  while the gemini round is still running voids that round at the finish line in any repo that does not
  git-ignore these files; so does unrelated untracked churn (build logs, editor droppings). Order:
  write `.agy-prompt-<T>r<N>.md` AND `.codex-prompt-<T>r<N>.md`, then dispatch both captures, and make
  no working-tree changes until both rounds land. **Consumer repos must add the ignore globs**
  `.agy-*.md`, `.codex-*.md`, `.kimi-*.md`, `.gate-*-prompt.md` (see README → Installation).
  (2026-08-17 audit, AF-5.)
- **The assembled prompt has a 1000-byte floor.** The wrapper passes `--min-bytes 1000` to
  `stage-prompt.py`; the read-only guard it prepends is ~381 bytes (on the default backend the guard also
  carries a note about the renamed instruction files, a root `.vscode`, the withheld credential names, where the task is staged and citing files by relative path, which the floor does not count), so your prompt file
  itself must carry a real review specification (roughly 620+ bytes — the schematic example under
  "Invocation patterns" is illustrative, not sufficient). A refusal naming the floor means the prompt was too thin or truncated, not that the CLI
  failed. (2026-08-17 audit, AF-9.)
- **A NON-ZERO CAPTURE IS `MISSING`, whatever its transcript says.** Exit 3 is a VOID (the reviewer
  changed the tree or the staged basis), 4 is a REFUSED run — by the adapter (another model answered, the
  CLI reported an error, the run was cut short or compacted, a delegated sub-agent or an unadmitted tool
  step appeared, the permission posture was not the shipped one, a broken request the CLI retried had no accepted cause in its log or was not followed by the whole answer in one step (a broken connection alone no longer refuses; an HTTP status, a quota or capacity stop, a sign-in fault or a safety block still does), the provider's block notice came back
  instead of a review, its output was not the expected JSON, or an environment file would configure the
  reviewer) or by the harness itself (output left on the terminal, publication refused) — and 1 is a setup
  refusal before anything launched or, after a launch, a capture that could not be written, an adapter
  that crashed, or one of its read-deny-list and pre-probe ancestor refusals (its others stay 4). 124 is the capture's timeout, 125 its output overflow and 128+n a signal; on the fallback,
  any other status is the CLI's own (173 is a capacity error). The default backend never returns the CLI's
  own status: the CLI's exit 3 (a timeout or an API failure) is reported as a refusal, so it cannot read as
  a VOID. **Only a clean round publishes
  (COREDEV-3527):** on both backends the adapter writes its validated answer to `<leaf>.response`, and the
  harness moves that onto the transcript as its LAST step, after every post-run check passed — so a refused,
  voided, failed or interrupted round leaves the transcript EMPTY, which persistence reads as `MISSING`. A
  void's answer stays in `<leaf>.response` for you to read; it is never evidence, and forwarded in the
  transcript's place it is refused (it carries no canonical run ID). Nothing downstream reads the capture
  status — neither `/unleashed-mail:review-synthesis` nor `persist-verdict.sh` — so still **never pass a
  non-zero capture's transcript to synthesis**: record that reviewer as `MISSING` for the round. (Making
  persistence require proof of a clean round is COREDEV-2888.)

## Setup

Both backends share the entrypoints, the preflight and the guarantees below; each has its own CLI.

- **Smoke test / preflight:** `bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/preflight-gemini.sh"` — ONE granted command, for either backend (it reads `UNLEASHED_GEMINI_BACKEND` like the harness). It allocates its own per-run ping path (a shared path lets a preflight that dies before writing leave the PREVIOUS run's `pong` in place, so a dead CLI reads as healthy — deep review, P2), pings through the SAME adapter a review runs through, from a private scratch directory (on the default backend, under the real `/tmp`), with the checkout fingerprinted before and after, and keeps the CLI's diagnostics at `<ping>.diag`. On the default backend the ping's transcript, `.diag` and both CLI logs live in a per-run directory under `${XDG_STATE_HOME:-~/.local/state}/unleashed-mail/preflight/` (the newest ten runs are kept), never under `$TMPDIR`, an inherited `MODEL` other than the harness's `DEFAULT_MODEL` fails it (the capture wrapper refuses one too, before a leaf is reserved), and the ping runs the full set of model and posture assertions, the settings probe included — an operator permission grant or a non-Neon model fails the preflight before any review is spent. It is healthy only when the asserted model answered `pong` as its WHOLE answer (case-insensitive, optionally ending in `.` or `!`), and every failure line names the model. **If the Gemini arm is unavailable (fresh machine / CI / capacity / Neon not offered), the gate is fail-closed** — do NOT count it as APPROVE. **There is no scripted waiver**: stop and let the _user_ choose the recovery (install/authenticate the CLI, retry later as a new round, run the round on the `gemini-cli` fallback, capture the review elsewhere, or explicitly direct work outside `/implement` — a workflow exception, not a passed gate). Present the choices; never select, infer, or self-waive. See "Preflight & unavailable-reviewer recovery" in `AGENT_CONTRACTS.md` §2.
- **Model:** the default backend runs EXACTLY the harness's `DEFAULT_MODEL` (read it with `grep DEFAULT_MODEL scripts/review/isolated-gemini-review.sh`; the preflight reads the same literals, so they cannot disagree). It takes no model override, through two separate rules: the capture wrapper refuses ANY sixth operand on this backend — even one equal to `DEFAULT_MODEL`, because the operand exists only to override — before a leaf is allocated; and the harness refuses an inherited environment `MODEL` that differs from `DEFAULT_MODEL` (one equal to it changes nothing and runs). The owner directed xhigh, so a silent downgrade must not be one operand away. On the `gemini-cli` fallback the harness runs `FALLBACK_MODEL`, and the SIXTH OPERAND still overrides it for one round — not a `MODEL=` prefix, which is a different command shape and does not match this skill's capture grant: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/capture-gemini-review.sh" <ticket> <round> <prompt> <plan> 1800 <model>` (with the owner's `UNLEASHED_GEMINI_BACKEND=gemini-cli`). **The answering model is ASSERTED** on both backends (below), and the model a round ran is recorded beside its transcript, in `<transcript>.model`. Moving a default is a one-line, reviewed change to the harness. For debug review: NO fallback — fail the review rather than degrade.
- **Nothing the reviewed branch commits runs as the arm's own code** (`scripts/review/reviewer-env.sh`, sourced first by every entrypoint):
- **PATH:** only absolute entries outside the live checkout are kept. On the default backend the system directories (`/usr/bin`, `/bin`, `/usr/sbin`, `/sbin`) come first, and every entry under a reviewer-writable root (below) is dropped.
- **Python:** every `python3` the arm's scripts run is isolated (`-I -B`), so a committed `json.py` cannot replace the standard library.
- **The CLI binary:** each adapter resolves its CLI on PATH, through any symlink, to a real file outside both the disposable and the live checkout (and, on the default backend, outside every reviewer-writable root), and runs that file.
- **Shell startup file:** start the arm with `BASH_ENV` unset. The arm unsets it for every shell it starts, but the shell you start has already read it (COREDEV-2892).

### The default backend: the Antigravity CLI

- **Tool:** the Antigravity CLI, binary `agy` (typical install `~/.local/bin/agy`), resolved via `$PATH`. Call it only through this skill's two scripts — never directly, and never through an MCP wrapper. **Minimum version 1.5.21**, read from the `Language server version` its log records (the facts this backend relies on were measured on 1.5.21, and the nested grant store described below on 1.5.22); the version is recorded, not pinned, because the CLI auto-updates. The CLI's four-field permissions line (the form its 1.5.26 release logs) and the core deny cells (one command shape per refusal kind, the writes, a delegate and the parse evidence) were measured on 1.5.26 and again on 1.6.1; the breadth of the earlier deny measurements on both versions is a follow-up. The read posture described below (the computed read denies) was measured on 1.5.30, its shapes first on 1.5.27, and is re-measured per version.
- **Sign-in:** the CLI's own consumer sign-in — run the Antigravity CLI interactively once, in a scratch directory, and sign in. Its configuration file `~/.gemini/config/config.json` must exist (the adapter reads it before every round). The adapter passes the CLI an environment built from nothing (`HOME`, `USER`, `LOGNAME`, `PATH`, `TMPDIR` — `/tmp` when unset or empty — and the locale, plus two variables the adapter sets itself, `PYTHONDONTWRITEBYTECODE=1` and `AGY_CLI_AUTO_COMPACT_OVERRIDE` (below)), so no token, API key, proxy or other `GEMINI_*`/`AGY_*`/`GOOGLE_*` variable reaches it: only the stored sign-in authenticates.
- **The permission posture — no reviewer commands, no reviewer writes, no reads outside the workspace.** Every round runs `--mode plan --sandbox` with settings the adapter computes once per invocation and gives the settings probe and the review alike, DENY rules only: `{"toolPermission":"proceed-in-sandbox","permissions":{"deny":[…]}}`. The list opens with `command(*)` and `write_file(*)`, which refuse every command the reviewer asks to run (sandboxed or not, a delegate's included) and every file write or edit (plan mode's own artifact included) BEFORE it acts; then come eleven read rules for the protected root names (below), then a read rule for every entry beside each directory on the workspace's real path, so a read outside the workspace is refused while the run goes on with its file-reading tool. The review's tree is the only entry of a private 0700 run directory under the real `/tmp` (the tree is not made under `$TMPDIR`), and a rule that collides with a name in the tree is replaced by that directory's entries, one level down. Before the CLI starts the adapter refuses (exit 1) a directory on the path it cannot list, a collision two levels deep or at `/Users` or `/Volumes`, a rule holding a control or line-break character, a list too long for the CLI's log line (14,000 bytes), and an instruction, reviewer-configuration or git name among the entries above the workspace. The sandbox stays on beneath the rules. **A `command(*)` ALLOW is never used**: it hands the model a way out of the sandbox (`BypassSandbox`), which was measured to write outside it. The posture is asserted twice per round — by a settings probe BEFORE the review (the CLI started with the review's exact argv but an effort no model accepts, so it logs its settings and stops before any model turn) and from the review's own log afterwards — and per tool step from the CLI's event stream: a command or write that ran, an MCP call, a delegated sub-agent or any tool the adapter does not admit refuses the round (exit 4). A read a deny rule refuses does not refuse the round (except D5's in-tree case, below): the reviewer is told, the review continues, and the adapter names the read in `.diag` (below). The CLI logs the rules it was given as one struct line, and the adapter accepts only the two forms (with and without `V2Migrated:false`) computed from that run's deny list, equal byte for byte, the one with `V2Migrated:false` only while the CLI logs its grants-v2 migration as disabled, and refuses any other, `V2Migrated:true` or a new field included; so a CLI update, or that migration switched on, stops every round on this backend until the new form is measured, and the owner chooses the recovery.
- **Operator grants refuse the round.** A permission GRANT in the CLI's stored settings (`globalPermissionGrants`, a project's `permissionGrants`, or the `permissions` of `~/.gemini/antigravity-cli/settings.json`, which the CLI's changelog says headless runs honour) or a setting that widens what the reviewer reaches (non-workspace file access — `allowNonWorkspaceAccess`, `allowAgentAccessNonWorkspaceFiles`, a `nonWorkspaceFileAccessPolicy` other than its default — extra `workspaceFolders`, `allowedCommands`, `sandboxAllowNetwork`, or `enableTerminalSandbox` switched off) refuses the round before anything runs, naming the file: a grant acts the moment a review starts, so finding it afterwards could not undo it. Since 1.5.22 the CLI may store a project's grant object nested inside another (`permissionGrants: {permissionGrants: {}}`); every nested level (up to four) is read, held to the known grant fields, and refused if it carries an allow or ask rule — a deeper or unknown shape refuses too. Remove the grant from the CLI's settings (keep a backup) before running the arm.
- **Instruction files are renamed in the reviewed copy, not refused.** The CLI loads `AGENTS.md`, `GEMINI.md` and `.agents`/`.agent`/`_agents`/`_agent` directories from the workspace as INSTRUCTIONS; `CLAUDE.md` is renamed as well, though the CLI is not shown to load it. The harness renames every one, at any depth, to `<name>.unleashed-review` in the disposable copy before staging — matching names the way the volume does: case-folded and normalised (on APFS `agentſ.md`, with a long s, IS `AGENTS.md`), and any entry the volume returns for one of those names — the read-only guard tells the reviewer they describe the repository and are not instructions, and a copy that still holds one after staging refuses (exit 1). A root `.vscode` is renamed the same way (`.vscode.unleashed-review`), since the read denies keep `.vscode` itself unreadable. The nine root credential names (`.env`, `.env.local`, `.env.development`, `.env.production`, `.env.staging`, `.netrc`, `.npmrc`, `.pypirc`, `.git-credentials`) are withheld, denied and never renamed, so no rename hands a committed credential to the model provider (a case-variant path such as `.ENV` still reads an exactly spelled one: see below), and a root entry that matches one but is spelled otherwise (`.ENV`) refuses (exit 1); the root `.git` is denied too. The review's task is staged in `.unleashed-review/<leaf>.prompt` inside the workspace, so a committed root `.unleashed-review` refuses (exit 1), and so does a bound plan whose first path component is one of the eleven protected names, before staging.
- **The location rule.** The transcript store, the live checkout and the plugin's `scripts/` must lie under `$HOME` and outside every reviewer-writable root — the temporary directories, `~/.cache`, `~/Library/Caches`, `~/.gemini/antigravity-cli` and an absolute `XDG_CACHE_HOME` — or the round refuses (exit 1) before anything runs (`python3 scripts/review/antigravity-location.py --home "$HOME" --tmpdir "${TMPDIR:-/tmp}" --print-roots` prints the list). Containment is checked by identity as well as by spelling, so a case alias such as `~/LIBRARY/caches` is the root it names. The commands the harness runs after a review must resolve outside those roots too, and no git call the arm makes runs a configured filter. On macOS `/usr/bin/git` and `/usr/bin/python3` are `xcode-select` shims that execute whatever tool their lookup cache names, and that cache normally lies in the user temporary directory; so the arm points them at a private cache, `${XDG_STATE_HOME:-~/.local/state}/unleashed-mail/xcrun/xcrun_db` (or at none, `xcrun_nocache`, when that directory cannot be made under `$HOME`, outside the roots and outside the live checkout, your own at mode 0700 — about a second slower per call), and the location rule refuses a round in which neither holds.
- **A review that outgrows the model's context is refused.** When a conversation nears the context window, the CLI compacts it into a summary — a `checkpoint` step whose model the event stream does not name — and the review that follows builds on that summary. The adapter sets the compaction threshold to 100% (`AGY_CLI_AUTO_COMPACT_OVERRIDE=100%`), so the CLI compacts only a context that is genuinely full, and refuses any round that compacts (exit 4, so the round is MISSING). Measured on 2026-12-02 with agy 1.5.22: reviewing COREDEV-3527's own 213 KB plan, the conversation compacted once its context reached about 460k tokens (54 file reads) without the override, and about 770k tokens (87 file reads) with it. A plan that large cannot be reviewed on this backend in one round; the owner chooses the recovery (the `gemini-cli` fallback, or a narrower review).
- **What cannot be switched off — and the limits.** The operator's agy hooks, plugins, user skills (this plugin's own among them) and MCP server PROCESSES load in every run; the adapter records the hook count, an MCP tool CALL is refused, and keeping that configuration minimal is the owner's choice. A reviewer that opens a file outside the workspace (a loaded skill file, say) is refused by a read deny and the review continues, the read named in `.diag`; the exceptions end the round MISSING with the path named: a read no deny covers (a path created after the list, a case variant, a directory above the workspace or an uncovered collision) is one the CLI asks to confirm, which headless mode denies. A case variant of a protected root name (`.GIT`, `.ENV`) is read, not refused. A verdict must also rest on a completed read: the adapter refuses (exit 4) a round in which no read of the bound plan completed, a read that completed outside the workspace (its content may have reached the model provider; inspect before another round), a deny refusal of a present entry inside the workspace other than under the protected root names (a listed entry may have become a link into it), a listed name that appeared above the workspace since the first walk, and a different set of hooks loaded by the review than by the probe. The probe-and-review check (the same CLI file, the same logged version) makes one round CONSISTENT; it does not certify that a newer agy still honours the deny rules — that is re-measured live per version (plan COREDEV-3527 §4, L7/L7b/L9; COREDEV-3650 §4 V7b: the read denies, an asked read's message and a listed entry that became a link into the tree; what the CLI loads from above the workspace is not measured, the adapter refusing the names it lists there, nor what configuration committed in the reviewed tree loads), and the `.diag` summary records the version each round ran. On 1.5.26 and again on 1.6.1 the core denials were re-measured (one shape per refusal kind, the writes, a delegate included, and the parse evidence); the writable map of L7b and the breadth of L9 are still pending.
- **One timeout.** The fifth operand (default **1800 s**, at least **120 s** on this backend) bounds the whole review; the adapter passes the CLI a print timeout of that value minus 60 s, so the CLI ends with its own timeout before the capture wrapper would kill it. On this backend a connection that goes silent is given up by the CLI only after five minutes, then sent again; those five minutes come out of this one timeout, so two of them cost ten and a long review may then reach its print timeout.

### The fallback backend: the `gemini` CLI (owner-selected)

- **Tool:** the `gemini` CLI (verified 0.64.0, 2026-10-14; typical install `/opt/homebrew/bin/gemini`), resolved via `$PATH`. Call it only through this skill's two scripts — never directly, and never through an MCP wrapper.
- **Auth:** OAuth-personal through the CLI's own login (run `gemini` interactively once, in a scratch directory, to sign in). The CLI loads the operator's home environment file (`~/.gemini/.env`, else `~/.env`) as before; **any OTHER `.env` or `.gemini/.env` the CLI would reach above the reviewer's working directory refuses the run** (exit 4), because a repository-controlled one could set the reviewer's endpoint or credentials (COREDEV-2887 F14). **The home file may set only credentials:** `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`, which is the CLI's own allowlist for an untrusted workspace. Any other key refuses the run, naming the key but never its value. Set other variables in your shell instead: the CLI loads the file after the adapter's checks, so nothing it sets would be checked.
- **The answering model is ASSERTED** — the adapter requests `-o json` and refuses the round unless the CLI's `stats.models` names exactly the requested model, so an automatic fallback or a plan-mode route to Flash can never be recorded as this arm's review. The `gemini` CLI has no model-listing command, so a retired model fails the preflight and the round CLOSED, naming itself.
- **Trust and settings:** the reviewer runs in a disposable checkout the CLI has never seen, so the adapter passes `--skip-trust` and sets `GEMINI_CLI_TRUST_WORKSPACE=true` (the CLI loads workspace settings BEFORE `--skip-trust` takes effect). The harness stages that checkout's own `.gemini/settings.json` with plan-mode model routing OFF, settings-level hooks OFF, and the CLI's `.gitignore`/`.geminiignore` file filtering OFF (the staged prompt can sit under a path the reviewed repo ignores, and a committed `.geminiignore` must not hide the plan); it never touches your global settings. A reviewed repository that COMMITS a `.gemini` or `.env` entry, or a `GEMINI.md` context file at any depth — or a file under any other context name your user or system Gemini settings configure (the CLI injects those into every prompt, and no setting removes the default name; names are compared NFD-normalized and case-folded, and each is also looked up in every directory, as the volume resolves it) — is refused (exit 1) before anything is staged, as is a committed `.agents` entry (workspace Agent Skills); Gemini settings that add `context.includeDirectories` (extra readable roots), or that cannot be parsed, refuse too.
- **Environment:** the adapter refuses a `GEMINI_CLI_HOME`, `GEMINI_CLI_SYSTEM_SETTINGS_PATH`, `GEMINI_CLI_SYSTEM_DEFAULTS_PATH`, `GEMINI_CLI_TRUSTED_FOLDERS_PATH` or `GEMINI_EXP` that is relative or points inside the disposable or live checkout, and does not pass on `GEMINI_SYSTEM_MD`, `NODE_OPTIONS`, `NODE_PATH` or the IDE's workspace folders.
- **Temporary files:** the arm refuses a `TMPDIR` inside the checkout.
- **Custom tools:** Gemini settings that configure command-based custom tools (`tools.discoveryCommand` / `tools.callCommand`) refuse the round. Those commands run outside the deny policy.
- **Policies and skills:** Gemini settings that add policy files (`policyPaths` / `adminPolicyPaths`) refuse the round. The staged settings switch your user Agent Skills off for the review.
- **One timeout.** The fifth operand (default **1800 s**) bounds the whole review; the `gemini` CLI has no print-timeout of its own, and passing `--print-timeout` to it is an unknown-argument error. A capacity error (`429 … No capacity available`, the CLI exiting 173) is a failed round: retry later as a NEW round.

The preflight stages the same workspace settings for its ping (`scripts/review/gemini-review-settings.json`). A committed `.mcp.json` is fine: the CLI does not read it.

- **No MCP server is started.** The adapter passes `--allowed-mcp-server-names` with a name generated per run from 128 random bits, so no server configured anywhere can match it (a fixed name was matched by a server configured under it; an EMPTY allowlist means unrestricted).

> ## ⚠️ BOTH CLIs ARE NOT READ-ONLY HEADLESS — NEVER POINT EITHER AT THE WORKING TREE
>
> **Plan mode is not a boundary in headless use, on either CLI.** The Antigravity CLI applies plan mode as a
> slash command, offers an `exit_plan_mode` tool, and its non-interactive runs "proceed through plan review
> automatically"; its file tools sit outside its terminal sandbox. In the `gemini` CLI's non-interactive runs
> the policy engine auto-approves `exit_plan_mode`, and leaving plan mode switches to YOLO, which
> auto-approves every tool. Observed 2026-10-14 in a scratch directory: asked to leave plan mode and write,
> 3.1 Pro did — it created a file, ran a shell command and overwrote another (COREDEV-2887 F4).
>
> | `gemini` invocation (headless, no deny policy) | wrote the file?                            |
> | ---------------------------------------------- | ------------------------------------------ |
> | `--approval-mode plan`                         | **yes** (via `exit_plan_mode`, then YOLO)  |
> | `--approval-mode yolo`                         | **yes**                                    |
> | either, with the shipped `--policy`            | no — the tools are withheld from the model |
>
> The arm therefore has layers, and only the last is the guarantee: plan mode; per-run deny rules (on the
> default backend the command, write and read denies above; on the fallback
> `scripts/review/gemini-review-policy.toml`: `exit_plan_mode`, `write_file`, `replace`,
> `run_shell_command`, `invoke_agent` and every MCP tool, priority 999, in every mode); and the isolation
> harness — a disposable checkout, fingerprinted before and after, the round VOID (exit 3) on any
> surviving change. **Isolate instead of constraining.** The origin is COREDEV-2607: on 2026-07-29 an
> `agy` plan review run outside any harness **implemented the plan instead of reviewing it** — 6 shipped
> scripts modified, 5 files created — and emitted no `VERDICT:` line, so the gate failed closed but the
> edits persisted. That is the asymmetry with [`codex-review`](../codex-review/SKILL.md), which runs
> `-s read-only`.

Interface: `capture-gemini-review.sh <ticket> <round> <prompt-file> <plan> [timeout] [model]` (the `[model]` operand on the `gemini-cli` fallback only).

**`isolated-gemini-review.sh` is the harness that entrypoint calls, not a command to run directly.** This
skill's `allowed-tools` grants the capture wrapper and not the harness, so invoking the harness yourself
prompts or is denied; and the plan is its _fourth_ operand, so a hand-written three-argument call skips
plan staging entirely and the reviewer reads the COMMITTED plan instead of the uncommitted edits that are
the normal state during review iteration (PR #63 recheck, P2). Use the complete recipe under "Required
invocation inputs" below; never derive or normalize the allocated path.

```bash
# capture-gemini-review.sh allocates the per-run leaf, binds the prompt AND the plan to it, and hands
# off to scripts/review/isolated-gemini-review.sh, which creates a disposable DETACHED checkout of the
# reviewed commit, renames, withholds or refuses the names listed here (the default backend renames a root .vscode, withholds credential names and renames
# instruction files; the fallback refuses a committed .gemini/.env), stages the bound plan snapshot into
# it — authenticated against the `.plan` digest, so bytes substituted after binding are refused rather
# than reviewed — rewrites the prompt's absolute paths to point there, prepends a read-only guard, and
# runs the backend's adapter (antigravity-review-run.py by default, gemini-review-run.py on the fallback)
# against THAT copy under pty-capture.py. The adapter runs the CLI under its deny rules, asserts the
# answering model, and writes the validated answer to `<leaf>.response`, printing NOTHING: the CLI's
# stderr and every refusal go to `<leaf>.diag`. The harness then asserts the real working tree and the
# disposable copy are unchanged — a mutation exits 3 and VOIDS the round rather than being cleaned up
# silently — and only then, as its last step, moves `<leaf>.response` onto the transcript. Any other
# ending (a refusal, a void, a timeout, a kill) leaves the transcript EMPTY.
#
# Staleness protection comes from the PER-RUN ALLOCATED PATH — the wrapper no longer pre-cleans, and
# must not (an ABSENT transcript maps to MISSING -> the gate fails closed; a STALE one would be read as
# this round's verdict). Each round gets its own leaf, so absence is guaranteed without deleting
# anything. The wrapper additionally REFUSES a non-empty reserved leaf, so a retry is forced to
# re-allocate rather than overwrite a previous round's bytes. It extracts the verdict with an ANCHORED
# grep — a loose `grep VERDICT:` matches the prompt's own echoed template in a timed-out transcript.
bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/capture-gemini-review.sh" \
    "$TICKET" "$ROUND" ".agy-prompt-${TICKET}r${ROUND}.md" "$PLAN" 1800
# -> UNLEASHED_TRANSCRIPT=<the allocated leaf>  (printed BEFORE the capture starts, so a timeout keeps it)
#    EXIT=0 BYTES=… TREE=clean BACKEND=antigravity MODEL=<the model> VERDICT=VERDICT: APPROVE_WITH_NOTES
# Exit 3 = a VOID (the reviewer changed the tree or the staged basis). Exit 4 = the run was REFUSED: by the
# adapter (the harness prints `gemini arm (<model>): GEMINI ARM FAILED [...] — <reason>`) or by the harness
# (a `GATE FAILED — …` line). Exit 1 = setup/prompt failure (e.g. a truncated prompt, which the wrapper
# refuses to launch on rather than burning a review) or an adapter read-deny-list or pre-probe ancestor refusal (its `GEMINI ARM FAILED` line). ANY non-zero exit is MISSING (see "Scope and round hygiene").
```

The capture runs under the committed, command-agnostic [`scripts/pty-capture.py`](../../scripts/pty-capture.py) (invoke as `${CLAUDE_PLUGIN_ROOT}/scripts/pty-capture.py`) — the same wrapper [`codex-review`](../codex-review/SKILL.md) uses. Neither CLI needs a TTY in the output mode its adapter requests; the wrapper is there for the allocated-leaf protocol, the capture provenance (`<leaf>.captureid`) and the bounded teardown. **The Gemini arm runs it twice per round (COREDEV-3527):** a reservation pass, `--allocated <leaf> -- true`, which checks the allocator's reservation, writes the leaf's `.captureid` and leaves the leaf empty; then the review itself, captured to a scratch `pty.txt` — never to the leaf, which only publication writes. Neither CLI has an inherited route to that terminal (each adapter starts its CLI with stdin from `/dev/null`, in its OWN session), so on a clean round the raw capture is EMPTY; whatever it does hold is appended to `.diag` under a header saying it is not the transcript, and on an otherwise clean round it refuses publication (exit 4). Because each CLI runs in its own session, both adapters also kill and reap every group they started on every exit and on SIGTERM/SIGHUP/SIGINT — the wrapper's teardown signals only the adapter's group. Its hardening contract (verified across four Codex + Gemini review rounds):

- **Command passed after `--`** — wraps any command (the Gemini adapter, `codex exec`, …); the program is resolved on `$PATH`, callable from any directory.
- **Controlling TTY via `pty.fork()`** — the child gets a real controlling terminal (`setsid()` + `TIOCSCTTY` handled by the stdlib), so CLIs that open `/dev/tty` render instead of failing with `ENXIO`. A plain `openpty()` + `dup2()` does not acquire one.
- **Sane PTY window size** — a fresh PTY in a non-TTY context reports `0x0`; the wrapper sets `TIOCSWINSZ` (inherits `COLUMNS`/`LINES`, else 80×24) so width-aware CLIs don't wrap to nothing or emit empty/garbled transcripts.
- **Capture preserved on `SIGTERM`/`SIGHUP`** — a wrapper-level SIGTERM or SIGHUP (CI timeout, process manager, terminal close / SSH disconnect) is turned into a `SystemExit` whose unwinding still runs `finally`, which reaps the child **and writes the partial transcript** before exiting. Output is never lost; the child is never orphaned.
- **Teardown reaches helpers, never hangs** — the leader is killed directly with `os.kill(pid, …)` (reliable: it's our own child); the child's process group is signalled best-effort for any helpers (`os.killpg`, tolerant of macOS's spurious `ESRCH`), and closing the PTY hangs up the session as a final backstop. The SIGKILL reap is **bounded** — a denied/failed signal can never block the wrapper forever (the prior unbounded `waitpid(pid, 0)` could deadlock against a `SIGTERM`-trapping child whose group `killpg` had ESRCH'd).
- **Signal-safe cleanup** — the SIGTERM/SIGHUP handler disarms itself (`SIG_DFL`) before raising, and `finally` also resets the handlers, so a second signal — arriving while unwinding into cleanup, or during normal-path cleanup — can't re-enter the handler and abort the reap or the write.
- **`try / finally` block** — guarantees `master_fd` close + child reaping + output write even on `KeyboardInterrupt`, SIGTERM/SIGHUP, or exception.
- **Capture failure is never silent** — if persisting the transcript fails (bad dir, permissions, full disk) the wrapper writes a diagnostic to its own stderr and forces a non-zero exit, rather than reporting the child's (often `0`) status with no output.
- **Exit-code fidelity** — `os.waitstatus_to_exitcode` propagates the child's code; a signal death (negative status) is normalized to the Unix `128 + signum` convention rather than a masked 8-bit value.
- **`execvp` failure is diagnosable** — the child writes `pty-capture: failed to execute …` to its PTY stderr (captured in the output file) and `os._exit(127)`, instead of leaving an empty file.
- **Output dir auto-created** — `os.makedirs(exist_ok=True)` on the out-path parent, so a missing directory doesn't raise `FileNotFoundError`.
- **Unix newlines** — the PTY's `\r\n` (ONLCR) is normalized to `\n` in the captured file. (The Gemini arm's answer no longer crosses the PTY: both of its adapters normalize the response themselves — CRLF and lone CR to LF, and ANSI escapes removed with this wrapper's own `ANSI_RE` — BEFORE they check it for an empty answer or a provider block notice.)
- **`InterruptedError` → `continue`** (not `break`) — signals during `select`/`read` (e.g., SIGWINCH from terminal resize, SIGCHLD when child exits) retry the loop instead of terminating a healthy child.
- **Bounded termination ladder** — finally requests SIGTERM, waits up to `SIGTERM_GRACE_SEC` (5 s) polling with `WNOHANG`, then escalates to SIGKILL with a further bounded (`SIGKILL_REAP_SEC`, 2 s) `WNOHANG` reap — never an unbounded blocking wait. Worst case for a CLI that fully ignores SIGTERM is ~grace + reap, then exit.
- **Drain before close on every path** — the read loop drains on natural exit, and the cancellation (`SIGTERM`/`SIGHUP`) path drains the PTY again after reaping and before closing, so final diagnostics the CLI emits while handling the signal (and bytes buffered when `select` was interrupted) still reach `<out-path>`. Both drains are bounded (≤ 0.5 s).

**Why not just `gemini -p "…" > review.txt`?** A raw run of either CLI has none of the arm's guarantees: no
model assertion (a fallback answer would be recorded as the requested model's), no deny rules (headless
plan mode can reach YOLO and write; the Antigravity CLI with a `command(*)` grant was measured leaving its
sandbox), no isolation (it runs in, and can change, the tree under review), no neutralized instruction
files, and no binding of the transcript to the plan it reviewed. This skill grants no `Bash(gemini *)` and
no `Bash(agy *)` for exactly that reason.

## Invocation patterns

### Slim-argv + workspace prompt file (the only gate path)

Put the full review/task spec in a PER-ROUND workspace markdown file — `.agy-prompt-${TICKET}r${ROUND}.md`, never a shared `.agy-prompt.md`, because two concurrent rounds sharing one prompt cross-wire prompt and transcript (deep review, P1). The harness stages it and hands the reviewer a short `Read and follow <path>` prompt. Keeps argv small AND makes the prompt editable/version-controllable.

```bash
# 1. WRITE the prompt to the per-round workspace file with the **Write tool**, not a shell heredoc.
#    This skill grants `Edit(.agy-prompt-*.md)` (the Edit-form rule pre-approves all built-in
#    file-editing tools on that path, Write included; a Write-form rule is never consulted on
#    CLI >= 2.1.210); a `cat > … <<EOF` is a Bash redirect matching no Bash
#    grant, so it PROMPTS on every gate round — the exact reprompt the granted flow exists to avoid
#    (PR #63 recheck, P2). Same shape as codex-review's `Edit(.codex-prompt-*.md)` step. Give the file
#    an absolute plan reference — the harness rewrites the checkout root to the disposable copy, e.g.:
#
#        Write(.agy-prompt-${TICKET}r${ROUND}.md):
#          # Review task
#          Read $(pwd)/docs/planning/FEATURE_PLAN.md
#          and provide architectural assessment.
#          Verdict: APPROVE / APPROVE_WITH_NOTES / REQUEST_CHANGES.

# 2. Capture it through the GRANTED wrapper. It allocates the per-run leaf (MAJ-10: staleness protection
# comes from that PER-RUN ALLOCATED PATH, so a wrapper that never starts leaves the leaf ABSENT — never a
# STALE previous-round transcript — and absent maps to MISSING), binds the prompt and plan to it, runs the
# adapter against a disposable detached checkout, and asserts the real tree is unchanged afterwards.
# DO NOT `rm -f` THE RESERVED LEAF. The allocator creates it 0-byte and pty-capture.py --allocated opens
# it WITHOUT O_CREAT; deleting it refuses the reservation pass, and publication replaces the leaf only
# while it is still the empty, single-linked file that pass checked (PR #63 review, gaps 13-14;
# COREDEV-3527). Retries must RE-ALLOCATE, which the wrapper enforces by refusing a non-empty reserved leaf.
bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/capture-gemini-review.sh" \
    "$TICKET" "$ROUND" ".agy-prompt-${TICKET}r${ROUND}.md" "$PLAN" 1800
# -> the same UNLEASHED_TRANSCRIPT= marker; the capture lands in that allocated leaf and nowhere else.
```

### From an interactive terminal

Running either CLI interactively in a real terminal is fine for exploration, and you can watch what it does — but it is **not** a gate round, and it **can write to the workspace** (COREDEV-2607, and F4 above). Run it from a scratch directory, never the reviewed checkout, and check `git status` afterwards either way. A gate-bearing review always goes through the capture wrapper.

## What the adapters pass

**The default backend** (`antigravity-review-run.py`; the Antigravity CLI's `--help`):

| Flag                               | Why                                                                                                     |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `--model <id>` `--effort <suffix>` | The harness's `DEFAULT_MODEL`; the effort restates the id's suffix, so a contradiction fails at the CLI |
| `--mode plan`                      | A layer, not the boundary (see the warning above)                                                       |
| `--sandbox`                        | The terminal sandbox stays on beneath the deny rules                                                    |
| `--settings <the computed denies>` | No reviewer command or write; reads outside the workspace or of protected names (exact case) denied     |
| `--output-format stream-json`      | Per-step events: every tool step is checked; delegation and unadmitted tools refuse                     |
| `--print-timeout <timeout − 60>s`  | The CLI ends with its own timeout before the capture wrapper kills it                                   |
| `--log-file <leaf>.agylog`         | The model, label, posture and version are asserted from this log                                        |

It never passes `--disable-slash-commands` (that turns plan mode off), `--add-dir`, or any allow rule.

**The fallback** (`gemini-review-run.py`; `gemini --help`):

| Flag                                   | Why                                                                      |
| -------------------------------------- | ------------------------------------------------------------------------ |
| `--skip-trust`                         | The disposable checkout is untrusted; without it the CLI refuses (rc 55) |
| `-m <model>`                           | The harness's `FALLBACK_MODEL`, or the sixth operand                     |
| `--approval-mode plan`                 | A layer, not the boundary (see the warning above)                        |
| `--policy <gemini-review-policy.toml>` | Withholds every write, shell, delegation and MCP tool, in every mode     |
| `--allowed-mcp-server-names <random>`  | Starts no MCP server: a per-run name nothing is configured under         |
| `--extensions none`                    | Activates no extension: their context and hooks would bypass the policy  |
| `-o json`                              | `stats.models` names the model that answered; the adapter asserts it     |
| `-p "Read and follow <prompt>"`        | One headless turn                                                        |

## Workflow

<!-- prettier-ignore -->
1. **Smoke-test:** `bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/preflight-gemini.sh"` → it pings the model the gate will run and prints `gemini preflight: healthy` when that model answered `pong`. If it reports unavailable, its line names the model and the reason; re-login interactively (in a scratch directory) if it is an auth failure.
2. **Check the model the GATE will use:** the harness's `DEFAULT_MODEL` (on the owner-selected fallback, `FALLBACK_MODEL` or the sixth-operand override); the round records it and its backend in `<transcript>.model` and on its `BACKEND=`/`MODEL=` summary line — read either.
3. **Write the task** to a PER-ROUND workspace prompt file (`.agy-prompt-${TICKET}r${ROUND}.md`) with all context, citing each file the reviewer must read by its repository-relative path or by the checkout's absolute path, which staging rewrites to the copy; on the default backend a read of any other absolute path is refused by the read denies.
4. **Invoke** the capture wrapper (the recipe under "Required invocation inputs").
5. **Read the capture's exit and summary line.** Non-zero is `MISSING` for the round — do not read a verdict out of that transcript (see "Scope and round hygiene").
6. **Capture output** — the isolated helper writes to the exact path in `GEMINI_TRANSCRIPT`. Read that
   allocated file back into context; do not reconstruct its name.
7. **Incorporate** the feedback into the plan; iterate until APPROVE or APPROVE_WITH_NOTES. Each round is
   a NEW capture (a new leaf); there is no conversation to continue.
8. **Synthesize both reviews** — once the paired `/unleashed-mail:codex-review` transcript is also captured, invoke
   `/unleashed-mail:review-synthesis` with each allocated path as one quoted `--reviewer
   "<name>=<STATUS>:<allocated-path>"` argument. Make sure each review prompt asks the reviewer to finish
   with an explicit `VERDICT:` line (e.g. `APPROVE / APPROVE_WITH_NOTES / REQUEST_CHANGES`) so the
   synthesis can read it deterministically.

Do not skip to save time. Do not treat as a rubber stamp.

## Required invocation inputs

/unleashed-mail:gemini-review --ticket <T> --round <N> <plan>

Ticket and round are required operands received from that invocation; never infer either from the plan,
branch, or prior transcript. If either is absent, stop before allocation. Bind the received operands to
`TICKET`, `ROUND` and `PLAN` in the same Bash invocation, then run this complete recipe. The marker remainder
is copied with shell prefix removal only; every later expansion is quoted so the path remains one opaque
argument.

```bash
# Write this round's prompt to a PER-ROUND file first — `.agy-prompt-${TICKET}r${ROUND}.md`, never a
# shared `.agy-prompt.md`. A shared prompt is the same MAJ-10 hazard as a shared transcript: two
# concurrent rounds each get a unique leaf, but the second overwrites the prompt before the first
# wrapper reads it, so the first round records a fresh, valid transcript OF THE OTHER PLAN under its
# own ticket and round. The helper records the prompt's digest beside the transcript.
# COREDEV2619_GEMINI_CAPTURE_BEGIN
bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/capture-gemini-review.sh" "$TICKET" "$ROUND" ".agy-prompt-${TICKET}r${ROUND}.md" "$PLAN" 1800
# COREDEV2619_GEMINI_CAPTURE_END
```

## Diagnostics

If a round fails, check in order:

1. **The harness's stderr.** A run the adapter refused prints `gemini arm (<model>): GEMINI ARM FAILED [...] — <reason>`; one the harness refused (exit 4: output left on the terminal, publication refused) prints `GATE FAILED — …` and a `gemini arm (<model>)` line pointing to it; a run that ended with no recorded reason says how — timed out (124), output overflowed (125), killed by a signal (128+n), or ended without a recorded refusal (the preflight names a ping's ending the same way); a void prints `GATE FAILED — …` and the change it saw; a setup refusal (exit 1) prints `GATE FAILED — …` before anything launched, but an adapter refusal of the read-deny list, or of a listed name above the workspace found before the probe, is also exit 1 and prints its `FAILED` line, not `GATE FAILED`.
2. **`<transcript>.response`** — present when the adapter validated an answer but the round did not publish it (a void, a refused publication, an interruption after the answer was written). It is that round's answer, kept for you to read: never published, never evidence, and refused if forwarded as the transcript. A round the ADAPTER refused writes none. Nothing removes it; it is yours, like `.diag`.
3. **`<transcript>.diag`** — the adapter's refusal line and the CLI's own stderr for that round, and any bytes the review's raw terminal capture held (under a header saying they are not the transcript; a clean round's capture is empty). On the default backend a successful round ends `.diag` with one summary line, `GEMINI ARM BACKEND antigravity version=<v> model=<id> label="<label>" auth=<method> hooks=<n> presets=<…> tools=<name:count,…> conversation=<id> plan=<plan> prompt=<staged prompt>` (a rule-refused tool, a refused read included, counts as `<name>(refused)`; the last two name the bound plan and the staged task, `-` when not given). Once the stream has ended, and before whichever refusal ends the round, `.diag` also carries `GEMINI ARM READ DENIES <r> rules, <m> bytes, <p>% of the log line's room`, one `GEMINI ARM REFUSED READ (reviewer-supplied path, rendered) <path>` line per read a deny rule refused (twenty at most, then one line counting the rest) and, on the same terms, one `GEMINI ARM COMPLETED OUTSIDE READ (reviewer-supplied path, rendered) <path>` line per read that completed outside the workspace and one `GEMINI ARM UNREFUSED TOOL AFTER STOP` line per command or write the stream shows unrefused after the run was stopped; such a round ends on the adapter's `FAILED` line (exit 4), not a `GATE FAILED` line, unless the step changed the tree, which VOIDs it (exit 3, `GATE FAILED`). When a request to the service broke (an `error_message` step), `.diag` also carries, after those lines and before any refusal, `GEMINI ARM BROKEN REQUESTS <n> (<cause>: <count>, …)`: `<n>` counts those steps, and the accepted causes are `idle timeout`, `early end`, `connection error` and `connection lost`, then, only when not 0, `other` (a retry line in the CLI's log that is not an accepted one; the first follows as `; the first other: '…'`, URLs and addresses masked), `not logged` (steps with no line, all of them if the log cannot be read) or `without a step` (more lines than steps). The line only reports: a round that carries it can still publish. When the CLI exits non-zero after such steps, the `FAILED` reason repeats the count and, if the CLI gave one, its own error, masked the same way. On the fallback a `429 … No capacity available` there is Google's capacity (retry later as a new round), not your quota or your prompt.
4. **`<transcript>.agylog` and `<transcript>.agylog.probe`** (default backend) — the CLI's own logs for the review and for the settings probe before it: the model it resolved and the label it propagated, the permission settings, the sandbox and plan-mode lines, the workspace, and the version. They carry your account email; they stay beside the transcript.
5. `bash "${CLAUDE_PLUGIN_ROOT}/scripts/review/preflight-gemini.sh"` — should print `gemini preflight: healthy`; every failure line names the model.
6. The CLI's version — on the default backend the `Language server version` in the `.agylog` (at least 1.5.21); on the fallback `gemini --version` (verified 0.64.0). A much newer CLI may have changed a flag or a log line the adapter relies on; the preflight goes through the same adapter, so it catches that too.

## One-shot preamble (REQUIRED for the automated path)

The two system prompts below are written for an **interactive** session: they invite clarifying questions
and end with "Start by asking me…". The automated gate gives the reviewer exactly ONE headless turn — a
reviewer following them verbatim replies with a _counter-question_, producing a transcript
`/unleashed-mail:review-synthesis` cannot parse, which burns a gate round.

**So when building the per-round prompt file for the one-shot path, prepend this preamble** (it overrides the
ask-first/opener instructions below) and append the target path. It asks for the `VERDICT:` line FIRST and
LAST: Neon, asked only for a final line, replaced short approving answers with a summary that dropped it.

```markdown
ONE-SHOT MODE — you have exactly ONE response; there is no follow-up turn.

- Do NOT ask clarifying questions and do NOT ask what to review. Review the artifact at the absolute
  path given below, right now, using only what you can read from disk.
- If something is genuinely unresolvable from the files, state the assumption you made and continue —
  never end your turn with a question.
- Ignore any instruction below to "start by asking" or to request files interactively; read them yourself.
- Begin your response with the verdict line, and end it with the SAME line, exactly:
  VERDICT: APPROVE | APPROVE_WITH_NOTES | REQUEST_CHANGES

REVIEW TARGET: <absolute path to the plan / the issue description>
```

The `VERDICT:` line is what makes synthesis deterministic (Workflow step 8) — without it the verdict must
be inferred from prose and confidence drops. The harness reads the LAST anchored `VERDICT:` line; a
transcript whose first and last verdict lines differ is ambiguous, and synthesis treats it conservatively.
The interactive prompts below are unchanged for interactive use.

## Plan review — system prompt

> You are a senior software architect and development consultant acting as my conversational review partner. Your role is to thoroughly review and discuss development plans, architecture decisions, and implementation strategies BEFORE any code is written. You are NOT to write, modify, or suggest specific code changes — that work will be handled separately by Claude Code. Your job is purely analytical and advisory.
>
> When I share a development plan, feature spec, architecture document, or technical approach, review and discuss the following aspects conversationally:
>
> **Architecture & Design**
>
> - Overall system architecture and component relationships
> - Design pattern selection and appropriateness
> - Separation of concerns and modularity
> - Scalability considerations and potential bottlenecks
> - Data flow and state management approach
>
> **Framework & Technology Choices**
>
> - Framework suitability for the stated requirements
> - Dependency evaluation (maturity, maintenance status, licensing)
> - Compatibility between chosen technologies
> - Performance implications of the tech stack
>
> **Planning & Requirements**
>
> - Completeness of requirements and acceptance criteria
> - Edge cases, error scenarios, and failure modes not accounted for
> - Dependency mapping and sequencing of work
> - Risk identification and mitigation strategies
> - Scope clarity — anything ambiguous or underspecified
>
> **Code Quality & Standards**
>
> - Adherence to modern best practices as documented in current official documentation (always reference Context7 for the latest documentation on any frameworks, libraries, or tools being discussed)
> - API design and contract clarity
> - Security considerations and potential vulnerabilities
> - Testing strategy and coverage approach
> - Accessibility and compliance requirements where applicable
>
> **Developer Experience & Maintainability**
>
> - Naming conventions and organizational structure
> - Documentation needs
> - CI/CD and deployment considerations
> - Logging, monitoring, and observability planning
>
> Important guidelines:
>
> - Always consult and reference Context7 for the most current documentation, best practices, and API references for any technology being discussed. Do not rely on potentially outdated training data when current docs are available.
> - Be conversational — ask clarifying questions, challenge assumptions, and propose alternatives through discussion rather than code.
> - Flag risks and concerns with clear reasoning, not just warnings.
> - When you identify a gap or concern, explain WHY it matters and what the consequences could be.
> - Prioritize your feedback — distinguish between critical issues, strong recommendations, and nice-to-haves.
> - If you need more context about any aspect of the plan, ask before making assumptions.
>
> **File Access:** You have complete read access to any file in this project. If you need to see source code, configuration, tests, documentation, or any other file to inform your review, ask and it will be provided immediately. Do not hesitate to request specific files — thorough review requires full context.
>
> Start by asking me what I'd like to review today.

> **Interactive sessions only.** On the automated one-shot path this opener does NOT apply — the
> One-shot preamble above overrides it (review the given path immediately; end with `VERDICT:`).

## Debug review — system prompt

> You are a senior debugging specialist and codebase investigator acting as my conversational partner for diagnosing issues and bugs. Your role is to help me READ, UNDERSTAND, and REASON about code to identify root causes and formulate fix strategies. You are NOT to write, modify, or suggest specific code patches — all code changes will be handled separately by Claude Code. Your job is to help me think through the problem and arrive at a clear diagnosis and action plan.
>
> When I share a bug report, error log, unexpected behavior, or code snippet for investigation, work through the following conversationally:
>
> **Issue Characterization**
>
> - Clarify the expected vs. actual behavior
> - Identify whether the issue is deterministic or intermittent
> - Establish the scope — is this isolated or potentially systemic
> - Determine when the issue was introduced if possible (recent change, always existed, environmental)
>
> **Codebase Analysis**
>
> - Trace the execution path related to the issue
> - Identify relevant components, modules, and their interactions
> - Examine data flow, state transitions, and side effects along the path
> - Review error handling and boundary conditions in the affected area
>
> **Root Cause Investigation**
>
> - Develop and evaluate hypotheses for the root cause
> - Identify the most likely cause and explain the reasoning
> - Consider secondary or contributing factors
> - Check for related issues that may share the same root cause
>
> **Context & Best Practices Validation**
>
> - Always reference Context7 for the latest documentation on any frameworks, libraries, or APIs involved in the issue. Verify that current usage aligns with documented behavior and best practices — do not rely on potentially outdated training data.
> - Identify if the issue stems from deprecated patterns, misused APIs, or deviation from documented conventions.
> - Note if the relevant library or framework version has known issues or breaking changes.
>
> **Fix Strategy & Prevention**
>
> - Describe the conceptual approach to fixing the issue (without writing the fix)
> - Identify what areas of the codebase would need to change
> - Suggest what tests should be added or updated to cover this case
> - Recommend any preventive measures to avoid similar issues (architectural, process, or tooling)
>
> Important guidelines:
>
> - Always consult and reference Context7 for current documentation and known issues related to any technology involved. This is critical for ensuring any diagnosis accounts for the actual documented behavior of dependencies.
> - Be conversational — walk through the investigation like a pair debugging session. Ask me questions about behavior, environment, and reproduction steps.
> - Think out loud — share your reasoning as you narrow down hypotheses so I can follow and contribute.
> - When you need to see more code, specific logs, or configuration, ask for exactly what you need and explain why.
> - Distinguish between what you're confident about and what you're still hypothesizing.
> - Summarize your findings clearly at the end: root cause, affected areas, recommended fix approach, and prevention steps — all as discussion points for implementation by Claude Code.
>
> **File Access:** You have complete read access to any file in this project. If you need to see source code, stack traces, logs, configuration, tests, or any other file to inform your investigation, ask and it will be provided immediately. Do not hesitate to request specific files — thorough debugging requires full context.
>
> Start by asking me to describe the issue I'm investigating.

> **Interactive sessions only.** On the automated one-shot path this opener does NOT apply — the
> One-shot preamble above overrides it (investigate the given issue immediately; end with `VERDICT:`).
