#!/usr/bin/env python3
"""Run one Gemini-arm review through the Antigravity CLI and hold ONLY the reviewer's text (COREDEV-3527).

This is the antigravity backend's reviewer COMMAND: `isolated-gemini-review.sh` (and `preflight-gemini.sh`) run it
under `pty-capture.py`, whose capture becomes the transcript. As with the gemini-cli adapter
(`gemini-review-run.py`), the validated, normalized response is written to `--response` and NOTHING to stdout: the
harness publishes that file onto the transcript only after every post-run check has passed (plan §2.3, round 12).
Every fact cited as F<n> is in `docs/planning/COREDEV-3527_AGY_NEON_ARM_PLAN.md` §1.

1. NOTHING REACHES THE PTY. The diagnostics file is created FIRST, through one exclusive, no-follow descriptor, and
   made this process's stderr before the CLI starts; the CLI's stderr is drained into it, and the CLI runs in its own
   session with no controlling terminal (F33). A refused, voided or interrupted run therefore leaves the transcript
   EMPTY, which every layer downstream treats as MISSING.
2. THE MODEL IS CLOSED AND ASSERTED FROM THE CLI'S OWN LOG. The CLI's JSON names no model (F2). Its `--log-file`
   does: every `Resolving model <id>` line must name the requested id and every `Propagating selected model override
   to backend: label="<label>"` line the table's label (F6-F9), with no `Failed to resolve model flag` (F8). The
   `Model resolved via default` line that opens EVERY run, correct ones included, is provider routing and is NOT a
   refusal (F5). Only lines carrying a glog header count, so text quoted inside another line cannot pose as one.
3. THE PERMISSION POSTURE IS FIXED AND ASSERTED. `--sandbox --mode plan` with `toolPermission: proceed-in-sandbox`
   and NO allow rules (plan §2.5): a `command(*)` grant lets the model run commands OUTSIDE the sandbox (F13). The deny
   list is computed per invocation (COREDEV-3650 §2.2): every command, every write, the protected root names, and a
   read rule for every sibling along the workspace's real path, so a read outside the workspace is refused, not asked.
   The log and the stream must both show that posture, and an operator's global or project permission grant, which
   widens every run (F16), refuses the round.
4. A RUN THE CLI CUT SHORT IS NOT A REVIEW. Headless mode ends a run that needed a denied permission with rc 0,
   status SUCCESS and an EMPTY response (F12); `denied_actions`, any `error`, any `finished_reason`, a non-SUCCESS
   status or an empty response refuses. The CLI's own exit status is named, never returned: its 3 (a timeout or an
   API failure, F4) would read as the harness's VOID. A verdict also rests on a completed read of the bound plan,
   and a completed read outside the workspace, a rule refusing a present tree entry, a name appearing above the
   workspace, or a hooks file changing between the probe and the review refuses (COREDEV-3650 §2.5).
5. A DELEGATE IS NOT NEON. A sub-agent's model is asserted nowhere (F3), so the first sub-agent step kills the CLI
   and refuses the run.
6. NOTHING THE CLI OR ITS COMMANDS SEE COMES FROM THE CALLER'S ENVIRONMENT BUT AN ALLOWLIST (F15, F20), and the CLI
   that runs is a real file outside every reviewed tree, however PATH and symlinks reach it.

Usage: antigravity-review-run.py --model M --diagnostics PATH --agy-log PATH --response PATH --print-timeout SECONDS
                                 [--reviewed-root DIR ...] [--plan REL] [--staged-prompt REL] -- <prompt text>
       Run it as `python3 -I -B`: the working directory is the reviewed checkout.
Exit:  0 a confirmed review was written to `--response` · 1 a read-deny-list or ancestor refusal before the probe
       (§2.2 item 4) · 4 anything else, including the adapter's other refusals before the CLI starts
       (§2.2 is COREDEV-3650's; every refusal's reason is ONE line in the diagnostics file)
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import importlib.util
import json
import os
import re
import select
import signal
import subprocess  # nosec B404 — the reviewer CLI is run with a fixed argv list, never a shell
import sys
import threading
import time
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from collections.abc import Callable

# NO MODEL LITERAL LIVES HERE (plan §2.1): the harness declares the model and the label the CLI logs for it, and
# passes both. The effort is the id's own suffix, restated so a contradiction fails inside the CLI (F10).
_EFFORT_SUFFIX = re.compile(r"-(low|medium|high|xhigh|max)\Z")
# The settings probe (plan §2.2 item 7): the review's own model with an EFFORT OUTSIDE THE CLI'S ENUM. The CLI rejects
# it while selecting the model — after it has logged its posture, before any turn (F25) — and no model, custom ones
# included, can make an out-of-enum effort valid (round 2, codex Q1: an unknown model id could be a custom model).
_PROBE_EFFORT = "unleashed-mail-settings-probe"
_PROBE_PROMPT = "Settings probe: this run is expected to stop before any model turn. Reply with nothing."
# The version every fact in the plan was measured on (plan §2.6). Older builds are refused; newer ones run, and a
# changed log format fails closed because each assertion below requires its line to be present.
_MIN_VERSION = (1, 5, 21)
# The permission posture (plan §2.5; COREDEV-3650 §2.2 item 3): no allow rules, and a deny list computed once per
# invocation (`_read_denies`, `_settings`), given identically to the probe and the review. It OPENS with these two
# rules (COREDEV-3650 H16's `deny` head): every command, sandboxed or not (F29), and every file write or edit, plan
# mode's own artifact included (F31). The sandbox lets a command write `~/.cache` and `~/Library/Caches`, where other
# tools keep executables they run unsandboxed (F28), and agy's file tools are not in that sandbox at all; a
# rule-denied call returns a tool error and the run goes on, for a delegate too (F30, F31).
_FIXED_DENIES: Final[tuple[str, ...]] = ("command(*)", "write_file(*)")
# THE ELEVEN PROTECTED ROOT NAMES (COREDEV-3650 H5, §2.3; H16's `PROTECTED`), next in every list, in H5's order, as
# RELATIVE read denies (H6: a relative rule resolves against the workspace root). A read of one at the root, or under
# `.git` or `.vscode`, asks and is cut, present or missing; under its deny rule it is refused and the run goes on.
# Protection and the rules are case-sensitive (H5, H6): a case variant is §6's.
_PROTECTED_READS: Final[tuple[str, ...]] = (
    "read_file(.git)",
    "read_file(.vscode)",
    "read_file(.env)",
    "read_file(.env.local)",
    "read_file(.env.development)",
    "read_file(.env.production)",
    "read_file(.env.staging)",
    "read_file(.netrc)",
    "read_file(.npmrc)",
    "read_file(.pypirc)",
    "read_file(.git-credentials)",
)
# THE LOGGED FORM'S BUDGET (COREDEV-3650 H13, H16; §2.2 item 4): the CLI's log cuts each line at 15,000 bytes, and the
# prefix before the logged permissions form (96 bytes in every measured log) and the tail after it (35) leave that form
# 14,868 bytes; less an 868-byte margin for a longer prefix, form B of the computed list (`_permissions_logged`) must
# fit this many UTF-8 bytes, or the round refuses before the probe. A line cut anyway fails closed at the posture check.
_LOGGED_FORM_LIMIT = 14_000
_PERMISSION_MODE = "proceed-in-sandbox"
# What a rule-denied call's error IS (F29-F31), matched WHOLE: agy's permission checker writes this exact sentence,
# quoting the reviewer's command or path inside it, so a substring test could be met by a command whose own text holds
# the phrase and whose failure repeats it (final check). Per tool, the permission kinds its refusal may name: a
# command is checked as `command`, or `unsandboxed` when it asks to leave the sandbox; an edit is checked as
# `write_file`; a read as `read_file` (COREDEV-3650 §2.4, H4). `error.type` must be `TOOL_ERROR` as well. Only the
# parenthesised path is resolved (`resolved`): the quoted one was the resolved path on 1.5.27 and is the model's own
# spelling on 1.5.30 (H4, P2).
_DENY_PATTERN = re.compile(
    r'\Apermission check failed for (?P<kind>command|unsandboxed|write_file|read_file) ".*": Permission denied for '
    r"(?P=kind)\((?P<resolved>.*)\)\. Matches user-configured deny rule\.\Z",
    re.DOTALL,
)
# A READ THE CLI ASKED TO CONFIRM (COREDEV-3650 §2.4, H4): headless mode denies it and, through `denied_actions`, cuts
# the run. The resolved path is read only from the message as recorded (CLI 1.5.26, 1.5.27, 1.5.30, 1.6.2): the opening,
# the quoted path, this phrase, the resolved path, `)`, a newline, the CLI's advice. A path may hold any of these, so the
# text between the two paths and the text that closes the second must each occur ONCE; else none is read, not a guess,
# and the refusal names `Path` alone.
_ASKED_READ_PHRASE = "user denied permission for read_file("
_ASKED_READ = re.compile(
    r'\Apermission check failed for read_file "(?!(?:.*": user denied permission for read_file\(){2})'
    r'(?!(?:.*\)\nDo not attempt to circumvent){2}).*": user denied permission for read_file\('
    r"(?P<resolved>.*)\)\nDo not attempt to circumvent",
    re.DOTALL,
)
# At most this many refused reads are named, one line each; one more line counts the rest (§2.4).
_REFUSED_READ_LINES = 20
# THE ELEVEN PROTECTED ROOT NAMES themselves (COREDEV-3650 §2.5, In-tree): a rule's refusal of a read under one of them
# is the rule working, never a sign of a listed entry swapped for a link into the tree.
_PROTECTED_NAMES = frozenset(rule[len("read_file(") : -1] for rule in _PROTECTED_READS)
# THE HOOKS LINES (COREDEV-3650 §2.5, Hooks; H18), keyed as a family with `keyed()`'s discipline: every log line whose
# message begins with the word `loaded` and holds the words `named hooks from` must be WHOLLY the measured shape.
_HOOKS_FAMILY = re.compile(r"\Aloaded\b.*\bnamed hooks from\b", re.DOTALL)
_HOOKS_SHAPE = re.compile(r"loaded (\d+) named hooks from (\d+) hooks\.json file\(s\)")
_WHITESPACE_RUN = re.compile(r"(\s+)")
_DENY_KINDS = {
    "run_command": ("command", "unsandboxed"),
    "write_file": ("write_file",),
    "edit_file": ("write_file",),
}
# The event kinds every measured stream carries (F31); any other kind refuses, since step rules could not see it.
_EVENT_KINDS = frozenset({"init", "result", "step_update"})
# The provider's block notice, as measured (a SUCCESS run whose whole response is this notice).
_BLOCK_NOTICE = "This request was blocked by Gemini's filters."

# Bounds on what the CLI may print (stream-json, one event per line). A review's stream is a few megabytes of tool
# output; these only stop a runaway.
_LINE_CAP = 16 * 1024 * 1024
_STREAM_CAP = 256 * 1024 * 1024
_STDERR_CAP = 16 * 1024 * 1024
_LOG_CAP = 64 * 1024 * 1024

# The ONLY variables the CLI is given (plan §2.2 item 4). Its commands inherit its environment (F15), so anything
# else — a token, an API key, a proxy — would be one `printenv` away from the transcript.
_ENV_ALLOWED = (
    "HOME",
    "USER",
    "LOGNAME",
    "PATH",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
)

# A glog line: severity, MMDD, time, thread, `file.go:line] message`. Continuation lines (a hook's multi-line stderr)
# and text quoted inside a message do not start with this header.
_GLOG = re.compile(
    r"\A[IWEF]\d{4} \d\d:\d\d:\d\d\.\d+ +\d+ [\w.-]+\.go:\d+\] (?P<message>.*)\Z"
)

_REQUESTED = ""
# Tools that hand work to another agent or a workflow (the init event lists `invoke_subagent`, `define_subagent`,
# `manage_subagents`, `browser_subagent` and `run_workflow`): none of their models is asserted (advisory Neon review).
_DELEGATION = re.compile(r"subagent|workflow|swarm|orchestrat", re.IGNORECASE)
# THE STEP RULES (plan §2.2 item 6, revision 8). They OBSERVE; the guarantee that no reviewer code runs and nothing is
# written is the pre-execution denials F12 and F29-F31. Fail closed on SHAPE: the steps that carry no tool name in
# every measured stream are exactly these three types; any other type must be a `tool` step with an allowlisted name
# (taken from `tool_name`, else `tool_info.name`), or it refuses — a type or a tool agy adds later included. An
# `error_message` step is judged apart, by its own measured shape (`_BROKEN_STEP_KEYS`).
_NAMELESS_STEPS = frozenset({"user_input", "agent_response", "system_message"})
# A BROKEN REQUEST (COREDEV-3806 §2.1, R1): the CLI marks one with an `error_message` step, `DONE`, of these keys only,
# in an event of these keys only, so a text or a code put beside either is seen.
_BROKEN_STEP_KEYS = frozenset(
    {"conversation_id", "step_index", "state", "step_type", "duration_seconds"}
)
_BROKEN_EVENT_KEYS = frozenset({"event", "step_update"})
# THE ACCEPTED CAUSES (COREDEV-3806 §2.2), in the report's order. Each is matched WHOLE, and no part takes free text:
# the client's own words for a connection that was not made, went silent or broke, never the service's. `_ADDRESS` is
# address-shaped, not a valid address; a digit is one of ten (`\d` would take every script's).
_DURATION = r"(?:[0-9]+h)?(?:[0-9]+m)?[0-9]+(?:\.[0-9]+)?(?:ns|µs|ms|s)"
_ADDRESS = (
    r"(?:(?:[0-9]{1,3}(?:\.[0-9]{1,3}){3}|\[[0-9A-Fa-f:.]+(?:%[^\s\]>]+)?\]):[0-9]+)"
)
_PAIR = rf"(?:(?:{_ADDRESS}->)?{_ADDRESS})"
_SYSTEM = (
    r"(?:broken pipe|can't assign requested address|connection refused|connection reset by peer|host is down|"
    r"network dropped connection on reset|network is down|network is unreachable|no route to host|"
    r"operation timed out|socket is not connected|software caused connection abort)"
)
_NET = rf"(?:(?:(?:connect|read|write): )?{_SYSTEM}|i/o timeout)"
_LOOKUP = (
    rf"(?:lookup \S+(?: on {_ADDRESS})?: (?:no such host|i/o timeout|"
    rf"(?:dial|read|write) udp {_PAIR}: {_NET}))"
)
_CAUSES: Final[tuple[tuple[str, str], ...]] = (
    (
        "idle timeout",
        rf"stream idle timeout \({_DURATION}\): context deadline exceeded",
    ),
    ("early end", r"unexpected EOF"),
    (
        "connection error",
        rf"(?:proxyconnect tcp: )?(?:dial|read|write) tcp(?: {_PAIR})?: (?:{_NET}|{_LOOKUP})",
    ),
    (
        "connection lost",
        (
            r"http2: (?:client connection lost|client connection force closed via ClientConn\.Close|"
            r"timeout awaiting response headers)"
        ),
    ),
)
_REASONS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = tuple(
    (
        cause,
        re.compile(
            r'(?:request failed|stream reading error): (?:Post "https://[^"\\\s]+": )?'
            rf"(?:{pattern})"
        ),
    )
    for cause, pattern in _CAUSES
)
_RUN_PREFIX = "Run: "
_RUN_LINE = re.compile(
    rf"Run: attempt [1-9][0-9]* failed \((?P<reason>.*)\), retrying in {_DURATION}"
)
# WHAT THE CLI DID BY ITSELF (§2.2, condition 4), by how its log line begins: an answer it continued INSIDE one step
# (R14), or a model it changed after the start (R9). The stream shows neither.
_CLI_CHANGES: Final[tuple[tuple[str, str], ...]] = (
    (
        "Resuming stream generation from continuation checkpoint",
        "continued an answer inside one step",
    ),
    (
        "Retrying continuation stream dial",
        "continued an answer inside one step",
    ),
    ("Static model ", "changed the model after the start"),
    ("Inherited model ", "changed the model after the start"),
)
# What a shown text never prints (§2.2): a URL, up to a double quote or whitespace; then each IPv6 address, bracketed
# or bare, with its zone and port, and each IPv4 address with its port. The lengths are bounded (an IPv6 address has at
# most 45 characters, and a bracketed one's zone ends at the next bracket), so a long text costs no more than its length.
_SHOWN_URL = re.compile(r'https?://[^\s"]*')
_SHOWN_ADDRESS = re.compile(
    r"(?:\[(?=[0-9A-Fa-f.]*:)[0-9A-Fa-f:.]{2,45}(?:%[^\s\[\]]*)?\]"
    r"|(?<![\w.])(?=[0-9A-Fa-f:.]{0,39}::|(?:[0-9A-Fa-f]{1,4}:){7})[0-9A-Fa-f:]+(?:\.\d+)*(?:%[\w.-]+)?"
    r"|(?<!\d)(?<!\d\.)\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?"
)
# At most this many header-less lines are joined to a message that a line break cut (§2.2; `_joined`).
_JOINED_LINES = 20
# NO COMPACTION (COREDEV-3527 live cell L2, agy 1.5.22). agy compacts a long conversation into a `checkpoint` summary
# once it passes a server-chosen threshold (the binary's checkpointer configs: 50 000 tokens, a summary by the SAME
# model in some variants and by a separate `checkpoint_model` in others); this plan's own review crossed it after 54
# reads. The `checkpoint` step names no model, so a review continued from that summary is not shown to be Neon's — the
# same reason a delegate refuses. The threshold is pinned to the model's whole context window (the CLI's documented
# `AGY_CLI_AUTO_COMPACT_OVERRIDE`, 1.5.15) so a review never compacts while it fits, and a `checkpoint` step that
# still occurs refuses the round (below).
_COMPACT_OVERRIDE = ("AGY_CLI_AUTO_COMPACT_OVERRIDE", "100%")
# The one tool a review uses that may COMPLETE (F29: 94 `read_file` calls in a full review).
_READ_TOOLS = frozenset({"read_file"})
# The tools the deny rules refuse (F29-F31). A step of one is acceptable only while ACTIVE (the request) or as ERROR
# carrying `_DENY_PATTERN`'s whole refusal; `DONE`, or an ERROR without the message, means it may have acted.
_DENIED_TOOLS = frozenset({"run_command", "write_file", "edit_file"})
# What a command or a write could have reached had one run (F28; agy's file tools are not sandboxed at all).
_WRITABLE_NOTE = "a command can write $TMPDIR, /private/tmp, ~/.cache and ~/Library/Caches, and a file write anywhere the user can"
# THE CLI RUNS THIS ADAPTER HAS STARTED and not yet reaped. Each runs in its own process group (so a delegate can be
# killed without killing the adapter), which the PTY wrapper's timeout ladder — it signals only the adapter and the
# adapter's group — would not reach (round 2, codex Q2). So every exit path and every catchable signal sweeps them.
_ACTIVE: list[subprocess.Popen[bytes]] = []
# The shortest print timeout a review can finish in (the harness passes its timeout minus 60, and requires 120).
_MIN_PRINT_TIMEOUT = 60
# Nested grant objects read in a project file (F35: 1.5.22 writes one level); a deeper shape is unmeasured and refuses.
_GRANT_NESTING_LIMIT = 4


def main() -> int:
    """Run the review, assert the model and posture, and print only the response text."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument(
        "--label", required=True, help="the model label the CLI must log for --model"
    )
    parser.add_argument("--diagnostics", required=True)
    parser.add_argument("--agy-log", required=True)
    parser.add_argument(
        "--response",
        required=True,
        help="where the validated answer is written (never stdout)",
    )
    parser.add_argument("--print-timeout", required=True, type=int)
    parser.add_argument("--reviewed-root", action="append", default=[])
    # THE ROUND'S BOUND FILES, relative to the working directory (COREDEV-3650 §2.4, §2.5): the harness passes the bound
    # plan when one is bound and the prompt it staged in `.unleashed-review`; the preflight passes neither.
    parser.add_argument(
        "--plan", default=None, help="the bound plan, relative to the workspace"
    )
    parser.add_argument(
        "--staged-prompt",
        default=None,
        help="the staged prompt, relative to the workspace",
    )
    parser.add_argument("prompt", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    global _REQUESTED  # noqa: PLW0603 — every refusal names the model it was asked to confirm
    _REQUESTED = args.model

    if not _redirect_stderr(args.diagnostics):
        return 4  # SILENT ON PURPOSE: any text here would reach the transcript
    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(signum, _on_signal)
    try:
        return _review(args)
    finally:
        _sweep()


# One return per named refusal: the counters below measure the refusal list, not tangled control flow.
def _review(args: argparse.Namespace) -> int:  # noqa: PLR0911, PLR0912, PLR0915
    """Everything after the diagnostics file exists: the probe, the review, and the assertions."""
    effort = _EFFORT_SUFFIX.search(args.model)
    if effort is None or not args.label.strip():
        return _fail(
            "the model id carries no effort suffix, or no label was given; nothing can be asserted"
        )
    if args.print_timeout < _MIN_PRINT_TIMEOUT:
        return _fail(
            "the print timeout is under 60 seconds; a review cannot finish in it"
        )
    for log in (args.agy_log, args.agy_log + ".probe"):
        if not _create_exclusive(log):
            return _fail(
                f"could not create the CLI log {log!r} exclusively (an entry already exists there?)"
            )

    prompt_args = args.prompt[1:] if args.prompt[:1] == ["--"] else args.prompt
    prompt = " ".join(prompt_args).strip()
    if not prompt:
        return _fail("no prompt was given")
    trees = [
        Path.cwd().resolve(),
        *(Path(root).resolve() for root in args.reviewed_root),
    ]
    rule = _location_rule()
    if rule is None:
        return _fail(
            "could not read the reviewer-writable roots from antigravity-location.py beside this adapter"
        )
    roots, inside = rule
    resolved = _resolve_cli(trees, roots, inside)
    if resolved is None:
        return _fail(
            "no executable Antigravity CLI on PATH outside the reviewed trees and the reviewer-writable roots "
            "(relative entries are skipped)"
        )
    invoked, cli = resolved

    # THE WORKSPACE AND ITS READ-DENY LIST (COREDEV-3650 §2.2 items 3-4), before anything runs: the real ancestors are
    # walked for a name the CLI could load, then the list is computed from the workspace's real path, checked, and
    # given to the probe and the review alike. Each refusal here exits 1, with no CLI started.
    workspace = os.path.realpath(Path.cwd())
    problem = _ancestor_problem(workspace)
    if problem:
        return _fail(problem, 1)
    rules, uncovered, problem = _read_denies(workspace)
    if problem:
        return _fail(problem, 1)
    deny = [
        *_FIXED_DENIES,
        *_PROTECTED_READS,
        *(f"read_file({rule})" for rule in rules),
    ]
    problem = _list_problem(deny, workspace)
    if problem:
        return _fail(problem, 1)
    if uncovered:
        with contextlib.suppress(OSError):
            print(
                f"GEMINI ARM UNCOVERED {len(uncovered)} outside path(s) left uncovered by the read-deny list (an "
                "identity-bearing name, or a re-rooted collision that cannot descend; rendered), whose read asks "
                "and ends the round: "
                + " · ".join(_render(path, workspace) for path in uncovered),
                file=sys.stderr,
            )
    identity = _identity(cli)
    if identity is None:
        return _fail(f"could not stat the Antigravity CLI {cli!r}")
    env = _cli_env()
    if env is None:
        return _fail(
            "HOME, PATH and TMPDIR must be set to absolute paths for the Antigravity CLI"
        )

    # THE OPERATOR'S STORED GRANTS FIRST (round 5): the probe stops at model selection, before the CLI applies a
    # PROJECT's grants, and the shared-grants log line is written only when grants exist — so both stores are read
    # here, directly, before anything runs.
    problem = _stored_grants(Path(env["HOME"]) / ".gemini")
    if problem:
        return _fail(problem)
    presets = _presets(Path(env["HOME"]) / ".gemini" / "config" / "config.json")

    # THE SETTINGS PROBE NEXT (plan §2.2 item 7): the same argv, environment and working directory, an
    # unresolvable model and a fixed prompt. The CLI stops before any model turn having logged its posture (F25), so
    # a grant that would widen the reviewer is refused BEFORE the reviewer could use it.
    probe_argv = _argv(
        invoked,
        _PROBE_PROMPT,
        args.model,
        _PROBE_EFFORT,
        args.print_timeout,
        args.agy_log + ".probe",
        deny,
    )
    probe, probe_rc, problem = _run(probe_argv, cli, env)
    # The probe's stream has no workspace, so any read it completed is outside (COREDEV-3650 §2.5): named, as the
    # review's are, before its refusal.
    _report_stop(probe, "")
    if problem:
        return _fail(f"settings probe: {problem}")
    if probe.init is not None or probe.steps:
        return _fail(
            "settings probe: the CLI started a model turn for an impossible selection; refusing to run a review"
        )
    if probe.result is None:
        return _fail(
            f"settings probe: the CLI exited {probe_rc} without a result event; its posture is unconfirmed"
        )
    if (
        probe_rc == 0
        or probe.result.get("status") != "ERROR"
        or probe.result.get("finished_reason") != "error"
        or f'invalid --effort "{_PROBE_EFFORT}"'
        not in str(probe.result.get("error") or "")
    ):
        return _fail(
            f"settings probe: expected an invalid-model refusal, got rc {probe_rc} / {str(probe.result.get('status'))[:40]!r}"
        )
    config = os.path.realpath(Path(env["HOME"]) / ".gemini" / "config" / "config.json")
    probe_facts, problem = _read_log(
        args.agy_log + ".probe", None, None, config, workspace, deny
    )
    if problem:
        return _fail(f"settings probe: {problem}")

    # THE SAME BINARY (pre-gate review, critic): the probe and the review are two processes, and agy can be replaced
    # between them (F22) — by an auto-update the probe itself may have spawned. The file is unchanged right before the
    # review starts, and (below) both logs name one version.
    if _identity(cli) != identity:
        return _fail(
            "the Antigravity CLI binary changed between the settings probe and the review; nothing was reviewed"
        )
    argv = _argv(
        invoked,
        prompt,
        args.model,
        effort.group(1),
        args.print_timeout,
        args.agy_log,
        deny,
    )
    stream, returncode, problem = _run(argv, cli, env, workspace)
    # THE READS, NAMED BEFORE ANY LATER REFUSAL (COREDEV-3650 §2.4): the list's size, then the reads a deny rule refused,
    # whatever the stream's own refusal, so the round's `.diag` shows what the reviewer reached for.
    _report_reads(deny, stream, workspace)
    # THE BROKEN REQUESTS (COREDEV-3806 §2.4), counted before any refusal; a round without one meets no new check.
    broken = _broken_requests(args.agy_log, stream.broken) if stream.broken else None
    if broken is not None:
        with contextlib.suppress(OSError):
            print(
                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",
                file=sys.stderr,
            )
    if problem:
        return _fail(problem)
    if returncode != 0:
        reason = f"the CLI exited {returncode} (its stderr is above, in this file); nothing is a review"
        if broken is not None:
            reason += f"; {broken.steps} requests to the service broke before that {broken.summary()}"
            own = (stream.result or {}).get("error")
            if own:
                reason += f"; the CLI's own error: '{_shown(str(own))}'"
        return _fail(reason)
    init = stream.init
    if init is None:
        return _fail("the CLI's stream carried no init event")
    if init.get("model") != args.model:
        return _fail(
            f"the stream's init event names model {str(init.get('model'))[:80]!r}"
        )
    if init.get("permission_mode") != _PERMISSION_MODE:
        return _fail(
            f"the stream's init event reports permission mode {str(init.get('permission_mode'))[:80]!r}"
        )
    result = stream.result
    if result is None:
        return _fail("the CLI's stream carried no result event")
    if result.get("status") != "SUCCESS":
        return _fail(
            f"the CLI reported status {str(result.get('status'))[:40]!r}: '{_shown(str(result.get('error') or ''))}'"
        )
    if result.get("error"):
        return _fail(
            f"the CLI reported an error beside its response: '{_shown(str(result.get('error')))}'"
        )
    if result.get("finished_reason"):
        return _fail(
            f"the run finished for reason {str(result.get('finished_reason'))[:80]!r}, not completion"
        )
    if result.get("denied_actions"):
        return _fail(
            f"headless mode denied {json.dumps(result.get('denied_actions'))[:300]} and cut the run short; "
            f"its output is not a review; {_asked_reads(stream, workspace)}"
        )
    # WHAT A VERDICT MUST REST ON (COREDEV-3650 §2.5), after the `denied_actions` refusal, so a soft-denied read keeps
    # its clause. First the completed reads the stream could not judge at their events (Outside: an output-less `DONE`,
    # a state no rule names, a `Path` that is not usable), then a completed read of the bound plan, by `realpath`;
    # then a rule's refusal of a present tree entry (In-tree) and a name above the workspace (the walk, again).
    problem = _unjudged_problem(stream, workspace)
    if problem:
        return _fail(problem)
    if (
        args.plan is not None
        and os.path.realpath(Path(workspace) / args.plan) not in stream.read_paths
    ):
        return _fail(
            f"the reviewer never completed a read of the bound plan {_render(args.plan)}; a verdict on it rests on "
            "nothing read"
        )
    problem = _in_tree_problem(stream, workspace)
    if problem:
        return _fail(problem)
    problem = _ancestor_problem(workspace)
    if problem:
        return _fail(problem)
    response = result.get("response")
    if not isinstance(response, str):
        return _fail("the CLI returned no response text")
    returned = response
    # NORMALIZED FIRST, ALL OF IT, then validated (COREDEV-3527 round 18, codex Q2): every content check below reads
    # the text that would be published. Checked on the raw text, an ANSI-only answer passed "non-blank" and published
    # as a lone newline, and an ANSI-decorated block notice slipped past its prefix check. CRLF and lone CR become LF,
    # and ANSI escapes go with `pty-capture.py`'s own pattern — the answer never passes through the PTY (round 12).
    response = response.replace("\r\n", "\n").replace("\r", "\n")
    stripped = _strip_ansi(response)
    if stripped is None:
        return _fail(
            "could not load pty-capture.py's ANSI pattern, so the transcript cannot be normalized as stated"
        )
    response = stripped
    if not response.strip():
        return _fail("the CLI returned no response text")
    # THE PROVIDER'S BLOCK NOTICE IS NOT A REVIEW (round 9, codex Q2): it comes back as a SUCCESS run with the notice as
    # the response, and nothing downstream extracts a verdict mechanically, so it is refused here, by its measured
    # opening. Other verdict-less answers remain the synthesizer's to mark MISSING (plan §6).
    if response.lstrip().startswith(_BLOCK_NOTICE):
        return _fail(
            "the response opens with the provider's safety-filter block notice; nothing was reviewed"
        )

    facts, problem = _read_log(
        args.agy_log, args.model, args.label, config, workspace, deny
    )
    if problem:
        return _fail(problem)
    # A ROUND WITH A BROKEN REQUEST (COREDEV-3806): each cause in the log (§2.2), then the answer in the stream (§2.3),
    # on the response as the CLI returned it.
    if broken is not None:
        problem = broken.problem() or _answer_problem(stream, returned)
        if problem:
            return _fail(problem)
    if facts["version"] != probe_facts["version"]:
        return _fail(
            f"the settings probe ran Antigravity CLI {probe_facts['version']} and the review ran {facts['version']}; the review's "
            "posture was never probed"
        )
    # THE SAME HOOKS (COREDEV-3650 §2.5): the (N, K) pairs of the two logs' hooks lines, as sets, so a repeated line is
    # no change.
    if facts["hook_pairs"] != probe_facts["hook_pairs"]:
        return _fail(
            f"the settings probe loaded hooks {_pairs(probe_facts['hook_pairs'])} and the review loaded "
            f"{_pairs(facts['hook_pairs'])}; a hooks file changed between them"
        )

    tools = (
        ",".join(f"{name}:{count}" for name, count in sorted(stream.tools.items()))
        or "-"
    )
    with contextlib.suppress(OSError):
        print(
            f"GEMINI ARM BACKEND antigravity version={facts['version']} model={args.model} "
            # `label="<label>"`, the documented shape (diff audit F18), not a Python repr: the label is the harness's
            # DEFAULT_MODEL_LABEL, which its pattern keeps free of a double quote, and the CLI's log matched it exactly.
            f'label="{args.label}" '
            f"auth={facts['auth']} hooks={facts['hooks']} presets={presets} tools={tools} "
            f"conversation={str(init.get('conversation_id') or result.get('conversation_id') or '-')[:64]} "
            # THE BOUND FILES (COREDEV-3650 §2.4), as the harness gave them, relative to the workspace; `-` when not given.
            f"plan={_render(args.plan) if args.plan else '-'} "
            f"prompt={_render(args.staged_prompt) if args.staged_prompt else '-'}",
            file=sys.stderr,
        )
    # (Normalized above, before the content checks.)
    answer = response if response.endswith("\n") else response + "\n"
    if not _write_response(args.response, answer):
        return _fail(f"could not write the response file {args.response!r} exclusively")
    return 0


def _argv(  # noqa: PLR0913, PLR0917 — the fixed argv's seven variable parts
    invoked: str,
    prompt: str,
    model: str,
    effort: str,
    timeout: int,
    log: str,
    deny: list[str],
) -> list[str]:
    """The CLI's fixed argv (plan §2.2 item 5); the probe differs only in its prompt, effort and log.

    `deny` is the invocation's one computed list (COREDEV-3650 §2.2 item 3), so the probe and the review are given
    the same settings string.
    """
    return [
        invoked,
        "--print",
        prompt,
        "--model",
        model,
        "--effort",
        effort,
        "--mode",
        "plan",
        "--sandbox",
        "--settings",
        _settings(deny),
        "--output-format",
        "stream-json",
        "--print-timeout",
        f"{timeout}s",
        "--log-file",
        log,
    ]


def _settings(deny: list[str]) -> str:
    """The `--settings` string for `deny` (COREDEV-3650 H16's `settings`): the mode and a deny list, no allow rules.

    Compact and unescaped: the CLI logs the raw rule strings it was given (F31), which `_permissions_logged` spells.
    """
    return json.dumps(
        {"toolPermission": _PERMISSION_MODE, "permissions": {"deny": list(deny)}},
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _permissions_logged(deny: list[str]) -> tuple[str, str]:
    """How the CLI logs `deny` (COREDEV-3650 §2.4, H16's `logged`): (form A, form B), compared by EQUALITY.

    The RAW rule strings, space-joined, not their parse (F31: an unparsable entry is logged verbatim, and the probe
    draws no warning), so this pins what was asked for, not that it holds. A CLOSED SET of two WHOLE strings, each
    measured (COREDEV-3641 §2.1), never a prefix, a pattern or a parse: the CLI prints its permissions struct with Go's
    `%+v`, every field in the struct's own order (G3, G21), so another field, another value or another order is
    another struct, whose meaning is unmeasured. `V2Migrated:true` was never measured and refuses. A TUPLE, annotated
    so mypy rejects a str: `in` on one joined string would be a substring test.
    """
    rules = " ".join(deny)
    return (
        # Form A, measured on 1.5.21 and 1.5.22 (F29, F31).
        f"&{{Allow:[] Deny:[{rules}] Ask:[]}}",
        # Form B, measured on 1.5.26 (COREDEV-3641 G5, G13-G16): the struct's fourth field, printed at its zero value.
        f"&{{Allow:[] Deny:[{rules}] Ask:[] V2Migrated:false}}",
    )


# THE LEXICAL RENDERER (COREDEV-3650 §2.4): every path the adapter prints goes through `_render`, which never resolves
# or stats what it prints. Step 1 collapses a leading run of slashes and normalises (`//`, `/./`, `..`); step 2 shows a
# path in the workspace as `./<rel>` and one under `$HOME` (as given, normalised, or resolved) as `~/<rest>`; step 3
# redacts each component holding `@` and each case-insensitive occurrence of an identity token; step 4 escapes control
# and line-break characters and cuts the result.
_RENDER_CUT = 160
_REDACTED = "<redacted>"
_LEADING_SLASHES = re.compile(r"\A/+")
# Below this code point an escaped character is `\xNN`, from it `\uNNNN` (every Cc and line-break character is BMP).
_BYTE_ESCAPE_BELOW = 0x100


def _normal(path: str) -> str:
    """Renderer step 1: a leading run of slashes collapsed to one (POSIX `normpath` keeps `//`), then `normpath`."""
    return os.path.normpath(_LEADING_SLASHES.sub("/", path))


def _identity_tokens(user: str | None, home: str | None) -> list[str]:
    """COREDEV-3650 §2.2 item 3's identity tokens: a non-empty `USER`, and the basename of `HOME` after renderer step 1.

    A `HOME` that is empty, relative or normalises to `/` gives none (never the basename of `normpath("")`, `.`).
    """
    tokens = [user] if user else []
    if home and home.startswith("/"):
        normal = _normal(home)
        if normal != "/":
            tokens.append(normal.rsplit("/", 1)[-1])
    return tokens


def _identity_bearing(name: str, user: str | None, home: str | None) -> bool:
    """Whether `name`, the part of a chain rule beneath its chain level, carries an identity (COREDEV-3650 §2.2 item 3).

    It does when it holds `@` (which every email-shaped token holds) or, case-insensitively and NFC-normalised, one of
    `_identity_tokens(user, home)`.
    """
    if "@" in name:
        return True
    folded = unicodedata.normalize("NFC", name).casefold()
    return any(
        unicodedata.normalize("NFC", token).casefold() in folded
        for token in _identity_tokens(user, home)
    )


def _breaks_a_line(character: str) -> bool:
    """A control character (Unicode Cc) or any other character `str.splitlines` breaks on (U+2028, U+2029)."""
    return (
        unicodedata.category(character) == "Cc"
        or len(f"a{character}b".splitlines()) > 1
    )


def _escape(text: str) -> str:
    """Renderer step 4's escape, without the cut: each `_breaks_a_line` character as an `xNN` or `uNNNN` escape."""
    shown = []
    for character in text:
        code = ord(character)
        if not _breaks_a_line(character):
            shown.append(character)
        elif code < _BYTE_ESCAPE_BELOW:
            shown.append(f"\\x{code:02x}")
        else:
            shown.append(f"\\u{code:04x}")
    return "".join(shown)


def _redact(text: str, tokens: list[str]) -> str:
    """Renderer step 3 on a path, `tokens` being `_identity_tokens`.

    Each `/` component holding `@` (an email-shaped token included), then each case-insensitive occurrence of a token
    (NFC or NFD) in what is left, becomes `<redacted>`, in one pass, so a replacement is never matched again. A
    component in which `_identity_bearing`'s full case folding still finds a token (`ß` against `ss`, which the
    pattern's simple folding misses) goes whole.
    """
    variants = {
        unicodedata.normalize(form, token)
        for token in tokens
        if token
        for form in ("NFC", "NFD")
    }
    pattern = (
        re.compile(
            "|".join(
                re.escape(variant)
                for variant in sorted(variants, key=len, reverse=True)
            ),
            re.IGNORECASE,
        )
        if variants
        else None
    )
    folded = [
        unicodedata.normalize("NFC", token).casefold() for token in tokens if token
    ]
    shown = []
    for part in text.split("/"):
        if "@" in part:
            shown.append(_REDACTED)
            continue
        replaced = (
            _REDACTED.join(
                pattern.sub(_REDACTED, piece) for piece in part.split(_REDACTED)
            )
            if pattern is not None
            else part
        )
        rest = unicodedata.normalize("NFC", replaced.replace(_REDACTED, "/")).casefold()
        shown.append(_REDACTED if any(token in rest for token in folded) else replaced)
    return "/".join(shown)


def _beneath(path: str, base: str) -> str | None:
    """`path` relative to `base` ("" when equal), or None when it is neither; a base that is empty or `/` is none."""
    if not base or base == "/":
        return None
    if path == base:
        return ""
    if path.startswith(base + "/"):
        return path[len(base) + 1 :]
    return None


def _render(path: str, workspace: str = "") -> str:
    """COREDEV-3650 §2.4's renderer for one path the adapter prints, steps 1-4; `workspace` is step 2's base.

    The identity tokens and `$HOME` are this process's `USER` and `HOME`.
    """
    text = _normal(path)
    home = os.environ.get("HOME") or ""
    homes = [_normal(home), os.path.realpath(home)] if home.startswith("/") else []
    inside = _beneath(text, _normal(workspace)) if workspace else None
    if inside is not None:
        text = f"./{inside}" if inside else "."
    else:
        for base in homes:
            rest = _beneath(text, base)
            if rest is not None:
                text = f"~/{rest}" if rest else "~"
                break
    tokens = _identity_tokens(os.environ.get("USER"), home)
    return _escape(_redact(text, tokens))[:_RENDER_CUT]


def _echo(text: str) -> str:
    """Renderer steps 3-4 for CLI-supplied text that is not one path (the hooks-line echo, COREDEV-3650 §2.4).

    Its components are its whitespace-separated words, each holding `@` becoming `<redacted>`; then every identity
    token anywhere in the rest (`_redact`, which also splits at `/`), so a token holding a space is still found; then
    the escape and the cut.
    """
    words = "".join(
        _REDACTED if "@" in word else word for word in _WHITESPACE_RUN.split(text)
    )
    tokens = _identity_tokens(os.environ.get("USER"), os.environ.get("HOME"))
    return _escape(_redact(words, tokens))[:_RENDER_CUT]


# THE READ-DENY LIST (COREDEV-3650 §2.2 items 3-4, H16). Every non-symlink entry of every level of the workspace's real
# path, `/` down to the run directory, except the chain's own component, becomes an absolute read rule; since a deny
# only narrows (E3), the rules make nothing newly readable. An absolute rule also applies to the same path re-rooted
# under the workspace (H6), so a rule whose spelling exists in the tree COLLIDES and is replaced by its own entries,
# ONE level (H11; C4e, P5). Identity-bearing names at the two nearest levels stay out of the list (§2.2 item 3).
# The levels whose entry names are tested for identity: the run directory's and `TMP_ROOT`'s, in production.
_IDENTITY_LEVELS = 2
# Root entries whose entries are account and volume names: a colliding one refuses instead of descending.
_UNDESCENDED_ROOT_NAMES = frozenset({"Users", "Volumes"})
# How many of the heaviest levels a budget refusal names.
_HEAVIEST_LEVELS = 3
# THE NAMES ABOVE THE WORKSPACE THAT REFUSE A ROUND (COREDEV-3650 §2.2 item 4; H22), compared NFD-normalised and
# case-folded, as the harness compares its instruction names: those names (the harness's INSTRUCTION_NAMES), the
# reviewer-configuration names, and `.git` (a planted one would become the non-git ping's git root). Any local account
# can write the shared `/private/tmp` level.
_ANCESTOR_NAMES: Final[frozenset[str]] = frozenset(
    {
        "agents.md",
        "gemini.md",
        "claude.md",
        ".agents",
        ".agent",
        "_agents",
        "_agent",
        ".gemini",
        ".antigravity",
        ".antigravitycli",
        "hooks.json",
        "mcp_config.json",
        ".env",
        ".git",
    }
)
# ... and any name beginning so.
_ANCESTOR_PREFIXES: Final[tuple[str, ...]] = (".env.",)


def _scan(directory: str) -> list[tuple[str, bool, bool]]:
    """`directory`'s entries sorted by name, each (name, is a symlink, is a directory not followed); raises OSError."""
    with os.scandir(directory) as found:
        return sorted(
            (entry.name, entry.is_symlink(), entry.is_dir(follow_symlinks=False))
            for entry in found
        )


def _child(directory: str, name: str) -> str:
    """`directory`'s entry `name`, as an absolute path (`/` joined without doubling)."""
    return f"{directory.rstrip('/')}/{name}"


class _ReadDenies:
    """One computation of the list (`_read_denies`): the rules and the uncovered paths, raw, in chain order."""

    def __init__(self, real: str, base: str) -> None:
        self.real = real
        self.base = base
        self.user = os.environ.get("USER")
        self.home = os.environ.get("HOME")
        self.rules: list[str] = []
        self.uncovered: list[str] = []
        self._names: dict[str, frozenset[str]] = {}

    def level(self, components: list[str], skip: str, *, nearest: bool) -> str:
        """Add the rules of the chain level `components` (below the base), whose chain component is `skip`."""
        directory = "/".join([self.base, *components]) or "/"
        try:
            entries = _scan(directory)
        except OSError as error:
            return (
                f"unlistable chain level {_render(directory, self.real)} ({error.strerror or 'unreadable'}): "
                "its entries cannot be denied, so a read of one would ask and end the round; refusing before the probe"
            )
        for name, is_link, is_dir in entries:
            if name == skip or is_link:
                continue
            path = _child(directory, name)
            if nearest and _identity_bearing(name, self.user, self.home):
                self.uncovered.append(path)
                continue
            if not self.collides([*components, name]):
                self.rules.append(path)
                continue
            problem = self.descend(
                path, [*components, name], is_dir=is_dir, nearest=nearest
            )
            if problem:
                return problem
        return ""

    def descend(
        self, path: str, components: list[str], *, is_dir: bool, nearest: bool
    ) -> str:
        """Replace the colliding rule `path` by its entries, one level (H11); a child still colliding refuses."""
        if len(components) == 1 and components[0] in _UNDESCENDED_ROOT_NAMES:
            return (
                f"the reviewed tree holds {_render(self.tree_entry(components), self.real)}, the re-rooted spelling of "
                f"the outside rule {_render(path, self.real)}, whose entries are account or volume names and are not "
                "descended; refusing before the probe"
            )
        try:
            children = _scan(path) if is_dir else None
        except OSError:
            children = None
        if children is None:
            # Not a directory, or not listable: dropped, and named uncovered (§6).
            self.uncovered.append(path)
            return ""
        for child, is_link, _is_dir in children:
            if is_link:
                continue
            if nearest and _identity_bearing(
                f"{components[-1]}/{child}", self.user, self.home
            ):
                self.uncovered.append(_child(path, child))
                continue
            if self.collides([*components, child]):
                return (
                    f"the reviewed tree holds {_render(self.tree_entry([*components, child]), self.real)}, which "
                    f"collides with the outside rule {_render(_child(path, child), self.real)} after one level of "
                    "descent; refusing before the probe"
                )
            self.rules.append(_child(path, child))
        return ""

    def tree_entry(self, components: list[str]) -> str:
        """The path `components` name re-rooted under the workspace."""
        return "/".join([self.real.rstrip("/"), *components])

    def collides(self, components: list[str]) -> bool:
        """Whether `components` exists under the workspace by EXACT name (H6).

        Each component is found in its parent's listing, never by `lexists`, which a case-insensitive volume answers
        for another case; a directory that cannot be listed holds nothing found.
        """
        current = self.real
        for component in components:
            names = self._names.get(current)
            if names is None:
                try:
                    names = frozenset(name for name, _link, _dir in _scan(current))
                except OSError:
                    names = frozenset()
                self._names[current] = names
            if component not in names:
                return False
            current = _child(current, component)
        return True


def _read_denies(workspace: str, root: str = "/") -> tuple[list[str], list[str], str]:
    """COREDEV-3650 §2.2 item 3's chain rules for `workspace`: (rules, uncovered, problem).

    `rules` are bare absolute paths in chain order (each level's entries sorted; a descended rule's entries in its
    place); `uncovered` the paths left out, RAW (render before printing): identity-bearing names at the two nearest
    levels, and colliding rules that cannot descend. `problem` is "" or a refusal: an unlistable chain level, a
    second-level collision, or a colliding `Users` or `Volumes` at the root. `root` stands for `/` (unit cells pass a
    synthetic one); the identity tokens are this process's `USER` and `HOME`.
    """
    real = os.path.realpath(workspace)
    base = root.rstrip("/")
    if real != base and not real.startswith(base + "/"):
        return (
            [],
            [],
            f"the workspace {_render(real)} is not under {_render(root)}; a fault in the list's computation",
        )
    parts = [part for part in real[len(base) :].split("/") if part]
    computed = _ReadDenies(real, base)
    for index, component in enumerate(parts):
        problem = computed.level(
            parts[:index],
            component,
            nearest=index >= len(parts) - _IDENTITY_LEVELS,
        )
        if problem:
            return computed.rules, computed.uncovered, problem
    return computed.rules, computed.uncovered, ""


def _rule_path(rule: str) -> str | None:
    """The target of a `read_file(<target>)` rule, else None."""
    if rule.startswith("read_file(") and rule.endswith(")"):
        return rule[len("read_file(") : -1]
    return None


def _shown_rule(rule: str, real: str) -> str:
    """A rule as a refusal names it: a read rule's target rendered, any other rule escaped and cut."""
    target = _rule_path(rule)
    if target is None:
        return _escape(rule)[:_RENDER_CUT]
    return f"read_file({_render(target, real)})"


def _list_problem(deny: list[str], real: str) -> str:
    """The checks on a computed list before the probe (COREDEV-3650 §2.2 item 4): "" or a refusal.

    A rule holding a control or line-break character (it would split the logged line where `_read_log` splits it); a
    computed chain rule (an absolute `read_file(/…)` entry after `_FIXED_DENIES` and `_PROTECTED_READS`) whose target,
    resolved, is the workspace `real`, an ancestor of it or inside it (a fault in the computation); a form B over
    `_LOGGED_FORM_LIMIT` bytes, naming the rule count, the bytes and the levels contributing most.
    """
    for rule in deny:
        if any(_breaks_a_line(character) for character in rule):
            return (
                f"the read-deny rule {_shown_rule(rule, real)} holds a control or line-break character, which would "
                "split the CLI's logged settings line; refusing before the probe"
            )
    weights: dict[str, int] = {}
    for rule in deny[len(_FIXED_DENIES) + len(_PROTECTED_READS) :]:
        target = _rule_path(rule)
        if target is None or not target.startswith("/"):
            continue
        resolved = os.path.realpath(target)
        if (
            resolved == real
            or real.startswith(resolved.rstrip("/") + "/")
            or resolved.startswith(real.rstrip("/") + "/")
        ):
            return (
                f"the computed read rule {_shown_rule(rule, real)} resolves to {_render(resolved, real)}, the "
                "workspace, one of its ancestors or a path inside it; a fault in the list's computation"
            )
        level = target.rsplit("/", 1)[0] or "/"
        weights[level] = weights.get(level, 0) + len(rule.encode("utf-8")) + 1
    size = len(_permissions_logged(deny)[1].encode("utf-8"))
    if size > _LOGGED_FORM_LIMIT:
        heaviest = sorted(weights.items(), key=lambda item: (-item[1], item[0]))
        levels = ", ".join(
            f"{_render(level, real)} ({weight} bytes)"
            for level, weight in heaviest[:_HEAVIEST_LEVELS]
        )
        return (
            f"read-deny budget exceeded: {len(deny)} rules make the logged permissions form {size} bytes, over the "
            f"{_LOGGED_FORM_LIMIT}-byte budget under the CLI's 15,000-byte log line, so its posture could not be "
            f"confirmed; the levels contributing most: {levels}; refusing before the probe"
        )
    return ""


def _ancestor_problem(real: str) -> str:
    """A refusal naming an entry above the workspace `real` the CLI could load, else "" (COREDEV-3650 §2.2 item 4).

    Every real ancestor is listed, the nearest first, up to `/`; an entry whose NFD-normalised, case-folded name is one
    of `_ANCESTOR_NAMES` (or begins `.env.`) refuses, named rendered and labelled host-supplied, and so does an
    ancestor that cannot be listed.
    """
    current = real
    while current != "/":
        current = current.rsplit("/", 1)[0] or "/"
        try:
            entries = _scan(current)
        except OSError as error:
            return (
                f"unlistable chain level {_render(current, real)} above the workspace "
                f"({error.strerror or 'unreadable'}): what it holds cannot be checked for a name the CLI could load"
            )
        for name, _is_link, _is_dir in entries:
            folded = unicodedata.normalize("NFD", name).casefold()
            if folded in _ANCESTOR_NAMES or folded.startswith(_ANCESTOR_PREFIXES):
                return (
                    f"{_render(_child(current, name), real)} (host-supplied, rendered) is an instruction, "
                    "reviewer-configuration or git name above the workspace, which the CLI could load"
                )
    return ""


def _usable_path(value: object) -> str | None:
    """A read step's `Path` when it is USABLE (COREDEV-3650 §2.4): a non-empty, absolute, NUL-free string; else None."""
    if (
        isinstance(value, str)
        and value
        and "\0" not in value
        and Path(value).is_absolute()
    ):
        return value
    return None


def _report_reads(deny: list[str], stream: _Stream, workspace: str) -> None:
    """COREDEV-3650 §2.4's reporting, once the review's stream has ended and before any later refusal or the summary.

    One `READ DENIES` line: the list's rule count, form B's UTF-8 bytes, and how full the room the adapter allows that
    form in the CLI's log line is (`_LOGGED_FORM_LIMIT`, a list past it having refused before the probe). Then one
    `REFUSED READ` line per read a deny rule refused, rendered, at most `_REFUSED_READ_LINES`, and one line counting
    the rest.
    """
    size = len(_permissions_logged(deny)[1].encode("utf-8"))
    room = size * 100 // _LOGGED_FORM_LIMIT
    lines = [
        f"GEMINI ARM READ DENIES {len(deny)} rules, {size} bytes, {room}% of the log line's room"
    ]
    lines += [
        "GEMINI ARM REFUSED READ (reviewer-supplied path, rendered) "
        + (
            _render(path, workspace)
            if path is not None
            else "(the stream named no path)"
        )
        for path in stream.refused_reads[:_REFUSED_READ_LINES]
    ]
    rest = len(stream.refused_reads) - _REFUSED_READ_LINES
    if rest > 0:
        lines.append(
            f"GEMINI ARM REFUSED READS NOT NAMED: {rest} more, past the first {_REFUSED_READ_LINES}"
        )
    lines += _stop_lines(stream, workspace)
    with contextlib.suppress(OSError):
        print("\n".join(lines), file=sys.stderr)


def _stop_lines(stream: _Stream, workspace: str) -> list[str]:
    """COREDEV-3650 §2.4's lines for §2.5's Outside stop and post-stop scan, whichever refusal wins.

    One `COMPLETED OUTSIDE READ` line per completed read (an output, a usable `Path`) found outside the workspace, in
    stream order, the post-stop scan's included; then one `UNREFUSED TOOL AFTER STOP` line per denied tool's step
    that scan names, through renderer step 4 (its escape; the step and the state are cut where they are recorded, so
    the fixed tail is never cut away).
    """
    lines = [
        f"GEMINI ARM COMPLETED OUTSIDE READ (reviewer-supplied path, rendered) {_render(path, workspace)}"
        for path in stream.outside_reads
    ]
    lines += [
        _escape(
            f"GEMINI ARM UNREFUSED TOOL AFTER STOP {named}; it may have run ({_WRITABLE_NOTE}); inspect before "
            "another round"
        )
        for named in stream.unrefused
    ]
    return lines


def _report_stop(stream: _Stream, workspace: str) -> None:
    """`_stop_lines` printed on their own (the settings probe's stream, which has no `READ DENIES` line)."""
    lines = _stop_lines(stream, workspace)
    if lines:
        with contextlib.suppress(OSError):
            print("\n".join(lines), file=sys.stderr)


def _inside(p: str, ws: str) -> bool:
    """COREDEV-3650 §2.5's one containment predicate, at the event and after the run.

    `p` (a `realpath`) is the workspace `ws` or under it. An empty workspace (the probe's) holds nothing, so every
    read there is outside; it is never `realpath`'d, which would give the working directory.
    """
    return bool(ws) and (p == ws or p.startswith(ws + "/"))


def _drained(descriptor: int, room: int, wait: float) -> bytes | None:
    """The post-stop drain's next chunk (§2.5): at most `room` bytes within `wait` seconds, b"" at EOF, else None."""
    if room <= 0 or wait <= 0:
        return None
    try:
        ready, _, _ = select.select([descriptor], [], [], wait)
        return os.read(descriptor, min(1 << 16, room)) if ready else None
    except OSError:
        return None


def _outside_reason(real: str, workspace: str) -> str:
    """The Outside refusal (§2.5) for a completed read whose `realpath` is `real`, rendered."""
    return (
        f"the reviewer completed a read of {_render(real, workspace)} (reviewer-supplied, rendered) outside the "
        "workspace; the read-deny list did not hold; its content may have reached the model provider; inspect before "
        "another round"
    )


def _refused_by_rule(name: str, state: object, info: dict[str, Any]) -> bool:
    """Whether a denied tool's step ended in its kind's WHOLE deny-rule refusal, a `TOOL_ERROR` (the post-stop scan)."""
    raw = info.get("error")
    failure: dict[str, Any] = raw if isinstance(raw, dict) else {}
    denial = _DENY_PATTERN.match(str(failure.get("message") or ""))
    return (
        state == "ERROR"
        and failure.get("type") == "TOOL_ERROR"
        and denial is not None
        and denial.group("kind") in _DENY_KINDS[name]
    )


def _unjudged_problem(stream: _Stream, workspace: str) -> str:
    """§2.5's Outside, after the run, for the completed reads the stream could not judge at their events; else "".

    In stream order, one with no usable `Path` refuses as such, and one whose `realpath` lies outside the workspace
    refuses as the stop does.
    """
    for given in stream.unjudged:
        if given is None:
            return "a completed read carried no absolute path"
        real = os.path.realpath(given)
        if not _inside(real, workspace):
            return _outside_reason(real, workspace)
    return ""


def _in_tree_problem(stream: _Stream, workspace: str) -> str:
    """§2.5's In-tree refusal, else "": a rule-refused read of a present tree entry.

    Its resolved path (renderer step 1) lies under the workspace, names an entry present there (the reviewer cannot
    write the tree, H15), and does not begin with one of the eleven protected names: only a listed entry swapped for
    a link into the tree, or a glob-matching CLI, explains it.
    """
    for resolved in stream.refused_resolved:
        path = _normal(resolved)
        rest = _beneath(path, workspace)
        if (
            not rest
            or not os.path.lexists(path)
            or rest.split("/", 1)[0] in _PROTECTED_NAMES
        ):
            continue
        return (
            f"the read-deny list refused a read of {_render(path, workspace)} (reviewer-supplied, rendered) inside the "
            "workspace; a listed entry may have become a link into it"
        )
    return ""


def _pairs(pairs: set[tuple[int, int]]) -> str:
    """A log's hooks pairs (§2.5), each `(N, K)`, sorted; `none` when it has no hooks line."""
    return ", ".join(f"({named}, {files})" for named, files in sorted(pairs)) or "none"


def _asked_reads(stream: _Stream, workspace: str) -> str:
    """The `denied_actions` refusal's account of the reads the CLI asked to confirm (COREDEV-3650 §2.4).

    One clause per recorded read (at most `_REFUSED_READ_LINES`, then a count), or `the stream named no path`.
    """
    clauses = []
    for given, resolved, step in stream.asked_reads[:_REFUSED_READ_LINES]:
        if given is None and resolved is None:
            clauses.append(
                f"the CLI asked to confirm a read at step {step}; the stream named no path"
            )
            continue
        shown = (
            _render(given, workspace) if given is not None else "a path it did not give"
        )
        where = (
            f"resolved {_render(resolved, workspace)}; " if resolved is not None else ""
        )
        clauses.append(
            f"the CLI asked to confirm a read of {shown} ({where}reviewer-supplied, rendered) at step {step}, which no "
            "deny rule covers (a path created after the list, a case variant, a directory above the workspace, or an "
            "uncovered collision)"
        )
    rest = len(stream.asked_reads) - _REFUSED_READ_LINES
    if rest > 0:
        clauses.append(f"{rest} more such read(s)")
    return "; ".join(clauses) or "the stream named no path"


def _common_bytes(seen: bytes, computed: bytes) -> int:
    """How many leading bytes `seen` and `computed` share."""
    shared = 0
    for left, right in zip(seen, computed):
        if left != right:
            break
        shared += 1
    return shared


def _posture_refusal(logged: str, mode: str, deny: list[str]) -> str:
    """The refusal of a logged settings line that is not a computed form with the review's mode (COREDEV-3650 §2.4).

    It names the computed list's rule count, the logged line's bytes, those of the computed form sharing the longer
    common prefix with it (form B on a tie) and the first byte (0-based) differing from that form, and echoes the logged
    line's first 120 characters, rendered: escaped, and redacted only from the first differing byte, since the bytes
    before it are the adapter's own fixed and protected rules, which a short `USER` would otherwise corrupt.
    """
    forms = _permissions_logged(deny)
    seen = logged.encode("utf-8")
    shared = [_common_bytes(seen, form.encode("utf-8")) for form in forms]
    closer = max(range(len(forms)), key=lambda which: (shared[which], which))
    computed = forms[closer].encode("utf-8")
    difference = (
        f"first difference at byte {shared[closer]}"
        if seen != computed
        else "identical to it (only the mode differs)"
    )
    # The echo's own bytes, kept whole up to the first difference (a character cut there stays with what follows).
    kept = min(len(seen[: shared[closer]].decode("utf-8", "ignore")), 120)
    tokens = _identity_tokens(os.environ.get("USER"), os.environ.get("HOME"))
    echo = _escape(logged[:kept] + _redact(logged[kept:120], tokens))[:_RENDER_CUT]
    return (
        f"the session's permissions were '{echo}' / {mode[:40]!r} (the logged line's first 120 characters, rendered; "
        f"{len(seen)} bytes), not {_PERMISSION_MODE!r} with the computed list of {len(deny)} rules (no grants; every "
        "command and every write denied), reads outside the workspace and of protected root names denied too: form "
        f"{'AB'[closer]}, {len(computed)} bytes, {difference}; only measured forms are accepted, so a CLI update that "
        "changes this line refuses every round until the new form is measured"
    )


def _run(
    argv: list[str], cli: str, env: dict[str, str], workspace: str = ""
) -> tuple[_Stream, int, str]:
    """Run the CLI once, in its own process group, reading its stream; (stream, status, "" or a refusal).

    `workspace` is the realpath of the review's working directory, held by its stream's read branch (COREDEV-3650
    §2.4); the probe passes none.
    """
    _reap_only_here()
    try:
        _begin_launch()
        proc = subprocess.Popen(  # nosec B603 — fixed argv, no shell
            argv,
            executable=cli,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
        _ACTIVE.append(proc)
    except OSError as launch_error:
        return _Stream(), -1, f"could not run the Antigravity CLI: {launch_error}"
    finally:
        _end_launch()
    stderr_capped = threading.Event()
    drain = threading.Thread(
        target=_drain_stderr, args=(proc, stderr_capped), daemon=True
    )
    drain.start()
    stream = _Stream(workspace)
    stream.read(proc)
    # The leader gets a bounded moment to finish exiting on its own (a clean exit must keep its status); then anything
    # it left in its group (a language server, a delegate) goes — BEFORE the stderr drain is joined, because such a
    # descendant may hold the stderr pipe open and the drain would never see EOF (round 3, codex Q2). The exit is
    # learned WITHOUT reaping, so the group is signalled while its id is still reserved; only then is the leader reaped.
    _exited(proc, 10)
    _kill_group(proc)
    drain.join(timeout=5)
    _reap(proc, 5)
    if stderr_capped.is_set():
        return (
            stream,
            proc.returncode,
            f"the CLI's diagnostics exceeded {_STDERR_CAP} bytes; it was stopped",
        )
    return stream, proc.returncode, stream.refusal


def _whole(number: object) -> int | None:
    """COREDEV-3806 §2.3's whole number, an integer from 0 up; None for a boolean, a negative number or a string."""
    if isinstance(number, int) and not isinstance(number, bool) and number >= 0:
        return number
    return None


class _Answer:
    """One `agent_response` step since the last broken request (COREDEV-3806 §2.3)."""

    def __init__(self) -> None:
        self.pieces: list[str] = []
        # Its last state, whether any of its events said `ERROR`, and whether one came after its `DONE`.
        self.state: object = None
        self.failed = False
        self.reopened = False
        # The (type, state) of the first step event after it began that is not its own.
        self.followed: tuple[object, object] | None = None


class _Stream:
    """The CLI's stream-json output, read incrementally: only the init and result events and per-tool counts."""

    def __init__(self, workspace: str = "") -> None:
        self.init: dict[str, Any] | None = None
        self.result: dict[str, Any] | None = None
        self.tools: dict[str, int] = {}
        self.steps = 0
        self.refusal = ""
        # Denied-tool steps seen ACTIVE and not yet refused by the rule: each must END in its refusal (final check).
        self.pending: set[tuple[str, str]] = set()
        # THE READS (COREDEV-3650 §2.4): the workspace's realpath ("" for the probe); each read a deny rule refused, by
        # its resolved path, else its usable `Path`, else None, in stream order; and each read the CLI asked to confirm,
        # as (its usable `Path`, its resolved path, its step), the paths None when the stream gave none.
        self.workspace = workspace
        self.refused_reads: list[str | None] = []
        self.asked_reads: list[tuple[str | None, str | None, str]] = []
        # WHAT A VERDICT RESTS ON (COREDEV-3650 §2.5): the realpath of each completed read (`DONE`, an output, a usable
        # `Path`) inside the workspace; each other completed read, judged after the run, by its usable `Path` (None
        # when it has none); each refused read's resolved path, for the In-tree check; each completed read found
        # outside the workspace, at the stop or by the post-stop scan; and each denied tool's step that scan names.
        self.read_paths: list[str] = []
        self.unjudged: list[str | None] = []
        self.refused_resolved: list[str] = []
        self.outside_reads: list[str] = []
        self.unrefused: list[str] = []
        # BROKEN REQUESTS (COREDEV-3806 §2.1, §2.3): the `error_message` steps seen, one whose shape stopped the run
        # included. Since the last of them: each `agent_response` step by its whole number, the one no other step has
        # followed yet, the steps that had text, and whether a piece was not a string or stood in a step without a
        # number. To the end of the run: the steps that had text before a break.
        self.broken = 0
        self.answers: dict[int, _Answer] = {}
        self.latest: tuple[int, _Answer] | None = None
        self.texts: set[str] = set()
        self.not_text = False
        self.no_number = False
        self.answered_before: set[str] = set()

    def read(self, proc: subprocess.Popen[bytes]) -> None:
        """Read the stream until EOF — or until the LEADER has exited and its buffered output is drained.

        A descendant the CLI left behind can hold the stdout pipe open, so EOF alone may never come (round 3, codex Q2).
        After the leader exits, whatever is already in the pipe is read for at most one more second, and reading stops.
        """
        if (
            proc.stdout is None
        ):  # stdout=PIPE always provides one; checked, not asserted
            raise RuntimeError
        descriptor = proc.stdout.fileno()
        pending = b""
        total = 0
        exited_at = None
        while not self.refusal:
            # THE LEADER'S EXIT IS CHECKED ON EVERY PASS, ready or not (advisory Neon review, Q2): a descendant that
            # keeps WRITING to the inherited pipe would otherwise keep `ready` true and the one-second bound unreached.
            if _exited(proc, 0):
                exited_at = time.monotonic() if exited_at is None else exited_at
                if time.monotonic() - exited_at > 1.0:
                    break
            ready, _, _ = select.select([descriptor], [], [], 0.25)
            if ready:
                chunk = os.read(descriptor, 1 << 16)
                if not chunk:
                    break
                total += len(chunk)
                if total > _STREAM_CAP:
                    self._stop(
                        proc,
                        f"the CLI's stream exceeded {_STREAM_CAP} bytes; it was stopped",
                    )
                    break
                pending += chunk
                while b"\n" in pending and not self.refusal:
                    line, pending = pending.split(b"\n", 1)
                    if not self._event(line):
                        self._stop(proc, self.refusal)
                if len(pending) > _LINE_CAP:
                    self._stop(
                        proc,
                        f"one line of the CLI's stream exceeded {_LINE_CAP} bytes; it was stopped",
                    )
        # What a stop left unparsed (COREDEV-3650 §2.5): named after the stream's own ending, never judged.
        left = pending if self.refusal else b""
        if not self.refusal and pending.strip():
            self._event(pending)
        if not self.refusal and self.pending:
            name, index = min(self.pending)
            self._stop(
                proc,
                f"a reviewer {name!r} call (step {index[:12]}) started and never ended in the deny rule's refusal, so it "
                f"may have run ({_WRITABLE_NOTE})",
            )
        self._scan_after_stop(descriptor, left, total)
        proc.stdout.close()

    def _stop(self, proc: subprocess.Popen[bytes], reason: str) -> None:
        self.refusal = self.refusal or reason
        _kill_group(proc)

    def _scan_after_stop(self, descriptor: int, left: bytes, total: int) -> None:
        """COREDEV-3650 §2.5's post-stop scan, once a run was stopped: what its stream still held, parsed only to name.

        The complete lines a stop left unparsed, then those a drain reads (to EOF, for at most one second, within
        `_STREAM_CAP`; `_drained`), each through `_name_after_stop`, which never judges, never replaces the first
        refusal and never raises; a line still incomplete at EOF is the stream's last. Then each denied tool's step
        seen `ACTIVE`, before or after the stop, that the stream never ended. What the kill misses is §6's.
        """
        if not self.refusal:
            return
        buffered = left
        deadline = time.monotonic() + 1.0
        while True:
            *lines, buffered = buffered.split(b"\n")
            for line in lines:
                self._name_after_stop(line)
            chunk = (
                None
                if len(buffered) > _LINE_CAP
                else _drained(
                    descriptor, _STREAM_CAP - total, deadline - time.monotonic()
                )
            )
            if not chunk:
                break
            total += len(chunk)
            buffered += chunk
        if chunk == b"":
            self._name_after_stop(buffered)
        self.unrefused.extend(
            f"{name} step {_escape(index)[:12]} never ended"
            for name, index in sorted(self.pending)
        )

    def _name_after_stop(self, line: bytes) -> None:
        """One line after a stop (§2.5), parsed only to name.

        A completed read outside the workspace is recorded for its line, and a denied tool's step that ended without
        its kind's refusal is named; a line that cannot be parsed or classified is skipped.
        """
        try:
            event = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            return
        body = event.get("step_update") if isinstance(event, dict) else None
        if not isinstance(body, dict) or event.get("event") != "step_update":
            return
        tool_info = body.get("tool_info")
        info: dict[str, Any] = tool_info if isinstance(tool_info, dict) else {}
        name = str(body.get("tool_name") or info.get("name") or "")
        state = body.get("state")
        if name in _READ_TOOLS:
            output = info.get("output")
            parameters = info.get("parameters")
            given = _usable_path(
                parameters.get("Path") if isinstance(parameters, dict) else None
            )
            if state == "DONE" and isinstance(output, str) and output and given:
                real = os.path.realpath(given)
                if not _inside(real, self.workspace):
                    self.outside_reads.append(real)
        elif name in _DENIED_TOOLS:
            key = (name, str(body.get("step_index")))
            if state == "ACTIVE":
                self.pending.add(key)
                return
            self.pending.discard(key)
            if not _refused_by_rule(name, state, info):
                self.unrefused.append(
                    f"{name} step {_escape(key[1])[:12]} ended {str(state)[:20]!r}"
                )

    def _event(self, line: bytes) -> bool:  # noqa: PLR0911, PLR0912
        """Record one event; False (with `refusal` set) when the run must stop."""
        if not line.strip():
            return True
        try:
            event = json.loads(line.decode("utf-8"))
        except ValueError:
            self.refusal = "the CLI's stream carried a line that is not JSON"
            return False
        if not isinstance(event, dict):
            self.refusal = "the CLI's stream carried an event that is not an object"
            return False
        kind = event.get("event")
        # ONE init FIRST, ONE result LAST (round 8, codex note): nothing may follow the result — an earlier error must
        # not be overwritten by a later success — and the init must precede every step.
        if self.result is not None:
            self.refusal = f"the CLI's stream carried an event ({str(kind)[:40]!r}) after its result event"
            return False
        if kind == "init":
            if self.init is not None:
                self.refusal = "the CLI's stream carried two init events"
                return False
            if self.steps:
                self.refusal = "the CLI's stream carried its init event after a step"
                return False
            body = event.get("init")
            self.init = (
                dict(body, conversation_id=event.get("conversation_id"))
                if isinstance(body, dict)
                else {}
            )
        elif kind == "result":
            # (A second result needs no check of its own: every event after the first is refused above.)
            body = event.get("result")
            self.result = body if isinstance(body, dict) else {}
        elif kind == "step_update":
            step = event.get("step_update")
            step = step if isinstance(step, dict) else {}
            self.steps += 1
            if step.get("step_type") == "error_message":
                return self._broken_request(event, step)
            tool_info = step.get("tool_info")
            info: dict[str, Any] = tool_info if isinstance(tool_info, dict) else {}
            if (
                step.get("tool_name")
                and info.get("name")
                and step.get("tool_name") != info.get("name")
            ):
                self.refusal = (
                    f"a step named {str(step.get('tool_name'))[:60]!r} carries tool_info for "
                    f"{str(info.get('name'))[:60]!r}; the step rules cannot tell which tool ran"
                )
                return False
            name = str(step.get("tool_name") or info.get("name") or "")
            step_type = step.get("step_type")
            # A DELEGATE IS NOT NEON (item 5): stop at the first sign of one, before it spends the run.
            if step.get("step_type") == "subagent" or _DELEGATION.search(name):
                self.refusal = (
                    f"the reviewer delegated to a sub-agent ({name[:80] or 'subagent step'!r}); a delegate's model "
                    "is not asserted, so the run is not a review by the requested model"
                )
                return False
            self._note_answer(step)
            return self._step(
                step_type, name, step.get("state"), info, step.get("step_index")
            )
        elif kind not in _EVENT_KINDS:
            self.refusal = f"the CLI's stream carried an event of kind {str(kind)[:40]!r}, which the step rules cannot see"
            return False
        return True

    def _broken_request(self, event: dict[str, Any], step: dict[str, Any]) -> bool:
        """COREDEV-3806 §2.1: a step of the measured shape is counted and the run goes on; any other stops it."""
        self.broken += 1
        extra = [key for key in step if key not in _BROKEN_STEP_KEYS]
        beside = [key for key in event if key not in _BROKEN_EVENT_KEYS]
        seconds = step.get("duration_seconds", 0)
        if step.get("state") != "DONE":
            wrong = f"the state {str(step.get('state'))[:20]!r}"
        elif extra:
            wrong = f"the key {extra[0][:40]!r}"
        elif beside:
            wrong = f"the key {beside[0][:40]!r} beside it in its event"
        elif isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            wrong = "a 'duration_seconds' that is not a number"
        else:
            # What came before the break is no answer (§2.3); only which steps had text is remembered.
            self.answered_before |= self.texts
            self.answers = {}
            self.latest = None
            self.texts = set()
            self.not_text = self.no_number = False
            return True
        self.refusal = (
            f"the CLI reported an 'error_message' step with {wrong}; only the measured shape is recognised, so the "
            "run is refused"
        )
        return False

    def _note_answer(self, step: dict[str, Any]) -> None:
        """COREDEV-3806 §2.3: what one step event says about the answer. It judges nothing and never raises."""
        index = step.get("step_index")
        state = step.get("state")
        answers = step.get("step_type") == "agent_response"
        number = _whole(index) if answers else None
        if self.latest is not None and number != self.latest[0]:
            self.latest[1].followed = (step.get("step_type"), state)
            self.latest = None
        if not answers:
            return
        if number is not None:
            answer = self.answers.get(number)
            if answer is None:
                answer = self.answers[number] = _Answer()
                self.latest = (number, answer)
            answer.reopened = answer.reopened or answer.state == "DONE"
            answer.state = state
            answer.failed = answer.failed or state == "ERROR"
        if "text_delta" not in step:
            return
        piece = step["text_delta"]
        text = isinstance(piece, str)
        self.not_text = self.not_text or not text
        self.no_number = self.no_number or number is None
        if number is not None and text:
            self.answers[number].pieces.append(piece)
        # Steps are told apart by `str(step_index)`, as `pending` does. A list or an object can equal no step number,
        # and writing out a deep one could raise.
        if (piece or not text) and not isinstance(index, (list, dict)):
            self.texts.add(str(index))

    def _step(  # noqa: PLR0911
        self,
        step_type: object,
        name: str,
        state: object,
        info: dict[str, Any],
        index: object,
    ) -> bool:
        """The step rules (plan §2.2 item 6): True to go on, False (with `refusal` set) to stop the run."""
        if step_type in _NAMELESS_STEPS and not name:
            return True
        if step_type == "checkpoint":
            self.refusal = (
                "the CLI compacted the conversation (a 'checkpoint' step): the rest of the review would build on a "
                "summary whose model the stream does not name, so the run is refused (a review that outgrows the "
                "model's context window cannot be one Neon review)"
            )
            return False
        if step_type != "tool" or not name:
            self.refusal = (
                f"the CLI reported a step of type {str(step_type)[:40]!r} with tool {name[:80]!r}; only named tool "
                "steps, the three message types and an 'error_message' step of the measured shape are "
                "recognised, so the run is refused"
            )
            return False
        if name in _READ_TOOLS:
            return self._read(name, state, info, index)
        if name in _DENIED_TOOLS:
            if state == "ACTIVE":
                self.pending.add((name, str(index)))
                return True
            raw_error = info.get("error")
            error: dict[str, Any] = raw_error if isinstance(raw_error, dict) else {}
            refused = _DENY_PATTERN.match(str(error.get("message") or ""))
            if (
                state == "ERROR"
                and error.get("type") == "TOOL_ERROR"
                and refused is not None
                and refused.group("kind") in _DENY_KINDS[name]
            ):
                self.pending.discard((name, str(index)))
                self.tools[f"{name}(refused)"] = (
                    self.tools.get(f"{name}(refused)", 0) + 1
                )
                return True
            # Ended (its own breach), so the post-stop scan never names it as unended (COREDEV-3650 §2.5).
            self.pending.discard((name, str(index)))
            self.refusal = (
                f"a reviewer {name!r} call ended {str(state)[:20]!r} without the deny rule's refusal, so it may have "
                f"run; the permission posture did not hold ({_WRITABLE_NOTE}) — inspect before another round"
            )
            return False
        self.refusal = (
            f"the reviewer used the tool {name[:80]!r}, which is not on the review's allowlist (plan §2.2 item 6); "
            "the run is refused"
        )
        return False

    def _read(
        self, name: str, state: object, info: dict[str, Any], index: object
    ) -> bool:
        """The read branch (COREDEV-3650 §2.4): a read is admitted, and counted or recorded by how its step ended.

        `DONE` with an output (a non-empty string) is a completed read, counted as before. A `TOOL_ERROR` whose message
        is a deny rule's WHOLE refusal of kind `read_file` is counted `read_file(refused)` and recorded by its resolved
        path. A read the CLI asked to confirm, which headless mode denied, is recorded for the `denied_actions` refusal
        to name: an `ERROR` whose message says the user denied it, or a `DONE` with no output (H4). Anything else (a
        failed read, a refusal of another kind, a state no rule names) is admitted uncounted, as before.

        WHAT A VERDICT RESTS ON (§2.5): a step ending in neither `ACTIVE` nor `ERROR` completed. With an output and a
        usable `Path` it is judged here, at its event (`_completed`), and an outside one stops the run (False); any
        other is judged after the run (`_unjudged_problem`).
        """
        parameters = info.get("parameters")
        given = _usable_path(
            parameters.get("Path") if isinstance(parameters, dict) else None
        )
        step = "-" if index is None else _escape(str(index))[:12]
        if state == "DONE":
            output = info.get("output")
            if isinstance(output, str) and output:
                self.tools[name] = self.tools.get(name, 0) + 1
                if given is not None:
                    return self._completed(given)
            else:
                self.asked_reads.append((given, None, step))
            self.unjudged.append(given)
            return True
        if state != "ERROR":
            if state != "ACTIVE":
                self.unjudged.append(given)
            return True
        raw_failure = info.get("error")
        failure: dict[str, Any] = raw_failure if isinstance(raw_failure, dict) else {}
        message = str(failure.get("message") or "")
        by_rule = _DENY_PATTERN.match(message)
        if (
            by_rule is not None
            and by_rule.group("kind") == "read_file"
            and failure.get("type") == "TOOL_ERROR"
        ):
            counted = f"{name}(refused)"
            self.tools[counted] = self.tools.get(counted, 0) + 1
            self.refused_reads.append(by_rule.group("resolved") or given)
            self.refused_resolved.append(by_rule.group("resolved"))
            return True
        if _ASKED_READ_PHRASE in message:
            asked = _ASKED_READ.search(message)
            self.asked_reads.append(
                (given, (asked.group("resolved") or None) if asked else None, step)
            )
        return True

    def _completed(self, given: str) -> bool:
        """§2.5's Outside, at the event: a completed read with an output and a usable `Path`.

        Its `Path` is `realpath`'d, never joined to the workspace. Inside the workspace it is recorded for the plan-read
        check; outside (always, for the probe's empty workspace) it is recorded for its line, and the run stops at the
        first one (False, `refusal` set).
        """
        real = os.path.realpath(given)
        if _inside(real, self.workspace):
            self.read_paths.append(real)
            return True
        self.outside_reads.append(real)
        self.refusal = _outside_reason(real, self.workspace)
        return False


def _headed(path: str) -> tuple[list[tuple[str, list[str]]], str]:
    """The log's glog-headed messages, each with the header-less lines after it; (messages, "") or ([], a refusal)."""
    try:
        with Path(path).open("rb") as handle:
            raw = handle.read(_LOG_CAP + 1)
    except OSError as error:
        return [], f"could not read the CLI log {path!r}: {error}"
    if len(raw) > _LOG_CAP:
        return [], f"the CLI log exceeded {_LOG_CAP} bytes"
    messages: list[tuple[str, list[str]]] = []
    for line in raw.decode("utf-8", "replace").splitlines():
        match = _GLOG.match(line)
        if match:
            messages.append((match.group("message"), []))
        elif messages:
            messages[-1][1].append(line)
    return messages, ""


def _shown(text: str) -> str:
    """COREDEV-3806 §2.2's one mask for the CLI's own words: URLs, then addresses, then `_echo`."""
    return _echo(_SHOWN_ADDRESS.sub("<address>", _SHOWN_URL.sub("<url>", text)))


def _joined(message: str, after: list[str]) -> str:
    """§2.2: a message that a line break cut, with the header-less lines after it, each stripped, by one space each."""
    return " ".join([message, *(line.strip() for line in after[:_JOINED_LINES])])


class _BrokenRequests:
    """The log's one early reading (COREDEV-3806 §2.2, §2.4), for a stream with at least one `error_message` step."""

    def __init__(self, steps: int) -> None:
        self.steps = steps
        self.lines = 0
        self.causes: dict[str, int] = {}
        # The `Run: ` lines that are not an accepted one, and the first of them, masked.
        self.other = 0
        self.other_text = ""
        # Condition 4: what the first such line says the CLI did, and the line, masked.
        self.changed = ""
        self.changed_text = ""

    def summary(self) -> str:
        """§2.4: the counts in parentheses, the causes in the order of `_CAUSES`, then the first other text."""
        parts = [
            f"{cause}: {self.causes[cause]}"
            for cause, _pattern in _CAUSES
            if cause in self.causes
        ]
        if self.other:
            parts.append(f"other: {self.other}")
        if self.lines < self.steps:
            parts.append(f"not logged: {self.steps - self.lines}")
        elif self.lines > self.steps:
            parts.append(f"without a step: {self.lines - self.steps}")
        shown = f"; the first other: '{self.other_text}'" if self.other else ""
        return f"({', '.join(parts)}){shown}"

    def problem(self) -> str:
        """§2.2's conditions: a message of another shape or cause (1, 3), then the number (2), then condition 4."""
        if self.other:
            return (
                "the CLI log names a broken request in a shape or with a cause that is not an accepted one: "
                f"'{self.other_text}'"
            )
        if self.lines != self.steps:
            return (
                f"the stream reported {self.steps} broken request(s) and the CLI log names {self.lines}; what the "
                "difference means is unknown"
            )
        if self.changed:
            return f"the CLI {self.changed}: '{self.changed_text}'"
        return ""


def _broken_requests(path: str, steps: int) -> _BrokenRequests:
    """Read the log once, for its `Run: ` lines and condition 4's wordings.

    A log that cannot be read, or is over the cap, gives none (§2.4: every step is then `not logged`); on exit 0
    `_read_log` refuses it.
    """
    found = _BrokenRequests(steps)
    messages, _problem = _headed(path)
    for message, after in messages:
        # A message that a line break cut is shown with the lines after it (§2.2); one of the whole shape was not cut.
        change = next(
            (what for prefix, what in _CLI_CHANGES if message.startswith(prefix)), ""
        )
        if change and not found.changed:
            found.changed = change
            found.changed_text = _shown(_joined(message, after))
        if not message.startswith(_RUN_PREFIX):
            continue
        found.lines += 1
        line = _RUN_LINE.fullmatch(message)
        reason = line.group("reason") if line is not None else ""
        cause = next(
            (name for name, pattern in _REASONS if pattern.fullmatch(reason)), None
        )
        if cause is not None:
            found.causes[cause] = found.causes.get(cause, 0) + 1
            continue
        found.other += 1
        if found.other == 1:
            found.other_text = _shown(
                message if line is not None else _joined(message, after)
            )
    return found


def _answer_problem(stream: _Stream, returned: str) -> str:  # noqa: PLR0911
    """COREDEV-3806 §2.3: the answer is the one whole step after the last broken request; the first reason, or ""."""
    if stream.not_text:
        return "a piece of the answer after the last broken request is not text"
    if stream.no_number:
        return "a piece of the answer after the last broken request stands in a step without a number"
    texts = [
        (index, step) for index, step in stream.answers.items() if any(step.pieces)
    ]
    if not texts:
        return "no answer followed the last broken request"
    if len(texts) != 1:
        return f"{len(texts)} answer steps after the last broken request have text; exactly one was expected"
    index, answer = texts[0]
    if str(index) in stream.answered_before:
        return "the answer went on in a step from before a broken request"
    if answer.followed is not None:
        kind, state = answer.followed
        return (
            f"the run went on after the answer step, with a step of type {str(kind)[:40]!r} in state "
            f"{str(state)[:20]!r}"
        )
    if answer.state != "DONE":
        return f"the answer step's last state is {str(answer.state)[:20]!r}, not 'DONE'"
    if answer.failed:
        return "the answer step reported the state 'ERROR' before it ended 'DONE'"
    if answer.reopened:
        return "the answer step went on after it had ended 'DONE'"
    if "".join(answer.pieces) != returned:
        return "the response differs from the pieces of the answer step"
    return ""


def _read_log(  # noqa: PLR0911, PLR0912, PLR0913, PLR0915, PLR0917 — one return per named refusal
    path: str,
    model: str | None,
    label: str | None,
    config: str,
    workspace: str,
    deny: list[str],
) -> tuple[dict[str, Any], str]:
    """Assert the posture and version (always) and the model (for the review: `model` and `label` given).

    Returns (facts, "") or ({}, the refusal reason). The probe passes neither: it stops at model selection, so only its
    posture is asserted. `config` is the shared-settings file the adapter read (its realpath); `workspace` is the
    realpath of the working directory, the ONE workspace the Antigravity CLI may open; `deny` is the invocation's
    computed list, whose two logged forms (`_permissions_logged`) the settings line must equal.
    """
    forms = _permissions_logged(deny)
    headed, problem = _headed(path)
    if problem:
        return {}, problem
    messages = [message for message, _after in headed]

    def every(pattern: str) -> list[re.Match[str]]:
        compiled = re.compile(pattern)
        return [
            found
            for found in (compiled.match(message) for message in messages)
            if found
        ]

    def keyed(prefix: str, shape: str, what: str) -> tuple[list[re.Match[str]], str]:
        """EVERY line whose message BEGINS `prefix`, each of which must be WHOLLY `shape` (diff audit F1/F2).

        Selected by the whole shape (`every`), a line of the family with an extra tail — `Resolving model X (…)` beside
        the expected one — was never seen, so its value was never compared. Selected by the family's key instead, a
        line that does not fullmatch the measured shape refuses: what it says is unknown.
        """
        compiled = re.compile(shape)
        selected = []
        for message in messages:
            if not message.startswith(prefix):
                continue
            found = compiled.fullmatch(message)
            if found is None:
                return (
                    [],
                    f"the CLI log has an unrecognised {what} line {message[:160]!r}; what it says is unknown",
                )
            selected.append(found)
        return selected, ""

    if model is not None and label is not None:
        resolved, problem = keyed(
            "Resolving model ", r"Resolving model (\S+)", "model-resolution"
        )
        if problem:
            return {}, problem
        if not resolved:
            return (
                {},
                "the CLI log has no 'Resolving model' line, so the model the run used is unconfirmed",
            )
        wrong = sorted(
            {found.group(1)[:80] for found in resolved if found.group(1) != model}
        )
        if wrong:
            return (
                {},
                f"the CLI resolved {wrong!r}, not {model!r}; the run is not a review by the requested model",
            )
        labels, problem = keyed(
            "Propagating selected model override to backend:",
            r'Propagating selected model override to backend: label="([^"]*)"',
            "model-label",
        )
        if problem:
            return {}, problem
        if not labels:
            return (
                {},
                "the CLI log has no model-label line, so the model the run used is unconfirmed",
            )
        foreign = sorted(
            {found.group(1)[:80] for found in labels if found.group(1) != label}
        )
        if foreign:
            return {}, f"the CLI propagated model label(s) {foreign!r}, not {label!r}"
        if every(r"Failed to resolve model flag ") or every(
            r"Print mode: invalid model selection \("
        ):
            return (
                {},
                "the CLI could not resolve the requested model (it logged a model-resolution failure)",
            )
    # Keyed like the families above (delta review): a second sandbox or agent-mode line of another shape refuses.
    sandboxed, problem = keyed(
        "Print mode: enabling terminal sandbox",
        r"Print mode: enabling terminal sandbox for this session",
        "terminal-sandbox",
    )
    if problem:
        return {}, problem
    if not sandboxed:
        return {}, "the CLI log does not show the terminal sandbox enabled"
    planned, problem = keyed(
        "Print mode: applying agent mode",
        r"Print mode: applying agent mode plan",
        "agent-mode",
    )
    if problem:
        return {}, problem
    if not planned:
        return {}, "the CLI log does not show plan mode applied"
    if every(r"Print mode: --mode \S+ is unavailable \(terminal sandbox unavailable\)"):
        return {}, "the CLI reported its terminal sandbox unavailable"
    settings, problem = keyed(
        "CLI settings initialized:",
        r"CLI settings initialized: permissions=(.*), toolPermission=(\S+)",
        "permission-settings",
    )
    if problem:
        return {}, problem
    if not settings:
        return {}, "the CLI log does not show the session's permission settings"
    for found in settings:
        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:
            # The computed forms are long (a rule per sibling), so the reason names where the line departs from the
            # closer one instead of printing either whole; it stays one line.
            return {}, _posture_refusal(found.group(1), found.group(2), deny)
    # THE GRANTS-V2 MIGRATION'S STATE (COREDEV-3641 §2.1, G4, G22). Form B is the raw rules too (G5), so it cannot show
    # what a switched-on grants-v2 migration did to them, and that migration may switch on with no new version
    # (inferred). Every measured 1.5.26 log, probes included, has the CLI's migration manager log both grants-v2 IDs as
    # disabled, at start-up and again after sign-in; no 1.5.21 or 1.5.22 log names either ID. Those lines show only that
    # THIS process skipped the migration, not that none has touched the stores. Keyed on the grants-v2 prefix, which
    # leaves out the other IDs' migration lines every log carries (G22): any line of the family but the disabled one
    # refuses (`is enabled`, `already has status …`, the manager's other formats, a new suffix), for either ID and under
    # EITHER form, in the probe's log as in the review's.
    migrations, problem = keyed(
        "Migration [MIGRATION_ID_PERMISSION_GRANTS_V2",
        r"Migration \[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\] is disabled, skipping entirely",
        "grants-v2 migration",
    )
    if problem:
        return {}, problem
    # Form B is accepted only beside both IDs' disabled lines, each ID at least once (one ID's lines do not stand in for
    # the other's). ANY accepted settings line of form B (the set's second string) requires them: every record is read,
    # never only the loop's last. Form A requires neither, so 1.5.21 and 1.5.22 logs stay valid. NOT guarded by
    # `model`, unlike the project-grants check below: the probe's process logs these lines too, so a switched-on
    # migration it logs stops the round before the review starts.
    form_b = any(found.group(1) in forms[1:] for found in settings)
    disabled = {found.group(1) for found in migrations}
    missing = [
        identifier
        for identifier in (
            "MIGRATION_ID_PERMISSION_GRANTS_V2",
            "MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP",
        )
        if identifier not in disabled
    ]
    if form_b and missing:
        return {}, (
            "the grants-v2 migration's state is unconfirmed: the session's permissions carry V2Migrated:false, and "
            f"the CLI log has no disabled-migration line for {', '.join(missing)}"
        )
    # A RULE THE CLI COULD NOT PARSE IS DROPPED, not rejected (F31: `permission_grant_store.go] ignoring invalid deny
    # entry "<rule>": invalid grant string`, a W line in the REVIEW's log; the probe still logs no such warning,
    # COREDEV-3641 G5 and G16). The settings line above is the RAW strings, so this is the deny rules' parse evidence.
    # It is no longer the only rule-parse evidence a log can carry: from 1.5.26 the probe validates `unsandboxed` rules
    # and warns about them (G5), a warning the shipped settings never draw and nothing here asserts (COREDEV-3641 §6).
    # Anchored at the message start, glog-headed lines only, so a quoted copy (a monitor's reason quoting this plan)
    # cannot trip it.
    if every(r"ignoring invalid deny entry "):
        return (
            {},
            "the CLI ignored a deny rule it could not parse, so commands or writes may not be denied",
        )
    # THE SHARED SETTINGS AGY READ (pre-gate review, critic): written once in EVERY log, probe included, naming the file
    # (F27, corrected). Required present, exactly once, naming the file `_stored_grants` read — the link between the
    # adapter's read and agy's. The family has a THIRD format in 1.5.22 (delta review: the binary's own strings), logged
    # whenever the operator's global settings turn AI credits on: `inherited useG1Credits=true from %s`. It says
    # nothing about permissions, so it is recognised and not counted — refusing it voided every such operator's round.
    shared, problem = keyed(
        "applyUserSettings:",
        r"applyUserSettings: (?:inherited useG1Credits=true|no shared config permissions|stored shared config "
        r"permissions: allow=(\d+) deny=\d+ ask=(\d+)) from (.+)",
        "shared-settings",
    )
    if problem:
        return {}, problem
    shared = [
        found
        for found in shared
        if not found.group(0).startswith("applyUserSettings: inherited ")
    ]
    if not shared:
        return (
            {},
            "the CLI log has no shared-settings line, so which settings it read is unconfirmed",
        )
    if len(shared) > 1:
        return (
            {},
            f"the CLI log has {len(shared)} shared-settings lines; exactly one was expected",
        )
    for found in shared:
        if found.group(1) not in (None, "0") or found.group(2) not in (None, "0"):
            return {}, (
                f"the operator's Antigravity settings grant {found.group(1)} allow and {found.group(2)} ask "
                "permission rule(s) to every run, which widens the reviewer; remove them (userSettings."
                "globalPermissionGrants in the CLI's config.json) to run the gate"
            )
        if os.path.realpath(found.group(3)) != config:
            return (
                {},
                f"the CLI read its shared settings from {found.group(3)[:160]!r}, not {config!r}, which was checked",
            )
    # THE WORKSPACE AGY OPENED (pre-gate review, critic): exactly one, and it is this run's working directory — the
    # disposable copy, or the preflight's scratch directory. The file tools read the workspace and auto-deny the rest.
    # Keyed (delta review): the measured line WHOLLY, so a field after `workspaceDirs=[…]` (another directory) refuses.
    opened, problem = keyed(
        "Creating CLI server backend:",
        r"Creating CLI server backend: product=antigravity workspaceDirs=\[([^\]]*)\] appDataDir=.+ "
        r"languageServer=(?:true|false) codeAssist=(?:true|false)",
        "workspace",
    )
    if problem:
        return {}, problem
    if not opened:
        return (
            {},
            "the CLI log has no workspace line, so the workspace it opened is unconfirmed",
        )
    if len(opened) > 1:
        return (
            {},
            f"the CLI log has {len(opened)} workspace lines; exactly one was expected",
        )
    for found in opened:
        if found.group(1) != workspace:
            return (
                {},
                f"the CLI opened workspace(s) [{found.group(1)[:160]!r}]; exactly [{workspace!r}] was expected",
            )
    # THE PROJECT'S GRANTS, by the binary's two formats (agy 1.5.22: `no grants for project %q, cleared project
    # permissions` and `stored %d allow, %d deny grants from project %q`). The rule is the stores' rule (diff audit
    # E2): `deny` only narrows, so a deny-only project runs, and an allow count above zero refuses. (`ask` is not
    # counted in the line; `_stored_grants` refuses it in the project's file before anything runs.)
    projects, problem = keyed(
        "ApplyProjectPermissionGrants:",
        r'ApplyProjectPermissionGrants: (?:no grants for project "(?:[^"\\]|\\.)*", cleared project permissions'
        r'|stored (\d+) allow, \d+ deny grants from project "(?:[^"\\]|\\.)*")',
        "project-grants",
    )
    if problem:
        return {}, problem
    # PRESENT IN THE REVIEW'S LOG (round 5, codex Q2): the CLI applies a project's grants after model selection, so the
    # probe never logs this line, and the review always does.
    if model is not None and not projects:
        return (
            {},
            "the CLI log does not show the project's permission grants being applied",
        )
    for found in projects:
        if found.group(1) is not None and int(found.group(1)) > 0:
            return (
                {},
                f"the operator's Antigravity project settings grant permissions: {found.group(0)[:200]!r}",
            )
    versioned, problem = keyed(
        "Language server version:", r"Language server version: (\S+)", "version"
    )
    if problem:
        return {}, problem
    versions = {found.group(1) for found in versioned}
    if len(versions) != 1:
        return (
            {},
            f"the CLI log names {len(versions)} versions; exactly one was expected",
        )
    version = versions.pop()
    parsed = _version(version)
    if parsed is None or parsed < _MIN_VERSION:
        minimum = ".".join(str(part) for part in _MIN_VERSION)
        return (
            {},
            f"the CLI is version {version[:40]!r}; the arm requires at least {minimum}",
        )
    auth = next(
        (found.group(1) for found in every(r"applyAuthResult: .*authMethod=(\w+)")), "-"
    )
    # THE HOOKS LINES, KEYED AS A FAMILY (COREDEV-3650 §2.5): each must be WHOLLY the measured shape, or what it says is
    # unknown; the refusal echoes the CLI's line through renderer steps 3-4 (§2.4). Their (N, K) pairs, a set, go to
    # `_review`, which requires the probe's and the review's to be equal; `hooks=` stays the largest N (H18).
    pairs: set[tuple[int, int]] = set()
    for message in messages:
        if not _HOOKS_FAMILY.match(message):
            continue
        hooked = _HOOKS_SHAPE.fullmatch(message)
        if hooked is None:
            return {}, (
                f"the CLI log has an unrecognised hooks line '{_echo(message)}' (CLI-supplied, rendered); what it "
                "says is unknown"
            )
        pairs.add((int(hooked.group(1)), int(hooked.group(2))))
    hooks = max((named for named, _files in pairs), default=0)
    return {
        "version": version,
        "auth": auth[:40],
        "hooks": hooks,
        "hook_pairs": pairs,
    }, ""


# Keys, normalized (lower case, no `_`), that must appear ONLY in their canonical spelling: protojson accepts both
# `permissionGrants` and `permission_grants`, and the adapter reads the former (pre-gate review, critic).
_GRANT_KEYS = {
    "usersettings": "userSettings",
    "globalpermissiongrants": "globalPermissionGrants",
    "permissiongrants": "permissionGrants",
    # `settings.json`'s own grants (diff audit F28). agy looks the key up exactly (delta review: a map lookup), so a
    # case variant grants nothing there; refusing it costs nothing and does not rest on that measurement.
    "permissions": "permissions",
}
# The fields a grants object may hold (F27, measured stores): anything else is a shape the adapter cannot judge.
_GRANT_FIELDS = frozenset({"allow", "ask", "deny", "v2Migrated"})
# Persisted settings that WIDEN what the reviewer reaches, by normalized key, wherever they appear in a store the adapter
# reads (pre-gate review, critic; diff audit E1: every one is a settings field of the agy 1.5.22 binary). A truthy value
# of these refuses: non-workspace file access (two spellings of it), extra workspace folders, an allowed-commands list,
# and network access from the terminal sandbox.
_WIDENING_KEYS = (
    "allownonworkspaceaccess",
    "workspacefolders",
    "allowagentaccessnonworkspacefiles",
    "allowedcommands",
    "sandboxallownetwork",
)
# The terminal sandbox switched OFF refuses (`false`, `0`, or a false-like string): the review's posture is the sandbox.
_SANDBOX_SWITCH = "enableterminalsandbox"
_FALSE_WORDS = frozenset({"false", "0", "no", "off", "disabled"})
# The non-workspace file-access policy refuses unless empty or its proto default (an upper-case form ending
# `UNSPECIFIED`): the values that widen are not measured, so only the default is known to grant nothing.
_ACCESS_POLICY = "nonworkspacefileaccesspolicy"


def _widens(normal: str, value: object) -> bool:
    """True when the setting `normal` (a normalized key) with `value` widens what the reviewer reaches (E1)."""
    if normal in _WIDENING_KEYS:
        return bool(value)
    if normal == _SANDBOX_SWITCH:
        if isinstance(value, str):
            return value.strip().lower() in _FALSE_WORDS
        # `false`, or a number equal to 0 (a bool is an int, so `true` is not one).
        return isinstance(value, (int, float)) and value == 0
    if normal == _ACCESS_POLICY:
        unset = value is None or (isinstance(value, (str, list, dict)) and not value)
        return not unset and not str(value).upper().endswith("UNSPECIFIED")
    return False


def _stored_grants(gemini: Path) -> str:  # noqa: PLR0911, PLR0912
    """'' when the CLI's stored settings grant and widen nothing; otherwise the refusal reason (plan §2.2 item 7, F16).

    The stores, read without running the CLI: `config/config.json`'s `userSettings.globalPermissionGrants` (every run;
    the file must exist — its path is what the CLI's log must name, item 9), each `config/projects/*.json`'s
    `permissionGrants` (a project's runs; every project is read, since one bound to a parent folder would apply), and
    `antigravity-cli/settings.json`'s `permissions`. An `allow` or `ask` list that is not empty refuses; `deny` only narrows. A grant
    key in a non-canonical spelling, a widening setting (`_widens`: non-workspace file access, extra workspace folders,
    allowed commands, a networked or disabled terminal sandbox) set anywhere, or a file that cannot be read as JSON
    refuses: what it grants is then unknown.
    """
    config = gemini / "config"
    if not (config / "config.json").is_file():
        return (
            f"the CLI's shared settings {str(config / 'config.json')!r} do not exist; run the Antigravity CLI once interactively to "
            "create them, so the grants every run gets can be checked"
        )
    sources: list[tuple[Path, tuple[str, ...]]] = [
        (config / "config.json", ("userSettings", "globalPermissionGrants"))
    ]
    projects = config / "projects"
    if projects.is_dir():
        sources += [
            (path, ("permissionGrants",)) for path in sorted(projects.glob("*.json"))
        ]
    # `settings.json`'s `permissions` are held to the grant rule too (diff audit, F28): the CLI's own changelog says
    # headless runs honour the policies persisted there, permissions included, and that a project's grants take
    # precedence over them — so they are grants like the others, whether or not the logged settings line shows them.
    settings = gemini / "antigravity-cli" / "settings.json"
    if settings.exists():
        sources.append((settings, ("permissions",)))
    for path, keys in sources:
        try:
            node = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            return f"the CLI's settings file {str(path)!r} could not be read ({error}); its permission grants are unknown"
        problem = _scan_store(path, node)
        if problem:
            return problem
        # A PROJECT'S OWN `settings` apply after the probe stops, like its grants, and their effect is unmeasured: a
        # non-empty one refuses until a live cell has measured it (final check).
        if (
            keys == ("permissionGrants",)
            and isinstance(node, dict)
            and node.get("settings")
        ):
            return f"{str(path)!r} carries project settings, whose effect on the reviewer is unmeasured; refusing"
        if not keys:
            continue
        for key in keys:
            node = node.get(key) if isinstance(node, dict) else None
        if node is None:
            continue
        # AGY 1.5.22 NESTS THE GRANT OBJECT (plan F35: a project file it wrote holds `permissionGrants:
        # {permissionGrants: {}}`). Each nested level is held to the same fields — the nested key aside — and to the
        # same rule: no `allow`, no `ask`. Deeper than four levels is not a measured shape and refuses.
        levels: list[Any] = []
        while (
            isinstance(node, dict)
            and "permissionGrants" in node
            and keys == ("permissionGrants",)
            and len(levels) < _GRANT_NESTING_LIMIT
        ):
            levels.append(
                {key: value for key, value in node.items() if key != "permissionGrants"}
            )
            node = node["permissionGrants"]
        levels.append(node)
        for level in levels:
            if not isinstance(level, dict) or set(level) - _GRANT_FIELDS:
                return f"{str(path)!r} has grants in an unrecognised shape; refusing rather than guessing what they allow"
            for kind in ("allow", "ask"):
                granted = level.get(kind)
                if granted:
                    return (
                        f"{str(path)!r} grants {kind} {json.dumps(granted)[:200]} to the CLI's runs, which widens the "
                        "reviewer; remove them to run the gate"
                    )
    return ""


def _scan_store(path: Path, node: object) -> str:
    """'' unless the store spells a grant key non-canonically or sets a widening setting anywhere in it."""
    stack = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
            continue
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            normal = str(key).lower().replace("_", "")
            canonical = _GRANT_KEYS.get(normal)
            if canonical is not None and key != canonical:
                return f"{str(path)!r} spells a grant field {str(key)[:60]!r}; refusing rather than guessing what it grants"
            if _widens(normal, value):
                return (
                    f"{str(path)!r} sets {str(key)[:60]!r}, which widens what the reviewer reaches (its file tools, "
                    "commands or sandbox); remove it to run the gate"
                )
            stack.append(value)
    return ""


def _presets(config: Path) -> str:
    """The operator's Antigravity CLI presets F12 and F29-F31 were measured under, for the `.diag` summary (not asserted)."""
    try:
        settings = (
            json.loads(config.read_text(encoding="utf-8")).get("userSettings") or {}
        )
    except (OSError, ValueError, AttributeError):
        return "-"
    names = (
        "permissionPreset",
        "autoExecutionPolicy",
        "artifactReviewMode",
        "browserJsExecutionPolicy",
    )
    return "/".join(
        str(settings.get(name, "-")).rsplit("_", 1)[-1][:20] for name in names
    )


def _version(text: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(part) for part in match.groups()) if match else None


def _cli_env() -> dict[str, str] | None:
    """The CLI's environment: the allowlist, nothing else, and two pinned values.

    No-bytecode for the commands it runs, and the compaction threshold (`_COMPACT_OVERRIDE`, never inherited: the
    allowlist drops the operator's own).
    """
    env = {key: os.environ[key] for key in _ENV_ALLOWED if key in os.environ}
    # AN UNSET OR EMPTY TMPDIR MEANS /tmp (codex diff review, P2), as it does for the location rule the harness applied
    # first (`${TMPDIR:-/tmp}`): refusing it made every round fail where TMPDIR is commonly unset (Linux). (B108: the
    # CLI's temporary directory, already a reviewer-writable root.)
    if not env.get("TMPDIR"):
        env["TMPDIR"] = "/tmp"  # nosec B108
    for key in ("HOME", "PATH", "TMPDIR"):
        if not Path(env.get(key, "")).is_absolute():
            return None
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env[_COMPACT_OVERRIDE[0]] = _COMPACT_OVERRIDE[1]
    return env


# The Antigravity CLI's executable name: the one shipped line that names it (`test_agy_recipe_gate`).
_CLI_NAME = "agy"


def _resolve_cli(
    trees: list[Path], roots: list[Path], inside: Callable[[str, str], bool]
) -> tuple[str, str] | None:
    """The CLI the review runs: an absolute PATH entry's executable whose real file is outside every reviewed tree.

    The same rule as the gemini-cli adapter's `_resolve_cli`: relative entries are skipped, every candidate is
    resolved to its real file and skipped if that is inside a reviewed tree, and the real file is what runs. Inside
    is the location rule's own predicate, which also compares by identity: a case alias of a tree or root (APFS is
    case-insensitive by default) is inside it (codex diff review, P2).
    """
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry or not Path(entry).is_absolute():
            continue
        candidate = Path(os.path.realpath(Path(entry) / _CLI_NAME))
        if any(inside(str(candidate), str(tree)) for tree in trees):
            continue
        # NOR FROM A REVIEWER-WRITABLE ROOT (round 2, codex Q1; revision 8): a command could write there (plan F28), so
        # a CLI resolving into one — through a symlink in a kept PATH directory, say — could be replaced between rounds.
        if any(inside(str(candidate), str(root)) for root in roots):
            continue
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(Path(entry) / _CLI_NAME), str(candidate)
    return None


def _strip_ansi(text: str) -> str | None:
    """Remove ANSI escape sequences with `pty-capture.py`'s own `ANSI_RE` — the ONE definition (plan §2.2 item 10).

    The answer no longer passes through the PTY, whose capture stripped them (round 12), so the adapter applies the
    capture's exact pattern itself. Loaded by path from the plugin's own `scripts/`; unloadable refuses the run.
    """
    capture = Path(__file__).resolve().parent.parent / "pty-capture.py"
    try:
        spec = importlib.util.spec_from_file_location("pty_capture", capture)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        pattern: re.Pattern[bytes] = module.ANSI_RE
    except (OSError, ImportError, AttributeError, SyntaxError):
        return None
    return pattern.sub(b"", text.encode("utf-8")).decode("utf-8")


def _location_rule() -> tuple[list[Path], Callable[[str, str], bool]] | None:
    """The reviewer-writable roots (plan §2.3 item 1) and the containment predicate, from `antigravity-location.py`.

    THE ONE LIST and THE ONE PREDICATE live in the helper beside this file; this adapter loads both rather than keep a
    copy that could drift.
    """
    helper = Path(__file__).resolve().with_name("antigravity-location.py")
    try:
        spec = importlib.util.spec_from_file_location("antigravity_location", helper)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        roots = module.writable_roots(
            os.path.realpath(os.environ.get("HOME", "/")),
            os.environ.get("TMPDIR")
            or "/tmp",  # nosec B108 — names a root to refuse; nothing is written there
            os.environ.get("XDG_CACHE_HOME", ""),
        )
        inside = module.inside
    except (OSError, ImportError, AttributeError, SyntaxError):
        return None
    return [Path(root) for root in roots], inside


def _identity(cli: str) -> tuple[int, ...] | None:
    """The CLI file's identity, so the probe and the review are shown to run the SAME binary (F22: the CLI auto-updates)."""
    try:
        # `os.stat`, not `Path.stat`: `Path('')` would stat the working directory.
        info = os.stat(cli)  # noqa: PTH116
    except OSError:
        return None
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _drain_stderr(proc: subprocess.Popen[bytes], capped: threading.Event) -> None:
    """Copy the CLI's stderr into the diagnostics file (fd 2), stopping and killing the CLI past `_STDERR_CAP`."""
    if proc.stderr is None:
        return
    written = 0
    while True:
        chunk = os.read(proc.stderr.fileno(), 1 << 16)
        if not chunk:
            break
        if written + len(chunk) > _STDERR_CAP:
            capped.set()
            _kill_group(proc)
            break
        try:
            os.write(2, chunk)
        except OSError:
            _kill_group(proc)
            break
        written += len(chunk)
    proc.stderr.close()


def _sweep() -> None:
    """Kill and reap every CLI process group this adapter started and has not reaped (bounded: 5 s per run)."""
    for proc in _ACTIVE.copy():  # a copy: `_reap` takes each one out of `_ACTIVE`
        _kill_group(proc)
        _reap(proc, 5)


def _on_signal(signum: int, _frame: object) -> None:
    """The PTY wrapper is stopping this adapter (timeout, cancellation): take the CLI's group down first."""
    if _LAUNCHING:
        _PENDING.append(signum)
        return
    _sweep()
    os._exit(128 + signum)


# A SIGNAL DURING THE LAUNCH IS DEFERRED (COREDEV-3527 round 13): between `Popen` returning and the CLI being tracked,
# a sweep would miss it — and in its own session it is out of the PTY's reach — so the handler records the signal and
# `_end_launch` acts on it once the CLI is tracked.
_LAUNCHING = False
_PENDING: list[int] = []


def _begin_launch() -> None:
    global _LAUNCHING  # noqa: PLW0603 — the one flag the signal handler reads
    _LAUNCHING = True


def _end_launch() -> None:
    """The CLI is tracked (or never started): act on a signal that arrived meanwhile."""
    global _LAUNCHING  # noqa: PLW0603
    _LAUNCHING = False
    if _PENDING:
        _on_signal(_PENDING[0], None)


# THE GROUP IS SIGNALLED ONLY WHILE ITS LEADER IS UNREAPED (PR #127 review). A reaped leader frees its pid, and once
# nothing is left in its session the number can go to a new process that leads its own group, so a `killpg` sent after
# the reap could SIGKILL a stranger. An exited but unreaped leader (a zombie) keeps the number reserved, as a pid and as
# the group's id. So `_exited` learns of the exit without reaping; `_kill_group` signals only a CLI still in `_ACTIVE`;
# and `_reap`, the one place a CLI is reaped, first takes it out of `_ACTIVE` under the lock every killer holds (this
# thread, the stderr drain, the signal sweep). Re-entrant, because the sweep runs in a signal handler on a thread that
# may already hold it. The leader is its session's leader, so it cannot leave the group: `killpg` always reaches it.
_GROUP_LOCK = threading.RLock()


def _reap_only_here() -> None:
    """Make `_reap` the only thing that can reap the CLI: SIGCHLD back to its default before the launch.

    On Linux an ignored SIGCHLD survives exec, and with it the kernel reaps every child the moment it exits (PR #127
    review). The leader's pid is then free before its group is signalled, `waitid` fails with ECHILD (read as "still
    running", so the reader waited out a descendant holding its stdout), and Popen reads the lost status as 0. macOS
    keeps an inherited SIG_IGN but not the reaping (measured: only a process that ignores SIGCHLD itself gets it, and
    this one never does), so there the reset is defence in depth. The default keeps an exited leader a zombie until
    `_reap`.
    """
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)


def _kill_group(proc: subprocess.Popen[bytes]) -> None:
    """Kill the CLI's whole process group (it was started in its own session), so a delegate it spawned dies too."""
    with _GROUP_LOCK:
        if proc not in _ACTIVE:
            return  # reaped, or being reaped: its pid may already name a stranger's group
        with contextlib.suppress(OSError):
            os.killpg(proc.pid, signal.SIGKILL)


def _reap(proc: subprocess.Popen[bytes], timeout: float | None) -> None:
    """Close the CLI's group to every killer, then reap its leader (waiting at most `timeout` seconds)."""
    with _GROUP_LOCK:
        if proc in _ACTIVE:
            _ACTIVE.remove(proc)
    with contextlib.suppress(Exception):
        proc.wait(timeout=timeout)


def _exited(proc: subprocess.Popen[bytes], timeout: float | None) -> bool:
    """Whether the CLI's leader has exited, waiting at most `timeout` seconds (None: until it does), WITHOUT reaping it.

    Never called once the leader is reaped (its pid could then be a stranger's).
    """
    try:
        return _wait_unreaped(proc.pid, timeout)
    except OSError:
        return False  # unknown: the caller kills the group, safe because only `_reap` reaps (`_reap_only_here`)


# macOS's stock Python 3.9 has no `os.waitid`. Its kqueue reports the exit (NOTE_EXIT, or ESRCH on registering for a
# leader that is already a zombie) and leaves the zombie in place (measured on 3.9.6 and 3.14). Chosen by platform at
# import, so the type checker reads only the branch that exists where it runs.
if sys.platform == "darwin":

    def _wait_unreaped(pid: int, timeout: float | None) -> bool:
        """kqueue: True once `pid` has exited (or is already a zombie); False if `timeout` passes first."""
        queue = select.kqueue()
        try:
            event = select.kevent(
                pid,
                filter=select.KQ_FILTER_PROC,
                flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                fflags=select.KQ_NOTE_EXIT,
            )
            fired = queue.control([event], 1, timeout)
        finally:
            queue.close()
        return any(
            not (each.flags & select.KQ_EV_ERROR) or each.data == errno.ESRCH
            for each in fired
        )

else:

    def _wait_unreaped(pid: int, timeout: float | None) -> bool:
        """`waitid` with WNOWAIT, polled: True once `pid` has exited; False if `timeout` passes first."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(0.05)
        return True


def _write_response(path: str, text: str) -> bool:
    """Write the validated answer to `path` through ONE exclusive, no-follow 0600 descriptor, flushed to disk.

    THE ANSWER NEVER GOES TO THE PTY (COREDEV-3527 plan §2.3; rounds 12-13, codex Q1). The PTY's capture ends BEFORE
    the harness has checked the trees, so it is diagnostics only — a scratch file, never the transcript — and the
    harness publishes this file onto the transcript only after every post-run check has passed.
    """
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError:
        return False
    try:
        payload = text.encode("utf-8")
        written = 0
        while written < len(payload):
            written += os.write(descriptor, payload[written:])
        os.fsync(descriptor)
    except OSError:
        return False
    finally:
        os.close(descriptor)
    return True


def _create_exclusive(path: str) -> bool:
    """Create `path` empty through one exclusive, no-follow descriptor (a pre-existing entry of any kind refuses)."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError:
        return False
    os.close(descriptor)
    return True


def _redirect_stderr(path: str) -> bool:
    """Create `path` through ONE exclusive, no-follow descriptor and make it this process's stderr (fd 2)."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError:
        return False
    sys.stderr.flush()
    os.dup2(descriptor, 2)
    os.close(descriptor)
    return True


def _fail(reason: str, status: int = 4) -> int:
    """Report a refused run on ONE line, to stderr (the diagnostics file), and return its status."""
    with contextlib.suppress(OSError):
        print(
            f"GEMINI ARM FAILED [{_REQUESTED!r}] — "
            + reason.replace("\n", " ").replace("\r", " "),
            file=sys.stderr,
        )
    return status


if __name__ == "__main__":
    sys.exit(main())
