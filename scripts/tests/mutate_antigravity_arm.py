#!/usr/bin/env python3
"""The executed mutant table for the Gemini arm's ANTIGRAVITY backend (COREDEV-3527 plan §4).

Each mutant deletes or weakens ONE control in the shipped scripts, and the cells it names must go RED. An anchor that
does not match exactly once is reported as OPERATOR BROKEN, never as a kill, so a no-op mutation cannot pass. Every
file is restored byte-for-byte after each mutant (the digest is asserted).

A BASELINE RUNS FIRST (round 2, codex Q2): every cell the selected mutants name is run unmutated, and the table aborts
unless they all pass — a broken fixture would otherwise be scored as a killed mutant.

Not a unittest module (it is not named `test_*`): it re-runs suites once per mutant, so it is run by hand before a
change to the arm ships, and its output is recorded in the PR.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py <repo root> [mutant name ...]
Exit:  0 every mutant was killed · 1 a mutant survived or an anchor was broken · 2 the baseline failed
"""

from __future__ import annotations

import hashlib
import os
import subprocess  # nosec B404 — re-runs this interpreter's unittest with fixed arguments
import sys
from pathlib import Path

A = "scripts/review/antigravity-review-run.py"
H = "scripts/review/isolated-gemini-review.sh"
W = "scripts/review/capture-gemini-review.sh"
E = "scripts/review/reviewer-env.sh"
L = "scripts/review/antigravity-location.py"
G = "scripts/review/stage-prompt.py"
F = "scripts/review/tree-fingerprint.sh"
T = "scripts.tests.test_antigravity_arm."
A2 = T + "A2NothingUnvalidatedReachesTheTranscript"
A3 = T + "A3TheTranscriptIsTheResponse"
A2B = T + "A2bTheSettingsProbeGatesTheReview"
MUTANTS = [
    # --- the adapter: model and posture assertions (A2) ---
    (
        "resolve lines not compared",
        A,
        '        if wrong:\n            return (\n                {},\n                f"the CLI resolved',
        '        if False:\n            return (\n                {},\n                f"the CLI resolved',
        [A2 + ".test_a_resolve_line_naming_another_model"],
    ),
    (
        "missing resolve line allowed",
        A,
        "        if not resolved:\n",
        "        if False:\n",
        [A2 + ".test_no_resolve_line"],
    ),
    (
        "labels not compared",
        A,
        '        if foreign:\n            return {}, f"the CLI propagated',
        '        if False:\n            return {}, f"the CLI propagated',
        [
            A2 + ".test_a_foreign_label",
            A2 + ".test_a_forged_label_inside_a_monitor_reason_does_not_pass",
        ],
    ),
    (
        "missing label line allowed",
        A,
        "        if not labels:\n",
        "        if False:\n",
        [A2 + ".test_no_label_line"],
    ),
    (
        "labels compared on substring",
        A,
        "for found in labels if found.group(1) != label}",
        "for found in labels if label not in found.group(1)}",
        [
            A2 + ".test_a_foreign_label",
            A2 + ".test_a_label_that_merely_contains_the_expected_one",
        ],
    ),
    (
        "glog header not required",
        A,
        '_GLOG = re.compile(\n    r"\\A[IWEF]\\d{4} \\d\\d:\\d\\d:\\d\\d\\.\\d+ +\\d+ [\\w.-]+\\.go:\\d+\\] (?P<message>.*)\\Z"\n)',
        '_GLOG = re.compile(\n    r"\\A.*?\\] (?P<message>.*)\\Z"\n)',
        [
            A2 + ".test_a_forged_label_inside_a_monitor_reason_does_not_pass",
            A2 + ".test_a_header_less_label_line_cannot_stand_in_for_a_missing_one",
        ],
    ),
    (
        "sandbox line not required",
        A,
        '    if not every(r"Print mode: enabling terminal sandbox for this session\\Z"):',
        "    if False:",
        [A2 + ".test_no_sandbox_line"],
    ),
    (
        "plan mode line not required",
        A,
        '    if not every(r"Print mode: applying agent mode plan\\Z"):',
        "    if False:",
        [A2 + ".test_no_plan_mode_line"],
    ),
    (
        "logged permissions not checked",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) != _PERMISSIONS_LOGGED:",
        "        if False:",
        [
            A2 + ".test_logged_tool_permission_not_proceed_in_sandbox",
            A2 + ".test_logged_permissions_without_any_rule",
        ],
    ),
    # --- revision 7 and 8: no reviewer command, the step allowlist, the total cap (plan §2.2 items 6 and 9) ---
    # --- revision 8: commands AND writes denied by rule; the step rules; families; stores; the same binary ---
    # --- the final check: whole-message refusals, anchored absence checks, events, families, stores ---
    # --- round 12: the publication boundary — the answer reaches the transcript only after every check ---
    (
        "publication skipped",
        H,
        'if [[ ${RC} -eq 0 ]]; then\n\tif ! python3 - "${OUT}.response" "${OUT}" <<\'PY\'; then',
        'if false; then\n\tif ! python3 - "${OUT}.response" "${OUT}" <<\'PY\'; then',
        [
            T + "A1IsolationStillCatchesAWriter.test_a_clean_round",
            T
            + "A10RefusedRoundsAreMissing.test_a_clean_round_publishes_the_held_answer",
        ],
    ),
    (
        "answer printed to the PTY too",
        A,
        "    if not _write_response(args.response, answer):",
        "    sys.stdout.write(response)\n    if not _write_response(args.response, answer):",
        [
            A2 + ".test_the_valid_base_run_passes",
            T
            + "A10RefusedRoundsAreMissing.test_a_clean_round_publishes_the_held_answer",
        ],
    ),
    (
        "fallback answer printed to the PTY too",
        "scripts/review/gemini-review-run.py",
        "    if not _write_response(args.response, answer):",
        "    sys.stdout.write(response)\n    if not _write_response(args.response, answer):",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_fallback_cli_has_no_route_to_the_pty"
        ],
    ),
    (
        "cli attached to the pty session",
        A,
        "start_new_session=True",
        "start_new_session=False",
        [T + "A10RefusedRoundsAreMissing.test_the_cli_has_no_route_to_the_pty"],
    ),
    (
        "published answer older than its launch",
        H,
        "os.replace(source, leaf)\n",
        "os.replace(source, leaf)\nos.utime(leaf, (0, 0))\n",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_published_round_persists_and_passes_the_gate"
        ],
    ),
    (
        "ansi kept by the adapter",
        A,
        "    response = stripped\n",
        "    response = response\n",
        [
            A3 + ".test_normalization",
            T
            + "A10RefusedRoundsAreMissing.test_the_published_transcript_has_no_ansi_escapes_on_either_backend",
        ],
    ),
    (
        "ansi kept by the fallback adapter",
        "scripts/review/gemini-review-run.py",
        "    response = stripped\n",
        "    response = response\n",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_published_transcript_has_no_ansi_escapes_on_either_backend"
        ],
    ),
    (
        "unloadable ansi pattern accepted",
        A,
        "    if stripped is None:\n",
        "    if False:\n",
        [A3 + ".test_an_unloadable_ansi_pattern_refuses"],
    ),
    (
        "response pre-check skipped",
        H,
        'if [[ -e "${OUT}.response" ]] || [[ -L "${OUT}.response" ]]; then',
        "if false; then",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_harness_refuses_a_pre_existing_response_entry"
        ],
    ),
    (
        "response written through an existing entry",
        A,
        'only after every post-run check has passed.\n    """\n    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)',
        'only after every post-run check has passed.\n    """\n    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)',
        [A3 + ".test_a_pre_existing_response_entry_is_never_written_through"],
    ),
    (
        "publication of any entry kind",
        H,
        "if not stat.S_ISREG(held.st_mode) or held.st_uid != os.getuid() or held.st_size == 0:",
        "if False:",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_response_swapped_for_a_link_or_an_empty_file_is_not_published",
            T + "A10RefusedRoundsAreMissing.test_an_emptied_response_is_not_published",
        ],
    ),
    # --- round 13, codex Q1: the fallback CLI isolated; the leaf written by publication alone ---
    (
        "fallback cli in the pty's session",
        "scripts/review/gemini-review-run.py",
        "            env=_cli_env(),\n            start_new_session=True,\n",
        "            env=_cli_env(),\n",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_fallback_cli_has_no_route_to_the_pty"
        ],
    ),
    (
        "fallback cli reads the pty as stdin",
        "scripts/review/gemini-review-run.py",
        "            stdin=subprocess.DEVNULL,\n            stdout=subprocess.PIPE,\n            stderr=subprocess.PIPE,\n            env=_cli_env(),",
        "            stdout=subprocess.PIPE,\n            stderr=subprocess.PIPE,\n            env=_cli_env(),",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_fallback_cli_has_no_route_to_the_pty"
        ],
    ),
    (
        "fallback signals do not sweep",
        "scripts/review/gemini-review-run.py",
        "    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):\n        signal.signal(signum, _on_signal)\n",
        "",
        [
            T + "A10RefusedRoundsAreMissing.test_a_term_leaves_no_fallback_descendant",
            T
            + "A10RefusedRoundsAreMissing.test_the_pty_timeout_leaves_no_fallback_descendant",
        ],
    ),
    (
        "fallback group left after the read",
        "scripts/review/gemini-review-run.py",
        "    _kill_group(proc)\n    drain.join(timeout=5)\n",
        "    drain.join(timeout=5)\n",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_finished_fallback_cli_leaves_no_descendant"
        ],
    ),
    (
        "pty captured into the leaf",
        H,
        '--timeout "${TIMEOUT}" "${RAW}" -- \\\n\t\tpython3 -I -B "${SCRIPT_DIR}/antigravity-review-run.py"',
        '--timeout "${TIMEOUT}" --allocated "${OUT}" -- \\\n\t\tpython3 -I -B "${SCRIPT_DIR}/antigravity-review-run.py"',
        [
            T
            + "A10RefusedRoundsAreMissing.test_an_adapter_that_dies_at_start_up_leaves_the_leaf_empty"
        ],
    ),
    (
        "fallback pty captured into the leaf",
        H,
        '--timeout "${TIMEOUT}" "${RAW}" -- \\\n\t\tpython3 -I -B "${SCRIPT_DIR}/gemini-review-run.py"',
        '--timeout "${TIMEOUT}" --allocated "${OUT}" -- \\\n\t\tpython3 -I -B "${SCRIPT_DIR}/gemini-review-run.py"',
        [
            T
            + "A10RefusedRoundsAreMissing.test_an_adapter_that_dies_at_start_up_leaves_the_leaf_empty"
        ],
    ),
    (
        "terminal output published anyway",
        H,
        "if [[ ${RC} -eq 0 && ${RAW_STATE} != empty ]]; then",
        "if false; then",
        [
            T
            + "A10RefusedRoundsAreMissing.test_stray_terminal_output_refuses_an_otherwise_clean_round"
        ],
    ),
    (
        "terminal output not kept for the owner",
        H,
        '    os.write(descriptor, head + b"\\n")',
        "    pass",
        [
            T
            + "A10RefusedRoundsAreMissing.test_an_adapter_that_dies_at_start_up_leaves_the_leaf_empty"
        ],
    ),
    (
        "reservation pass skipped",
        H,
        'if ! python3 "${PLUGIN_WRITER}" --allocated "${OUT}" -- true >/dev/null; then',
        "if false; then",
        [
            T
            + "A10RefusedRoundsAreMissing.test_an_unusable_reservation_refuses_before_the_cli_runs"
        ],
    ),
    (
        "launch signal not deferred",
        A,
        "    if _LAUNCHING:\n        _PENDING.append(signum)\n        return\n",
        "",
        [
            T
            + "A10bASignalDuringTheLaunch.test_each_adapter_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    (
        "fallback launch signal not deferred",
        "scripts/review/gemini-review-run.py",
        "    if _LAUNCHING:\n        _PENDING.append(signum)\n        return\n",
        "",
        [
            T
            + "A10bASignalDuringTheLaunch.test_each_adapter_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    (
        "deferred signal never acted on",
        A,
        "    if _PENDING:\n        _on_signal(_PENDING[0], None)\n",
        "",
        [
            T
            + "A10bASignalDuringTheLaunch.test_each_adapter_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    (
        "fallback deferred signal never acted on",
        "scripts/review/gemini-review-run.py",
        "    if _PENDING:\n        _on_signal(_PENDING[0], None)\n",
        "",
        [
            T
            + "A10bASignalDuringTheLaunch.test_each_adapter_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    # --- round 13 pre-gate review: an unpublished leaf is empty; the real launch paths; the CLI log's exclusivity ---
    (
        "leaf not emptied on a non-publishing exit",
        H,
        "\tif [[ -n ${RESERVED} && -z ${PUBLISHED} ]]; then",
        "\tif false; then",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_voided_round_is_emptied",
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_refused_round_is_emptied",
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_by_a_failing_fallback_cli_is_emptied",
        ],
    ),
    (
        "reservation never marked",
        H,
        'RESERVED=1\nif ! python3 "${PLUGIN_WRITER}" --allocated',
        'if ! python3 "${PLUGIN_WRITER}" --allocated',
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_voided_round_is_emptied",
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_by_a_failing_fallback_cli_is_emptied",
        ],
    ),
    (
        "publication over a written leaf",
        H,
        "if current.st_size != 0 or current.st_nlink != 1:",
        "if False:",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_clean_round_refuses_publication"
        ],
    ),
    (
        "verdict read from an unpublished leaf",
        H,
        "if [[ -n ${PUBLISHED} ]]; then\n\tVERDICT=",
        "if true; then\n\tVERDICT=",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_refused_round_is_emptied",
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_clean_round_refuses_publication",
        ],
    ),
    (
        "launch flag never set",
        A,
        "        _begin_launch()\n        proc = subprocess.Popen(",
        "        proc = subprocess.Popen(",
        [
            T
            + "A10RefusedRoundsAreMissing.test_each_real_launch_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    (
        "fallback launch flag never set",
        "scripts/review/gemini-review-run.py",
        "        _begin_launch()\n        proc = subprocess.Popen(",
        "        proc = subprocess.Popen(",
        [
            T
            + "A10RefusedRoundsAreMissing.test_each_real_launch_defers_a_signal_until_the_cli_is_tracked"
        ],
    ),
    (
        "cli log written through",
        A,
        '(a pre-existing entry of any kind refuses)."""\n    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)',
        '(a pre-existing entry of any kind refuses)."""\n    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)',
        [A3 + ".test_a_pre_existing_cli_log_refuses"],
    ),
    (
        "cli log pre-check skipped",
        H,
        "\t\tif [[ -e ${_log} ]] || [[ -L ${_log} ]]; then",
        "\t\tif false; then",
        [
            T
            + "A10RefusedRoundsAreMissing.test_the_harness_refuses_a_pre_existing_cli_log"
        ],
    ),
    (
        "publication renamed before the post-run checks",
        H,
        "fi\n\n# --- after: the assertion that would have caught COREDEV-2607",
        'fi\n[[ -s "${OUT}.response" ]] && mv -f "${OUT}.response" "${OUT}" && PUBLISHED=1\n\n# --- after: the assertion that would have caught COREDEV-2607',
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_voided_approving_round_is_missing_at_both_layers",
            T
            + "A10RefusedRoundsAreMissing.test_a_voided_fallback_round_is_missing_at_both_layers",
        ],
    ),
    (
        "held answer discarded on exit",
        H,
        'cleanup() {\n\trm -rf "${SCR}"\n',
        'cleanup() {\n\trm -rf "${SCR}" "${OUT}.response"\n',
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_voided_approving_round_is_missing_at_both_layers",
            T
            + "A10RefusedRoundsAreMissing.test_a_voided_fallback_round_is_missing_at_both_layers",
        ],
    ),
    (
        "published before the post-run checks",
        H,
        "fi\n\n# --- after: the assertion that would have caught COREDEV-2607",
        'fi\n[[ -s "${OUT}.response" ]] && cat "${OUT}.response" >"${OUT}"\n\n# --- after: the assertion that would have caught COREDEV-2607',
        [T + "A10RefusedRoundsAreMissing.test_the_leaf_stays_empty_until_publication"],
    ),
    # --- round 9 and round 8's notes: staging re-walk, stream cardinality, the provider block notice ---
    (
        "second init admitted",
        A,
        '            if self.init is not None:\n                self.refusal = "the CLI\'s stream carried two init events"',
        '            if False:\n                self.refusal = "the CLI\'s stream carried two init events"',
        [A2 + ".test_two_init_events_refuse"],
    ),
    (
        "block notice matched anywhere",
        A,
        "    if response.lstrip().startswith(_BLOCK_NOTICE):",
        "    if _BLOCK_NOTICE in response:",
        [A2 + ".test_a_review_quoting_the_block_notice_completes"],
    ),
    (
        "empty tmpdir taken as written",
        L,
        '    temporary = tmpdir or "/tmp"  # nosec B108\n',
        "    temporary = tmpdir  # nosec B108\n",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_an_unset_or_empty_tmpdir_means_tmp"
        ],
    ),
    (
        "empty xdg taken as a root",
        E,
        "\t\t[[ ${_re_entry} == /* ]] || continue\n\t\t_re_real=",
        "\t\t_re_real=",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_an_unset_or_relative_xdg_cache_home_is_no_root"
        ],
    ),
    (
        "post-staging instruction check skipped",
        H,
        "    for name in dirs + files:\n        if name.lower() in names:",
        "    for name in []:\n        if name.lower() in names:",
        [
            T
            + "A7InstructionFilesAreNeutralized.test_a_plan_staged_under_an_instruction_path_refuses",
            T
            + "A7InstructionFilesAreNeutralized.test_a_state_directory_under_an_instruction_name_refuses",
        ],
    ),
    (
        "events after the result admitted",
        A,
        "        if self.result is not None:\n            self.refusal = f\"the CLI's stream carried an event",
        "        if False:\n            self.refusal = f\"the CLI's stream carried an event",
        [A2 + ".test_an_event_after_the_result_refuses"],
    ),
    (
        "late init admitted",
        A,
        '            if self.steps:\n                self.refusal = "the CLI\'s stream carried its init event after a step"',
        '            if False:\n                self.refusal = "the CLI\'s stream carried its init event after a step"',
        [A2 + ".test_an_init_after_a_step_refuses"],
    ),
    (
        "blank check on the raw response",
        A,
        "    response = stripped\n    if not response.strip():",
        '    response = stripped\n    if not result.get("response", "").strip():',
        [A2 + ".test_an_ansi_only_response_refuses"],
    ),
    (
        "block notice checked on the raw response",
        A,
        "    if response.lstrip().startswith(_BLOCK_NOTICE):",
        '    if result.get("response", "").lstrip().startswith(_BLOCK_NOTICE):',
        [A2 + ".test_an_ansi_decorated_block_notice_refuses"],
    ),
    (
        "fallback blank check on the raw response",
        "scripts/review/gemini-review-run.py",
        "    response = stripped\n    if not response.strip():",
        '    response = stripped\n    if not data.get("response", "").strip():',
        [
            T
            + "A10RefusedRoundsAreMissing.test_an_ansi_only_fallback_answer_publishes_nothing"
        ],
    ),
    (
        "nested grants not unwrapped",
        A,
        '        while (\n            isinstance(node, dict)\n            and "permissionGrants" in node',
        '        while (\n            False\n            and isinstance(node, dict)\n            and "permissionGrants" in node',
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_the_1_5_22_nested_project_grants_are_read"
        ],
    ),
    (
        "only the innermost grant level checked",
        A,
        "        for level in levels:",
        "        for level in levels[-1:]:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_an_allow_beside_a_nested_grant_object_refuses"
        ],
    ),
    (
        "block notice accepted",
        A,
        "    if response.lstrip().startswith(_BLOCK_NOTICE):",
        "    if False:",
        [A2 + ".test_the_provider_block_notice_refuses"],
    ),
    (
        "failed model flag allowed",
        A,
        '        if every(r"Failed to resolve model flag ") or every(\n            r"Print mode: invalid model selection \\("\n        ):',
        "        if False:",
        [A2 + ".test_a_failed_model_flag"],
    ),
    (
        "failed model flag matched anywhere",
        A,
        'every(r"Failed to resolve model flag ")',
        'every(r".*Failed to resolve model flag")',
        [A2 + ".test_the_absence_checks_ignore_quoted_copies"],
    ),
    (
        "invalid selection matched anywhere",
        A,
        'r"Print mode: invalid model selection \\("',
        'r".*invalid model selection"',
        [A2 + ".test_the_absence_checks_ignore_quoted_copies"],
    ),
    (
        "sandbox-unavailable line allowed",
        A,
        '    if every(r"Print mode: --mode \\S+ is unavailable \\(terminal sandbox unavailable\\)"):',
        "    if False:",
        [A2 + ".test_a_sandbox_unavailable_line"],
    ),
    (
        "sandbox-unavailable matched anywhere",
        A,
        '    if every(r"Print mode: --mode \\S+ is unavailable \\(terminal sandbox unavailable\\)"):',
        '    if every(r".*is unavailable \\(terminal sandbox unavailable\\)"):',
        [A2 + ".test_the_absence_checks_ignore_quoted_copies"],
    ),
    (
        "operator grants allowed",
        A,
        '        if found.group(1) not in (None, "0") or found.group(2) not in (None, "0"):',
        "        if False:",
        [A2 + ".test_an_operator_grant", A2 + ".test_an_operator_ask_rule"],
    ),
    (
        "denied tool completion allowed",
        A,
        '            if (\n                state == "ERROR"\n',
        '            if state in ("DONE", "COMPLETED") or (\n                state == "ERROR"\n',
        [
            A2 + ".test_a_command_that_completed",
            A2 + ".test_a_denied_tool_that_completed_refuses",
            A2 + ".test_a_denied_tool_in_an_unknown_state_refuses",
        ],
    ),
    (
        "deny message matched as a substring",
        A,
        '            if (\n                state == "ERROR"\n                and error.get("type") == "TOOL_ERROR"\n                and refused is not None\n                and refused.group("kind") in _DENY_KINDS[name]\n            ):',
        '            if (\n                state == "ERROR"\n                and "Matches user-configured deny rule" in str(error.get("message") or "")\n            ):',
        [
            A2 + ".test_a_non_rule_error_quoting_the_deny_phrase_refuses",
            A2 + ".test_a_refusal_of_the_wrong_kind_refuses",
            A2 + ".test_a_refusal_that_is_not_a_tool_error_refuses",
        ],
    ),
    (
        "deny message not required",
        A,
        '                and refused is not None\n                and refused.group("kind") in _DENY_KINDS[name]\n',
        "",
        [A2 + ".test_a_denied_tool_error_without_the_deny_message_refuses"],
    ),
    (
        "refusal kind not compared",
        A,
        '                and refused.group("kind") in _DENY_KINDS[name]\n',
        "",
        [A2 + ".test_a_refusal_of_the_wrong_kind_refuses"],
    ),
    (
        "error type not compared",
        A,
        '                and error.get("type") == "TOOL_ERROR"\n',
        "",
        [A2 + ".test_a_refusal_that_is_not_a_tool_error_refuses"],
    ),
    (
        "active denied tools not tracked",
        A,
        "        if not self.refusal and self.pending:",
        "        if False:",
        [A2 + ".test_a_denied_tool_left_active_refuses"],
    ),
    (
        "unknown event kinds admitted",
        A,
        "        elif kind not in _EVENT_KINDS:",
        "        elif False:",
        [A2 + ".test_an_unknown_event_kind_refuses"],
    ),
    (
        "disagreeing names admitted",
        A,
        '            if (\n                step.get("tool_name")\n                and info.get("name")\n                and step.get("tool_name") != info.get("name")\n            ):',
        "            if False:",
        [A2 + ".test_disagreeing_name_fields_refuse"],
    ),
    (
        "shared presence dropped",
        A,
        "    if not shared:\n",
        "    if False:\n",
        [T + "A2cEveryPostureRecordMustBePresent"],
    ),
    (
        "two shared lines accepted",
        A,
        "    if len(shared) > 1:",
        "    if False:",
        [A2 + ".test_two_shared_settings_lines"],
    ),
    (
        "shared settings path not compared",
        A,
        "        if os.path.realpath(found.group(3)) != config:",
        "        if False:",
        [
            A2 + ".test_shared_settings_read_from_another_file",
            A2B
            + ".test_a_probe_naming_another_workspace_or_settings_file_stops_the_review",
        ],
    ),
    (
        "workspace presence dropped",
        A,
        "    if not opened:\n",
        "    if False:\n",
        [T + "A2cEveryPostureRecordMustBePresent"],
    ),
    (
        "two workspace lines accepted",
        A,
        "    if len(opened) > 1:",
        "    if False:",
        [A2 + ".test_two_workspace_lines"],
    ),
    (
        "workspace not compared",
        A,
        "        if found.group(1) != workspace:",
        "        if False:",
        [
            A2 + ".test_another_workspace_opened",
            A2 + ".test_a_second_workspace_opened",
            A2B
            + ".test_a_probe_naming_another_workspace_or_settings_file_stops_the_review",
        ],
    ),
    (
        "unknown grant fields accepted",
        A,
        "            if not isinstance(level, dict) or set(level) - _GRANT_FIELDS:",
        "            if not isinstance(level, dict):",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_an_unknown_grant_field_refuses"
        ],
    ),
    (
        "project settings accepted",
        A,
        '        if (\n            keys == ("permissionGrants",)\n            and isinstance(node, dict)\n            and node.get("settings")\n        ):',
        "        if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_non_empty_project_settings_refuse"
        ],
    ),
    (
        "allow rule added",
        A,
        '"permissions":{"deny":["command(*)","write_file(*)"]}}\'',
        '"permissions":{"allow":["command(*)"],"deny":["command(*)","write_file(*)"]}}\'',
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "command deny dropped",
        A,
        '"permissions":{"deny":["command(*)","write_file(*)"]}}\'',
        '"permissions":{"deny":["write_file(*)"]}}\'',
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "write deny dropped",
        A,
        '"permissions":{"deny":["command(*)","write_file(*)"]}}\'',
        '"permissions":{"deny":["command(*)"]}}\'',
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "ignored deny entry allowed",
        A,
        '    if every(r"ignoring invalid deny entry "):',
        "    if False:",
        [A2 + ".test_an_ignored_deny_entry"],
    ),
    (
        "ignored deny entry matched anywhere",
        A,
        '    if every(r"ignoring invalid deny entry "):',
        '    if every(r".*ignoring invalid deny entry"):',
        [A2 + ".test_an_ignored_deny_entry_only_counts_with_a_header"],
    ),
    (
        "every denied-tool step refused",
        A,
        '            if state == "ACTIVE":\n                self.pending.add((name, str(index)))\n                return True',
        "            if False:\n                return True",
        [A2 + ".test_each_allowlisted_step_is_accepted"],
    ),
    (
        "any tool admitted",
        A,
        '        self.refusal = (\n            f"the reviewer used the tool {name[:80]!r}',
        '        return True\n        self.refusal = (\n            f"the reviewer used the tool {name[:80]!r}',
        [
            A2 + ".test_each_tool_off_the_allowlist_refuses_even_when_it_failed",
            A2 + ".test_a_tool_step_named_only_in_tool_info",
        ],
    ),
    (
        "nameless tool steps admitted",
        A,
        "        if step_type in _NAMELESS_STEPS and not name:",
        "        if not name:",
        [
            A2 + ".test_a_tool_step_with_no_name_at_all",
            A2 + ".test_an_unknown_step_type",
        ],
    ),
    (
        "unknown step types admitted",
        A,
        '        if step_type != "tool" or not name:',
        "        if not name:",
        [A2 + ".test_an_unknown_step_type"],
    ),
    (
        "tool_info name ignored",
        A,
        '            name = str(step.get("tool_name") or info.get("name") or "")',
        '            name = str(step.get("tool_name") or "")',
        [A2 + ".test_a_tool_step_named_only_in_tool_info"],
    ),
    (
        "read tool dropped",
        A,
        '_READ_TOOLS = frozenset({"read_file"})',
        "_READ_TOOLS = frozenset()",
        [A2 + ".test_the_valid_base_run_passes"],
    ),
    (
        "per-line cap dropped",
        A,
        "                if len(pending) > _LINE_CAP:",
        "                if False:",
        [A2 + ".test_the_per_line_cap_on_its_own"],
    ),
    (
        "probe identity not compared",
        A,
        "    if _identity(cli) != identity:",
        "    if False:",
        [A2B + ".test_a_binary_replaced_after_the_probe_stops_the_review"],
    ),
    (
        "probe version not compared",
        A,
        '    if facts["version"] != probe_facts["version"]:',
        "    if False:",
        [A2B + ".test_a_probe_and_review_naming_different_versions"],
    ),
    (
        "resolver ignores home caches",
        A,
        "        if any(candidate == root or root in candidate.parents for root in roots):",
        '        if any(candidate == root or root in candidate.parents for root in roots if root.name != ".cache"):',
        [
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_an_agy_only_reachable_into_a_home_cache_is_not_run"
        ],
    ),
    (
        "missing shared settings accepted",
        A,
        '    if not (config / "config.json").is_file():',
        "    if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_a_missing_shared_settings_file"
        ],
    ),
    (
        "grant key spellings accepted",
        A,
        "            if canonical is not None and key != canonical:",
        "            if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_a_grant_key_spelled_another_way"
        ],
    ),
    (
        "widening settings accepted",
        A,
        "            if normal in _WIDENING_KEYS and value:",
        "            if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_widening_setting_refuses"
        ],
    ),
    (
        "agy settings file not read",
        A,
        "    if settings.exists():\n        sources.append((settings, ()))",
        "    if False:\n        sources.append((settings, ()))",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_widening_setting_refuses"
        ],
    ),
    (
        "fsmonitor not neutralized in the helper",
        L,
        '                    "--no-optional-locks",\n                    "-c",\n                    "core.fsmonitor=false",\n                    "-C",\n                    checkout,\n                    "ls-files",',
        '                    "-C",\n                    checkout,\n                    "ls-files",',
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_the_location_helper_runs_no_fsmonitor_hook"
        ],
    ),
    (
        "missing TMPDIR not taken",
        E,
        '|| _re_tmp="${TMPDIR:-/tmp}"',
        '|| _re_tmp=""',
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_missing_tmpdir_is_dropped_as_written"
        ],
    ),
    (
        "symlinked path entries compared lexically",
        E,
        """	_re_real="$(CDPATH='' cd -P -- "${_re_entry}" 2>/dev/null && pwd -P)" || _re_real="${_re_entry}"
	if [[ -n ${_re_top} ]]""",
        """	_re_real="${_re_entry}"
	if [[ -n ${_re_top} ]]""",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_symlinked_path_entry_into_a_root_is_dropped"
        ],
    ),
    (
        "revision 6 permission forms accepted",
        A,
        "found.group(1) != _PERMISSIONS_LOGGED:",
        'found.group(1) not in (_PERMISSIONS_LOGGED, "<nil>", "&{Allow:[] Deny:[] Ask:[]}"):',
        [
            A2 + ".test_logged_permissions_without_any_rule",
            A2 + ".test_logged_permissions_with_an_empty_deny_list",
        ],
    ),
    (
        "total cap dropped",
        A,
        "                if total > _STREAM_CAP:",
        "                if False:",
        [A2 + ".test_the_total_stream_cap_on_its_own"],
    ),
    (
        "cache root dropped",
        L,
        '_HOME_ROOTS = (".cache", "Library/Caches", ".gemini/antigravity-cli")',
        '_HOME_ROOTS = ("Library/Caches", ".gemini/antigravity-cli")',
        [T + "A8TheHomeRoots.test_each_home_root_refuses_a_store_on_its_own"],
    ),
    (
        "library caches root dropped",
        L,
        '_HOME_ROOTS = (".cache", "Library/Caches", ".gemini/antigravity-cli")',
        '_HOME_ROOTS = (".cache", ".gemini/antigravity-cli")',
        [T + "A8TheHomeRoots.test_each_home_root_refuses_a_store_on_its_own"],
    ),
    (
        "agy state root dropped",
        L,
        '_HOME_ROOTS = (".cache", "Library/Caches", ".gemini/antigravity-cli")',
        '_HOME_ROOTS = (".cache", "Library/Caches")',
        [T + "A8TheHomeRoots.test_each_home_root_refuses_a_store_on_its_own"],
    ),
    (
        "xdg cache not taken",
        L,
        "    if os.path.isabs(xdg_cache_home):",
        "    if False:",
        [T + "A8TheHomeRoots.test_a_set_xdg_cache_home_refuses"],
    ),
    (
        "home root path entries kept",
        E,
        "	[[ -n ${_re_drop} ]] && continue",
        "	:",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_home_root_entries_are_dropped_and_other_home_entries_kept",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_every_root_the_location_helper_lists_is_dropped",
        ],
    ),
    (
        "project grants allowed",
        A,
        '        if not found.group(1).startswith("no grants for project"):',
        "        if False:",
        [A2 + ".test_a_project_grant"],
    ),
    (
        "old version allowed",
        A,
        "    if parsed is None or parsed < _MIN_VERSION:",
        "    if parsed is None:",
        [A2 + ".test_an_old_version"],
    ),
    (
        "two versions allowed",
        A,
        "    if len(versions) != 1:",
        "    if not versions:",
        [A2 + ".test_two_versions"],
    ),
    # --- the adapter: stream and result checks (A2) ---
    (
        "init model not compared",
        A,
        '    if init.get("model") != args.model:',
        "    if False:",
        [A2 + ".test_init_names_another_model"],
    ),
    (
        "init permission mode not compared",
        A,
        '    if init.get("permission_mode") != _PERMISSION_MODE:',
        "    if False:",
        [A2 + ".test_init_reports_another_permission_mode"],
    ),
    (
        "status not checked",
        A,
        '    if result.get("status") != "SUCCESS":',
        "    if False:",
        [A2 + ".test_an_error_status_with_rc_zero"],
    ),
    (
        "error beside response allowed",
        A,
        '    if result.get("error"):\n',
        "    if False:\n",
        [A2 + ".test_an_error_beside_an_approving_response"],
    ),
    (
        "finished reason allowed",
        A,
        '    if result.get("finished_reason"):',
        "    if False:",
        [A2 + ".test_a_print_timeout_with_rc_zero"],
    ),
    (
        "denied actions allowed",
        A,
        '    if result.get("denied_actions"):',
        "    if False:",
        [A2 + ".test_denied_actions_beside_an_approving_response"],
    ),
    (
        "cli status returned",
        A,
        '        return _fail(\n            f"the CLI exited {returncode} (its stderr is above, in this file); nothing is a review"\n        )',
        "        return returncode",
        [A2 + ".test_rc_three_is_never_returned_as_three"],
    ),
    (
        "sub-agent steps allowed",
        A,
        '            if step.get("step_type") == "subagent" or _DELEGATION.search(name):',
        "            if False:",
        [A2 + ".test_a_subagent_step"],
    ),
    (
        "only the leader killed",
        A,
        "        os.killpg(proc.pid, signal.SIGKILL)",
        "        pass",
        [
            A2 + ".test_the_subagent_kill_reaches_the_process_group",
            T + "A11NoCliOutlivesTheAdapter",
        ],
    ),
    (
        "signals not handled",
        A,
        "        signal.signal(signum, _on_signal)",
        "        pass",
        [T + "A11NoCliOutlivesTheAdapter"],
    ),
    # --- the adapter: the settings probe (A2b) ---
    (
        "probe skipped",
        A,
        "    probe, probe_rc, problem = _run(probe_argv, cli, env)",
        "    probe, probe_rc, problem = _Stream(), 1, ''\n    probe.result = {'status': 'ERROR', 'error': f'invalid --effort \"{_PROBE_EFFORT}\"'}",
        [A2B],
    ),
    (
        "probe posture not asserted",
        A,
        '    probe_facts, problem = _read_log(\n        args.agy_log + ".probe", None, None, config, workspace\n    )',
        '    probe_facts, problem = {"version": "1.5.21"}, ""',
        [A2B],
    ),
    (
        "probe turn allowed",
        A,
        "    if probe.init is not None or probe.steps:",
        "    if False:",
        [A2B + ".test_a_probe_that_started_a_turn_stops_the_review"],
    ),
    # --- the adapter: what the CLI receives (A4) ---
    (
        "environment passed through",
        A,
        "    env = {key: os.environ[key] for key in _ENV_ALLOWED if key in os.environ}",
        "    env = dict(os.environ)",
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "agy temporary target allowed",
        A,
        "        if any(candidate == root or root in candidate.parents for root in roots):",
        "        if False:",
        [
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_an_agy_only_reachable_into_tmpdir_is_not_run"
        ],
    ),
    # --- the harness, the wrapper and the environment ---
    (
        "location rule skipped",
        H,
        '	if ! python3 "${SCRIPT_DIR}/antigravity-location.py"',
        "	if false && ! python3",
        [T + "A8TheLocationRule"],
    ),
    (
        "instruction files not renamed",
        H,
        "    os.rename(path, target)",
        "    pass",
        [T + "A7InstructionFilesAreNeutralized"],
    ),
    (
        "guard note dropped",
        H,
        '--guard --guard-note "${GUARD_NOTE}" --min-bytes 1000',
        "--guard --min-bytes 1000",
        [
            T
            + "A7InstructionFilesAreNeutralized.test_the_reviewer_sees_only_renamed_instruction_files"
        ],
    ),
    (
        "model override allowed on antigravity",
        H,
        '[[ ${BACKEND} == antigravity ]] && [[ ${MODEL} != "${DEFAULT_MODEL}" ]]',
        "false",
        [T + "A9BackendSelection.test_an_environment_model_on_antigravity_refuses"],
    ),
    (
        "wrapper model operand accepted on antigravity",
        W,
        "[[ ${UNLEASHED_GEMINI_BACKEND:-antigravity} == antigravity ]] && [[ -n ${MODEL_OVERRIDE} ]]",
        "false",
        [
            T
            + "A9BackendSelection.test_a_model_operand_on_antigravity_refuses_before_allocation"
        ],
    ),
    (
        "wrapper backend check dropped",
        W,
        '*) die "UNLEASHED_GEMINI_BACKEND is not a backend (antigravity or gemini-cli)" ;;',
        "*) ;;",
        [T + "A9BackendSelection.test_an_unknown_backend_consumes_no_leaf"],
    ),
    (
        "wrapper timeout check dropped",
        W,
        "[[ ${TIMEOUT} =~ ^[1-9][0-9]{0,4}$ ]] || die",
        "true || die",
        [T + "A9bTheTimeoutCannotExecute"],
    ),
    (
        "temporary path entries kept",
        E,
        "		continue\n		;;\n	*) ;;\n	esac",
        "		;;\n	*) ;;\n	esac",
        [
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_planted_tools_in_a_temporary_path_entry_never_run",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_antigravity_puts_system_directories_first_and_drops_temporary_entries",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_each_temporary_rule_drops_on_its_own",
        ],
    ),
    (
        "physical TMPDIR entries kept",
        E,
        '	if [[ -n ${_re_tmp} ]] && [[ ${_re_real} == "${_re_tmp}" || ${_re_real} == "${_re_tmp}"/* ]]; then',
        "	if false; then",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_each_temporary_rule_drops_on_its_own"
        ],
    ),
    (
        "command check skipped",
        L,
        "    for name in COMMANDS:",
        "    for name in ():",
        [
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_a_kept_directory_symlinking_grep_into_tmpdir_is_refused_by_the_helper"
        ],
    ),
    (
        "leader-exit sweep dropped",
        A,
        "    _kill_group(proc)\n    drain.join(timeout=5)",
        "    drain.join(timeout=5)",
        [
            T
            + "A11bTheLeaderExitSweep.test_the_probes_leftover_child_dies_before_the_review_ends"
        ],
    ),
    (
        "read until EOF only",
        A,
        "                if time.monotonic() - exited_at > 1.0:\n                    break",
        "                if False:\n                    break",
        [
            T
            + "A11bTheLeaderExitSweep.test_a_descendant_holding_the_pipes_cannot_hang_the_adapter"
        ],
    ),
    (
        "filters not neutralized",
        F,
        '        [[ ${_ug_n} -eq 0 ]] || export GIT_CONFIG_COUNT="${_ug_n}"',
        "        :",
        [T + "A8cThePostReviewGitRunsNothingConfigurable", T + "A8cEndToEnd"],
    ),
    (
        "only clean neutralized",
        F,
        "            for _ug_part in clean smudge process; do",
        "            for _ug_part in clean; do",
        [T + "A8cThePostReviewGitRunsNothingConfigurable"],
    ),
    (
        "config origin check skipped",
        L,
        '                if _inside(path, root):\n                    return f"git reads configuration from',
        '                if False:\n                    return f"git reads configuration from',
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_user_configuration_under_a_temporary_root_refuses"
        ],
    ),
    (
        "include values not checked",
        L,
        '        if (\n            lowered == "include.path"\n',
        '        if (\n            False and lowered == "include.path"\n',
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_an_absent_include_under_a_temporary_root_refuses",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_relative_include_resolves_against_its_file",
        ],
    ),
    (
        "gitlinks allowed",
        L,
        '    if any(entry.startswith(b"160000 ") for entry in staged.split(b"\\0")):',
        "    if False:",
        [T + "A8cTheEnvironmentAndGitConfiguration.test_a_gitlink_refuses"],
    ),
    (
        "drain deadline only when idle",
        A,
        "            if proc.poll() is not None:\n                exited_at = time.monotonic() if exited_at is None else exited_at\n                if time.monotonic() - exited_at > 1.0:\n                    break\n            ready, _, _ = select.select([descriptor], [], [], 0.25)\n",
        "            ready, _, _ = select.select([descriptor], [], [], 0.25)\n            if not ready and proc.poll() is not None:\n                exited_at = time.monotonic() if exited_at is None else exited_at\n                if time.monotonic() - exited_at > 1.0:\n                    break\n",
        [
            T
            + "A11bTheLeaderExitSweep.test_a_descendant_that_keeps_writing_cannot_hold_the_adapter"
        ],
    ),
    (
        "probe finish reason ignored",
        A,
        '        or probe.result.get("finished_reason") != "error"\n',
        "",
        [
            T
            + "A2bTheSettingsProbeGatesTheReview.test_a_probe_that_finished_for_another_reason_stops_the_review"
        ],
    ),
    (
        "workflow delegation allowed",
        A,
        '_DELEGATION = re.compile(r"subagent|workflow|swarm|orchestrat", re.IGNORECASE)',
        '_DELEGATION = re.compile(r"subagent", re.IGNORECASE)',
        [
            T
            + "A2NothingUnvalidatedReachesTheTranscript.test_a_workflow_tool_is_a_delegation"
        ],
    ),
    (
        "baseline status runs filters",
        H,
        'BEFORE_STATUS="$(_u_git -C "${REPO}" status --porcelain)"',
        'BEFORE_STATUS="$(git status --porcelain)"',
        [T + "A8dAPlantedFilterNeverRunsInALaterRound"],
    ),
    (
        "codex baseline status runs filters",
        "scripts/review/isolated-codex-review.sh",
        'BEFORE_STATUS="$(_u_git -C "${REPO}" status --porcelain)"',
        'BEFORE_STATUS="$(git -C "${REPO}" status --porcelain)"',
        [T + "A8dAPlantedFilterNeverRunsInALaterRound"],
    ),
    (
        "fallback preflight baseline runs filters",
        "scripts/review/preflight-gemini.sh",
        '	BEFORE_STATUS="$(_u_git -C "${REPO_ROOT}" status --porcelain 2>/dev/null)"',
        '	BEFORE_STATUS="$(git -C "${REPO_ROOT}" status --porcelain 2>/dev/null)"',
        [T + "A8dAPlantedFilterNeverRunsInALaterRound"],
    ),
    (
        "antigravity preflight baseline runs filters",
        "scripts/review/preflight-antigravity.sh",
        '	BEFORE_STATUS="$(_u_git -C "${REPO_ROOT}" status --porcelain 2>/dev/null)"',
        '	BEFORE_STATUS="$(git -C "${REPO_ROOT}" status --porcelain 2>/dev/null)"',
        [T + "A8dAPlantedFilterNeverRunsInALaterRound"],
    ),
    (
        "stored grants not read",
        A,
        '    problem = _stored_grants(Path(env["HOME"]) / ".gemini")',
        '    problem = ""',
        [T + "A2dStoredGrantsRefuseBeforeAnythingRuns"],
    ),
    (
        "project grants line not required",
        A,
        "    if model is not None and not projects:",
        "    if False:",
        [
            T
            + "A2NothingUnvalidatedReachesTheTranscript.test_no_project_grants_line_in_the_review"
        ],
    ),
    (
        "submodule check skipped",
        L,
        '    if os.path.lexists(os.path.join(checkout, ".gitmodules")):',
        "    if False:",
        [T + "A8cTheEnvironmentAndGitConfiguration.test_submodules_refuse"],
    ),
    (
        "system directories not first",
        E,
        '	_re_kept="${_re_sys}${_re_kept:+:${_re_kept}}"',
        "	:",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_antigravity_puts_system_directories_first_and_drops_temporary_entries"
        ],
    ),
    (
        "preflight retries without a cap",
        "scripts/review/preflight-antigravity.sh",
        "[[ ${ATTEMPT} -eq 1 ]] &&",
        "[[ ${ATTEMPT} -lt 9 ]] &&",
        [T + "A5ThePreflight.test_two_plan_artifacts_are_unavailable"],
    ),
    (
        "preflight pong as a substring",
        "scripts/review/preflight-antigravity.sh",
        're.fullmatch(r"(?i)pong[.!]?"',
        're.search(r"(?i)pong"',
        [T + "A5ThePreflight.test_unavailable_answers_name_the_model"],
    ),
    (
        "guard note ignored",
        G,
        "            READ_ONLY_GUARD\n            if not note\n",
        "            READ_ONLY_GUARD\n            if True\n",
        [
            T
            + "A7InstructionFilesAreNeutralized.test_the_reviewer_sees_only_renamed_instruction_files"
        ],
    ),
]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cells(cells: list[str], root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 — this interpreter, fixed arguments
        [sys.executable, "-m", "unittest", *cells],
        cwd=root,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )


def _run_one(root: Path, mutant: tuple) -> bool:
    """Apply one mutant, run its cells, restore the file byte-for-byte. True when the mutant was killed."""
    name, path, old, new, cells = mutant
    target = root / path
    original = target.read_text(encoding="utf-8")
    before = _digest(target)
    if original.count(old) != 1:
        print(f"OPERATOR BROKEN  {name}: anchor occurs {original.count(old)} times")
        return False
    try:
        target.write_text(original.replace(old, new), encoding="utf-8")
        result = _cells(cells, root)
    finally:
        target.write_text(original, encoding="utf-8")
        if _digest(target) != before:
            raise SystemExit(f"{path} was NOT restored byte-for-byte")
    killed = result.returncode != 0
    print(f"{'RED (killed)' if killed else 'GREEN — SURVIVED':18} {name}")
    return killed


def main() -> int:
    """Run the baseline, then every mutant (or the named ones); report survivors and broken anchors."""
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    only = set(sys.argv[2:])
    selected = [mutant for mutant in MUTANTS if not only or mutant[0] in only]
    cells = sorted({cell for mutant in selected for cell in mutant[4]})
    baseline = _cells(cells, root)
    if baseline.returncode != 0:
        print(
            "BASELINE FAILED — the unmutated cells are red, so no mutant can be scored:"
        )
        print(baseline.stderr[-4000:])
        return 2
    print(f"baseline green ({len(cells)} cell ids)")
    bad = sum(0 if _run_one(root, mutant) else 1 for mutant in selected)
    print(f"survivors/broken: {bad} of {len(selected)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
