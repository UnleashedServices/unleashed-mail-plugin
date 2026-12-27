#!/usr/bin/env python3
"""The executed mutant table for the Gemini arm's ANTIGRAVITY backend (COREDEV-3527 plan §4).

Each mutant deletes or weakens ONE control in the shipped scripts, and the cells it names must go RED. A row is
`(name, path, old, new, cells)`, or carries a sixth element: further `(path, old, new)` edits applied with the first,
for a control that cannot be weakened in one place (one moved, or one skipped together with what reads its result).
An anchor that does not match exactly once is reported as OPERATOR BROKEN, never as a kill, so a no-op mutation
cannot pass. Every file is restored byte-for-byte after each mutant (the digest is asserted).

A BASELINE RUNS FIRST (round 2, codex Q2): every cell the selected mutants name is run unmutated, and the table aborts
unless they all pass — a broken fixture would otherwise be scored as a killed mutant.

Not a unittest module (it is not named `test_*`): it re-runs suites once per mutant, so it is run by hand before a
change to the arm ships, and its output is recorded in the PR.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_antigravity_arm.py <repo root> [mutant name ...]
Exit:  0 every mutant was killed · 1 a mutant survived, an anchor was broken, a cell reported this machine
       (ENVIRONMENT, COREDEV-3650 §3 item 6), or a row cannot run on this platform (NOT RUN: declared in NEEDS, or
       every cell skipped here; see `mutation_platform`) · 2 the baseline failed, a selected name names no row, or
       NEEDS is wrong
"""

from __future__ import annotations

import hashlib
import os
import subprocess  # nosec B404 — re-runs this interpreter's unittest with fixed arguments
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # `mutation_platform` sits beside this file
from mutation_platform import (  # after the path entry it needs
    baseline,
    declaration_errors,
    unknown,
    unmet,
)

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
# COREDEV-3650 §3 item 6's new rows: the preflight, and the classes their cells sit in (two in the fallback's suite).
P = "scripts/review/preflight-antigravity.sh"
A4 = T + "A4WhatTheCliReceives"
A5 = T + "A5ThePreflight"
A6 = T + "A6TheReviewerSeesTheBoundPlan"
A7 = T + "A7InstructionFilesAreNeutralized"
A7B = T + "A7bFoldedInstructionNamesAreNeutralized"
A7D = T + "A7dTheGuardNoteIsNotCountedTowardTheFloor"
A10 = T + "A10RefusedRoundsAreMissing"
A12 = T + "A12ThePromptAndTheTreeAreStaged"
A13 = T + "A13TheReadDenyList"
# COREDEV-3806 §3 item 5: a round whose connection broke and that the CLI retried.
A14 = T + "A14ABrokenRequestIsRetried"
GC4A = "scripts.tests.test_gemini_cli_arm.G4aWhatTheCliReceives"
GC7 = "scripts.tests.test_gemini_cli_arm.G7AReviewedTreeCannotConfigureItsReviewer"
MUTANTS: list[tuple] = [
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
        # Re-anchored (delta review): the family is keyed now; its presence check is `if not sandboxed`.
        "    if not sandboxed:\n",
        "    if False:\n",
        [A2 + ".test_no_sandbox_line"],
    ),
    (
        "plan mode line not required",
        A,
        "    if not planned:\n",
        "    if False:\n",
        [A2 + ".test_no_plan_mode_line"],
    ),
    (
        "logged permissions not checked",
        A,
        # Re-anchored (COREDEV-3641 §3 item 3; COREDEV-3650 §3 item 6): the logged permissions are compared by
        # membership in the two forms computed from the run's deny list (`forms`), on black's one line. The whole
        # condition becomes `False`.
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:",
        "        if False:",
        [
            A2 + ".test_logged_tool_permission_not_proceed_in_sandbox",
            A2 + ".test_logged_permissions_without_any_rule",
        ],
    ),
    # --- COREDEV-3641 (plan §2.1, §3 item 3): the logged permissions are a CLOSED SET of two whole strings (form A,
    # 1.5.21-1.5.22; form B, 1.5.26), and the grants-v2 migration family refuses any of its lines but the disabled one
    # and, under form B, requires each ID's disabled line, in the probe's log as in the review's ---
    (
        "1.5.26 permission form not accepted",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): the forms are computed, so `_permissions_logged()` returns form A alone.
        # The two sites sizing the list by form B (the budget and the `READ DENIES` line) then take the last form, so
        # the one-member tuple refuses the logged form B rather than ending the adapter with an `IndexError` (V3).
        '        f"&{{Allow:[] Deny:[{rules}] Ask:[] V2Migrated:false}}",\n',
        "",
        [A2B + ".test_the_1_5_26_posture_passes_the_probe_and_the_review"],
        [
            (
                A,
                '    size = len(_permissions_logged(deny)[1].encode("utf-8"))\n    if size > _LOGGED_FORM_LIMIT:\n',
                '    size = len(_permissions_logged(deny)[-1].encode("utf-8"))\n    if size > _LOGGED_FORM_LIMIT:\n',
            ),
            (
                A,
                '    size = len(_permissions_logged(deny)[1].encode("utf-8"))\n    room = size * 100 // _LOGGED_FORM_LIMIT\n',
                '    size = len(_permissions_logged(deny)[-1].encode("utf-8"))\n    room = size * 100 // _LOGGED_FORM_LIMIT\n',
            ),
        ],
    ),
    (
        "1.5.21 permission form not accepted",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): `_permissions_logged()` returns form B alone, the two sizing sites
        # guarded as in the row above.
        '        f"&{{Allow:[] Deny:[{rules}] Ask:[]}}",\n',
        "",
        [
            A2 + ".test_the_valid_base_run_passes",
            A2B + ".test_a_passing_probe_then_the_review",
        ],
        [
            (
                A,
                '    size = len(_permissions_logged(deny)[1].encode("utf-8"))\n    if size > _LOGGED_FORM_LIMIT:\n',
                '    size = len(_permissions_logged(deny)[-1].encode("utf-8"))\n    if size > _LOGGED_FORM_LIMIT:\n',
            ),
            (
                A,
                '    size = len(_permissions_logged(deny)[1].encode("utf-8"))\n    room = size * 100 // _LOGGED_FORM_LIMIT\n',
                '    size = len(_permissions_logged(deny)[-1].encode("utf-8"))\n    room = size * 100 // _LOGGED_FORM_LIMIT\n',
            ),
        ],
    ),
    (
        "any V2Migrated value accepted",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6), as are the four rows after it: the membership test is in the computed
        # `forms`, on the condition's one line.
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        '        if found.group(2) != _PERMISSION_MODE or re.sub(r"V2Migrated:\\w+", "V2Migrated:false", found.group(1)) not in forms:\n',
        [
            A2 + ".test_logged_permissions_with_v2_migrated_true",
            A2B + ".test_a_v2_migrated_true_posture_in_the_probe_stops_the_review",
        ],
    ),
    (
        "permissions accepted by form A's prefix",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        "        if found.group(2) != _PERMISSION_MODE or not found.group(1).startswith(forms[0][:-1]):\n",
        [
            A2 + ".test_logged_permissions_with_v2_migrated_true",
            A2 + ".test_logged_permissions_with_a_field_after_v2_migrated",
            A2 + ".test_logged_permissions_with_another_fourth_field",
        ],
    ),
    (
        "permissions accepted by the V2Migrated suffix",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        '        if found.group(2) != _PERMISSION_MODE or (found.group(1) not in forms and not found.group(1).endswith(" V2Migrated:false}")):\n',
        [A2 + ".test_logged_1_5_26_permissions_with_another_deny_list"],
    ),
    (
        "permission fields compared in any order",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        '        if found.group(2) != _PERMISSION_MODE or sorted(re.findall(r"\\w+:(?:\\[[^\\]]*\\]|\\w+)", found.group(1))) not in [sorted(re.findall(r"\\w+:(?:\\[[^\\]]*\\]|\\w+)", form)) for form in forms]:\n',
        [A2 + ".test_logged_permissions_with_v2_migrated_out_of_order"],
    ),
    (
        "form B skips the toolPermission check",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): the mode test is on the condition's one line, and form B is `forms[1:]`.
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        "        if (found.group(2) != _PERMISSION_MODE and found.group(1) not in forms[1:]) or found.group(1) not in forms:\n",
        [A2 + ".test_logged_1_5_26_permissions_not_proceed_in_sandbox"],
    ),
    (
        "grants-v2 migration lines not asserted",
        A,
        # The family removed, and its presence check with it (an empty family would otherwise refuse form B).
        '    migrations, problem = keyed(\n        "Migration [MIGRATION_ID_PERMISSION_GRANTS_V2",\n        r"Migration \\[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\\] is disabled, skipping entirely",\n        "grants-v2 migration",\n    )\n    if problem:\n        return {}, problem\n',
        "    migrations = []\n",
        [
            A2 + ".test_logged_permission_grants_v2_migration_enabled",
            A2 + ".test_logged_permission_grants_v2_migration_with_a_new_suffix",
            A2B
            + ".test_a_permission_grants_v2_migration_enabled_in_the_probe_stops_the_review",
        ],
        [(A, "    if form_b and missing:\n", "    if False:\n")],
    ),
    (
        "grants-v2 migration lines not required under form B",
        A,
        "    if form_b and missing:\n",
        "    if False:\n",
        [
            A2 + ".test_logged_1_5_26_permissions_without_the_migration_disabled_lines",
            A2B
            + ".test_a_1_5_26_probe_without_the_migration_disabled_lines_stops_the_review",
        ],
    ),
    (
        "grants-v2 presence checked only in the review",
        A,
        # The project-grants guard (`model is not None`), mirroring `project grants required on the probe` in reverse.
        "    if form_b and missing:\n",
        "    if model is not None and form_b and missing:\n",
        [
            A2B
            + ".test_a_1_5_26_probe_without_the_migration_disabled_lines_stops_the_review"
        ],
    ),
    (
        "one grants-v2 ID suffices under form B",
        A,
        "    if form_b and missing:\n",
        "    if form_b and not migrations:\n",
        # Both subTests (one ID missing each) must go red.
        [A2 + ".test_logged_1_5_26_permissions_with_one_grants_v2_id_missing"],
    ),
    (
        "a completed grants-v2 migration accepted",
        A,
        '        r"Migration \\[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\\] is disabled, skipping entirely",\n',
        '        r"Migration \\[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\\] (?:is disabled, skipping entirely|already has status MIGRATION_STATUS_COMPLETED, skipping)",\n',
        # Both subTests (one per ID) must go red.
        [A2 + ".test_logged_permission_grants_v2_migration_already_completed"],
    ),
    (
        "grants-v2 GE-cleanup lines of any shape accepted",
        A,
        '        r"Migration \\[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\\] is disabled, skipping entirely",\n',
        '        r"Migration \\[(MIGRATION_ID_PERMISSION_GRANTS_V2(?:_GE_CLEANUP)?)\\] is disabled, skipping entirely|Migration \\[MIGRATION_ID_PERMISSION_GRANTS_V2_GE_CLEANUP\\] .*",\n',
        # The GE_CLEANUP subTest of each cell goes red; each cell's V2 subTest stays green, as it should.
        [
            A2 + ".test_logged_permission_grants_v2_migration_enabled",
            A2 + ".test_logged_permission_grants_v2_migration_already_completed",
        ],
    ),
    (
        "grants-v2 shape checked only under form B",
        A,
        # Mutation rewritten (COREDEV-3650 §3 item 6), its anchor kept: form B is the computed `forms[1:]`.
        "    migrations, problem = keyed(\n",
        '    form_b = any(found.group(1) in forms[1:] for found in settings)\n    migrations, problem = ([], "") if not form_b else keyed(\n',
        [A2 + ".test_logged_1_5_21_permissions_with_a_grants_v2_migration_enabled"],
    ),
    (
        "grants-v2 family keyed on every migration line",
        A,
        '        "Migration [MIGRATION_ID_PERMISSION_GRANTS_V2",\n',
        '        "Migration [",\n',
        # A fixture-reachability guard: killed only because the 1.5.26 base holds G22's measured neighbour migration
        # lines, the first of which the cut prefix selects and refuses (in the probe's log).
        [A2B + ".test_the_1_5_26_posture_passes_the_probe_and_the_review"],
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
        # Re-anchored (delta review): the rename is inside a `try` now, so the inserted line keeps its indentation
        # (unindented, it was a syntax error that refused publication — a kill for the wrong reason).
        "    os.replace(source, leaf)\n",
        "    os.replace(source, leaf)\n    os.utime(leaf, (0, 0))\n",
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
        "    for name in instruction_entries(top, dirs + files, names):\n        where",
        "    for name in []:\n        where",
        [
            T
            + "A7InstructionFilesAreNeutralized.test_a_plan_staged_under_an_instruction_path_refuses",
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
        # Re-anchored (COREDEV-3650 §3 item 6), as are the two rows after it: the settings string is computed by
        # `_settings()`, whose fixed rules are `_FIXED_DENIES`. Here `_settings()` emits an `allow` key.
        '        {"toolPermission": _PERMISSION_MODE, "permissions": {"deny": list(deny)}},\n',
        '        {"toolPermission": _PERMISSION_MODE, "permissions": {"allow": ["command(*)"], "deny": list(deny)}},\n',
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "command deny dropped",
        A,
        '_FIXED_DENIES: Final[tuple[str, ...]] = ("command(*)", "write_file(*)")\n',
        '_FIXED_DENIES: Final[tuple[str, ...]] = ("write_file(*)",)\n',
        [T + "A4WhatTheCliReceives"],
    ),
    (
        "write deny dropped",
        A,
        '_FIXED_DENIES: Final[tuple[str, ...]] = ("command(*)", "write_file(*)")\n',
        '_FIXED_DENIES: Final[tuple[str, ...]] = ("command(*)",)\n',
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
        "        if any(inside(str(candidate), str(root)) for root in roots):",
        '        if any(inside(str(candidate), str(root)) for root in roots if root.name != ".cache"):',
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
        "            if _widens(normal, value):",
        "            if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_widening_setting_refuses"
        ],
    ),
    (
        "agy settings file not read",
        A,
        "    if settings.exists():",
        "    if False:",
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
        # Re-anchored (COREDEV-3641 §3 item 3; COREDEV-3650 §3 item 6): the set is a tuple of the two forms computed
        # from the run's deny list (`forms`), so it is widened by unpacking it beside the two revision-6 forms.
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        '        if found.group(2) != _PERMISSION_MODE or found.group(1) not in (*forms, "<nil>", "&{Allow:[] Deny:[] Ask:[]}"):\n',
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
        '\t_re_w_list="${_re_home_roots}"',
        '\t_re_w_list=""',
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
        "        if found.group(1) is not None and int(found.group(1)) > 0:",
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
        "        return _fail(reason)",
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
        "the group never signalled",
        A,
        "            os.killpg(proc.pid, signal.SIGKILL)",
        "            pass",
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
        "    probe, probe_rc, problem = _Stream(), 1, ''\n    probe.result = {'status': 'ERROR', 'finished_reason': 'error', 'error': f'invalid --effort \"{_PROBE_EFFORT}\"'}",
        [
            A2B + ".test_a_passing_probe_then_the_review",
            A2B + ".test_a_widened_posture_in_the_probe_stops_the_review",
        ],
        [
            # Re-anchored (COREDEV-3650 §3 item 6): the probe's `_read_log` call also takes the list; the third edit
            # guards D5's hooks-pairs comparison, as the second guards the version's.
            (
                A,
                '    probe_facts, problem = _read_log(\n        args.agy_log + ".probe", None, None, config, workspace, deny\n    )',
                '    probe_facts, problem = None, ""',
            ),
            (
                A,
                '    if facts["version"] != probe_facts["version"]:',
                '    if probe_facts is not None and facts["version"] != probe_facts["version"]:',
            ),
            (
                A,
                '    if facts["hook_pairs"] != probe_facts["hook_pairs"]:',
                '    if probe_facts is not None and facts["hook_pairs"] != probe_facts["hook_pairs"]:',
            ),
        ],
    ),
    (
        "probe posture not asserted",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): the call also takes the list, and the stand-in carries the fixtures'
        # base hooks pairs (`loaded 2 named hooks from 1 hooks.json file(s)`) under D5's key.
        '    probe_facts, problem = _read_log(\n        args.agy_log + ".probe", None, None, config, workspace, deny\n    )',
        '    probe_facts, problem = {"version": "1.5.21", "hook_pairs": {(2, 1)}}, ""',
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
        "        if any(inside(str(candidate), str(root)) for root in roots):",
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
        [
            T
            + "A9BackendSelection.test_an_environment_model_refuses_when_the_harness_is_called_directly"
        ],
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
        '/private/var/folders; do\n\t\t_re_under "$1" "${_re_w_root}" && return 0',
        "/private/var/folders; do\n\t\t:",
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
        '\t[[ -n ${_re_tmp} ]] && _re_under "$1" "${_re_tmp}" && return 0',
        "\t:",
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
        '            set -- -c "filter.${_ug_name}.clean=" -c "filter.${_ug_name}.smudge=" -c "filter.${_ug_name}.process=" \\\n                -c "filter.${_ug_name}.required=false" "$@"',
        "            :",
        [T + "A8cThePostReviewGitRunsNothingConfigurable", T + "A8cEndToEnd"],
    ),
    (
        "only clean neutralized",
        F,
        '-c "filter.${_ug_name}.clean=" -c "filter.${_ug_name}.smudge=" -c "filter.${_ug_name}.process=" \\',
        '-c "filter.${_ug_name}.clean=" \\',
        [T + "A8cThePostReviewGitRunsNothingConfigurable"],
    ),
    (
        "config origin check skipped",
        L,
        '                if inside(path, root):\n                    return f"git reads configuration from',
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
        "            if _exited(proc, 0):\n                exited_at = time.monotonic() if exited_at is None else exited_at\n                if time.monotonic() - exited_at > 1.0:\n                    break\n            ready, _, _ = select.select([descriptor], [], [], 0.25)\n",
        "            ready, _, _ = select.select([descriptor], [], [], 0.25)\n            if not ready and _exited(proc, 0):\n                exited_at = time.monotonic() if exited_at is None else exited_at\n                if time.monotonic() - exited_at > 1.0:\n                    break\n",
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
    # --- diff audit fixes (B): identity-aware containment, xcrun, instruction matcher, git, settings, MODEL ---
    (
        "inside identity walk disabled",
        L,
        "    if target is not None:\n        node = path",
        "    if False:\n        node = path",
        [
            T + "A8TheHomeRoots.test_a_case_alias_of_a_home_root_refuses",
            T + "A8TheHomeRoots.test_inside_compares_by_identity_and_by_spelling",
        ],
    ),
    (
        "shell containment identity walk disabled",
        E,
        "\tif [[ -e ${_re_r} ]]; then",
        "\tif false; then",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_case_alias_of_a_home_root_is_dropped",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_the_shell_predicate_compares_by_identity",
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_a_tmpdir_that_is_a_case_alias_inside_the_checkout_is_inside",
        ],
    ),
    (
        "unset TMPDIR not defaulted for the CLI",
        A,
        '    if not env.get("TMPDIR"):\n        env["TMPDIR"] = "/tmp"  # nosec B108',
        "    pass",
        [
            T + "A4WhatTheCliReceives.test_an_unset_tmpdir_reaches_the_cli_as_tmp",
            T + "A4WhatTheCliReceives.test_an_empty_tmpdir_reaches_the_cli_as_tmp",
        ],
    ),
    (
        "compaction override not set",
        A,
        "    env[_COMPACT_OVERRIDE[0]] = _COMPACT_OVERRIDE[1]",
        "    pass",
        [T + "A4WhatTheCliReceives.test_the_argv_settings_stdin_and_environment"],
    ),
    (
        "checkpoint step admitted",
        A,
        '        if step_type == "checkpoint":',
        "        if False:",
        [A2 + ".test_a_checkpoint_step_refuses_as_compaction"],
    ),
    (
        "resolver containment by spelling only",
        A,
        "        if any(inside(str(candidate), str(root)) for root in roots):",
        '        if any(str(candidate).startswith(str(root) + "/") for root in roots):',
        [
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_an_agy_only_reachable_into_a_case_alias_of_a_home_cache_is_not_run"
        ],
    ),
    (
        "xcrun cache not pinned",
        E,
        "if [[ -n ${_re_drop_tmp} ]]; then\n\tunset xcrun_db xcrun_nocache",
        "if false; then\n\tunset xcrun_db xcrun_nocache",
        [
            T
            + "A8eTheXcrunCache.test_antigravity_points_the_shims_at_a_private_cache_under_home"
        ],
    ),
    (
        "xcrun state under a writable root accepted",
        E,
        # Re-anchored (delta review): the condition continues on the next line (the checkout, owner and mode tests).
        ' && ! _re_writable "${_re_real}" &&\n',
        " &&\n",
        [
            T
            + "A8eTheXcrunCache.test_a_state_directory_under_a_writable_root_switches_the_cache_off"
        ],
    ),
    (
        "xcrun cache check skipped",
        L,
        "    problem = _xcrun_cache(home, roots, args.checkout)",
        '    problem = ""',
        [
            T
            + "A8eTheXcrunCache.test_the_location_helper_refuses_a_cache_a_reviewer_could_write"
        ],
    ),
    (
        "rename walk matches by lower()",
        H,
        '        if unicodedata.normalize("NFD", entry).casefold() in names:\n            yield entry\n            continue\n        if found:\n            try:\n                st = os.lstat(os.path.join(top, entry))\n            except OSError:\n                continue\n            if (st.st_dev, st.st_ino) in found:\n                yield entry\n\n\ntree = sys.argv[1]\nnames = set(sys.argv[2].split())\nfound = []',
        "        if entry.lower() in names:\n            yield entry\n            continue\n        if found:\n            try:\n                st = os.lstat(os.path.join(top, entry))\n            except OSError:\n                continue\n            if (st.st_dev, st.st_ino) in found:\n                yield entry\n\n\ntree = sys.argv[1]\nnames = set(sys.argv[2].split())\nfound = []",
        [
            T + "A7cTheVolumesOwnEquivalence.test_a_folded_spelling_matches_on_its_own",
            T + "A7cTheVolumesOwnEquivalence.test_both_walks_carry_the_same_matcher",
        ],
    ),
    (
        "identity leg disabled",
        H,
        "            if (st.st_dev, st.st_ino) in found:\n                yield entry\n\n\ntree = sys.argv[1]\nnames = set(sys.argv[2].split())\nfound = []",
        "            if False:\n                yield entry\n\n\ntree = sys.argv[1]\nnames = set(sys.argv[2].split())\nfound = []",
        [
            T
            + "A7cTheVolumesOwnEquivalence.test_an_entry_the_volume_returns_for_a_canonical_name_matches"
        ],
    ),
    (
        "status filter not applied",
        F,
        " | sed -e '/^ M /d' -e 's/^\\(.\\)M /\\1  /'",
        "",
        [
            T
            + "A8cAnIndexRefreshIsNotAMutation.test_an_outside_status_between_the_fingerprints_changes_nothing"
        ],
    ),
    (
        "settings.json permissions not read as grants",
        A,
        '        sources.append((settings, ("permissions",)))',
        "        sources.append((settings, ()))",
        [T + "A2dSettingsJsonPermissionsAreGrants"],
    ),
    (
        "wrapper inherited MODEL accepted",
        W,
        '\tif [[ ${MODEL} != "${_default_model}" ]]; then',
        "\tif false; then",
        [
            T
            + "A9BackendSelection.test_an_environment_model_on_antigravity_refuses_before_allocation"
        ],
    ),
    (
        "preflight inherited MODEL accepted",
        "scripts/review/preflight-antigravity.sh",
        'if [[ -n ${INHERITED_MODEL} && ${INHERITED_MODEL} != "${MODEL}" ]]; then',
        "if false; then",
        [
            T
            + "A5ThePreflight.test_an_inherited_model_that_differs_refuses_before_the_ping"
        ],
    ),
    (
        "preflight keeps every run",
        "scripts/review/preflight-antigravity.sh",
        "for _, path in runs[9:]:",
        "for _, path in runs[len(runs):]:",
        [T + "A5ThePreflight.test_only_the_newest_ten_runs_are_kept"],
    ),
    (
        "diag label as a repr",
        A,
        "            f'label=\"{args.label}\" '",
        '            f"label={args.label!r} "',
        [A2 + ".test_the_valid_base_run_passes"],
    ),
    (
        "a failed driver listing ignored",
        F,
        "        [[ ${_ug_rc} -le 1 ]] || exit 1",
        "        :",
        [
            T
            + "A8cTheNeutralizationCannotFailOpen.test_a_git_that_cannot_list_the_drivers_fails_closed"
        ],
    ),
    # --- the plan-required cells (C) and the E1/E2 findings ---
    (
        "an extra resolve line tolerated",
        A,
        "            {found.group(1)[:80] for found in resolved if found.group(1) != model}\n        )",
        "            {found.group(1)[:80] for found in resolved if found.group(1) != model}\n        ) if all(found.group(1) != model for found in resolved) else []",
        [A2 + ".test_an_extra_resolve_line_beside_the_right_one_refuses"],
    ),
    (
        "an extra label line tolerated",
        A,
        "            {found.group(1)[:80] for found in labels if found.group(1) != label}\n        )",
        "            {found.group(1)[:80] for found in labels if found.group(1) != label}\n        ) if all(found.group(1) != label for found in labels) else []",
        [A2 + ".test_an_extra_label_line_beside_the_right_one_refuses"],
    ),
    (
        "an unrecognised keyed line skipped",
        A,
        "            found = compiled.fullmatch(message)\n            if found is None:\n",
        "            found = compiled.fullmatch(message)\n            if found is None:\n                continue\n            if False:\n",
        [
            A2 + ".test_a_keyed_line_with_an_extra_tail_refuses",
            A2 + ".test_an_unrecognised_project_grants_line_refuses",
        ],
    ),
    (
        "a CLI inside a reviewed tree allowed",
        A,
        "        if any(inside(str(candidate), str(tree)) for tree in trees):",
        "        if False:",
        [
            T
            + "A4bAPlantedCliInAReviewedTreeNeverRuns.test_an_agy_in_a_tree_reached_through_an_outside_symlink_never_runs",
            T
            + "A4bAPlantedCliInAReviewedTreeNeverRuns.test_an_agy_in_the_working_tree_reached_through_dot_or_its_own_path_never_runs",
        ],
    ),
    (
        "harness timeout check dropped",
        H,
        "if [[ ! ${TIMEOUT} =~ ^[1-9][0-9]{0,4}$ ]]; then",
        "if false; then",
        [
            T
            + "A9bTheTimeoutCannotExecute.test_the_harness_called_directly_refuses_them_and_runs_nothing"
        ],
    ),
    (
        "project grants required on the probe",
        A,
        "    if model is not None and not projects:",
        "    if not projects:",
        [A2B + ".test_a_probe_log_without_project_grants_passes"],
    ),
    (
        "an unlisted command after the review (harness)",
        H,
        'BYTES_OUT="$(wc -c 2>/dev/null <"${OUT}" | tr -d \' \')"',
        'BYTES_OUT="$(wc -c 2>/dev/null <"${OUT}" | awk \'{print $1}\')"',
        [
            T
            + "A8bfEveryCommandAfterTheReviewIsListed.test_every_command_after_the_review_is_listed_or_absolute"
        ],
    ),
    (
        "an unlisted command after the review (fingerprint)",
        F,
        "    printf '\\036\\n'   # a record separator",
        "    head -c 0 </dev/null\n    printf '\\036\\n'   # a record separator",
        [
            T
            + "A8bfEveryCommandAfterTheReviewIsListed.test_every_command_after_the_review_is_listed_or_absolute"
        ],
    ),
    (
        "an unlisted command after the review (preflight)",
        "scripts/review/preflight-antigravity.sh",
        "\tprintf '%s\\n' \"${PING}\"\n",
        "\tprintf '%s\\n' \"${PING}\" | cat\n",
        [
            T
            + "A8bfEveryCommandAfterTheReviewIsListed.test_every_command_after_the_review_is_listed_or_absolute"
        ],
    ),
    (
        "plugin scripts not checked",
        L,
        '        ("the plugin\'s scripts", args.scripts),\n',
        "",
        [T + "A8TheHomeRoots.test_the_plugins_scripts_under_any_root_refuse"],
    ),
    (
        "probe built without the sandbox flag",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): the probe's `_argv` call ends with the list.
        '        args.agy_log + ".probe",\n        deny,\n    )\n',
        '        args.agy_log + ".probe",\n        deny,\n    )\n    probe_argv.remove("--sandbox")\n',
        [A2B + ".test_the_probe_argv_is_the_reviews_but_three_values"],
    ),
    (
        "probe effort inside the enum",
        A,
        '_PROBE_EFFORT = "unleashed-mail-settings-probe"',
        '_PROBE_EFFORT = "high"',
        [A2B + ".test_the_probe_argv_is_the_reviews_but_three_values"],
    ),
    (
        "review launched despite a failed probe",
        A,
        "    if (\n        probe_rc == 0\n",
        "    if False and (\n        probe_rc == 0\n",
        [A2B + ".test_a_probe_that_succeeded_stops_the_review"],
    ),
    (
        "probe posture asserted only after the review",
        A,
        # Re-anchored (COREDEV-3650 §3 item 6): both `_read_log` calls also take the list, and black wraps the review's.
        '    probe_facts, problem = _read_log(\n        args.agy_log + ".probe", None, None, config, workspace, deny\n    )\n    if problem:\n        return _fail(f"settings probe: {problem}")\n',
        '    probe_facts, probe_problem = _read_log(\n        args.agy_log + ".probe", None, None, config, workspace, deny\n    )\n',
        [
            A2B + ".test_a_widened_posture_in_the_probe_stops_the_review",
            A2B + ".test_an_operator_grant_in_the_probe_stops_the_review",
        ],
        [
            (
                A,
                "    facts, problem = _read_log(\n        args.agy_log, args.model, args.label, config, workspace, deny\n    )\n",
                '    if probe_problem:\n        return _fail(f"settings probe: {probe_problem}")\n    facts, problem = _read_log(\n        args.agy_log, args.model, args.label, config, workspace, deny\n    )\n',
            ),
        ],
    ),
    (
        "submodule key allowed",
        L,
        '        if lowered.startswith("submodule."):',
        "        if False:",
        [T + "A8cTheEnvironmentAndGitConfiguration.test_a_submodule_key_refuses"],
    ),
    (
        "rename walk follows symlinks",
        H,
        'os.walk(tree, topdown=True, followlinks=False):\n    if top == tree and ".git" in dirs:\n        dirs.remove(".git")\n    found.extend(',
        'os.walk(tree, topdown=True, followlinks=True):\n    if top == tree and ".git" in dirs:\n        dirs.remove(".git")\n    found.extend(',
        [
            T
            + "A7InstructionFilesAreNeutralized.test_the_reviewer_sees_only_renamed_instruction_files"
        ],
    ),
    (
        "verdict grep loosened",
        H,
        "grep -aE '^VERDICT: (APPROVE|APPROVE_WITH_NOTES|REQUEST_CHANGES)[[:space:]]*$'",
        "grep -aE '^VERDICT: '",
        [
            T
            + "A3bTheSummaryReportsTheResponsesOwnVerdict.test_an_echoed_template_line_is_no_verdict"
        ],
    ),
    (
        "1.5.22 widening keys dropped",
        A,
        '    "allowagentaccessnonworkspacefiles",\n    "allowedcommands",\n    "sandboxallownetwork",\n',
        "",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_1_5_22_widening_setting_refuses"
        ],
    ),
    (
        "terminal sandbox off accepted",
        A,
        "    if normal == _SANDBOX_SWITCH:",
        "    if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_1_5_22_widening_setting_refuses"
        ],
    ),
    (
        "false-like sandbox strings accepted",
        A,
        "            return value.strip().lower() in _FALSE_WORDS",
        "            return False",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_1_5_22_widening_setting_refuses"
        ],
    ),
    (
        "non-workspace access policy accepted",
        A,
        "    if normal == _ACCESS_POLICY:",
        "    if False:",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_each_1_5_22_widening_setting_refuses"
        ],
    ),
    (
        "the access policy's default refused",
        A,
        '        return not unset and not str(value).upper().endswith("UNSPECIFIED")',
        "        return not unset",
        [
            T
            + "A2dStoredGrantsRefuseBeforeAnythingRuns.test_the_defaults_of_the_1_5_22_settings_are_accepted"
        ],
    ),
    # --- the delta review (items 1-13 of the regression pass) ---
    (
        "case fold runs a bare tr",
        E,
        "\t_re_p=\"$(printf '%s' \"${_re_p}\" | LC_ALL=C /usr/bin/tr '[:upper:]' '[:lower:]')\"",
        "\t_re_p=\"$(printf '%s' \"${_re_p}\" | LC_ALL=C tr '[:upper:]' '[:lower:]')\"",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_the_case_fold_runs_no_tr_from_a_path_entry",
            T
            + "A8bNothingTheArmRunsComesFromAWritableRoot.test_planted_tools_in_a_temporary_path_entry_never_run",
        ],
        [
            (
                E,
                "\t_re_r=\"$(printf '%s' \"${_re_r%/}\" | LC_ALL=C /usr/bin/tr '[:upper:]' '[:lower:]')\"",
                "\t_re_r=\"$(printf '%s' \"${_re_r%/}\" | LC_ALL=C tr '[:upper:]' '[:lower:]')\"",
            ),
        ],
    ),
    (
        "credits line not recognised",
        A,
        'r"applyUserSettings: (?:inherited useG1Credits=true|no shared config permissions|stored shared config "',
        'r"applyUserSettings: (?:no shared config permissions|stored shared config "',
        [A2 + ".test_a_credits_line_beside_one_permissions_line_runs"],
    ),
    (
        "credits line counted",
        A,
        '        if not found.group(0).startswith("applyUserSettings: inherited ")',
        "        if True",
        [
            A2 + ".test_a_credits_line_beside_one_permissions_line_runs",
            A2 + ".test_a_credits_line_does_not_stand_in_for_the_permissions_line",
        ],
    ),
    (
        "workspace line selected by its old loose shape",
        A,
        (
            '    opened, problem = keyed(\n        "Creating CLI server backend:",\n'
            '        r"Creating CLI server backend: product=antigravity workspaceDirs=\\[([^\\]]*)\\] appDataDir=.+ "\n'
            '        r"languageServer=(?:true|false) codeAssist=(?:true|false)",\n        "workspace",\n    )'
        ),
        '    opened, problem = every(r"Creating CLI server backend: .*?workspaceDirs=\\[([^\\]]*)\\]"), ""',
        [A2 + ".test_a_workspace_line_with_an_extra_field_refuses"],
    ),
    (
        "sandbox line selected by its whole message",
        A,
        (
            '    sandboxed, problem = keyed(\n        "Print mode: enabling terminal sandbox",\n'
            '        r"Print mode: enabling terminal sandbox for this session",\n        "terminal-sandbox",\n    )'
        ),
        '    sandboxed, problem = every(r"Print mode: enabling terminal sandbox for this session\\Z"), ""',
        [A2 + ".test_a_sandbox_line_of_another_shape_refuses"],
    ),
    (
        "agent-mode line selected by its whole message",
        A,
        (
            '    planned, problem = keyed(\n        "Print mode: applying agent mode",\n'
            '        r"Print mode: applying agent mode plan",\n        "agent-mode",\n    )'
        ),
        '    planned, problem = every(r"Print mode: applying agent mode plan\\Z"), ""',
        [A2 + ".test_a_second_agent_mode_line_refuses"],
    ),
    (
        "settings.json permissions key not a grant key",
        A,
        '    "permissions": "permissions",\n',
        "",
        [
            T
            + "A2dSettingsJsonPermissionsAreGrants.test_a_case_variant_of_the_permissions_key_refuses"
        ],
    ),
    (
        "xcrun cache inside the checkout accepted (shell)",
        E,
        '\t\t! { [[ -n ${_re_top} ]] && _re_under "${_re_real}" "${_re_top}"; } &&\n',
        "",
        [
            T
            + "A8eTheXcrunCache.test_a_state_directory_inside_the_live_checkout_switches_the_cache_off"
        ],
    ),
    (
        "xcrun chain modes not checked",
        E,
        (
            "\t\t[[ -O ${_re_real} && -O ${_re_real%/*} ]] &&\n"
            '\t\t[[ -n "$(find "${_re_real%/*}" "${_re_real}" -prune -perm 0700 2>/dev/null | sed -n \'2p\')" ]]; then'
        ),
        "\t\t[[ -O ${_re_real} && -O ${_re_real%/*} ]]; then",
        [T + "A8eTheXcrunCache.test_a_chain_not_exactly_0700_switches_the_cache_off"],
    ),
    (
        "xcrun state chain made under the caller's umask",
        E,
        '(umask 077 && mkdir -p -- "${_re_state}")',
        '(mkdir -p -- "${_re_state}")',
        [
            T
            + "A8eTheXcrunCache.test_a_fresh_state_chain_is_private_under_a_permissive_umask"
        ],
    ),
    (
        "xcrun cache inside the checkout accepted (helper)",
        L,
        "    if checkout and inside(real, os.path.realpath(checkout)):",
        "    if False:",
        [
            T
            + "A8eTheXcrunCache.test_the_location_helper_refuses_a_cache_inside_the_live_checkout"
        ],
    ),
    (
        "any xcrun_nocache value switches the cache off",
        L,
        '    if nocache == "1":\n        return ""',
        '    if nocache:\n        return ""',
        [T + "A8eTheXcrunCache.test_only_xcrun_nocache_1_switches_the_cache_off"],
    ),
    (
        "optional prefix not stripped",
        L,
        "            target = value.removeprefix(optional)",
        "            target = value",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_an_optional_attributes_file_under_a_temporary_root_refuses"
        ],
    ),
    (
        "status filtered in a checkout with a gitlink",
        F,
        '160000 "*) [[ -z ${_tf_status} ]] || printf \'%s\\n\' "${_tf_status}" ;;',
        "160000 \"*) [[ -z ${_tf_status} ]] || printf '%s\\n' \"${_tf_status}\" | sed -e '/^ M /d' -e 's/^\\(.\\)M /\\1  /' ;;",
        [
            T
            + "A8cAnIndexRefreshIsNotAMutation.test_a_change_inside_a_submodule_moves_the_fingerprint"
        ],
    ),
    (
        "a driver name holding = neutralized as written",
        F,
        "            [[ ${_ug_name} != *=* ]] || exit 1",
        "            :",
        [
            T
            + "A8cTheNeutralizationCannotFailOpen.test_a_driver_whose_name_holds_an_equals_sign_fails_the_probe"
        ],
    ),
    (
        "publication refusal not named after publication",
        H,
        (
            "\t\tprintf 'gemini arm (%s): the harness refused publication (exit 4): see the GATE FAILED line above; see %s.diag\\n' \\\n"
            '\t\t\t"${MODEL}" "${OUT}" >&2\n'
        ),
        "",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_leaf_written_in_a_clean_round_refuses_publication"
        ],
    ),
    (
        "a failed rename is a traceback",
        H,
        'except OSError as error:\n    sys.exit(f"GATE FAILED — the verified answer could not be published: {error}")',
        "except ArithmeticError:\n    raise",
        [
            T
            + "A10RefusedRoundsAreMissing.test_a_publication_that_fails_to_rename_refuses_without_a_traceback"
        ],
    ),
    (
        "harness refusal not remembered",
        H,
        "\tRC=4\n\tHARNESS_REFUSED=1\n",
        "\tRC=4\n",
        [
            T
            + "A10RefusedRoundsAreMissing.test_stray_terminal_output_refuses_an_otherwise_clean_round"
        ],
    ),
    (
        "timeout and overflow endings swapped",
        E,
        "\tif [[ $1 -eq 124 ]]; then\n\t\tprintf 'timed out (exit 124)'\n\telif [[ $1 -eq 125 ]]; then",
        "\tif [[ $1 -eq 125 ]]; then\n\t\tprintf 'timed out (exit 124)'\n\telif [[ $1 -eq 124 ]]; then",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_reviewer_ending_names_each_kind_of_ending"
        ],
    ),
    (
        "every ending read as a signal",
        E,
        "\telif [[ $1 -gt 128 ]]; then",
        "\telif [[ $1 -ge 0 ]]; then",
        [
            T
            + "A8cTheEnvironmentAndGitConfiguration.test_reviewer_ending_names_each_kind_of_ending",
            T
            + "A5ThePreflight.test_a_ping_that_ends_without_a_recorded_refusal_says_so",
        ],
    ),
    (
        "a run vanishing mid-prune fails the preflight",
        "scripts/review/preflight-antigravity.sh",
        "        except FileNotFoundError:\n            continue  # a concurrent preflight pruned it first (delta review)",
        "        except NotADirectoryError:\n            continue  # a concurrent preflight pruned it first (delta review)",
        [T + "A5ThePreflight.test_the_prune_skips_a_run_that_vanishes_while_it_lists"],
    ),
    (
        "agy kill lock dropped",
        A,
        "_GROUP_LOCK = threading.RLock()\n",
        "_GROUP_LOCK = contextlib.nullcontext()\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_a_reap_waits_for_a_kill_already_in_progress"
        ],
    ),
    (
        "agy late killer allowed",
        A,
        "        if proc not in _ACTIVE:\n            return  # reaped, or being reaped: its pid may already name a stranger's group\n",
        "",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_no_group_is_signalled_once_its_reap_has_begun"
        ],
    ),
    (
        "agy reap leaves the CLI killable",
        A,
        "        if proc in _ACTIVE:\n            _ACTIVE.remove(proc)\n",
        "        pass\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_no_group_is_signalled_once_its_reap_has_begun"
        ],
    ),
    (
        "agy kqueue ESRCH taken as running",
        A,
        "            not (each.flags & select.KQ_EV_ERROR) or each.data == errno.ESRCH\n",
        "            not (each.flags & select.KQ_EV_ERROR)\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "agy kqueue waits for the wrong event",
        A,
        "                fflags=select.KQ_NOTE_EXIT,\n",
        "                fflags=select.KQ_NOTE_FORK,\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "agy kqueue ignores the timeout",
        A,
        "            fired = queue.control([event], 1, timeout)\n",
        "            fired = queue.control([event], 1, 0)\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "agy waitid reaps",
        A,
        "        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:\n",
        "        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG) is None:\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "agy waitid ignores the timeout",
        A,
        "            if deadline is not None and time.monotonic() >= deadline:\n",
        "            if False:\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "fallback kill lock dropped",
        "scripts/review/gemini-review-run.py",
        "_GROUP_LOCK = threading.RLock()\n",
        "_GROUP_LOCK = contextlib.nullcontext()\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_a_reap_waits_for_a_kill_already_in_progress"
        ],
    ),
    (
        "fallback late killer allowed",
        "scripts/review/gemini-review-run.py",
        "        if proc not in _ACTIVE:\n            return  # reaped, or being reaped: its pid may already name a stranger's group\n",
        "",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_no_group_is_signalled_once_its_reap_has_begun"
        ],
    ),
    (
        "fallback reap leaves the CLI killable",
        "scripts/review/gemini-review-run.py",
        "        if proc in _ACTIVE:\n            _ACTIVE.remove(proc)\n",
        "        pass\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_no_group_is_signalled_once_its_reap_has_begun"
        ],
    ),
    (
        "fallback kqueue ESRCH taken as running",
        "scripts/review/gemini-review-run.py",
        "            not (each.flags & select.KQ_EV_ERROR) or each.data == errno.ESRCH\n",
        "            not (each.flags & select.KQ_EV_ERROR)\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "fallback kqueue waits for the wrong event",
        "scripts/review/gemini-review-run.py",
        "                fflags=select.KQ_NOTE_EXIT,\n",
        "                fflags=select.KQ_NOTE_FORK,\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "fallback kqueue ignores the timeout",
        "scripts/review/gemini-review-run.py",
        "            fired = queue.control([event], 1, timeout)\n",
        "            fired = queue.control([event], 1, 0)\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "fallback waitid reaps",
        "scripts/review/gemini-review-run.py",
        "        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:\n",
        "        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG) is None:\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "fallback waitid ignores the timeout",
        "scripts/review/gemini-review-run.py",
        "            if deadline is not None and time.monotonic() >= deadline:\n",
        "            if False:\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_exit_is_learned_without_reaping"
        ],
    ),
    (
        "agy reader reaps the leader",
        A,
        "            if _exited(proc, 0):\n",
        "            if proc.poll() is not None:\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_agy_run_signals_its_group_while_the_leader_is_unreaped"
        ],
    ),
    (
        "agy leader reaped before its group is signalled",
        A,
        "    _exited(proc, 10)\n",
        "    with contextlib.suppress(subprocess.TimeoutExpired):\n        proc.wait(timeout=10)\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_agy_run_signals_its_group_while_the_leader_is_unreaped"
        ],
    ),
    (
        "fallback leader reaped before its group is signalled",
        "scripts/review/gemini-review-run.py",
        "    _exited(proc, None)\n",
        "    proc.wait()\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_the_fallback_run_signals_its_group_while_the_leader_is_unreaped"
        ],
    ),
    (
        "agy SIGCHLD left as inherited",
        A,
        "    signal.signal(signal.SIGCHLD, signal.SIG_DFL)\n",
        "    pass\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_an_ignored_sigchld_cannot_reap_the_agy_cli_first"
        ],
    ),
    (
        "fallback SIGCHLD left as inherited",
        "scripts/review/gemini-review-run.py",
        "    signal.signal(signal.SIGCHLD, signal.SIG_DFL)\n",
        "    pass\n",
        [
            T
            + "A11cTheGroupIsSignalledOnlyBeforeTheReap.test_an_ignored_sigchld_cannot_reap_the_fallback_cli_first"
        ],
    ),
    (
        "guard note counted toward the floor",
        G,
        "    if arguments.min_bytes and len(payload) - uncounted < arguments.min_bytes:\n",
        "    if arguments.min_bytes and len(payload) < arguments.min_bytes:\n",
        [
            T
            + "A7dTheGuardNoteIsNotCountedTowardTheFloor.test_the_task_needs_the_same_bytes_with_and_without_the_note",
            T
            + "A7dTheGuardNoteIsNotCountedTowardTheFloor.test_a_stub_that_only_names_the_plan_is_refused_on_the_default_backend",
        ],
    ),
    (
        "floor discounts the whole guard",
        G,
        '        uncounted = len(guard.encode("utf-8")) - len(READ_ONLY_GUARD.encode("utf-8"))\n',
        '        uncounted = len(guard.encode("utf-8"))\n',
        [
            T
            + "A7dTheGuardNoteIsNotCountedTowardTheFloor.test_the_task_needs_the_same_bytes_with_and_without_the_note"
        ],
    ),
    # --- COREDEV-3650 §3 item 6, new rows 1-40 (H harness, A adapter, P preflight). Each name opens with the row's
    # number in the plan's table; each mutation is the row's, re-expressed on the code M2 wrote. ---
    (
        "3650 row 1: staging --rel given PROMPT_REL",
        H,
        '--tree "${TREE}" --rel "${STAGED_PROMPT_REL}"',
        '--tree "${TREE}" --rel "${PROMPT_REL}"',
        [
            A12 + ".test_the_prompt_is_staged_in_the_workspace_and_named_relative",
            A7 + ".test_an_instruction_state_directory_no_longer_reaches_the_copy",
            A7B + ".test_a_folded_instruction_state_directory_no_longer_reaches_it",
        ],
    ),
    (
        "3650 row 2: default launch path made absolute",
        H,
        '"Read and follow ${STAGED_PROMPT_REL}") >/dev/null',
        '"Read and follow ${TREE}/${STAGED_PROMPT_REL}") >/dev/null',
        [A12 + ".test_the_prompt_is_staged_in_the_workspace_and_named_relative"],
    ),
    (
        "3650 row 3: the .unleashed-review refusal made a no-op",
        H,
        '    if unicodedata.normalize("NFD", entry).casefold() == ".unleashed-review":\n',
        "    if False:\n",
        [
            A12 + ".test_a_committed_unleashed_review_entry_refuses_before_launch",
            GC7 + ".test_a_committed_unleashed_review_entry_refuses_the_fallback",
        ],
    ),
    (
        "3650 row 4: the prompt digest comparison made false",
        H,
        'if [[ ${ACTUAL_PROMPT_SHA} != "${PROMPT_TREE_SHA}" ]]; then\n',
        "if false; then\n",
        [A12 + ".test_a_reviewer_rewrite_of_the_staged_prompt_voids_the_round"],
    ),
    (
        "3650 row 5: fallback launch given TREE/PROMPT_REL",
        H,
        '"Read and follow ${TREE}/${STAGED_PROMPT_REL}") >/dev/null',
        '"Read and follow ${TREE}/${PROMPT_REL}") >/dev/null',
        [GC4A + ".test_the_fallback_prompt_is_staged_in_the_workspace"],
    ),
    # Rows 6 and 10 put the tree, or the ping, under the fixtures' `$TMPDIR`, whose hundreds of entries the budget
    # would refuse (scored broken): each also raises `_LOGGED_FORM_LIMIT`, so its cell fails on the location.
    (
        "3650 row 6: default TREE_BASE set to SCR",
        H,
        '\tTREE_BASE="${TREE_RUN}"\n',
        '\tTREE_BASE="${SCR}"\n',
        [A12 + ".test_the_tree_is_alone_in_a_private_run_directory_and_removed"],
        [(A, "_LOGGED_FORM_LIMIT = 14_000\n", "_LOGGED_FORM_LIMIT = 10**7\n")],
    ),
    (
        "3650 row 7: the cleanup's TREE_RUN line dropped",
        H,
        '\t[[ -n ${TREE_RUN} ]] && rm -rf -- "${TREE_RUN}"\n',
        "",
        [
            A12 + ".test_the_tree_is_alone_in_a_private_run_directory_and_removed",
            A10 + ".test_a_term_while_the_reviewer_runs_removes_the_run_directory",
            A10 + ".test_an_int_while_the_reviewer_runs_removes_the_run_directory",
            A10 + ".test_a_hup_while_the_reviewer_runs_removes_the_run_directory",
        ],
    ),
    (
        "3650 row 8: a TERM/INT/HUP trap emptying TREE_RUN",
        H,
        "trap cleanup EXIT\n",
        "trap cleanup EXIT\ntrap 'TREE_RUN=\"\"; exit 1' TERM INT HUP\n",
        [
            A10 + ".test_a_term_while_the_reviewer_runs_removes_the_run_directory",
            A10 + ".test_an_int_while_the_reviewer_runs_removes_the_run_directory",
            A10 + ".test_a_hup_while_the_reviewer_runs_removes_the_run_directory",
        ],
    ),
    (
        # `TMP_ROOT` defined on the fallback too, so the cell fails on the location, not an unbound variable.
        "3650 row 9: fallback TREE_BASE made like the default's",
        H,
        '\tTREE_BASE="${SCR}"\n',
        '\tTMP_ROOT="$(CDPATH=\'\' cd -P /tmp && pwd -P)"\n\tTREE_RUN="$(mktemp -d "${TMP_ROOT}/unleashed-review.XXXXXXXX")"\n\tTREE_BASE="${TREE_RUN}"\n',
        [GC4A + ".test_the_fallback_tree_stays_in_its_scratch"],
    ),
    (
        # The template and the shape check are left as they are, and pass. Declared darwin in NEEDS.
        "3650 row 10: the ping's TMP_ROOT set to TMPDIR's physical path",
        P,
        "TMP_ROOT=\"$(CDPATH='' cd -P /tmp && pwd -P)\"",
        'TMP_ROOT="$(CDPATH=\'\' cd -P "${TMPDIR}" && pwd -P)"',
        [A5 + ".test_the_ping_runs_from_a_private_scratch_under_the_real_tmp"],
        [(A, "_LOGGED_FORM_LIMIT = 14_000\n", "_LOGGED_FORM_LIMIT = 10**7\n")],
    ),
    (
        # The base run is red on rc 1: an ancestor in the list (no ENVIRONMENT phrase).
        "3650 row 11: the chain component not excluded at its level",
        A,
        "            if name == skip or is_link:\n",
        "            if is_link:\n",
        [
            A13 + ".test_every_chain_sibling_is_denied_and_nothing_else",
            A2 + ".test_the_valid_base_run_passes",
        ],
    ),
    (
        "3650 row 12: the tree's own level skipped",
        A,
        "    for index, component in enumerate(parts):\n",
        "    for index, component in enumerate(parts[:-1]):\n",
        [A13 + ".test_every_chain_sibling_is_denied_and_nothing_else"],
    ),
    (
        "3650 row 13: root entries not listed",
        A,
        "    for index, component in enumerate(parts):\n",
        "    for index, component in enumerate(parts):\n        if index == 0:\n            continue\n",
        [A13 + ".test_every_chain_sibling_is_denied_and_nothing_else"],
    ),
    (
        # Kept at every level: the chain levels' and the descent's.
        "3650 row 14: symlink entries kept",
        A,
        "            if name == skip or is_link:\n",
        "            if name == skip:\n",
        [A13 + ".test_symlink_entries_are_skipped_at_every_level"],
        [
            (
                A,
                "        for child, is_link, _is_dir in children:\n            if is_link:\n                continue\n",
                "        for child, is_link, _is_dir in children:\n",
            )
        ],
    ),
    (
        "3650 row 15: dot-named entries skipped",
        A,
        "            if name == skip or is_link:\n",
        '            if name == skip or is_link or name.startswith("."):\n',
        [A13 + ".test_every_chain_sibling_is_denied_and_nothing_else"],
    ),
    (
        "3650 row 16: a collided rule dropped instead of descended",
        A,
        "            problem = self.descend(\n                path, [*components, name], is_dir=is_dir, nearest=nearest\n            )\n",
        '            problem = ""\n',
        [A13 + ".test_a_colliding_rule_descends_exactly_one_level"],
    ),
    (
        "3650 row 17: a collided rule kept",
        A,
        "            if not self.collides([*components, name]):\n",
        "            if True:\n",
        [A13 + ".test_a_colliding_rule_descends_exactly_one_level"],
    ),
    (
        "3650 row 18: descent recursive, not one level",
        A,
        "            if self.collides([*components, child]):\n                return (\n",
        "            if self.collides([*components, child]):\n                problem = self.descend(\n                    _child(path, child), [*components, child], is_dir=_is_dir, nearest=nearest\n                )\n                if problem:\n                    return problem\n                continue\n            if False:\n                return (\n",
        [A13 + ".test_a_second_level_collision_refuses"],
    ),
    (
        "3650 row 19: a colliding file kept",
        A,
        "        if children is None:\n",
        '        if children is None and not is_dir:\n            self.rules.append(path)\n            return ""\n        if children is None:\n',
        [A13 + ".test_an_undescendable_collision_is_dropped_and_reported"],
    ),
    (
        "3650 row 20: an uncovered collision not written to .diag",
        A,
        "    if uncovered:\n        with contextlib.suppress(OSError):\n",
        "    if False:\n        with contextlib.suppress(OSError):\n",
        [A2 + ".test_an_uncovered_collision_is_named_in_diag"],
    ),
    (
        "3650 row 21: a chain level's listing error swallowed",
        A,
        "            entries = _scan(directory)\n        except OSError as error:\n            return (\n",
        '            entries = _scan(directory)\n        except OSError as error:\n            return "" if error else (\n',
        [A13 + ".test_an_unlistable_chain_level_refuses"],
    ),
    (
        "3650 row 22: the resolved at-above-into check made a no-op",
        A,
        "        if (\n            resolved == real\n",
        "        if False and (\n            resolved == real\n",
        [A13 + ".test_a_rule_resolving_at_above_or_into_the_tree_refuses"],
    ),
    (
        "3650 row 23: the budget check made a no-op",
        A,
        "    if size > _LOGGED_FORM_LIMIT:\n",
        "    if False:\n",
        [
            A13 + ".test_the_budget_boundary",
            A2 + ".test_a_deny_list_over_the_budget_refuses_before_the_probe",
        ],
    ),
    (
        "3650 row 24: the budget compared with >=",
        A,
        "    if size > _LOGGED_FORM_LIMIT:\n",
        "    if size >= _LOGGED_FORM_LIMIT:\n",
        [A13 + ".test_the_budget_boundary"],
    ),
    (
        "3650 row 25: the control-character check made a no-op",
        A,
        "        if any(_breaks_a_line(character) for character in rule):\n",
        "        if False:\n",
        [A2 + ".test_a_rule_with_a_control_character_refuses_before_the_probe"],
    ),
    (
        "3650 row 26: _PROTECTED_READS emptied",
        A,
        "_PROTECTED_READS: Final[tuple[str, ...]] = (\n",
        "_PROTECTED_READS: Final[tuple[str, ...]] = () and (\n",
        [A4 + ".test_the_cli_receives_the_computed_deny_list"],
    ),
    (
        "3650 row 27: the probe given no read rules",
        A,
        '        args.agy_log + ".probe",\n        deny,\n    )\n',
        '        args.agy_log + ".probe",\n        [rule for rule in deny if not rule.startswith("read_file(")],\n    )\n',
        [A2B + ".test_the_probe_and_the_review_carry_one_computed_list"],
    ),
    (
        "3650 row 28: the .vscode rename made a no-op",
        H,
        "    os.rename(os.path.join(tree, entry), os.path.join(tree, moved))\n",
        "    pass\n",
        [A7 + ".test_the_root_vscode_is_renamed_and_denied"],
    ),
    (
        "3650 row 29: .vscode matched by exact spelling",
        H,
        "for entry in list(instruction_entries(tree, sorted(os.listdir(tree)), renamed_roots)):\n",
        "for entry in [name for name in sorted(os.listdir(tree)) if name in renamed_roots]:\n",
        [A7B + ".test_a_folded_root_vscode_is_renamed"],
    ),
    (
        # The rename then raises onto the committed target, which the cell's no-Traceback assertion catches.
        "3650 row 30: the .vscode rename's collision refusal made a no-op",
        H,
        "    if os.path.lexists(os.path.join(tree, moved)):\n",
        "    if False:\n",
        [A7 + ".test_a_protected_rename_collision_refuses_naming_the_target"],
    ),
    (
        "3650 row 31: the protected-plan refusal made a no-op",
        H,
        'if unicodedata.normalize("NFD", first).casefold() in names:\n',
        "if False:\n",
        [A7 + ".test_a_plan_under_a_protected_root_name_refuses"],
    ),
    (
        # The note's new sentences replaced by e8f47a7's closing ones: the line is then e8f47a7's byte for byte.
        "3650 row 32: GUARD_NOTE given its e8f47a7 text",
        H,
        'A root .vscode directory, if the repository has one, was renamed the same way: read it as .vscode.unleashed-review. Root credential files (.env, .env.local, .env.development, .env.production, .env.staging, .netrc, .npmrc, .pypirc and .git-credentials) are withheld by design: do not read them. Your task is staged in the .unleashed-review directory at the root of this workspace. Cite every file by its workspace-relative path, never an absolute one. Do not delegate any part of this review to a sub-agent: a review that uses one is discarded. Read only files inside this workspace; a read of any other path, of the root .git directory or of a withheld file is refused by design, so do not retry it; a few such reads still end the review unfinished."\n',
        'Do not delegate any part of this review to a sub-agent: a review that uses one is discarded. Do not open any file outside this workspace (skill files included): such a read is refused and ends the review unfinished."\n',
        [A7D + ".test_the_guard_note_names_the_renames_and_the_staged_task"],
    ),
    (
        "3650 row 33: a prefix of a computed form accepted",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        "        if found.group(2) != _PERMISSION_MODE or not any(form.startswith(found.group(1)) for form in forms):\n",
        [A2 + ".test_a_logged_line_cut_inside_the_deny_list_refuses"],
    ),
    (
        "3650 row 34: a line starting with a computed form accepted",
        A,
        "        if found.group(2) != _PERMISSION_MODE or found.group(1) not in forms:\n",
        "        if found.group(2) != _PERMISSION_MODE or not any(found.group(1).startswith(form) for form in forms):\n",
        [A2 + ".test_a_logged_line_with_text_after_the_form_refuses"],
    ),
    (
        # 2.8.38's refusal (e8f47a7), its two forms joined from the computed ones.
        "3650 row 35: the posture refusal text back to 2.8.38's",
        A,
        "            return {}, _posture_refusal(found.group(1), found.group(2), deny)\n",
        '            return {}, (\n                f"the session\'s permissions were {found.group(1)[:120]!r} / {found.group(2)[:40]!r}, not "\n                f"{_PERMISSION_MODE!r} with exactly {\' or \'.join(repr(form) for form in forms)} (no grants; every command and every write denied); "\n                "only measured forms are accepted, so a CLI update that changes this line refuses every round "\n                "until the new form is measured"\n            )\n',
        [A2 + ".test_the_posture_refusal_names_the_computed_list"],
    ),
    (
        "3650 row 36: read_file dropped from _DENY_PATTERN's kinds",
        A,
        "(?P<kind>command|unsandboxed|write_file|read_file) ",
        "(?P<kind>command|unsandboxed|write_file) ",
        [A2 + ".test_a_rule_refused_read_is_counted_and_named"],
    ),
    (
        "3650 row 37: the quoted path required to equal the resolved",
        A,
        '            and by_rule.group("kind") == "read_file"\n',
        '            and by_rule.group("kind") == "read_file"\n            and message.startswith(f\'permission check failed for read_file "{by_rule.group("resolved")}": \')\n',
        [A2 + ".test_a_rule_refused_read_is_counted_and_named"],
    ),
    (
        # With the test made true, the recording lines are guarded, so a read with no match records no `.group`.
        "3650 row 38: any read_file ERROR counted refused",
        A,
        "        if (\n            by_rule is not None\n",
        "        if True or (\n            by_rule is not None\n",
        [A2 + ".test_a_failed_read_is_not_counted_refused"],
        [
            (
                A,
                '            self.refused_reads.append(by_rule.group("resolved") or given)\n            self.refused_resolved.append(by_rule.group("resolved"))\n',
                '            self.refused_reads.append((by_rule.group("resolved") if by_rule else None) or given)\n            if by_rule is not None:\n                self.refused_resolved.append(by_rule.group("resolved"))\n',
            )
        ],
    ),
    (
        "3650 row 39: the read refusal's kind not compared",
        A,
        '            and by_rule.group("kind") == "read_file"\n            and failure.get("type") == "TOOL_ERROR"\n',
        '            and failure.get("type") == "TOOL_ERROR"\n',
        [A2 + ".test_a_read_refusal_naming_another_kind_is_not_counted"],
    ),
    (
        "3650 row 40: REFUSED READ lines not printed",
        A,
        "        for path in stream.refused_reads[:_REFUSED_READ_LINES]\n",
        "        for path in stream.refused_reads[:0]\n",
        [A2 + ".test_a_rule_refused_read_is_counted_and_named"],
    ),
    # --- COREDEV-3650 §3 item 6, new rows 41-81, named and re-expressed as rows 1-40 are. ---
    (
        "3650 row 41: the auto-denied clause omitted",
        A,
        '            f"its output is not a review; {_asked_reads(stream, workspace)}"\n',
        '            "its output is not a review"\n',
        [A2 + ".test_an_auto_denied_read_names_both_paths"],
    ),
    (
        # The parenthesised path's pattern captures the quoted spelling instead. Declared darwin in NEEDS.
        "3650 row 42: the resolved path taken from the quoted spelling",
        A,
        '){2}).*": user denied permission for read_file\\(\'\n    r"(?P<resolved>.*)\\)\\nDo not attempt to circumvent",\n',
        '){2})(?P<resolved>.*)": user denied permission for read_file\\(\'\n    r".*\\)\\nDo not attempt to circumvent",\n',
        [A2 + ".test_an_auto_denied_read_names_both_paths"],
    ),
    (
        "3650 row 43: an output-less DONE read not recorded",
        A,
        "            else:\n                self.asked_reads.append((given, None, step))\n",
        "            else:\n                pass\n",
        [A2 + ".test_an_auto_denied_read_left_done_names_its_parameter"],
    ),
    (
        "3650 row 44: the renderer's step 1 dropped",
        A,
        "    text = _normal(path)\n",
        "    text = path\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        "3650 row 45: HOME not compared",
        A,
        '    homes = [_normal(home), os.path.realpath(home)] if home.startswith("/") else []\n',
        "    homes: list[str] = []\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        "3650 row 46: USER and the home basename not redacted",
        A,
        '    tokens = _identity_tokens(os.environ.get("USER"), home)\n',
        "    tokens: list[str] = []\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        "3650 row 47: @ and email-shaped tokens not redacted",
        A,
        '        if "@" in part:\n',
        "        if False:\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        "3650 row 48: control characters not escaped",
        A,
        "        if not _breaks_a_line(character):\n",
        "        if True:\n",
        [A2 + ".test_a_refused_read_path_with_a_control_character_is_escaped"],
    ),
    (
        "3650 row 49: the 160-character cut dropped",
        A,
        "    return _escape(_redact(text, tokens))[:_RENDER_CUT]\n",
        "    return _escape(_redact(text, tokens))\n",
        [A2 + ".test_a_long_refused_read_path_is_cut"],
    ),
    (
        "3650 row 50: the twenty-line cap dropped",
        A,
        "        for path in stream.refused_reads[:_REFUSED_READ_LINES]\n",
        "        for path in stream.refused_reads\n",
        [A2 + ".test_refused_read_lines_stop_at_twenty_and_count_the_rest"],
    ),
    (
        # The lines printed at the interpreter's exit, after whichever refusal `_fail` printed.
        "3650 row 51: REFUSED READ lines after the refusal",
        A,
        "    _report_reads(deny, stream, workspace)\n",
        '    __import__("atexit").register(_report_reads, deny, stream, workspace)\n',
        [A2 + ".test_refused_read_lines_precede_a_later_refusal"],
    ),
    (
        "3650 row 52: the READ DENIES line not printed",
        A,
        '    lines = [\n        f"GEMINI ARM READ DENIES {len(deny)} rules, {size} bytes, {room}% of the log line\'s room"\n    ]\n',
        "    lines: list[str] = []\n",
        [A2 + ".test_the_read_deny_size_is_reported"],
    ),
    (
        "3650 row 53: --plan not passed",
        H,
        '\t\tPLAN_OPTION=(--plan "${PLAN_REL}")\n',
        "\t\tPLAN_OPTION=()\n",
        [
            A6 + ".test_the_adapter_is_given_the_bound_plan_and_prompt",
            A10 + ".test_a_round_whose_reviewer_never_read_the_plan_is_missing",
        ],
    ),
    (
        "3650 row 54: the plan-read check made a no-op",
        A,
        "    if (\n        args.plan is not None\n",
        "    if False and (\n        args.plan is not None\n",
        [
            A2 + ".test_a_review_that_never_read_the_plan_refuses",
            A10 + ".test_a_round_whose_reviewer_never_read_the_plan_is_missing",
        ],
    ),
    (
        # The inside test keeps `realpath`; the path recorded for the plan-read check is the read's own `Path`.
        # Declared darwin in NEEDS.
        "3650 row 55: the plan's Path compared without realpath",
        A,
        "            self.read_paths.append(real)\n",
        "            self.read_paths.append(given)\n",
        [A2 + ".test_a_review_that_read_the_plan_passes"],
    ),
    (
        # Both kinds recorded for the plan-read check: an output-less `DONE` read's `Path` and a rule-refused one's.
        "3650 row 56: a refused or output-less read of the plan counted",
        A,
        "            else:\n                self.asked_reads.append((given, None, step))\n",
        "            else:\n                self.asked_reads.append((given, None, step))\n                if given is not None:\n                    self.read_paths.append(os.path.realpath(given))\n",
        [A2 + ".test_a_refused_or_output_less_read_of_the_plan_does_not_count"],
        [
            (
                A,
                '            self.refused_resolved.append(by_rule.group("resolved"))\n            return True\n',
                '            self.refused_resolved.append(by_rule.group("resolved"))\n            if given is not None:\n                self.read_paths.append(os.path.realpath(given))\n            return True\n',
            )
        ],
    ),
    (
        "3650 row 57: the plan matched by its basename",
        A,
        "        and os.path.realpath(Path(workspace) / args.plan) not in stream.read_paths\n",
        "        and os.path.basename(args.plan)\n        not in {os.path.basename(path) for path in stream.read_paths}\n",
        [A2 + ".test_a_read_of_another_file_named_like_the_plan_does_not_count"],
    ),
    (
        "3650 row 58: in-tree paths not shown workspace-relative",
        A,
        "    inside = _beneath(text, _normal(workspace)) if workspace else None\n",
        "    inside = None\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        # Without the marker the fixture never finds the default backend's scratch: the moment is never reached.
        "3650 row 59: SCR/round not written",
        H,
        '\tif ! printf \'%s\\n\' "${OUT##*/}" >"${SCR}/round"; then\n',
        "\tif false; then\n",
        [
            A10 + ".test_a_hard_kill_during_verification_publishes_nothing",
            A10 + ".test_a_term_during_verification_publishes_nothing",
        ],
    ),
    (
        "3650 row 60: every protected name but .git renamed",
        H,
        'renamed_roots = {".vscode"}\n',
        "renamed_roots = set(sys.argv[3].split())\n",
        [A7 + ".test_root_credential_names_stay_denied_and_unrenamed"],
    ),
    (
        "3650 row 61: the credential-variant refusal made a no-op",
        H,
        "    if entry not in withheld:\n",
        "    if False:\n",
        [A7B + ".test_a_root_credential_name_in_another_spelling_refuses"],
    ),
    (
        # The rename pass walks the whole tree, as the instruction pass does, instead of listing the root.
        "3650 row 62: the .vscode rename applied at every depth",
        H,
        "for entry in list(instruction_entries(tree, sorted(os.listdir(tree)), renamed_roots)):\n",
        "for entry in [os.path.relpath(os.path.join(top, name), tree) for top, dirs, files in os.walk(tree) for name in instruction_entries(top, sorted(dirs + files), renamed_roots)]:\n",
        [A7 + ".test_the_root_vscode_is_renamed_and_denied"],
    ),
    (
        "3650 row 63: an unlistable colliding directory kept",
        A,
        "        except OSError:\n            children = None\n",
        '        except OSError:\n            self.rules.append(path)\n            return ""\n',
        [A13 + ".test_an_undescendable_collision_is_dropped_and_reported"],
    ),
    (
        # The walk before the probe; the post-run walk (row 70) is left, so each subTest fails on the CLI having run.
        "3650 row 64: the ancestor check made a no-op",
        A,
        "    problem = _ancestor_problem(workspace)\n    if problem:\n        return _fail(problem, 1)\n",
        '    problem = ""\n    if problem:\n        return _fail(problem, 1)\n',
        [A2 + ".test_a_reviewer_name_above_the_workspace_refuses_before_probe"],
    ),
    (
        "3650 row 65: ancestor names compared without case folding",
        A,
        '            folded = unicodedata.normalize("NFD", name).casefold()\n',
        '            folded = unicodedata.normalize("NFD", name)\n',
        [A2 + ".test_a_reviewer_name_above_the_workspace_refuses_before_probe"],
    ),
    (
        "3650 row 66: the ping run in the scratch, not in ping",
        P,
        '(cd "${SCRATCH}/ping" && python3',
        '(cd "${SCRATCH}" && python3',
        [A5 + ".test_the_ping_runs_from_a_private_scratch_under_the_real_tmp"],
    ),
    (
        "3650 row 67: the in-tree refusal made a no-op",
        A,
        "    problem = _in_tree_problem(stream, workspace)\n",
        '    problem = ""\n',
        [A2 + ".test_a_rule_refused_read_of_an_existing_tree_file_refuses"],
    ),
    (
        "3650 row 68: a colliding /Users or /Volumes descended",
        A,
        "        if len(components) == 1 and components[0] in _UNDESCENDED_ROOT_NAMES:\n",
        "        if False:\n",
        [A13 + ".test_a_second_level_collision_refuses"],
    ),
    (
        "3650 row 69: identity-bearing chain rules kept",
        A,
        "            if nearest and _identity_bearing(name, self.user, self.home):\n",
        "            if False:\n",
        [A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out"],
    ),
    (
        # The walk after the run (`_fail(problem)`; the one before the probe exits 1).
        "3650 row 70: the post-run ancestor walk dropped",
        A,
        "    problem = _ancestor_problem(workspace)\n    if problem:\n        return _fail(problem)\n",
        "",
        [A2 + ".test_a_name_appearing_above_the_workspace_mid_run_refuses"],
    ),
    # Rows 71-81 (cells 56 and 57): row 71 kills `empty` on the checkout failure at `/tree` replacing the shape
    # refusal; rows 72, 74 and 75 on the foreign directory the cleanup removes; row 73 on the shape refusal replacing
    # the `mktemp` line; rows 76-81 (and 71's and 74's `leaf`) on their subTest's directory removed and no shape refusal.
    (
        "3650 row 71: the run directory's whole shape check dropped, TREE_RUN set unchecked",
        H,
        '\tif ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review\\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ! -L ${CANDIDATE} && -O ${CANDIDATE} ]] ||\n\t\t! MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)" || [[ ${MODE} != "${CANDIDATE}" ]] ||\n\t\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        "\tif false; then\n",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 72: TREE_RUN assigned before the shape check",
        H,
        '\tif ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review',
        '\tTREE_RUN="${CANDIDATE}"\n\tif ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review',
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 73: the run directory's mktemp failure made a no-op",
        H,
        '\tif ! CANDIDATE="$(mktemp -d "${TMP_ROOT}/unleashed-review.XXXXXXXX")"; then\n',
        '\tCANDIDATE="$(mktemp -d "${TMP_ROOT}/unleashed-review.XXXXXXXX")"\n\tif false; then\n',
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 74: the ping scratch's whole shape check dropped, SCRATCH set unchecked",
        P,
        'if ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-preflight\\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ! -L ${CANDIDATE} && -O ${CANDIDATE} ]] ||\n\t! MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)" || [[ ${MODE} != "${CANDIDATE}" ]] ||\n\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        "if false; then\n",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 75: SCRATCH assigned before the shape check",
        P,
        'if ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-preflight',
        'SCRATCH="${CANDIDATE}"\nif ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-preflight',
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 76: the run directory's parent anchor dropped",
        H,
        '[[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-review',
        "[[ ${CANDIDATE##*/} =~ ^unleashed-review",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 77: the leaf anchor loosened to unleashed-review.*",
        H,
        "${CANDIDATE##*/} =~ ^unleashed-review\\.[A-Za-z0-9]{8}$ &&",
        "${CANDIDATE##*/} == unleashed-review.* &&",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 78: the run directory's emptiness test dropped",
        H,
        ' ||\n\t\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        "; then\n",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 79: the ping scratch's parent anchor dropped",
        P,
        '[[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-preflight',
        "[[ ${CANDIDATE##*/} =~ ^unleashed-preflight",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 80: the ping leaf anchor loosened to a prefix glob",
        P,
        "${CANDIDATE##*/} =~ ^unleashed-preflight\\.[A-Za-z0-9]{8}$ &&",
        "${CANDIDATE##*/} == unleashed-preflight.* &&",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 81: the ping scratch's emptiness test dropped",
        P,
        ' ||\n\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        "; then\n",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    # --- COREDEV-3650 §3 item 6, new rows 82-122, named and re-expressed as rows 1-81 are. ---
    (
        "3650 row 82: the probe-to-review hooks comparison dropped",
        A,
        '    if facts["hook_pairs"] != probe_facts["hook_pairs"]:\n',
        "    if False:\n",
        [A2B + ".test_a_hooks_file_appearing_after_the_probe_refuses"],
    ),
    (
        # The removal together with the absence test that reads its result (row 98 drops that test alone), so the copy
        # keeps `.git/logs` and the round goes on: the reviewer reads `logs/HEAD`.
        "3650 row 83: the .git/logs removal dropped",
        H,
        '\tif ! rm -rf -- "${TREE}/.git/logs" || [[ -e ${TREE}/.git/logs || -L ${TREE}/.git/logs ]]; then\n',
        "\tif false; then\n",
        [A12 + ".test_the_copy_holds_no_git_logs"],
    ),
    (
        "3650 row 84: hooks.json dropped from _ANCESTOR_NAMES",
        A,
        '        "hooks.json",\n',
        "",
        [A2 + ".test_a_reviewer_name_above_the_workspace_refuses_before_probe"],
    ),
    # Rows 85-88, 102, 103 and 113 (cells 56 and 57): rows 85-88 kill on their subTest's directory removed and no shape
    # refusal; rows 102 and 103 on a template `mktemp` call and its line replacing `TMP_ROOT`'s; row 113 on the
    # checkout failure and the file removed.
    (
        "3650 row 85: the run directory's mode test dropped",
        H,
        '\t\t! MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)" || [[ ${MODE} != "${CANDIDATE}" ]] ||\n',
        "",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        # `[[ -n $(…) ]]` keeps the emptiness test and ignores the `find`'s status.
        "3650 row 86: the run directory's emptiness find status ignored",
        H,
        '\t\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        '\t\t[[ -n $(find "${CANDIDATE}" -mindepth 1 -print -quit) ]]; then\n',
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 87: the ping scratch's mode test dropped",
        P,
        '\t! MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)" || [[ ${MODE} != "${CANDIDATE}" ]] ||\n',
        "",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 88: the ping scratch's emptiness find status ignored",
        P,
        '\t! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then\n',
        '\t[[ -n $(find "${CANDIDATE}" -mindepth 1 -print -quit) ]]; then\n',
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        # An unset `USER` and a `HOME` normalising to `/` each give an empty token, which every name holds.
        "3650 row 89: empty identity tokens not skipped",
        A,
        '    tokens = [user] if user else []\n    if home and home.startswith("/"):\n        normal = _normal(home)\n        if normal != "/":\n',
        '    tokens = [user or ""]\n    if home and home.startswith("/"):\n        normal = _normal(home)\n        if True:\n',
        [A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out"],
    ),
    (
        # Renderer step 1 (row 121 is the in-tree check's own).
        "3650 row 90: leading slashes not collapsed",
        A,
        "    text = _normal(path)\n",
        "    text = os.path.normpath(path)\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        # Killed by cell 55's subTest with `USER` `user` beside the synthetic `Users` (the cell labels it `root`).
        "3650 row 91: identity tested on rules above the two nearest levels",
        A,
        "            nearest=index >= len(parts) - _IDENTITY_LEVELS,\n",
        "            nearest=True,\n",
        [A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out"],
    ),
    (
        "3650 row 92: step 2's base tested as a bare string prefix",
        A,
        '    if path.startswith(base + "/"):\n        return path[len(base) + 1 :]\n',
        '    if path.startswith(base):\n        return path[len(base) :].lstrip("/")\n',
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
    ),
    (
        # Declared darwin in NEEDS: its subTest skips where the synthetic root's volume is case-sensitive.
        "3650 row 93: collisions tested with lexists",
        A,
        "        current = self.real\n        for component in components:\n",
        '        return os.path.lexists("/".join([self.real, *components]))\n        current = self.real\n        for component in components:\n',
        [A13 + ".test_a_colliding_rule_descends_exactly_one_level"],
    ),
    (
        # The walk after the run only (the one before the probe keeps its refusal): an ancestor it cannot list is
        # passed over and the walk goes on.
        "3650 row 94: the post-run ancestor listing error swallowed",
        A,
        "    problem = _ancestor_problem(workspace)\n    if problem:\n        return _fail(problem)\n",
        "    problem = _ancestor_problem(workspace, swallow=True)\n    if problem:\n        return _fail(problem)\n",
        [A2 + ".test_a_name_appearing_above_the_workspace_mid_run_refuses"],
        [
            (
                A,
                "def _ancestor_problem(real: str) -> str:\n",
                "def _ancestor_problem(real: str, swallow: bool = False) -> str:\n",
            ),
            (
                A,
                '        except OSError as error:\n            return (\n                f"unlistable chain level {_render(current, real)} above the workspace "\n',
                '        except OSError as error:\n            if swallow:\n                continue\n            return (\n                f"unlistable chain level {_render(current, real)} above the workspace "\n',
            ),
        ],
    ),
    (
        # Only lines of the measured shape are read; any other line of the family is passed over.
        "3650 row 95: hooks lines not keyed as a family",
        A,
        "        if not _HOOKS_FAMILY.match(message):\n            continue\n        hooked = _HOOKS_SHAPE.fullmatch(message)\n        if hooked is None:\n",
        "        hooked = _HOOKS_SHAPE.fullmatch(message)\n        if hooked is None:\n            continue\n        if hooked is None:\n",
        [A2B + ".test_a_hooks_file_appearing_after_the_probe_refuses"],
    ),
    (
        # At the event, after the run (the unjudged reads, a missing `Path` included) and in the post-stop scan.
        "3650 row 96: the Outside check made a no-op",
        A,
        "        if _inside(real, self.workspace):\n            self.read_paths.append(real)\n",
        "        if True:\n            self.read_paths.append(real)\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
        [
            (
                A,
                "    problem = _unjudged_problem(stream, workspace)\n",
                '    problem = ""\n',
            ),
            (
                A,
                "                if not _inside(real, self.workspace):\n                    self.outside_reads.append(real)\n",
                "                if False:\n                    self.outside_reads.append(real)\n",
            ),
        ],
    ),
    (
        # The read's own `Path` compared, at the event, after the run and in the post-stop scan.
        "3650 row 97: the Outside check compared without realpath",
        A,
        "        if _inside(real, self.workspace):\n",
        "        if _inside(given, self.workspace):\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
        [
            (
                A,
                "        if not _inside(real, workspace):\n",
                "        if not _inside(given, workspace):\n",
            ),
            (
                A,
                "                if not _inside(real, self.workspace):\n",
                "                if not _inside(given, self.workspace):\n",
            ),
        ],
    ),
    (
        "3650 row 98: the .git/logs absence check made a no-op",
        H,
        '\tif ! rm -rf -- "${TREE}/.git/logs" || [[ -e ${TREE}/.git/logs || -L ${TREE}/.git/logs ]]; then\n',
        '\tif ! rm -rf -- "${TREE}/.git/logs"; then\n',
        [A12 + ".test_the_copy_holds_no_git_logs"],
    ),
    (
        "3650 row 99: an output-less DONE read skipped by the Outside check",
        A,
        "                self.asked_reads.append((given, None, step))\n            self.unjudged.append(given)\n",
        "                self.asked_reads.append((given, None, step))\n                return True\n            self.unjudged.append(given)\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        "3650 row 100: the Outside check applied to DONE reads only",
        A,
        '            if state != "ACTIVE":\n                self.unjudged.append(given)\n',
        "            if False:\n                self.unjudged.append(given)\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        # D4's capture (the Outside check only ever sees what D4 kept): `realpath` then resolves `""` and `src/x`
        # against the adapter's working directory, the workspace, so they pass.
        "3650 row 101: the usable-Path test accepting a non-absolute Path at capture",
        A,
        '        and value\n        and "\\0" not in value\n        and Path(value).is_absolute()\n',
        '        and "\\0" not in value\n',
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        "3650 row 102: the run directory's TMP_ROOT failure made a no-op",
        H,
        "\tif ! TMP_ROOT=\"$(CDPATH='' cd -P /tmp && pwd -P)\" || [[ ${TMP_ROOT} != /* ]]; then\n",
        "\tTMP_ROOT=\"$(CDPATH='' cd -P /tmp && pwd -P)\"\n\tif false; then\n",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 103: the ping scratch's TMP_ROOT failure made a no-op",
        P,
        "if ! TMP_ROOT=\"$(CDPATH='' cd -P /tmp && pwd -P)\" || [[ ${TMP_ROOT} != /* ]]; then\n",
        "TMP_ROOT=\"$(CDPATH='' cd -P /tmp && pwd -P)\"\nif false; then\n",
        [A5 + ".test_a_foreign_ping_scratch_refuses_and_is_kept"],
    ),
    (
        "3650 row 104: the inside-checkout refusal made a no-op",
        H,
        '\tif _re_under "${TREE_RUN}" "${REPO}"; then\n',
        "\tif false; then\n",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        # The walk before the probe lists the nearest ancestor alone; the walk after the run is whole, so the row kills
        # on the stub having run (that walk then refuses, exit 4, not 1).
        "3650 row 105: the pre-probe ancestor walk stopping after the nearest ancestor",
        A,
        "    problem = _ancestor_problem(workspace)\n    if problem:\n        return _fail(problem, 1)\n",
        "    problem = _ancestor_problem(workspace, nearest_only=True)\n    if problem:\n        return _fail(problem, 1)\n",
        [A2 + ".test_a_reviewer_name_above_the_workspace_refuses_before_probe"],
        [
            (
                A,
                "def _ancestor_problem(real: str) -> str:\n",
                "def _ancestor_problem(real: str, nearest_only: bool = False) -> str:\n",
            ),
            (
                A,
                '    while current != "/":\n',
                '    while current != "/" and not (nearest_only and current != real):\n',
            ),
        ],
    ),
    (
        # The walk after the run lists the nearest ancestor alone; the walk before the probe is whole.
        "3650 row 106: the post-run ancestor walk stopping after the nearest ancestor",
        A,
        "    problem = _ancestor_problem(workspace)\n    if problem:\n        return _fail(problem)\n",
        "    problem = _ancestor_problem(workspace, nearest_only=True)\n    if problem:\n        return _fail(problem)\n",
        [A2 + ".test_a_name_appearing_above_the_workspace_mid_run_refuses"],
        [
            (
                A,
                "def _ancestor_problem(real: str) -> str:\n",
                "def _ancestor_problem(real: str, nearest_only: bool = False) -> str:\n",
            ),
            (
                A,
                '    while current != "/":\n',
                '    while current != "/" and not (nearest_only and current != real):\n',
            ),
        ],
    ),
    (
        "3650 row 107: renderer step 3 applied to the whole posture echo",
        A,
        "    echo = _escape(logged[:kept] + _redact(logged[kept:120], tokens))[:_RENDER_CUT]\n",
        "    echo = _escape(_redact(logged[:120], tokens))[:_RENDER_CUT]\n",
        [A2 + ".test_the_posture_refusal_names_the_computed_list"],
    ),
    (
        "3650 row 108: the protected-plan check comparing the exact spelling",
        H,
        'if unicodedata.normalize("NFD", first).casefold() in names:\n',
        "if first in names:\n",
        [A7 + ".test_a_plan_under_a_protected_root_name_refuses"],
    ),
    (
        # The pattern's case and the full case folding's fallback both made case-sensitive.
        "3650 row 109: identity tokens redacted case-sensitively",
        A,
        "            re.IGNORECASE,\n",
        "            0,\n",
        [A2 + ".test_refused_read_paths_are_rendered_and_redacted"],
        [
            (
                A,
                '        unicodedata.normalize("NFC", token).casefold() for token in tokens if token\n',
                '        unicodedata.normalize("NFC", token) for token in tokens if token\n',
            ),
            (
                A,
                '        rest = unicodedata.normalize("NFC", replaced.replace(_REDACTED, "/")).casefold()\n',
                '        rest = unicodedata.normalize("NFC", replaced.replace(_REDACTED, "/"))\n',
            ),
        ],
    ),
    (
        "3650 row 110: the Outside check run after the plan-read check",
        A,
        (
            "    problem = _unjudged_problem(stream, workspace)\n    if problem:\n        return _fail(problem)\n"
            "    if (\n        args.plan is not None\n"
            "        and os.path.realpath(Path(workspace) / args.plan) not in stream.read_paths\n    ):\n"
            "        return _fail(\n"
            '            f"the reviewer never completed a read of the bound plan {_render(args.plan)}; a verdict on it rests on "\n'
            '            "nothing read"\n        )\n'
        ),
        (
            "    if (\n        args.plan is not None\n"
            "        and os.path.realpath(Path(workspace) / args.plan) not in stream.read_paths\n    ):\n"
            "        return _fail(\n"
            '            f"the reviewer never completed a read of the bound plan {_render(args.plan)}; a verdict on it rests on "\n'
            '            "nothing read"\n        )\n'
            "    problem = _unjudged_problem(stream, workspace)\n    if problem:\n        return _fail(problem)\n"
        ),
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        # Left to the post-run check (an inside read is still recorded for the plan-read check): the row kills on the
        # `denied_actions` reason replacing the Outside one.
        "3650 row 111: the read branch's Outside stop dropped",
        A,
        "                    return self._completed(given)\n",
        (
            "                    if _inside(os.path.realpath(given), self.workspace):\n"
            "                        self.read_paths.append(os.path.realpath(given))\n"
        ),
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        "3650 row 112: COMPLETED OUTSIDE READ lines not printed",
        A,
        "        for path in stream.outside_reads\n",
        "        for path in stream.outside_reads[:0]\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        "3650 row 113: the run directory's -d test dropped",
        H,
        "^unleashed-review\\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ",
        "^unleashed-review\\.[A-Za-z0-9]{8}$ && ",
        [A12 + ".test_a_failed_or_foreign_run_directory_refuses_and_is_kept"],
    ),
    (
        "3650 row 114: the hooks-line echo not rendered",
        A,
        "unrecognised hooks line '{_echo(message)}'",
        "unrecognised hooks line '{message}'",
        [A2B + ".test_a_hooks_file_appearing_after_the_probe_refuses"],
    ),
    (
        # No line after the stop parsed: the row kills on the second path's line missing.
        "3650 row 115: the post-stop scan dropped",
        A,
        "        self._scan_after_stop(descriptor, left, total)\n",
        "",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    (
        "3650 row 116: the post-stop scan not naming a denied tool's unrefused or unended step",
        A,
        "            if not _refused_by_rule(name, state, info):\n",
        "            if False:\n",
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
        [(A, "        self.unrefused.extend(\n", "        list(\n")],
    ),
    (
        # The rule's whole path tested at a chain level, and a descended child's.
        "3650 row 117: identity tested on the whole rule path",
        A,
        "            if nearest and _identity_bearing(name, self.user, self.home):\n",
        "            if nearest and _identity_bearing(path, self.user, self.home):\n",
        [A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out"],
        [
            (
                A,
                '                f"{components[-1]}/{child}", self.user, self.home\n',
                "                _child(path, child), self.user, self.home\n",
            )
        ],
    ),
    (
        "3650 row 118: an identity-bearing collision descended, its children tested by basename alone",
        A,
        "            if nearest and _identity_bearing(name, self.user, self.home):\n",
        (
            "            if (\n                nearest\n                and _identity_bearing(name, self.user, self.home)\n"
            "                and not self.collides([*components, name])\n            ):\n"
        ),
        [A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out"],
        [
            (
                A,
                '                f"{components[-1]}/{child}", self.user, self.home\n',
                "                child, self.user, self.home\n",
            )
        ],
    ),
    (
        "3650 row 119: HOME's basename and ~ base taken unnormalised",
        A,
        "        normal = _normal(home)\n",
        "        normal = home\n",
        [
            A13 + ".test_a_sibling_name_carrying_an_identity_token_is_left_out",
            A2 + ".test_refused_read_paths_are_rendered_and_redacted",
        ],
        [
            (
                A,
                '    homes = [_normal(home), os.path.realpath(home)] if home.startswith("/") else []\n',
                '    homes = [home, os.path.realpath(home)] if home.startswith("/") else []\n',
            )
        ],
    ),
    (
        "3650 row 120: the first difference measured against form A alone",
        A,
        "    closer = max(range(len(forms)), key=lambda which: (shared[which], which))\n",
        "    closer = 0\n",
        [A2 + ".test_the_posture_refusal_names_the_computed_list"],
    ),
    (
        "3650 row 121: the in-tree check's leading slashes not collapsed",
        A,
        "        path = _normal(resolved)\n",
        "        path = os.path.normpath(resolved)\n",
        [A2 + ".test_a_rule_refused_read_of_an_existing_tree_file_refuses"],
    ),
    (
        "3650 row 122: the empty-workspace guard dropped",
        A,
        '    return bool(ws) and (p == ws or p.startswith(ws + "/"))\n',
        '    return p == ws or p.startswith(ws + "/")\n',
        [A2 + ".test_a_completed_read_outside_the_workspace_refuses"],
    ),
    # --- COREDEV-3650 revision 4, new rows 123-130: how the resolved path is read from an asked read's message (H4). ---
    (
        # The closing the first fixture invented; no CLI message has it.
        "3650 row 123: a full stop wanted after an asked read's path",
        A,
        '    r"(?P<resolved>.*)\\)\\nDo not attempt to circumvent",\n',
        '    r"(?P<resolved>.*)\\)\\. Do not attempt to circumvent",\n',
        [
            A2 + ".test_an_auto_denied_read_as_the_cli_words_it_names_both_paths",
            A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all",
        ],
    ),
    (
        "3650 row 124: an asked read's opening not required",
        A,
        "    r'\\Apermission check failed for read_file \"(?!(?:.*\": user denied permission for read_file\\(){2})'\n",
        "    r'(?!(?:.*\": user denied permission for read_file\\(){2})'\n",
        [
            A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all",
            A2 + ".test_an_auto_denied_read_not_understood_still_refuses",
        ],
    ),
    (
        "3650 row 125: the text between an asked read's paths allowed twice",
        A,
        "    r'\\Apermission check failed for read_file \"(?!(?:.*\": user denied permission for read_file\\(){2})'\n",
        "    r'\\Apermission check failed for read_file \"'\n",
        [
            A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all",
            A2 + ".test_an_auto_denied_read_not_understood_still_refuses",
        ],
    ),
    (
        # Greedy: right for a whole message, wrong for one cut inside a path that holds the closing.
        "3650 row 126: an asked read's closing allowed twice, the last taken",
        A,
        "    r'(?!(?:.*\\)\\nDo not attempt to circumvent){2}).*\": user denied permission for read_file\\('\n",
        "    r'.*\": user denied permission for read_file\\('\n",
        [A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all"],
    ),
    (
        # Lazy: wrong for every path that holds the closing.
        "3650 row 127: an asked read's closing allowed twice, the first taken",
        A,
        '(?!(?:.*\\)\\nDo not attempt to circumvent){2}).*": user denied permission for read_file\\(\'\n    r"(?P<resolved>.*)',
        '.*": user denied permission for read_file\\(\'\n    r"(?P<resolved>.*?)',
        [A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all"],
    ),
    (
        "3650 row 128: an asked read's closing without the advice's first words",
        A,
        '    r"(?P<resolved>.*)\\)\\nDo not attempt to circumvent",\n',
        '    r"(?P<resolved>.*)\\)(?=\\n|\\.\\s|\\.?\\Z)",\n',
        [A2 + ".test_an_auto_denied_reads_path_is_read_whole_or_not_at_all"],
    ),
    (
        # Row 42 through paths that are only text, so it runs on every platform.
        "3650 row 129: the quoted spelling taken, on every platform",
        A,
        '){2}).*": user denied permission for read_file\\(\'\n    r"(?P<resolved>.*)\\)\\nDo not attempt to circumvent",\n',
        '){2})(?P<resolved>.*)": user denied permission for read_file\\(\'\n    r".*\\)\\nDo not attempt to circumvent",\n',
        [A2 + ".test_an_auto_denied_read_as_the_cli_words_it_names_both_paths"],
    ),
    (
        "3650 row 130: an asked read whose path is not understood is dropped",
        A,
        "            asked = _ASKED_READ.search(message)\n",
        "            asked = _ASKED_READ.search(message)\n            if asked is None:\n                return True\n",
        [A2 + ".test_an_auto_denied_read_not_understood_still_refuses"],
    ),
    # --- COREDEV-3806 (plan §3 item 5), new rows 1-103: a broken request that the CLI retried. The red run on the old
    # adapter (V1) cannot show that a new check works, because that adapter refuses every such round at its first broken
    # request. So each check has a row here that takes it away. ---
    # The step's shape (§2.1).
    (
        "3806 row 1: a broken request's step accepted in any state",
        A,
        '        if step.get("state") != "DONE":\n            wrong',
        "        if False:\n            wrong",
        [A14 + ".test_a_step_of_another_shape_stops_the_run"],
    ),
    (
        "3806 row 2: a further key in a broken request's step accepted",
        A,
        "        elif extra:\n",
        "        elif False:\n",
        [A14 + ".test_a_step_of_another_shape_stops_the_run"],
    ),
    (
        "3806 row 3: a key beside a broken request's step, in its event, accepted",
        A,
        "        elif beside:\n",
        "        elif False:\n",
        [A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run"],
    ),
    (
        "3806 row 4: any duration of a broken request's step accepted",
        A,
        "        elif isinstance(seconds, bool) or not isinstance(seconds, (int, float)):\n",
        "        elif False:\n",
        [A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run"],
    ),
    (
        "3806 row 5: a boolean accepted as a broken request's duration",
        A,
        "elif isinstance(seconds, bool) or not",
        "elif not",
        [A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run"],
    ),
    (
        "3806 row 6: null accepted as a broken request's duration",
        A,
        'step.get("duration_seconds", 0)',
        'step.get("duration_seconds") or 0',
        [A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run"],
    ),
    (
        "3806 row 7: a broken request's step judged after the delegate check",
        A,
        '            if step.get("step_type") == "error_message":\n                return self._broken_request(event, step)\n',
        "",
        [A14 + ".test_a_step_of_another_shape_stops_the_run"],
        [
            (
                A,
                "            self._note_answer(step)\n",
                '            if step_type == "error_message":\n                return self._broken_request(event, step)\n            self._note_answer(step)\n',
            )
        ],
    ),
    (
        "3806 row 8: a step in the settings probe allowed",
        A,
        "if probe.init is not None or probe.steps:",
        "if probe.init is not None:",
        [A2B + ".test_a_broken_request_in_the_probe_is_a_model_turn"],
    ),
    # The log's lines (§2.2).
    (
        "3806 row 9: the number of broken requests not compared",
        A,
        "        if self.lines != self.steps:\n            return (",
        "        if False:\n            return (",
        [
            A14 + ".test_the_log_must_name_as_many_requests_as_the_stream",
            A14 + ".test_the_log_conditions_are_judged_in_their_order",
        ],
    ),
    (
        "3806 row 10: a `Run: ` line of another shape skipped",
        A,
        "        found.lines += 1\n        line = _RUN_LINE.fullmatch(message)\n",
        "        line = _RUN_LINE.fullmatch(message)\n        if line is None:\n            continue\n        found.lines += 1\n",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_retry_line_of_another_shape_refuses",
            A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it",
        ],
    ),
    (
        "3806 row 11: `Run: ` searched anywhere in a message",
        A,
        "        if not message.startswith(_RUN_PREFIX):\n            continue\n",
        "        if _RUN_PREFIX not in message:\n            continue\n        message = message[message.index(_RUN_PREFIX):]\n",
        [A14 + ".test_a_retry_line_quoted_elsewhere_counts_for_nothing"],
    ),
    (
        "3806 row 12: lines without a glog header counted",
        A,
        "        elif messages:\n            messages[-1][1].append(line)",
        "        else:\n            messages.append((line, []))",
        [
            A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it",
            A14 + ".test_a_retry_line_quoted_elsewhere_counts_for_nothing",
            A14 + ".test_an_answer_continued_or_a_model_changed_by_the_cli_refuses",
        ],
    ),
    (
        "3806 row 13: the log's conditions judged without a broken request",
        A,
        "    if broken is not None:\n        problem = broken.problem() or _answer_problem(stream, returned)\n",
        "    if True:\n        problem = (broken.problem() or _answer_problem(stream, returned)) if broken else _broken_requests(args.agy_log, 0).problem()\n",
        [A14 + ".test_a_round_without_a_broken_request_meets_no_new_check"],
    ),
    (
        "3806 row 14: any digits accepted as an attempt's number",
        A,
        "attempt [1-9][0-9]* failed",
        "attempt [0-9]+ failed",
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 15: every script's digits accepted in an attempt's number",
        A,
        "attempt [1-9][0-9]* failed",
        "attempt [1-9]\\d* failed",
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 16: any text accepted as an attempt's number",
        A,
        "attempt [1-9][0-9]* failed",
        "attempt .* failed",
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 17: any text accepted as a retry's duration",
        A,
        'retrying in {_DURATION}"',
        'retrying in .*"',
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 18: a text after a retry's duration accepted",
        A,
        "_RUN_LINE.fullmatch(message)",
        "_RUN_LINE.match(message)",
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 19: an answer the CLI continued not looked for",
        A,
        '        change = next(\n            (what for prefix, what in _CLI_CHANGES if message.startswith(prefix)), ""\n        )\n',
        '        change = next(\n            (what for prefix, what in _CLI_CHANGES if message.startswith(prefix)), ""\n        )\n        change = "" if change.startswith("continued") else change\n',
        [A14 + ".test_an_answer_continued_or_a_model_changed_by_the_cli_refuses"],
    ),
    (
        "3806 row 20: a model the CLI changed not looked for",
        A,
        '        change = next(\n            (what for prefix, what in _CLI_CHANGES if message.startswith(prefix)), ""\n        )\n',
        '        change = next(\n            (what for prefix, what in _CLI_CHANGES if message.startswith(prefix)), ""\n        )\n        change = "" if change.startswith("changed") else change\n',
        [A14 + ".test_an_answer_continued_or_a_model_changed_by_the_cli_refuses"],
    ),
    (
        "3806 row 21: what the CLI did by itself searched anywhere in a message",
        A,
        "if message.startswith(prefix)",
        "if prefix in message",
        [A14 + ".test_a_retry_line_quoted_elsewhere_counts_for_nothing"],
    ),
    (
        "3806 row 22: a cut line of what the CLI did by itself not joined",
        A,
        "_shown(_joined(message, after))\n        if not message.startswith(_RUN_PREFIX)",
        "_shown(message)\n        if not message.startswith(_RUN_PREFIX)",
        [A14 + ".test_an_answer_continued_or_a_model_changed_by_the_cli_refuses"],
    ),
    (
        "3806 row 23: the number judged before a refused reason",
        A,
        "        if self.other:\n            return (",
        "        if self.other and self.lines == self.steps:\n            return (",
        [
            A14 + ".test_a_retry_line_of_another_shape_refuses",
            A14 + ".test_the_log_conditions_are_judged_in_their_order",
        ],
    ),
    (
        "3806 row 24: what the CLI did by itself judged before the number",
        A,
        "        if self.lines != self.steps:\n            return (",
        "        if self.lines != self.steps and not self.changed:\n            return (",
        [A14 + ".test_the_log_conditions_are_judged_in_their_order"],
    ),
    (
        "3806 row 25: what the CLI did by itself judged before a refused reason",
        A,
        "        if self.other:\n            return (",
        "        if self.other and not self.changed:\n            return (",
        [A14 + ".test_the_log_conditions_are_judged_in_their_order"],
    ),
    (
        "3806 row 26: the answer judged before the log's conditions",
        A,
        "broken.problem() or _answer_problem(stream, returned)",
        "_answer_problem(stream, returned) or broken.problem()",
        [A14 + ".test_the_log_conditions_are_judged_in_their_order"],
    ),
    # The reasons (§2.2).
    (
        "3806 row 27: the reasons not compared",
        A,
        "        if self.other:\n            return (",
        "        if False:\n            return (",
        [
            A14 + ".test_a_reason_outside_the_list_refuses",
            A14 + ".test_a_retry_line_of_another_shape_refuses",
            A14 + ".test_the_log_conditions_are_judged_in_their_order",
        ],
    ),
    (
        "3806 row 28: a reason matched at its beginning only",
        A,
        "pattern.fullmatch(reason)",
        "pattern.match(reason)",
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 29: any text accepted after the address",
        A,
        '(?: {_PAIR})?: (?:{_NET}|{_LOOKUP})",\n    ),',
        '(?: {_PAIR})?: .*",\n    ),',
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 30: any text accepted as the address",
        A,
        'r"(?:(?:[0-9]{1,3}(?:\\.[0-9]{1,3}){3}|\\[[0-9A-Fa-f:.]+(?:%[^\\s\\]>]+)?\\]):[0-9]+)"',
        'r"(?:[^\\s>]+:[0-9]+)"',
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 31: any text accepted as the idle timeout's duration",
        A,
        "stream idle timeout \\({_DURATION}\\)",
        "stream idle timeout \\(.*\\)",
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 32: any text accepted as a name lookup's cause",
        A,
        'rf"(?:lookup \\S+(?: on {_ADDRESS})?: (?:no such host|',
        'rf"(?:lookup \\S+(?: on {_ADDRESS})?: (?:.*|no such host|',
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 33: any text accepted as the cause of a name lookup's own connection",
        A,
        "udp {_PAIR}: {_NET}",
        "udp {_PAIR}: .*",
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 34: every script's digits accepted in an address",
        A,
        'r"(?:(?:[0-9]{1,3}(?:\\.[0-9]{1,3}){3}|\\[[0-9A-Fa-f:.]+(?:%[^\\s\\]>]+)?\\]):[0-9]+)"',
        'r"(?:(?:\\d{1,3}(?:\\.\\d{1,3}){3}|\\[[0-9A-Fa-f:.]+(?:%[^\\s\\]>]+)?\\]):\\d+)"',
        [A14 + ".test_a_reason_outside_the_list_refuses"],
    ),
    (
        "3806 row 35: every script's digits accepted in a duration",
        A,
        '_DURATION = r"(?:[0-9]+h)?(?:[0-9]+m)?[0-9]+(?:\\.[0-9]+)?',
        '_DURATION = r"(?:\\d+h)?(?:\\d+m)?\\d+(?:\\.\\d+)?',
        [A14 + ".test_a_retry_line_of_another_shape_refuses"],
    ),
    (
        "3806 row 36: only the recorded connection wordings accepted",
        A,
        'r"(?:broken pipe|can\'t assign requested address|connection refused|connection reset by peer|host is down|"\n    r"network dropped connection on reset|network is down|network is unreachable|no route to host|"\n    r"operation timed out|socket is not connected|software caused connection abort)"',
        'r"(?:connection refused|connection reset by peer)"',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 37: a connection's `i/o timeout` refused",
        A,
        "{_SYSTEM}|i/o timeout)",
        "{_SYSTEM})",
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 38: an address with a zone refused",
        A,
        'r"(?:(?:[0-9]{1,3}(?:\\.[0-9]{1,3}){3}|\\[[0-9A-Fa-f:.]+(?:%[^\\s\\]>]+)?\\]):[0-9]+)"',
        'r"(?:(?:[0-9]{1,3}(?:\\.[0-9]{1,3}){3}|\\[[0-9A-Fa-f:.]+\\]):[0-9]+)"',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    # The answer (§2.3).
    (
        "3806 row 39: the pieces from before the last break kept",
        A,
        "            self.answers = {}\n            self.latest = None\n",
        "            self.latest = None\n",
        [
            A14 + ".test_an_answer_from_before_the_last_break_refuses",
            A14 + ".test_an_answer_begun_again_after_the_last_break_publishes",
            A14 + ".test_a_whole_recorded_answer_after_a_break_publishes",
        ],
    ),
    (
        "3806 row 40: the pieces discarded at the first break only",
        A,
        "            self.answers = {}\n            self.latest = None\n            self.texts = set()\n            self.not_text = self.no_number = False\n",
        "            if self.broken == 1:\n                self.answers = {}\n                self.latest = None\n                self.texts = set()\n                self.not_text = self.no_number = False\n",
        [A14 + ".test_an_answer_from_before_the_last_break_refuses"],
    ),
    (
        "3806 row 41: a step from before the break allowed to go on",
        A,
        "    if str(index) in stream.answered_before:\n",
        "    if False:\n",
        [A14 + ".test_an_answer_from_before_the_last_break_refuses"],
    ),
    (
        "3806 row 42: the steps with text remembered since the previous break only",
        A,
        "self.answered_before |= self.texts",
        "self.answered_before = self.texts",
        [A14 + ".test_an_answer_from_before_the_last_break_refuses"],
    ),
    (
        "3806 row 43: every earlier step remembered, with text or without",
        A,
        "self.answered_before |= self.texts",
        "self.answered_before |= self.texts | {str(n) for n in self.answers}",
        [A14 + ".test_an_answer_begun_again_after_the_last_break_publishes"],
    ),
    (
        "3806 row 44: a step whose only piece was not a string not remembered",
        A,
        "if (piece or not text) and not",
        "if piece and text and not",
        [A14 + ".test_an_answer_from_before_the_last_break_refuses"],
    ),
    (
        "3806 row 45: the steps with text remembered by their raw number",
        A,
        "self.texts.add(str(index))",
        "self.texts.add(index)",
        [A14 + ".test_an_answer_from_before_the_last_break_refuses"],
        [
            (
                A,
                "str(index) in stream.answered_before",
                "index in stream.answered_before",
            )
        ],
    ),
    (
        "3806 row 46: a step's ERROR from before the break kept",
        A,
        "            self.answers = {}\n            self.latest = None\n",
        "            for kept in self.answers.values():\n                kept.pieces, kept.followed = [], None\n            self.latest = None\n",
        [A14 + ".test_an_answer_begun_again_after_the_last_break_publishes"],
    ),
    (
        "3806 row 47: a step taken to begin before the break",
        A,
        "            self.answers = {}\n            self.latest = None\n",
        "            for kept in self.answers.values():\n                kept.pieces, kept.state, kept.failed, kept.reopened = [], None, False, False\n",
        [A14 + ".test_an_answer_begun_again_after_the_last_break_publishes"],
    ),
    (
        "3806 row 48: an empty piece counted as text",
        A,
        "if any(step.pieces)",
        "if step.pieces",
        [A14 + ".test_an_empty_piece_and_step_zero_change_nothing"],
    ),
    (
        "3806 row 49: a piece that is not a string ignored",
        A,
        "    if stream.not_text:\n",
        "    if False:\n",
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 50: null counted as no piece",
        A,
        '        if "text_delta" not in step:\n',
        '        if step.get("text_delta") is None:\n',
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 51: a piece that is not a string held against a later answer",
        A,
        "            self.not_text = self.no_number = False\n",
        "            self.no_number = False\n",
        [
            A14 + ".test_an_answer_begun_again_after_the_last_break_publishes",
            A14 + ".test_an_answer_from_before_the_last_break_refuses",
        ],
    ),
    (
        "3806 row 52: a step without a number accepted",
        A,
        "        return number\n    return None\n",
        "        return number\n    return -1 if number is None else None\n",
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 53: an empty piece in a step without a number ignored",
        A,
        "self.no_number or number is None\n",
        'self.no_number or (number is None and piece != "")\n',
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 54: a missing number judged before a piece that is not a string",
        A,
        "    if stream.not_text:\n",
        "    if stream.not_text and not stream.no_number:\n",
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 55: a boolean accepted as a step's number",
        A,
        "isinstance(number, int) and not isinstance(number, bool) and number >= 0",
        "isinstance(number, int) and number >= 0",
        [
            A14 + ".test_a_piece_without_text_or_number_refuses",
            A14 + ".test_a_step_after_the_answer_refuses",
        ],
    ),
    (
        "3806 row 56: a negative number accepted as a step's number",
        A,
        "isinstance(number, int) and not isinstance(number, bool) and number >= 0",
        "isinstance(number, int) and not isinstance(number, bool)",
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 57: a string accepted as a step's number",
        A,
        "isinstance(number, int) and not isinstance(number, bool) and number >= 0",
        "isinstance(number, str) or (isinstance(number, int) and not isinstance(number, bool) and number >= 0)",
        [A14 + ".test_a_piece_without_text_or_number_refuses"],
    ),
    (
        "3806 row 58: a fraction accepted as a step's number",
        A,
        "isinstance(number, int) and not isinstance(number, bool) and number >= 0",
        "isinstance(number, (int, float)) and not isinstance(number, bool) and number >= 0",
        [
            A14 + ".test_a_piece_without_text_or_number_refuses",
            A14 + ".test_a_step_after_the_answer_refuses",
        ],
    ),
    (
        "3806 row 59: 0 refused as a step's number",
        A,
        "isinstance(number, int) and not isinstance(number, bool) and number >= 0",
        "isinstance(number, int) and not isinstance(number, bool) and number > 0",
        [A14 + ".test_an_empty_piece_and_step_zero_change_nothing"],
    ),
    (
        "3806 row 60: of several steps with text the last taken",
        A,
        "    if len(texts) != 1:\n",
        "    if False:\n",
        [A14 + ".test_an_answer_that_is_not_the_response_refuses"],
        [(A, "index, answer = texts[0]", "index, answer = texts[-1]")],
    ),
    (
        "3806 row 61: a later answer step not looked at",
        A,
        "if self.latest is not None and number != self.latest[0]:",
        "if self.latest is not None and number != self.latest[0] and not answers:",
        [A14 + ".test_a_step_after_the_answer_refuses"],
    ),
    (
        "3806 row 62: a later step of another type not looked at",
        A,
        "if self.latest is not None and number != self.latest[0]:",
        "if self.latest is not None and number != self.latest[0] and answers:",
        [A14 + ".test_a_step_after_the_answer_refuses"],
    ),
    (
        "3806 row 63: a later step of another type with the answer's number not looked at",
        A,
        "        number = _whole(index) if answers else None\n",
        "        number = _whole(index)\n",
        [A14 + ".test_a_step_after_the_answer_refuses"],
    ),
    (
        "3806 row 64: the string '7' taken for step 7",
        A,
        "        number = _whole(index) if answers else None\n",
        "        number = (_whole(int(index) if isinstance(index, str) and index.isdigit() else index)) if answers else None\n",
        [
            A14 + ".test_a_piece_without_text_or_number_refuses",
            A14 + ".test_a_step_after_the_answer_refuses",
        ],
    ),
    (
        "3806 row 65: `true` taken for step 1",
        A,
        "if self.latest is not None and number != self.latest[0]:",
        "if self.latest is not None and not (answers and index == self.latest[0]):",
        [A14 + ".test_a_step_after_the_answer_refuses"],
    ),
    (
        "3806 row 66: the answer step taken to begin with its first text",
        A,
        "if self.latest is not None and number != self.latest[0]:",
        "if self.latest is not None and not self.latest[1].pieces:\n            if number != self.latest[0]:\n                return\n        if self.latest is not None and number != self.latest[0]:",
        [
            A14 + ".test_a_step_after_the_answer_refuses",
            A14 + ".test_a_whole_recorded_answer_after_a_break_publishes",
        ],
    ),
    (
        "3806 row 67: the last step that followed the answer named, not the first",
        A,
        '            self.latest[1].followed = (step.get("step_type"), state)\n            self.latest = None\n',
        '            self.latest[1].followed = (step.get("step_type"), state)\n            if number is not None:\n                self.latest = None\n',
        [A14 + ".test_a_step_after_the_answer_refuses"],
    ),
    (
        "3806 row 68: the answer step's last state not compared",
        A,
        '    if answer.state != "DONE":\n',
        "    if False:\n",
        [A14 + ".test_an_answer_step_that_did_not_end_once_refuses"],
    ),
    (
        "3806 row 69: an earlier ERROR of the answer step ignored",
        A,
        "    if answer.failed:\n",
        "    if False:\n",
        [A14 + ".test_an_answer_step_that_did_not_end_once_refuses"],
    ),
    (
        "3806 row 70: an event of the answer step after its DONE allowed",
        A,
        "    if answer.reopened:\n",
        "    if False:\n",
        [A14 + ".test_an_answer_step_that_did_not_end_once_refuses"],
    ),
    (
        "3806 row 71: only an event with a piece counted after the answer step's DONE",
        A,
        'answer.reopened or answer.state == "DONE"',
        'answer.reopened or (answer.state == "DONE" and "text_delta" in step)',
        [A14 + ".test_an_answer_step_that_did_not_end_once_refuses"],
    ),
    (
        "3806 row 72: only a DONE after text counted as the answer step's end",
        A,
        'answer.reopened or answer.state == "DONE"',
        'answer.reopened or (answer.state == "DONE" and bool(answer.pieces))',
        [A14 + ".test_an_answer_step_that_did_not_end_once_refuses"],
    ),
    (
        "3806 row 73: the response not compared with the pieces",
        A,
        '    if "".join(answer.pieces) != returned:\n',
        "    if False:\n",
        [A14 + ".test_an_answer_that_is_not_the_response_refuses"],
    ),
    (
        "3806 row 74: the pieces compared with the normalized response",
        A,
        "_answer_problem(stream, returned)\n",
        "_answer_problem(stream, response)\n",
        [A14 + ".test_the_log_of_every_recovered_run_is_accepted"],
    ),
    (
        "3806 row 75: the answer judged without a broken request",
        A,
        "    if broken is not None:\n        problem = broken.problem() or _answer_problem(stream, returned)\n",
        "    if True:\n        problem = (broken.problem() if broken else '') or _answer_problem(stream, returned)\n",
        [A14 + ".test_a_round_without_a_broken_request_meets_no_new_check"],
    ),
    # The shown texts (§2.2).
    (
        "3806 row 76: a shown URL not masked",
        A,
        '_SHOWN_URL.sub("<url>", text)',
        "text",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
            A14 + ".test_the_clis_own_error_is_shown_masked",
        ],
    ),
    (
        "3806 row 77: a shown URL masked up to a bracket only",
        A,
        "r'https?://[^\\s\"]*'",
        "r'https?://[^\\s\"()\\[\\]{}]*'",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 78: a shown URL masked up to an apostrophe only",
        A,
        "r'https?://[^\\s\"]*'",
        "r'''https?://[^\\s\"']*'''",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 79: a shown address not masked",
        A,
        '_SHOWN_ADDRESS.sub("<address>", _SHOWN_URL.sub("<url>", text))',
        '_SHOWN_URL.sub("<url>", text)',
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
            A14 + ".test_the_clis_own_error_is_shown_masked",
        ],
    ),
    (
        "3806 row 80: a shown address's zone not masked",
        A,
        '(?:%[^\\s\\[\\]]*)?\\]"',
        '\\]"',
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
        [(A, '(?:\\.\\d+)*(?:%[\\w.-]+)?"', '(?:\\.\\d+)*"')],
    ),
    (
        "3806 row 81: a bracketed address searched to any length",
        A,
        "\\[(?=[0-9A-Fa-f.]*:)[0-9A-Fa-f:.]{2,45}",
        "\\[[0-9A-Fa-f:.]*:[0-9A-Fa-f:.]*",
        [A14 + ".test_a_very_long_error_is_masked_in_time"],
    ),
    (
        "3806 row 82: a bare address searched to any length",
        A,
        "(?=[0-9A-Fa-f:.]{0,39}::",
        "(?=[0-9A-Fa-f:.]*::",
        [A14 + ".test_a_very_long_error_is_masked_in_time"],
    ),
    (
        "3806 row 83: a shown text not passed through `_echo`",
        A,
        "    return _echo(_SHOWN_ADDRESS",
        "    return (_SHOWN_ADDRESS",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 84: the CLI's own error not masked",
        A,
        "_shown(str(own))",
        "str(own)",
        [A14 + ".test_the_clis_own_error_is_shown_masked"],
    ),
    (
        "3806 row 85: the CLI's own error passed through `_echo` only",
        A,
        "_shown(str(own))",
        "_echo(str(own))",
        [A14 + ".test_the_clis_own_error_is_shown_masked"],
    ),
    (
        "3806 row 86: the CLI's own error taken for a string",
        A,
        "_shown(str(own))",
        "_shown(own)",
        [A14 + ".test_the_clis_own_error_is_shown_masked"],
    ),
    (
        "3806 row 87: the lines after a cut message not joined",
        A,
        "message if line is not None else _joined(message, after)\n",
        "message\n",
        [A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it"],
    ),
    (
        "3806 row 88: the joined lines not stripped",
        A,
        "*(line.strip() for line in after[:_JOINED_LINES])",
        "*after[:_JOINED_LINES]",
        [
            A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it",
            A14 + ".test_an_answer_continued_or_a_model_changed_by_the_cli_refuses",
        ],
    ),
    (
        "3806 row 89: lines joined past the next headed line",
        A,
        '            messages.append((match.group("message"), []))\n',
        '            if messages:\n                messages[-1][1].append(line)\n            messages.append((match.group("message"), []))\n',
        [A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it"],
    ),
    (
        "3806 row 90: more than 20 lines joined",
        A,
        "_JOINED_LINES = 20\n",
        "_JOINED_LINES = 21\n",
        [A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it"],
    ),
    (
        "3806 row 91: lines joined to a message that was not cut",
        A,
        "message if line is not None else _joined(message, after)\n",
        "_joined(message, after)\n",
        [A14 + ".test_a_whole_line_is_shown_alone_and_the_first_one_only"],
    ),
    # The report (§2.4).
    (
        "3806 row 92: the broken requests reported only when the stream was not refused",
        A,
        '    if broken is not None:\n        with contextlib.suppress(OSError):\n            print(\n                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",\n                file=sys.stderr,\n            )\n',
        '    if broken is not None and not problem:\n        with contextlib.suppress(OSError):\n            print(\n                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",\n                file=sys.stderr,\n            )\n',
        [
            A14 + ".test_a_step_of_another_shape_stops_the_run",
            A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run",
            A14 + ".test_a_broken_request_excuses_no_other_check",
        ],
    ),
    (
        "3806 row 93: a report printed without a broken request",
        A,
        '    if broken is not None:\n        with contextlib.suppress(OSError):\n            print(\n                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",\n                file=sys.stderr,\n            )\n',
        "    if broken is None:\n        print('GEMINI ARM BROKEN REQUESTS 0 ()', file=sys.stderr)\n    if broken is not None:\n        with contextlib.suppress(OSError):\n            print(\n                f\"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}\",\n                file=sys.stderr,\n            )\n",
        [A14 + ".test_a_round_without_a_broken_request_meets_no_new_check"],
    ),
    (
        "3806 row 94: only the accepted steps counted",
        A,
        "        self.refusal = (\n            f\"the CLI reported an 'error_message'",
        "        self.broken -= 1\n        self.refusal = (\n            f\"the CLI reported an 'error_message'",
        [
            A14 + ".test_a_step_of_another_shape_stops_the_run",
            A14 + ".test_a_text_or_a_code_beside_the_shape_stops_the_run",
        ],
    ),
    (
        "3806 row 95: the causes reported in the order of the log",
        A,
        "            for cause, _pattern in _CAUSES\n            if cause in self.causes\n",
        "            for cause in self.causes\n",
        [A14 + ".test_the_log_must_name_as_many_requests_as_the_stream"],
    ),
    (
        "3806 row 96: the refused reasons not counted",
        A,
        '            parts.append(f"other: {self.other}")',
        "            pass",
        [
            A14 + ".test_a_retry_line_of_another_shape_refuses",
            A14 + ".test_a_reason_outside_the_list_refuses",
        ],
    ),
    (
        "3806 row 97: the last refused reason shown, not the first",
        A,
        "        if found.other == 1:\n",
        "        if found.other:\n",
        [A14 + ".test_a_whole_line_is_shown_alone_and_the_first_one_only"],
    ),
    (
        "3806 row 98: the broken requests reported before the read denials",
        A,
        '    _report_reads(deny, stream, workspace)\n    # THE BROKEN REQUESTS (COREDEV-3806 §2.4), counted before any refusal; a round without one meets no new check.\n    broken = _broken_requests(args.agy_log, stream.broken) if stream.broken else None\n    if broken is not None:\n        with contextlib.suppress(OSError):\n            print(\n                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",\n                file=sys.stderr,\n            )\n',
        '    broken = _broken_requests(args.agy_log, stream.broken) if stream.broken else None\n    if broken is not None:\n        with contextlib.suppress(OSError):\n            print(\n                f"GEMINI ARM BROKEN REQUESTS {broken.steps} {broken.summary()}",\n                file=sys.stderr,\n            )\n    _report_reads(deny, stream, workspace)\n',
        [A14 + ".test_a_broken_request_excuses_no_other_check"],
    ),
    (
        "3806 row 99: a log over the cap counted as far as it was read",
        A,
        '    if len(raw) > _LOG_CAP:\n        return [], f"the CLI log exceeded {_LOG_CAP} bytes"\n',
        "",
        [A14 + ".test_a_log_that_cannot_be_read_names_no_request"],
        [
            (
                A,
                '            messages[-1][1].append(line)\n    return messages, ""\n',
                '            messages[-1][1].append(line)\n    return messages, f"the CLI log exceeded {_LOG_CAP} bytes" if len(raw) > _LOG_CAP else ""\n',
            )
        ],
    ),
    (
        "3806 row 100: the count left out of a non-zero exit's reason",
        A,
        'f"; {broken.steps} requests to the service broke before that {broken.summary()}"',
        "broken.summary().partition(')')[2]",
        [
            A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it",
            A14 + ".test_a_recorded_give_up_says_how_many_requests_broke_and_why",
            A14 + ".test_a_log_that_cannot_be_read_names_no_request",
        ],
    ),
    (
        "3806 row 101: the refused reason left out of a non-zero exit's reason",
        A,
        'broke before that {broken.summary()}"',
        'broke before that {broken.summary().partition(chr(59))[0]}"',
        [A14 + ".test_a_give_up_on_a_reason_outside_the_list_shows_it"],
    ),
    (
        "3806 row 102: the CLI's own error left out of a non-zero exit's reason",
        A,
        "            if own:\n",
        "            if False:\n",
        [
            A14 + ".test_a_recorded_give_up_says_how_many_requests_broke_and_why",
            A14 + ".test_the_clis_own_error_is_shown_masked",
            A14 + ".test_a_very_long_error_is_masked_in_time",
        ],
    ),
    (
        "3806 row 103: the result event taken for granted after a non-zero exit",
        A,
        '            own = (stream.result or {}).get("error")\n',
        '            own = stream.result.get("error")\n',
        [A14 + ".test_a_recorded_give_up_says_how_many_requests_broke_and_why"],
    ),
    # --- COREDEV-3806, new rows 104-120, after the review of the change: the zone's time, the CLI's own error after exit 0,
    # the words for a line's shape, and the parts of the list, the masks and the reasons' order that no cell held. ---
    (
        "3806 row 104: a bracketed address's zone searched past the next bracket",
        A,
        '(?:%[^\\s\\[\\]]*)?\\]"',
        '(?:%[^\\s\\]]*)?\\]"',
        [A14 + ".test_a_very_long_error_is_masked_in_time"],
    ),
    (
        "3806 row 105: the CLI's own error beside a response not masked",
        A,
        "'{_shown(str(result.get('error')))}'\"",
        "{str(result.get('error'))[:300]!r}\"",
        [A14 + ".test_the_clis_own_error_is_shown_masked_after_exit_0"],
    ),
    (
        "3806 row 106: the CLI's own error beside another status than SUCCESS not masked",
        A,
        "'{_shown(str(result.get('error') or ''))}'\"",
        "{str(result.get('error') or '')[:300]!r}\"",
        [A14 + ".test_the_clis_own_error_is_shown_masked_after_exit_0"],
    ),
    (
        "3806 row 107: a line of another shape refused in the words for a cause",
        A,
        "names a broken request in a shape or with a cause that",
        "gives a broken request a cause that",
        [
            A14 + ".test_a_retry_line_of_another_shape_refuses",
            A14 + ".test_a_reason_outside_the_list_refuses",
            A14 + ".test_the_log_conditions_are_judged_in_their_order",
        ],
    ),
    (
        "3806 row 108: the six system wordings that no other cell needs refused",
        A,
        '    r"(?:broken pipe|can\'t assign requested address|connection refused|connection reset by peer|host is down|"\n    r"network dropped connection on reset|network is down|network is unreachable|no route to host|"\n    r"operation timed out|socket is not connected|software caused connection abort)"\n',
        '    r"(?:broken pipe|connection refused|connection reset by peer|"\n    r"network is unreachable|no route to host|"\n    r"operation timed out)"\n',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 109: a name lookup's timeout refused",
        A,
        '(?:no such host|i/o timeout|"',
        '(?:no such host|"',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 110: a name lookup whose own connection failed refused",
        A,
        'i/o timeout|"\n    rf"(?:dial|read|write) udp {_PAIR}: {_NET}))"',
        'i/o timeout))"',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 111: a system wording without its operation refused",
        A,
        "(?:(?:connect|read|write): )?{_SYSTEM}",
        "(?:(?:connect|read|write): ){_SYSTEM}",
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 112: a duration in another unit than seconds refused",
        A,
        "(?:ns|µs|ms|s)",
        "s",
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 113: a duration with hours refused",
        A,
        'r"(?:[0-9]+h)?(?:[0-9]+m)?',
        'r"(?:[0-9]+m)?',
        [A14 + ".test_a_lost_connection_no_run_recorded_is_accepted"],
    ),
    (
        "3806 row 114: a shown `http://` URL not masked",
        A,
        "https?://[^",
        "https://[^",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 115: a shown bare address of eight groups not masked",
        A,
        "|(?:[0-9A-Fa-f]{1,4}:){7})[0-9A-Fa-f:]+",
        ")[0-9A-Fa-f:]+",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 116: a shown bare address's IPv4 end not masked",
        A,
        "[0-9A-Fa-f:]+(?:\\.\\d+)*",
        "[0-9A-Fa-f:]+",
        [
            A14 + ".test_a_shown_line_of_another_shape_holds_no_url_address_or_name",
            A14 + ".test_a_shown_reason_holds_no_url_address_or_name",
        ],
    ),
    (
        "3806 row 117: a step from before the break judged before the number of steps",
        A,
        "    if len(texts) != 1:\n",
        '    if any(str(number) in stream.answered_before for number, _step in texts):\n        return "the answer went on in a step from before a broken request"\n    if len(texts) != 1:\n',
        [A14 + ".test_the_answer_conditions_are_judged_in_their_order"],
    ),
    (
        "3806 row 118: what followed the answer judged before a step from before the break",
        A,
        "    if str(index) in stream.answered_before:\n",
        "    if str(index) in stream.answered_before and answer.followed is None:\n",
        [A14 + ".test_the_answer_conditions_are_judged_in_their_order"],
    ),
    (
        "3806 row 119: the response judged before what followed the answer",
        A,
        "    if answer.followed is not None:\n",
        '    if "".join(answer.pieces) != returned:\n        return "the response differs from the pieces of the answer step"\n    if answer.followed is not None:\n',
        [A14 + ".test_the_answer_conditions_are_judged_in_their_order"],
    ),
    (
        "3806 row 120: the response judged before the answer step's state",
        A,
        '    if answer.state != "DONE":\n',
        '    if "".join(answer.pieces) != returned:\n        return "the response differs from the pieces of the answer step"\n    if answer.state != "DONE":\n',
        [A14 + ".test_the_answer_conditions_are_judged_in_their_order"],
    ),
]

# ROWS SOME PLATFORMS CANNOT KILL (PR #127 review): where a row's code never runs its cells pass, and it would read as a
# survivor with no reason given. A row whose code runs on one platform only is DECLARED here, and an unmet declaration
# reports it NOT RUN and fails the table (`mutation_platform`). `_wait_unreaped` is defined per platform at import: the
# kqueue definition is loaded on macOS only, and the cells load the waitid one only where this Python has `os.waitid`.
# `_re_under`'s case fold runs on Darwin only. A row whose every cell the platform SKIPS (a case-sensitive volume, no
# zsh) is found by the baseline instead. Every row runs on macOS with Python 3.13 or later and HOME on a
# case-insensitive volume (the APFS default).
#
# KILLED THROUGH A STAND-IN, NOT DECLARED (the platform sweep of both tables, PR #127). On macOS two kinds of row are
# killed only through a state macOS production never reaches: the waitid rows through their cells' forced Linux load,
# and the two "SIGCHLD left as inherited" rows through their cells' "in-process" mode, the only way macOS reaches the
# auto-reap an inherited SIG_IGN gives on Linux (on macOS `_reap_only_here` is defence in depth). The code each guards
# runs in production on Linux, where the inherited mode kills the SIGCHLD rows on the production path. Declaring them
# Linux-only would leave no platform that runs the whole table.
NEEDS: dict[str, str] = {
    **dict.fromkeys(
        (
            "agy kqueue ESRCH taken as running",
            "agy kqueue waits for the wrong event",
            "agy kqueue ignores the timeout",
            "fallback kqueue ESRCH taken as running",
            "fallback kqueue waits for the wrong event",
            "fallback kqueue ignores the timeout",
            "case fold runs a bare tr",
            # COREDEV-3650 §3 item 6: equivalent where `$TMPDIR`'s physical path is `realpath("/tmp")` (the
            # fixtures' `TMPDIR` is `tempfile.gettempdir()`, `/tmp` on Linux).
            "3650 row 10: the ping's TMP_ROOT set to TMPDIR's physical path",
            # Rows 42 and 55: equivalent where `realpath("/tmp")` is `/tmp` (cell 36's two spellings then coincide;
            # cell 46's `/tmp` subTest skips while its cell runs, so the baseline would not report the row NOT RUN).
            "3650 row 42: the resolved path taken from the quoted spelling",
            "3650 row 55: the plan's Path compared without realpath",
            # Row 93: its subTest (lowercase `users/x` and `library/y`) skips where the synthetic root's volume is
            # case-sensitive while its cell runs, so the baseline would not report the row NOT RUN.
            "3650 row 93: collisions tested with lexists",
        ),
        "darwin",
    ),
    **dict.fromkeys(
        (
            "agy waitid reaps",
            "agy waitid ignores the timeout",
            "fallback waitid reaps",
            "fallback waitid ignores the timeout",
        ),
        "waitid",
    ),
}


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
    """Apply one mutant (its edit and any further edits it carries), run its cells, restore every file it touched
    byte-for-byte. True when the mutant was killed.

    A cell whose output carries `ENVIRONMENT:` (COREDEV-3650 §3 item 5's shared check) failed on a refusal another
    process's entry at a shared level can cause, which says nothing about the mutant: the row is scored broken and
    printed `ENVIRONMENT`, never `RED (killed)`."""
    name, path, old, new, cells = mutant[:5]
    edits = [(path, old, new), *(mutant[5] if len(mutant) > 5 else ())]
    originals: dict[str, str] = {}
    digests: dict[str, str] = {}
    texts: dict[str, str] = {}
    for edit_path, edit_old, edit_new in edits:
        if edit_path not in originals:
            originals[edit_path] = texts[edit_path] = (root / edit_path).read_text(
                encoding="utf-8"
            )
            digests[edit_path] = _digest(root / edit_path)
        count = texts[edit_path].count(edit_old)
        if count != 1:
            print(
                f"OPERATOR BROKEN  {name}: an anchor in {edit_path} occurs {count} times"
            )
            return False
        texts[edit_path] = texts[edit_path].replace(edit_old, edit_new)
    try:
        for edit_path, text in texts.items():
            (root / edit_path).write_text(text, encoding="utf-8")
        result = _cells(cells, root)
    finally:
        for edit_path, original in originals.items():
            (root / edit_path).write_text(original, encoding="utf-8")
            if _digest(root / edit_path) != digests[edit_path]:
                raise SystemExit(f"{edit_path} was NOT restored byte-for-byte")
    if "ENVIRONMENT:" in result.stdout + result.stderr:
        print(
            f"{'ENVIRONMENT':18} {name}: a cell refused for a reason this machine's shared levels can cause; "
            "not scored"
        )
        return False
    killed = result.returncode != 0
    print(f"{'RED (killed)' if killed else 'GREEN — SURVIVED':18} {name}")
    return killed


def main() -> int:
    """Run the baseline, then every mutant (or the named ones); report survivors, broken anchors and rows not run."""
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    names = [mutant[0] for mutant in MUTANTS]
    refusals = declaration_errors(NEEDS, names)
    refusals += [f"no row is named {name!r}" for name in unknown(sys.argv[2:], names)]
    if refusals:
        for refusal in refusals:
            print(f"TABLE REFUSED — {refusal}")
        return 2
    only = set(sys.argv[2:])
    selected = [mutant for mutant in MUTANTS if not only or mutant[0] in only]
    blocked = {mutant[0]: unmet(NEEDS, mutant[0]) for mutant in selected}
    blocked = {name: why for name, why in blocked.items() if why}
    runnable = [mutant for mutant in selected if mutant[0] not in blocked]
    cells = sorted({cell for mutant in runnable for cell in mutant[4]})
    if cells:
        run, green, skipped = baseline(cells, root, 900)
        if not green:
            print(
                "BASELINE FAILED — the unmutated cells are red, so no mutant can be scored:"
            )
            print(run.stderr[-4000:])
            return 2
        print(f"baseline green ({len(cells)} cell ids, {len(skipped)} skipped here)")
        for mutant in runnable:
            if all(cell in skipped for cell in mutant[4]):
                blocked[mutant[0]] = (
                    f"every cell is skipped here ({skipped[mutant[4][0]]})"
                )
    for name, why in blocked.items():
        print(f"{'NOT RUN':18} {name}: {why}")
    bad = len(blocked) + sum(
        0 if _run_one(root, mutant) else 1
        for mutant in runnable
        if mutant[0] not in blocked
    )
    print(f"survivors/broken/not run: {bad} of {len(selected)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
