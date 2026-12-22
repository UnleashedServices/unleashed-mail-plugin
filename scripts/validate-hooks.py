#!/usr/bin/env python3
"""validate-hooks.py — COREDEV-2338.

Static integrity check for `hooks/hooks.json`: every hook the plugin declares must
actually be able to FIRE. `validate-plugin-assembly.py` only JSON-loads the manifest, and
`scripts/test-hooks.sh` hardcodes the script paths it exercises — so neither catches a
renamed/missing hook script, an invalid event name (a hook that silently NEVER fires), or
a typo'd tool matcher (a PreToolUse/PostToolUse hook that matches nothing). This does.

Checks:
  * top-level `hooks` is an object;
  * every event key is a real, CC-supported event (KNOWN_EVENTS) — else it never fires;
  * every tool matcher (PreToolUse/PostToolUse/PostToolUseFailure) is a known tool name
    or a valid regex — catches `Bsh`, `Write|Edti`, etc.;
  * every hook entry is `type: command` with a non-empty command and (if present) a
    positive numeric timeout;
  * every command references an existing, non-empty `scripts/<file>`;
  * `bash -n` parses every referenced shell script (tied to the manifest, not the broad
    shellcheck glob).

stdlib ONLY (python3 is already a hard dep via the review-synthesizer MCP).

Usage:
  python3 scripts/validate-hooks.py [--root .] [--strict]
    default   warn  — print problems, exit 0  (pre-commit)
    --strict        — print problems, exit 1  (CI)
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

# Supported Claude Code hook events — the COMPLETE documented set (35). Source:
# https://code.claude.com/docs/en/hooks.md and https://code.claude.com/docs/en/plugins-reference.md
# § "Hooks" (re-verified against the docs 2026-10-03, Claude Code 2.1.289; COREDEV-2873 added
# DirectoryAdded, PreModelSwitch and PostModelSwitch). Re-verified against the 2.1.294 binary's
# hook-event array, 2026-10-08 (COREDEV-2875): the 33 events were unchanged. For the 2.1.354 pin
# (COREDEV-3718, 2026-12-21) the check was made against the hooks page, not the binary, which is compiled:
# Interrupt and PreSkillShellCommand are new, and that CLI's `claude plugin validate` knows all 35.
# An event NOT in this set will silently never fire. If CI fails here on an event you intend to use,
# confirm it against the docs above and add it in the SAME PR.
KNOWN_EVENTS = {
    "SessionStart",
    "SessionEnd",
    "Setup",
    "UserPromptSubmit",
    "UserPromptExpansion",
    "PreToolUse",
    "PostToolUse",
    "PostToolUseFailure",
    "PostToolBatch",
    "PreSkillShellCommand",
    "PermissionRequest",
    "PermissionDenied",
    "Notification",
    "MessageDisplay",
    "SubagentStart",
    "SubagentStop",
    "TaskCreated",
    "TaskCompleted",
    "TeammateIdle",
    "Stop",
    "StopFailure",
    "Interrupt",
    "InstructionsLoaded",
    "ConfigChange",
    "CwdChanged",
    "DirectoryAdded",
    "FileChanged",
    "WorktreeCreate",
    "WorktreeRemove",
    "PreCompact",
    "PostCompact",
    "PreModelSwitch",
    "PostModelSwitch",
    "Elicitation",
    "ElicitationResult",
}

# Events whose `matcher` selects a TOOL by name (per the hooks-reference matcher table) — a
# typo'd tool name = a dead hook. The permission events filter on tool name too.
TOOL_MATCHER_EVENTS = {
    "PreToolUse",
    "PostToolUse",
    "PostToolUseFailure",
    "PermissionRequest",
    "PermissionDenied",
    "PreSkillShellCommand",
}

# Known Claude Code tool names, used to WARN (never hard-fail) on a likely-typo'd tool matcher.
# Claude Code does not publish a canonical/enumerable built-in tool list, and the set is
# environment- and plugin-dependent (MCP tools, OS-specific tools like PowerShell, plugin-
# contributed tools), so an unrecognized tool token is a non-blocking warning — a real typo and
# a valid-but-unlisted tool are indistinguishable here. The subagent dispatcher is `Agent`, not
# `Task` (AGENT_CONTRACTS.md §9). MCP tools (`mcp__server__tool`) are allowed through implicitly.
# Stale/invalid tool names to HARD-reject, mirroring validate-plugin-assembly.py's STALE_TOOLS.
# Merely dropping a name from KNOWN_TOOLS is NOT enough: an unrecognised token only lands in
# `warnings` unless difflib finds a close match, and "MultiEdit" scores ~0.62 against "Edit" —
# under the 0.7 cutoff. So the two validators disagreed: assembly hard-rejected `MultiEdit` while a
# hooks matcher reintroducing it validated clean (2026-08-17 audit remediation, AF-16 sweep).
STALE_TOOLS = {"Task", "MultiEdit"}
# Mirrors validate-plugin-assembly.py exactly, and for the same two reasons (codex, PR #69):
# the membership test is CASE-INSENSITIVE, because `multiedit` sailed past a case-sensitive set
# here while assembly rejected it; and the reason is PER TOOL, because one shared message is FALSE
# for the other name — this file used to tell you `Task` should be `Edit`, when the sub-agent
# dispatcher is `Agent`. Keyed lowercase to match the folded check.
_STALE_TOOL_REASONS = {
    "task": "the sub-agent dispatcher is `Agent`, not `Task` (AGENT_CONTRACTS §9)",
    "multiedit": "`MultiEdit` was removed from Claude Code; use `Edit` (COREDEV-2583 §4.5)",
}
_STALE_TOOLS_LOWER = {t.lower() for t in STALE_TOOLS}

KNOWN_TOOLS = {
    # Kept in step with validate-plugin-assembly.py's KNOWN_TOOLS — it had drifted 13 entries
    # ahead, so a hook matcher naming a REAL current tool was reported as unrecognised while the
    # assembly validator accepted the same name (codex, PR #69 round 2).
    "Agent",
    "Artifact",
    "AskUserQuestion",
    "Bash",
    "BashOutput",
    "EnterWorktree",
    "ExitWorktree",
    "Glob",
    "Grep",
    "KillShell",
    "PowerShell",
    "Read",
    "Edit",
    "ScheduleWakeup",
    "SendMessage",
    "SlashCommand",
    "TaskOutput",
    "TaskStop",
    "ToolSearch",
    "Workflow",
    "Write",
    "NotebookEdit",
    "WebFetch",
    "WebSearch",
    "TodoWrite",
    "Skill",
    "Monitor",
    "EnterPlanMode",
    "ExitPlanMode",
    "CronCreate",
    "CronList",
    "CronDelete",
}

# Per the hooks reference "Matcher value" table: a matcher of ONLY [A-Za-z0-9_ ,|] is an exact
# string or a `|`/`,`-separated list of exact strings (optional surrounding whitespace); a value
# containing ANY other character is a JavaScript regex. This is where tool-name typos are caught.
EXACT_MATCHER = re.compile(r"^[A-Za-z0-9_ ,|]+$")
# Captures the scripts/<path> a hook command runs — allows subdirs (e.g. scripts/lib/x.sh).
SCRIPT_REF = re.compile(r"scripts/([A-Za-z0-9._/-]+)")
# Shell interpreters whose script targets are shell scripts (drives `bash -n` selection).
SHELL_INTERPRETERS = {"sh", "bash", "zsh", "dash", "ksh"}


def _is_shell_script(path: Path) -> bool:
    """True if `path` is a shell script (by extension or shebang interpreter). `bash -n` runs
    only on real shell scripts so a `python3 scripts/x.py` hook command's target can't
    false-positive. The shebang is PARSED (not substring-scanned), so a path/arg merely
    CONTAINING 'sh'/'bash' (e.g. `#!/usr/bin/shared/python`, a comment mentioning bash) is
    correctly excluded."""
    if path.suffix in (".sh", ".bash"):
        return True
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            first = handle.readline(1024)  # bounded: a shebang lives in the first line
    except OSError:
        return False
    if not first.startswith("#!"):
        return False
    parts = first[2:].split()
    if not parts:
        return False
    # Resolve the interpreter: `#!/usr/bin/env [-S] <interp> …` -> <interp>;
    # `#!/bin/bash …` -> basename of the first token.
    if parts[0].rsplit("/", 1)[-1] == "env":
        parts = parts[1:]
        while parts and parts[0].startswith("-"):  # skip env opts like `-S`
            parts = parts[1:]
        interp = (
            parts[0].rsplit("/", 1)[-1] if parts else ""
        )  # basename even an absolute env arg
    else:
        interp = parts[0].rsplit("/", 1)[-1]
    interp = re.sub(r"[0-9.\-]+$", "", interp)  # strip version suffix: bash3.2 -> bash
    return interp in SHELL_INTERPRETERS


def _is_default_ignorable(ch: str) -> bool:
    """True for codepoints that render as nothing — the class that makes a matcher silently dead.

    Enumerated by RANGE rather than by name: the Unicode Default_Ignorable_Code_Point property is
    not exposed by `unicodedata`, and a name-based list is outrun by the next codepoint.
    """
    o = ord(ch)
    return (
        o in (0x00AD, 0x034F, 0x061C, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFFA0)
        or 0x180B <= o <= 0x180F
        or 0x200B <= o <= 0x200F
        or 0x202A <= o <= 0x202E
        or 0x2060 <= o <= 0x206F
        or 0xFE00 <= o <= 0xFE0F
        or o == 0xFEFF
        or 0xFFF0 <= o <= 0xFFF8
        or 0x1BCA0 <= o <= 0x1BCA3
        or 0x1D173 <= o <= 0x1D17A
        or 0xE0000 <= o <= 0xE0FFF
    )


def validate_matcher(
    event: str, matcher: str, where: str, problems: list[str], warnings: list[str]
) -> None:
    """Validate a hook matcher against the documented grammar (hooks reference "Matcher value"
    table): "" / "*" = match-all; a value of only [A-Za-z0-9_ ,|] is an exact string or a
    `|`/`,`-separated list of exact strings (optional surrounding whitespace); anything else is
    a JavaScript regex."""
    if matcher in ("", "*"):
        return
    # CONTROL BYTES AND EXOTIC WHITESPACE ARE REFUSED BEFORE CLASSIFICATION (codex, PR #69 r2).
    # `\tTask\t`, `Task\u00a0` and `MultiEdit\u00a0` validated CLEAN — neither problem nor warning —
    # because the padding breaks EXACT_MATCHER's `[A-Za-z0-9_ ,|]` grammar, so each was classified
    # as a JavaScript REGEX and skipped the tool-name checks entirely. As a regex it then matched
    # nothing at runtime (verified in node: false for Task, MultiEdit and Edit alike), so a padded
    # stale name was a silently dead hook. A plain ASCII space is LEGAL here — the grammar allows
    # it around list items — so only control characters and non-space whitespace are refused.
    # `str.isspace()` is not the right predicate on its own: ZERO-WIDTH and default-ignorable
    # format characters are not "space", so U+200B, U+FEFF, U+2060 and U+180E sailed through and
    # reclassified a stale name as a regex that matches nothing (codex, PR #69 round 3, verified in
    # node: matches_bare=false for all four). Unicode category Cf (format) and Cc (control) cover
    # the class; U+180E is Cf in current Unicode but was Zs historically, so category lookup is the
    # instrument rather than an enumerated blocklist that the next codepoint outruns.
    _bad = [
        c
        for c in matcher
        if ord(c) < 32
        or ord(c) == 127
        or unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs")
        # DEFAULT-IGNORABLE IS CHECKED REGARDLESS OF CATEGORY. Gating it on `Mn` was itself a
        # bypass: U+2065 and U+FFF0 are `Cn`, U+3164 HANGUL FILLER is `Lo`, and all three are
        # default-ignorable and matched nothing (codex, PR #69 round 6). The property is what
        # makes a matcher silently dead; the category is incidental to it. Ordinary marks are
        # still fine — and the example must actually CONTAIN one: `café.*` spelled with the
        # precomposed U+00E9 is all letters (Ll) and demonstrates nothing. The decomposed
        # `cafe\u0301.*` carries U+0301 COMBINING ACUTE (Mn) and is the case that matters.
        or _is_default_ignorable(c) or (c.isspace() and c != " ")
    ]
    if _bad:
        problems.append(
            f"{where}: matcher {matcher!r} contains {_bad[0]!r} — a control character or non-space "
            f"whitespace. It fails the exact-matcher grammar, is treated as a regex, and matches no "
            f"tool; remove it (a plain space is fine)"
        )
        return
    # NFKC-EQUIVALENT SPELLINGS ARE REFUSED. Full-width `Ｅｄｉｔ` and `ＭｕｌｔｉＥｄｉｔ` are LETTERS, so
    # the category guard above does not touch them — they fail the ASCII exact-matcher grammar,
    # become regexes, skip the known/stale checks, and match nothing at runtime (codex, PR #69
    # round 4, verified in node: false for the bare name). The test is normalisation: if a matcher
    # is not already canonical AND its NFKC form would be accepted by the exact grammar, it is a
    # homoglyph of a tool name rather than a deliberate regex.
    _nfkc = unicodedata.normalize("NFKC", matcher)
    if _nfkc != matcher and EXACT_MATCHER.match(_nfkc):
        problems.append(
            f"{where}: matcher {matcher!r} is a non-canonical spelling of {_nfkc!r} — it fails the "
            f"exact-matcher grammar, is treated as a regex, and matches no tool; write it in ASCII"
        )
        return
    if EXACT_MATCHER.match(matcher):
        # Exact string or exact-string list. Tool-name check, ONLY where matchers select a tool
        # (PreToolUse/PostToolUse/PostToolUseFailure/PermissionRequest/Denied). CC tool names
        # aren't canonically enumerable, so we can't simply reject every unknown token. Instead:
        # a token that is a NEAR-MATCH of a known tool is almost certainly a typo (`Bsh`→`Bash`)
        # → hard FAIL; a token FAR from every known tool is probably a valid/new/unlisted tool
        # (`PowerShell`, a plugin tool) → non-blocking WARNING. Split on `|`/`,` (optional
        # whitespace); MCP names (mcp__server__tool) pass implicitly.
        if event not in TOOL_MATCHER_EVENTS:
            return
        for raw in re.split(r"[|,]", matcher):
            token = raw.strip()
            if token.lower() in _STALE_TOOLS_LOWER:
                problems.append(
                    f"{where}: matcher token {token!r} is a stale/invalid tool name — "
                    f"{_STALE_TOOL_REASONS[token.lower()]}"
                )
                continue
            if not token or token in KNOWN_TOOLS:
                continue
            if token.startswith("mcp__"):
                # A full exact MCP tool name is `mcp__server__tool`; a server-only `mcp__server`
                # is an exact string that matches NO tool — to match a whole server you need the
                # regex `mcp__server__.*` (regex-form, handled above), not a bare exact prefix.
                if not re.fullmatch(r"mcp__.+__.+", token):
                    problems.append(
                        f"{where}: matcher token {token!r} is a server-only MCP prefix and matches "
                        f"no tool — use an exact 'mcp__server__tool', or the regex 'mcp__server__.*' "
                        f"to match a whole server"
                    )
                continue
            near = difflib.get_close_matches(token, KNOWN_TOOLS, n=1, cutoff=0.7)
            if near:
                problems.append(
                    f"{where}: matcher token {token!r} is not a known tool (did you mean "
                    f"{near[0]!r}?) — it will match nothing; if {token!r} is a real new tool, "
                    f"add it to KNOWN_TOOLS"
                )
            else:
                warnings.append(
                    f"{where}: matcher token {token!r} is not a recognized tool — if a typo the "
                    f"hook will match nothing; if a valid/new tool, add it to KNOWN_TOOLS"
                )
        return
    # Otherwise it is a JavaScript regex (NOT Python `re`). Validate with node when available —
    # Python's engine would both reject valid JS (e.g. `(?<n>…)`) and accept Python-only syntax
    # (`(?P<n>…)`). The matcher is passed via env (no argv-index ambiguity; safe for a leading
    # `-`). Without node we cannot faithfully check a JS regex, so we accept it (documented).
    node = shutil.which("node")
    if not node:
        return
    try:
        res = subprocess.run(
            [node, "-e", "new RegExp(process.env.HOOK_MATCHER)"],
            capture_output=True,
            text=True,
            env={**os.environ, "HOOK_MATCHER": matcher},
        )
    except OSError:
        return
    if res.returncode != 0:
        problems.append(f"{where}: matcher {matcher!r} is not a valid JavaScript regex")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Validate hooks/hooks.json manifest integrity."
    )
    ap.add_argument(
        "--root", default=None, help="plugin repo root (default: parent of scripts/)"
    )
    ap.add_argument(
        "--strict", action="store_true", help="exit non-zero on any problem (CI)"
    )
    ap.add_argument(
        "--require-manifest",
        action="store_true",
        help="treat a missing hooks/hooks.json as a problem (CI for a plugin that ships hooks)",
    )
    args = ap.parse_args()

    root = (
        Path(args.root).resolve()
        if args.root
        else Path(__file__).resolve().parent.parent
    )
    manifest = root / "hooks" / "hooks.json"
    problems: list[str] = []
    warnings: list[str] = []

    # A plugin need not ship hooks — absence is valid by default. Under --require-manifest
    # (CI for a plugin known to ship hooks) a missing manifest is a problem: deleting it
    # would silently disable every declared hook event while the path-hardcoded harness
    # could still pass.
    if not manifest.is_file():
        if args.require_manifest:
            print("hooks: 1 problem(s):")
            print(
                "  ❌ hooks/hooks.json is MISSING — --require-manifest set; all declared hook "
                "events would be disabled."
            )
            if args.strict:
                print("— failing (strict).")
                return 1
            print("— warn mode (not blocking; pass --strict to enforce).")
            return 0
        print("✅ OK — no hooks/hooks.json (plugin ships no hooks)")
        return 0

    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"hooks: hooks/hooks.json — invalid JSON ({exc})")
        return 1 if args.strict else 0

    hooks = data.get("hooks") if isinstance(data, dict) else None
    if not isinstance(hooks, dict):
        problems.append(
            "hooks/hooks.json: top-level `hooks` object missing or not an object"
        )
        hooks = {}

    events = 0
    invocations = 0
    referenced: set[Path] = set()
    shell_targets: set[Path] = (
        set()
    )  # scripts invoked via a shell — always bash -n'd (L294)

    for event, entries in hooks.items():
        events += 1
        where_ev = f"hooks.{event}"
        if event not in KNOWN_EVENTS:
            problems.append(
                f"{where_ev}: unknown hook event {event!r} — it will NEVER fire. If this is a "
                f"newly-supported Claude Code event, verify against the docs URL in this script "
                f"and add it to KNOWN_EVENTS."
            )
        if not isinstance(entries, list):
            problems.append(f"{where_ev}: value must be a list of hook entries")
            continue
        for idx, entry in enumerate(entries):
            where = f"{where_ev}[{idx}]"
            if not isinstance(entry, dict):
                problems.append(f"{where}: entry must be an object")
                continue
            # MIN-20: a misspelled `matcher` key (e.g. `matchers`) is a silent trap — `entry.get("matcher")`
            # then defaults to match-ALL, so the hook fires on EVERY tool call. Flag any key outside
            # {matcher, hooks}; a near-match of `matcher` is almost certainly that typo (hard problem).
            for key in entry:
                if key in ("matcher", "hooks"):
                    continue
                if difflib.get_close_matches(key, ["matcher"], n=1, cutoff=0.6):
                    problems.append(
                        f"{where}: unknown entry key {key!r} — did you mean 'matcher'? A hook "
                        f"entry with no `matcher` silently matches ALL tools."
                    )
                else:
                    warnings.append(
                        f"{where}: unknown entry key {key!r} (expected 'matcher' or 'hooks')"
                    )
            matcher = entry.get("matcher", "")
            if not isinstance(matcher, str):
                problems.append(f"{where}: `matcher` must be a string")
            else:
                validate_matcher(event, matcher, where, problems, warnings)
            hlist = entry.get("hooks")
            if not isinstance(hlist, list) or not hlist:
                problems.append(f"{where}: `hooks` must be a non-empty list")
                continue
            for hidx, hook in enumerate(hlist):
                whereh = f"{where}.hooks[{hidx}]"
                if not isinstance(hook, dict):
                    problems.append(f"{whereh}: must be an object")
                    continue
                # MIN-20: an unknown hook key (typo'd `timeout`/`command`) is silently ignored
                for key in hook:
                    if key not in ("type", "command", "args", "timeout"):
                        warnings.append(
                            f"{whereh}: unknown hook key {key!r} "
                            f"(expected type/command/args/timeout)"
                        )
                invocations += 1
                if hook.get("type") != "command":
                    problems.append(
                        f"{whereh}: unsupported hook type {hook.get('type')!r} (expected 'command')"
                    )
                timeout = hook.get("timeout")
                if "timeout" in hook and not (
                    isinstance(timeout, (int, float))
                    and not isinstance(timeout, bool)
                    and timeout > 0
                ):
                    problems.append(f"{whereh}: `timeout` must be a positive number")
                cmd = hook.get("command", "")
                if not isinstance(cmd, str) or not cmd.strip():
                    problems.append(f"{whereh}: `command` missing/empty")
                    continue
                # Scan the command AND any exec-form `args` (command:"bash",
                # args:["${CLAUDE_PLUGIN_ROOT}/scripts/x.sh"]) — in exec form the script path
                # lives in args, so command alone has no scripts/<file>.
                hook_args = hook.get("args")
                if "args" in hook and not (
                    isinstance(hook_args, list)
                    and all(isinstance(a, str) for a in hook_args)
                ):
                    problems.append(
                        f"{whereh}: `args`, when present, must be a list of strings"
                    )
                scan = cmd
                if isinstance(hook_args, list):
                    scan = (
                        cmd + " " + " ".join(a for a in hook_args if isinstance(a, str))
                    )
                matches = list(SCRIPT_REF.finditer(scan))
                if not matches:
                    problems.append(
                        f"{whereh}: command/args reference no scripts/<file> ({cmd!r})"
                    )
                    continue
                scripts_dir = str((root / "scripts").resolve())
                # A simple (non-compound) shell invocation makes its targets shell scripts even
                # without a .sh extension/shebang → they must be bash -n'd (codex L294). For a
                # compound command (&&/||/;/|) fall back to per-file detection so a `python3` arm
                # isn't bash -n'd.
                first_tok = cmd.strip().split()[0] if cmd.strip() else ""
                force_shell = first_tok.rsplit("/", 1)[
                    -1
                ] in SHELL_INTERPRETERS and not re.search(r"[;&|]", scan)
                # A command may run more than one script (e.g. `… && …`) — validate each.
                for m in matches:
                    rel = m.group(1)
                    spath = root / "scripts" / rel
                    # Containment: the ref must resolve to a real file UNDER scripts/, not escape
                    # it via `..`/absolute (codex L84 — `scripts/../README.md` would otherwise pass).
                    if not (str(spath.resolve()) + os.sep).startswith(
                        scripts_dir + os.sep
                    ):
                        problems.append(
                            f"{whereh}: script ref scripts/{rel} escapes the scripts/ directory"
                        )
                        continue
                    if not spath.is_file():
                        problems.append(
                            f"{whereh}: references missing script scripts/{rel}"
                        )
                    elif spath.stat().st_size == 0:
                        problems.append(
                            f"{whereh}: references empty script scripts/{rel}"
                        )
                    else:
                        referenced.add(spath)
                        if force_shell:
                            shell_targets.add(spath)

    # `bash -n` every referenced SHELL script (parse check tied to the manifest). Non-shell
    # targets (e.g. a `python3 scripts/x.py` hook command) are skipped — bash -n would
    # false-positive on them.
    bash = shutil.which("bash")
    parsed = 0
    if bash:
        for spath in sorted(referenced):
            rel = spath.relative_to(root)
            if not (_is_shell_script(spath) or spath in shell_targets):
                continue
            try:
                res = subprocess.run(
                    [bash, "-n", str(spath)], capture_output=True, text=True
                )
            except OSError as exc:
                problems.append(f"{rel}: could not run bash -n ({exc})")
                continue
            parsed += 1
            if res.returncode != 0:
                problems.append(f"{rel}: bash -n failed ({res.stderr.strip()})")
    else:
        print("  (note: bash not found — skipped `bash -n` parse checks)")

    summary = (
        f"{events} events, {invocations} invocations, "
        f"{len(referenced)} scripts, {parsed} parse-checked"
    )

    for warning in warnings:
        print(f"  ⚠️  {warning}")

    if not problems:
        suffix = f" — {len(warnings)} warning(s)" if warnings else ""
        print(f"✅ OK — hooks manifest ({summary}){suffix}")
        return 0

    print(f"hooks: {len(problems)} problem(s) [{summary}]:")
    for problem in problems:
        print(f"  ❌ {problem}")
    if args.strict:
        print("— failing (strict).")
        return 1
    print("— warn mode (not blocking; pass --strict to enforce).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
