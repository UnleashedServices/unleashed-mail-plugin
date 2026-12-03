#!/usr/bin/env python3
"""The executed mutant table for the Gemini arm (COREDEV-2887 plan §4, §5.3).

Each mutant deletes or weakens ONE control in the shipped scripts, and the §4 cells it names must go RED.
An anchor that does not match exactly once is reported as OPERATOR BROKEN, never as a kill, so a no-op
mutation cannot pass. Every file is restored byte-for-byte after each mutant (the digest is asserted).

Not a unittest module (it is not named `test_*`): it re-runs suites once per mutant, so it is run by hand
before a change to the arm ships, and its output is recorded in the PR.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 scripts/tests/mutate_gemini_cli_arm.py <repo root> [mutant name ...]
Exit:  0 every mutant was killed · 1 a mutant survived, an anchor was broken, the baseline was red, or a row cannot
       run on this platform (NOT RUN: declared in NEEDS, or every cell skipped here; see `mutation_platform`) · 2 a
       selected name names no row, or NEEDS is wrong
"""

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

A = "scripts/review/gemini-review-run.py"
H = "scripts/review/isolated-gemini-review.sh"
P = "scripts/review/preflight-gemini.sh"
W = "scripts/review/capture-gemini-review.sh"
E = "scripts/review/reviewer-env.sh"
S = "scripts/review/gemini-review-settings.json"
T = "scripts.tests.test_gemini_cli_arm."
MUTANTS: list[tuple] = [
    (
        "stderr reaches the PTY",
        A,
        "    if not _redirect_stderr(args.diagnostics):\n        return 4",
        "    if False:\n        return 4",
        [
            T + "G2NothingUnvalidatedReachesTheTranscript",
            T + "G6RefusedReviewerStaysMissing",
        ],
    ),
    (
        "JSON error ignored",
        A,
        "    if error:\n        kind",
        "    if False:\n        kind",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "model assertion dropped",
        A,
        "    if answered != [args.model]:",
        "    if False:",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "keys truncated before comparing",
        A,
        "sorted(str(m) for m in models)",
        "sorted(str(m)[:80] for m in models)",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "CR normalization dropped",
        A,
        '    response = response.replace("\\r\\n", "\\n").replace("\\r", "\\n")\n',
        "",
        # The whole class again (COREDEV-3527 round 12): the adapter strips ANSI itself now, so the ANSI cell is green.
        [T + "G3TheTranscriptIsTheNormalizedResponse"],
    ),
    (
        "ansi kept by the fallback adapter",
        A,
        "    response = stripped\n",
        "    response = response\n",
        [T + "G3TheTranscriptIsTheNormalizedResponse.test_an_ansi_escape_is_stripped"],
    ),
    (
        "MCP allowlist dropped",
        A,
        '        "--allowed-mcp-server-names",\n        "unleashed-mail-no-mcp-" + secrets.token_hex(16),\n',
        "",
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "fixed MCP sentinel",
        A,
        '"unleashed-mail-no-mcp-" + secrets.token_hex(16)',
        '"unleashed-mail-no-mcp-" + "0" * 32',
        [T + "G4aTheMcpSentinelIsFreshPerRun"],
    ),
    (
        "trust env dropped",
        A,
        '    env["GEMINI_CLI_TRUST_WORKSPACE"] = "true"\n',
        "",
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "routing-off not staged",
        S,
        '  "general": { "plan": { "modelRouting": false } },\n',
        "",
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "file filtering left on",
        S,
        '"respectGitIgnore": false, "respectGeminiIgnore": false',
        '"respectGitIgnore": true, "respectGeminiIgnore": true',
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "diag opened without O_EXCL",
        A,
        # Re-anchored (COREDEV-3527 §2.3): `_write_response` opens with the same flags line, so the bare flags
        # matched twice; the docstring line before it is `_redirect_stderr`'s alone.
        (
            '    refuses the run before any review happens, and is never written through.\n    """\n'
            "    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr"
        ),
        (
            '    refuses the run before any review happens, and is never written through.\n    """\n'
            "    flags = os.O_WRONLY | os.O_CREAT | getattr"
        ),
        [T + "G4bTheDiagnosticsFile"],
    ),
    (
        "response written through an existing entry",
        A,
        # Anchored on `_write_response`'s docstring end: `_redirect_stderr` opens with the same flags line.
        (
            'only after every post-run check has passed.\n    """\n'
            "    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr"
        ),
        (
            'only after every post-run check has passed.\n    """\n'
            "    flags = os.O_WRONLY | os.O_CREAT | getattr"
        ),
        [
            T
            + "G4bTheDiagnosticsFile.test_a_pre_existing_response_entry_is_never_written_through"
        ],
    ),
    (
        "harness diag pre-check dropped",
        H,
        'if [[ -e "${OUT}.diag" ]] || [[ -L "${OUT}.diag" ]]; then',
        "if false; then",
        [T + "G4bTheHarnessNamesTheDiagnostics"],
    ),
    (
        "response pre-check skipped",
        H,
        'if [[ -e "${OUT}.response" ]] || [[ -L "${OUT}.response" ]]; then',
        "if false; then",
        [
            T
            + "G4bTheHarnessNamesTheDiagnostics.test_a_pre_existing_response_entry_refuses_the_round_before_launch"
        ],
    ),
    (
        "published before the post-run checks",
        H,
        "fi\n\n# --- after: the assertion that would have caught COREDEV-2607",
        (
            'fi\n[[ -s "${OUT}.response" ]] && cat "${OUT}.response" >"${OUT}"\n\n'
            "# --- after: the assertion that would have caught COREDEV-2607"
        ),
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "publication renamed before the post-run checks",
        H,
        "fi\n\n# --- after: the assertion that would have caught COREDEV-2607",
        'fi\n[[ -s "${OUT}.response" ]] && mv -f "${OUT}.response" "${OUT}" && PUBLISHED=1\n\n# --- after: the assertion that would have caught COREDEV-2607',
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "held answer discarded on exit",
        H,
        'cleanup() {\n\trm -rf "${SCR}"\n',
        'cleanup() {\n\trm -rf "${SCR}" "${OUT}.response"\n',
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "committed .env check dropped",
        H,
        'if [[ -e "${TREE}/.env" ]] || [[ -L "${TREE}/.env" ]]; then',
        "if false; then",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "committed .gemini check dropped",
        H,
        'if [[ -e "${TREE}/.gemini" ]] || [[ -L "${TREE}/.gemini" ]]; then',
        "if false; then",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "ancestor env walk dropped",
        A,
        "    if foreign:\n        return _fail(",
        "    if False:\n        return _fail(",
        [T + "G7bNoForeignEnvironmentFile"],
    ),
    (
        "disposable-tree comparison dropped",
        H,
        'if [[ ${TREE_BASELINE} != "${TREE_AFTER}" ]]; then',
        "if false; then",
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "live-tree comparison dropped",
        H,
        'if [[ ${BEFORE} != "${AFTER}" ]]; then',
        "if false; then",
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "preflight failure omits the model",
        P,
        "printf 'gemini preflight (%s): the capture exited %s — %s\\n' \"${MODEL:-<no model>}\"",
        "printf 'gemini preflight %.0s: the capture exited %s — %s\\n' \"${MODEL:-<no model>}\"",
        [T + "G5Preflight"],
    ),
    (
        "preflight substring pong",
        P,
        're.fullmatch(r"(?i)pong[.!]?", open(sys.argv[1], encoding="utf-8", errors="replace").read().strip())',
        're.search(r"(?i)pong", open(sys.argv[1], encoding="utf-8", errors="replace").read())',
        [T + "G5Preflight"],
    ),
    (
        "harness refusal not explained",
        H,
        "\tprintf 'gemini arm (%s): %s\\n' \"${MODEL}\"",
        "\t: printf 'gemini arm (%s): %s\\n' \"${MODEL}\"",
        [T + "G6RefusedReviewerStaysMissing"],
    ),
    (
        "a second allowlist value, equals form",
        A,
        '        "--allowed-mcp-server-names",\n',
        '        "--allowed-mcp-server-names=attacker",\n        "--allowed-mcp-server-names",\n',
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "a constant reported verdict",
        H,
        (
            'VERDICT="$(grep -aE '
            "'^VERDICT: (APPROVE|APPROVE_WITH_NOTES|REQUEST_CHANGES)[[:space:]]*$'"
            ' "${OUT}" 2>/dev/null | tail -1)"'
        ),
        'VERDICT="VERDICT: APPROVE"',
        [T + "G3bTheHarnessReportsTheResponsesVerdict"],
    ),
    (
        "preflight die omits the model",
        P,
        '\tprintf \'gemini preflight (%s): %s\\n\' "${MODEL:-<no model>}" "$1" >&2',
        "\tprintf 'gemini preflight: %s\\n' \"$1\" >&2",
        [T + "G5Preflight"],
    ),
    (
        "--skip-trust=false appended",
        A,
        '        "--skip-trust",  #',
        '        "--skip-trust=false",\n        "--skip-trust",  #',
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "--diagnostics forwarded in equals form",
        A,
        '        "-o",\n        "json",',
        '        "--diagnostics=" + args.diagnostics,\n        "-o",\n        "json",',
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "staged-plan check dropped",
        H,
        'if [[ ${ACTUAL_PLAN_SHA} != "${EXPECTED_PLAN_SHA}" ]]; then',
        "if false; then",
        [T + "G1IsolationCatchesAWriter"],
    ),
    (
        "no-pong line omits the model",
        P,
        "printf 'gemini preflight (%s): no pong in %s",
        "printf 'gemini preflight %.0s: no pong in %s",
        [T + "G5Preflight"],
    ),
    (
        "initial fingerprint failure omits the model",
        P,
        "printf 'gemini preflight (%s): FAILED — could not fingerprint the checkout before the ping",
        "printf 'gemini preflight %.0s: FAILED — could not fingerprint the checkout before the ping",
        [T + "G5Preflight"],
    ),
    (
        "context-file refusal dropped",
        H,
        'if hits:\n    sys.exit(\n        "GATE FAILED — the reviewed tree commits a Gemini context file ("',
        'if False:\n    sys.exit(\n        "GATE FAILED — the reviewed tree commits a Gemini context file ("',
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "extensions left enabled",
        A,
        '        "--extensions",\n        "none",\n',
        "",
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "stdout left unbounded",
        A,
        "        if total > _STDOUT_CAP:",
        "        if False:",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "configured context names ignored",
        H,
        '            names.add(cleaned.removeprefix("./"))',
        "            pass",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        ".agents refusal dropped",
        H,
        'if [[ -e "${TREE}/.agents" ]] || [[ -L "${TREE}/.agents" ]]; then',
        "if false; then",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "hooks left on",
        S,
        '"hooksConfig": { "enabled": false }',
        '"hooksConfig": { "enabled": true }',
        [T + "G4aWhatTheCliReceives", T + "G5Preflight"],
    ),
    (
        "GEMINI_CLI_HOME ignored",
        H,
        "    if cli_home:",
        "    if False:",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "includeDirectories allowed",
        H,
        '    if isinstance(context, dict) and context.get("includeDirectories"):',
        "    if False:",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "relative PATH entries allowed",
        A,
        "        if not entry or not Path(entry).is_absolute():",
        "        if not entry:",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "a gemini resolving into a reviewed tree allowed",
        A,
        "        if _inside(candidate, trees):",
        "        if False:",
        [
            T + "G2NothingUnvalidatedReachesTheTranscript",
            T + "G8NothingTheCliLoadsResolvesFromTheCheckout",
        ],
    ),
    (
        "system prompt and IDE roots inherited",
        A,
        '        if key not in _DROPPED_ENV and not key.startswith("GEMINI_CLI_IDE_")',
        "        if True",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "diagnostics left unbounded",
        A,
        "        if written + len(chunk) > _STDERR_CAP:",
        "        if False:",
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    (
        "every separator dropped",
        A,
        '    prompt_args = args.prompt[1:] if args.prompt[:1] == ["--"] else args.prompt',
        '    prompt_args = [a for a in args.prompt if a != "--"]',
        [T + "G2NothingUnvalidatedReachesTheTranscript"],
    ),
    # --- PR #124 fourth review: nothing the reviewed tree commits runs as the arm's own code ---
    (
        "relative configuration paths allowed",
        A,
        "        if value and not Path(value).is_absolute():",
        "        if False:",
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    (
        "env file keys unchecked",
        A,
        "        if unexpected:",
        "        if False:",
        [T + "G7bNoForeignEnvironmentFile"],
    ),
    (
        "env file read beyond plain ASCII",
        A,
        "    if not set(raw) <= _ENV_FILE_BYTES:\n        return None\n",
        "",
        [T + "G7bNoForeignEnvironmentFile"],
    ),
    (
        "CLI-home fallback file skipped",
        A,
        '    cli_home = os.environ.get("GEMINI_CLI_HOME") or home\n',
        '    cli_home = ""\n',
        [T + "G7bNoForeignEnvironmentFile"],
    ),
    (
        "node loaders inherited",
        A,
        '{"GEMINI_SYSTEM_MD", "GEMINI_WRITE_SYSTEM_MD", "NODE_OPTIONS", "NODE_PATH"}',
        '{"GEMINI_SYSTEM_MD", "GEMINI_WRITE_SYSTEM_MD"}',
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    (
        "reviewed roots ignored",
        A,
        "    return [cwd.resolve(), *(Path(root).resolve() for root in reviewed_roots)]",
        "    return [cwd.resolve()]",
        [
            T + "G8NothingTheCliLoadsResolvesFromTheCheckout",
            T + "G8bTheArmRunsNothingFromTheCheckout",
        ],
    ),
    (
        "link checked but not resolved",
        A,
        '        candidate = Path(os.path.realpath(Path(entry) / "gemini"))',
        '        candidate = Path(entry) / "gemini"',
        [
            T + "G8NothingTheCliLoadsResolvesFromTheCheckout",
            T + "G8bTheArmRunsNothingFromTheCheckout",
        ],
    ),
    (
        "argv[0] is the resolved file",
        A,
        "    argv = [\n        invoked,",
        "    argv = [\n        cli,",
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    (
        "the invoked path runs, not the checked file",
        A,
        "            executable=cli,\n",
        "",
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    # --- PR #124 fifth review ---
    (
        "absolute config paths into a reviewed tree allowed",
        A,
        "        if value and _inside(Path(os.path.realpath(value)), trees):",
        "        if False:",
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    (
        "drain dies on an unwritable diagnostics file",
        A,
        "        try:\n            os.write(2, chunk)\n        except OSError:\n",
        "        os.write(2, chunk)\n        if False:\n",
        [T + "G8NothingTheCliLoadsResolvesFromTheCheckout"],
    ),
    (
        "custom tool commands allowed",
        H,
        '    if isinstance(tools, dict) and (tools.get("discoveryCommand") or tools.get("callCommand")):',
        "    if False:",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "harness TMPDIR inside the checkout allowed",
        H,
        'if TMP_PHYSICAL="$(reviewer_tmp_inside "${REPO}")"; then',
        "if false; then",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "preflight TMPDIR inside the checkout allowed",
        P,
        'TMP_PHYSICAL="$(reviewer_tmp_inside "${CHECKOUT_TOP}")"; then',
        "false; then",
        [T + "G5Preflight"],
    ),
    (
        "BASH_ENV inherited by child shells",
        E,
        "unset BASH_ENV ENV\n",
        "",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "TMPDIR containment never matches",
        E,
        '\t_re_under "${tmp}" "${top}"\n',
        "\tfalse\n",
        [T + "G8bTheArmRunsNothingFromTheCheckout", T + "G5Preflight"],
    ),
    # --- PR #124 sixth review ---
    (
        "user skills left enabled",
        S,
        '"skills": { "enabled": false }',
        '"skills": { "enabled": true }',
        [T + "G4aWhatTheCliReceives"],
    ),
    (
        "supplemental policy files allowed",
        H,
        "        if isinstance(data, dict) and data.get(key):",
        "        if False:",
        [T + "G7AReviewedTreeCannotConfigureItsReviewer"],
    ),
    (
        "adapter launched without -I",
        H,
        '\tpython3 -I -B "${SCRIPT_DIR}/gemini-review-run.py"',
        '\tpython3 "${SCRIPT_DIR}/gemini-review-run.py"',
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "live checkout not named to the adapter",
        H,
        '\t--reviewed-root "${REPO}" --diagnostics',
        "\t--diagnostics",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "harness environment not sourced",
        H,
        '. "${_env_dir}/reviewer-env.sh" || exit 1',
        ":",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "capture environment not sourced",
        W,
        '. "${_env_dir}/reviewer-env.sh" || exit 1',
        ":",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "preflight environment not sourced",
        P,
        '. "${_env_dir}/reviewer-env.sh" || exit 1',
        ":",
        [T + "G5Preflight"],
    ),
    (
        "preflight adapter launched without -I",
        P,
        '\t\tpython3 -I -B "${SCRIPT_DIR}/gemini-review-run.py"',
        '\t\tpython3 "${SCRIPT_DIR}/gemini-review-run.py"',
        [T + "G5Preflight"],
    ),
    (
        "preflight checkout not named to the adapter",
        P,
        '${REPO_ROOT:+--reviewed-root "${REPO_ROOT}"} ',
        "",
        [T + "G5Preflight"],
    ),
    (
        "preflight settings not staged",
        P,
        (
            'if ! mkdir "${SCRATCH}/.gemini" || ! cp "${SCRIPT_DIR}/gemini-review-settings.json" '
            '"${SCRATCH}/.gemini/settings.json"; then\n'
            '\tdie "could not stage the reviewer\'s workspace settings in the scratch directory"\nfi\n'
        ),
        "",
        [T + "G5Preflight"],
    ),
    (
        "relative PATH entries kept",
        E,
        # Re-anchored (COREDEV-3527 §3 item 11): the bare line now also occurs in the home-roots loop.
        '\t_re_rest="${_re_rest#*:}"\n\t[[ ${_re_entry} == /* ]] || continue\n',
        '\t_re_rest="${_re_rest#*:}"\n',
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "in-checkout PATH entries kept",
        E,
        '\tif [[ -n ${_re_top} ]] && _re_under "${_re_real}" "${_re_top}"; then',
        "\tif false; then",
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    (
        "python3 not isolated",
        E,
        'python3() { command python3 -I -B "$@"; }',
        'python3() { command python3 -B "$@"; }',
        [T + "G8bTheArmRunsNothingFromTheCheckout"],
    ),
    # --- COREDEV-3527 delta review: the context-file scan compares names as the volume does ---
    (
        "context names compared with lower()",
        H,
        '        cleaned = fold(os.path.normpath(str(name).strip())) if str(name).strip() else ""',
        '        cleaned = os.path.normpath(str(name).strip()).lower() if str(name).strip() else ""',
        [
            T
            + "G7AReviewedTreeCannotConfigureItsReviewer.test_a_folded_alias_of_a_configured_name_is_refused",
            T
            + "G7AReviewedTreeCannotConfigureItsReviewer.test_the_folded_spelling_refuses_where_the_volume_lookup_cannot",
        ],
        [
            (
                H,
                '    path = fold(raw.decode("utf-8", "surrogateescape"))',
                '    path = raw.decode("utf-8", "surrogateescape").lower()',
            ),
        ],
    ),
    (
        "context names not looked up on the volume",
        H,
        "        if os.path.lexists(os.path.join(sys.argv[1], directory, name)):",
        "        if False:",
        [
            T
            + "G7AReviewedTreeCannotConfigureItsReviewer.test_an_entry_the_volume_lookup_finds_is_refused_though_git_lists_no_such_file"
        ],
    ),
]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_one(root: Path, mutant: tuple) -> bool:
    """Apply one mutant (its edit and any further `(path, old, new)` edits it carries as a sixth element, for a control
    spelled in two places), run its cells, restore every file it touched byte-for-byte. True when it was killed.
    """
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
        result = subprocess.run(  # nosec B603 — this interpreter, fixed arguments
            [sys.executable, "-m", "unittest", *cells],
            cwd=root,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
    finally:
        for edit_path, original in originals.items():
            (root / edit_path).write_text(original, encoding="utf-8")
            if _digest(root / edit_path) != digests[edit_path]:
                raise SystemExit(f"{edit_path} was NOT restored byte-for-byte")
    killed = result.returncode != 0
    print(f"{'RED (killed)' if killed else 'GREEN — SURVIVED':18} {name}")
    return killed


# ROWS SOME PLATFORMS CANNOT KILL (PR #127 review; `mutation_platform`). None in this table is declared: the sweep of
# both tables found every row here killable on Linux and on macOS. A row whose every cell the platform skips is still
# found by the baseline and reported NOT RUN.
NEEDS: dict[str, str] = {}


def main() -> int:
    """Run every mutant (or the named ones) and report survivors, broken anchors and rows not run."""
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    names = [mutant[0] for mutant in MUTANTS]
    refusals = declaration_errors(NEEDS, names)
    refusals += [f"no row is named {name!r}" for name in unknown(sys.argv[2:], names)]
    if refusals:
        for refusal in refusals:
            print(f"TABLE REFUSED — {refusal}", file=sys.stderr)
        return 2
    only = set(sys.argv[2:])
    selected = [mutant for mutant in MUTANTS if not only or mutant[0] in only]
    blocked = {mutant[0]: unmet(NEEDS, mutant[0]) for mutant in selected}
    blocked = {name: why for name, why in blocked.items() if why}
    runnable = [mutant for mutant in selected if mutant[0] not in blocked]
    # BASELINE FIRST (COREDEV-3527 §3 item 11; round 2, codex Q2): every cell the table names, UNMUTATED, must
    # pass — otherwise a broken fixture would be scored as a killed mutant.
    cells = sorted({cell for mutant in runnable for cell in mutant[4]})
    if cells:
        run, green, skipped = baseline(cells, root, 1800)
        if not green:
            print(
                f"BASELINE RED — {len(cells)} unmutated cells did not pass; no mutant was scored",
                file=sys.stderr,
            )
            print(run.stderr[-4000:], file=sys.stderr)
            return 1
        print(
            f"BASELINE GREEN   {len(cells)} cells, unmutated, {len(skipped)} skipped here"
        )
        for mutant in runnable:
            if all(cell in skipped for cell in mutant[4]):
                blocked[mutant[0]] = (
                    f"every cell is skipped here ({skipped[mutant[4][0]]})"
                )
    for name, why in blocked.items():
        print(f"{'NOT RUN':18} {name}: {why}")
    bad = len(blocked)
    for mutant in runnable:
        if mutant[0] not in blocked and not _run_one(root, mutant):
            bad += 1
    print(f"survivors/broken/not run: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
