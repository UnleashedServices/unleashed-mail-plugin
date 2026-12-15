#!/usr/bin/env bash
# Health-check the plan gate's Gemini arm on its ANTIGRAVITY backend (COREDEV-3527 plan §2.4). Run by
# `preflight-gemini.sh` — the one granted entrypoint — when `UNLEASHED_GEMINI_BACKEND` is unset or `antigravity`.
#
# The ping runs through the SAME adapter a review runs through (`antigravity-review-run.py`), so the settings probe
# and every model and posture assertion apply: an operator permission grant, a model other than the harness's
# `DEFAULT_MODEL`, or an unrecognised log fail the preflight before any review is spent. The checkout is fingerprinted
# before and after, as on the gemini-cli backend.
#
# THE PING'S EVIDENCE IS PROTECTED (round 1, codex Q2): the ping transcript, its diagnostics and both CLI logs live in
# a per-run directory under the transcript store's parent — never under `$TMPDIR`, which a reviewer command can write
# (plan §1 F15) — and the location rule (`antigravity-location.py`) is applied first. Only the ping's EMPTY working
# directory is a scratch directory, the only entry of a private directory under the real `/tmp` (COREDEV-3650 §2.2).
#
# Exit: 0 Neon xhigh answered `pong` · 1 anything else. A non-zero exit is NOT a waiver: the gate is fail-closed and
# the operator chooses the recovery.
set -uo pipefail
case "${BASH_SOURCE[0]}" in */*) _env_dir="${BASH_SOURCE[0]%/*}" ;; *) _env_dir=. ;; esac
. "${_env_dir}/reviewer-env.sh" || exit 1

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
SCRIPTS_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)" || exit 1
# SOURCED BEFORE THE FIRST `git` (advisory Neon review): it clears every inherited `GIT_*` variable, so the checkout
# resolved below is the caller's, not one a variable points elsewhere.
. "${SCRIPT_DIR}/tree-fingerprint.sh"
HARNESS="${SCRIPT_DIR}/isolated-gemini-review.sh"
# AN INHERITED `MODEL` IS WHAT EVERY ROUND WOULD BE REFUSED FOR (diff audit F3): the harness adopts it as an override and
# this backend refuses any that differs, so the preflight refuses it too rather than report a healthy arm no round can use.
INHERITED_MODEL="${MODEL:-}"
# THE GATE'S MODEL AND ITS LABEL, from the harness — one authority (plan §2.1). The label has its own pattern: the
# model's admits no space or parenthesis (round 2, gemini).
MODEL="$(sed -nE 's/^DEFAULT_MODEL="([A-Za-z0-9][A-Za-z0-9._-]*)"$/\1/p' "${HARNESS}")"
LABEL="$(sed -nE 's/^DEFAULT_MODEL_LABEL="([A-Za-z0-9][A-Za-z0-9 ._()-]*)"$/\1/p' "${HARNESS}")"

die() {
	printf 'gemini preflight (antigravity, %s): %s\n' "${MODEL:-<no model>}" "$1" >&2
	exit 1
}

[[ -n ${MODEL} ]] || die "could not read DEFAULT_MODEL from isolated-gemini-review.sh — the ping did not run"
[[ -n ${LABEL} ]] || die "could not read DEFAULT_MODEL_LABEL from isolated-gemini-review.sh — the ping did not run"
if [[ -n ${INHERITED_MODEL} && ${INHERITED_MODEL} != "${MODEL}" ]]; then
	printf -v INHERITED_MODEL '%q' "${INHERITED_MODEL:0:80}"
	die "the environment sets MODEL (${INHERITED_MODEL}), which every round on this backend refuses; unset it — nothing was pinged"
fi

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || REPO_ROOT=""
if [[ -n ${REPO_ROOT} ]] && TMP_PHYSICAL="$(reviewer_tmp_inside "${REPO_ROOT}")"; then
	die "TMPDIR (${TMP_PHYSICAL}) is inside the checkout; set it outside ${REPO_ROOT} to run the preflight"
fi
STORE="${XDG_STATE_HOME:-${HOME}/.local/state}/unleashed-mail/preflight"
(umask 077 && mkdir -p "${STORE}") || die "could not create the protected evidence directory ${STORE}"
python3 "${SCRIPT_DIR}/antigravity-location.py" --home "${HOME:-}" --tmpdir "${TMPDIR:-/tmp}" --store "${STORE}" \
	--checkout "${REPO_ROOT}" --scripts "${SCRIPT_DIR}" || die "the location rule refused (above); nothing was pinged"

# ONE DIRECTORY PER RUN, THE NEWEST TEN KEPT (diff audit F17): a failed ping's evidence stays to be read, and the store
# does not grow without bound. Older runs are removed before this one is made; a stray entry that is not a run directory
# is left alone.
python3 -c 'import os, shutil, sys
store = sys.argv[1]
runs = []
for entry in os.scandir(store):
    if entry.name.startswith("run.") and entry.is_dir(follow_symlinks=False):
        try:
            runs.append((entry.stat(follow_symlinks=False).st_mtime, entry.path))
        except FileNotFoundError:
            continue  # a concurrent preflight pruned it first (delta review)
runs.sort(reverse=True)
for _, path in runs[9:]:
    shutil.rmtree(path, ignore_errors=True)' "${STORE}" || die "could not prune ${STORE}"
RUN_DIR="$(umask 077 && mktemp -d "${STORE}/run.XXXXXX")" || die "could not create a per-run evidence directory under ${STORE}"
# THE PING'S WORKING DIRECTORY IS MADE AS A REVIEW'S RUN DIRECTORY IS (COREDEV-3650 §2.2 item 2): a private 0700
# `unleashed-preflight.XXXXXXXX` under the real `/tmp`, checked by the harness's shape check on this template before it
# is used, its only entry the empty `ping` the CLI runs in — so the ping's workspace sits where a review's does, its
# parent private. `SCRATCH` is set only after every check, and the trap, set first, removes only what it names: a
# directory this run did not make is left as it is.
SCRATCH=""
# shellcheck disable=SC2329 # invoked by the EXIT trap on the next line
cleanup_scratch() { [[ -n ${SCRATCH} ]] && rm -rf -- "${SCRATCH}"; }
trap cleanup_scratch EXIT
if ! TMP_ROOT="$(CDPATH='' cd -P /tmp && pwd -P)" || [[ ${TMP_ROOT} != /* ]]; then
	die "could not resolve the physical path of /tmp, where the ping's private scratch is made; nothing was pinged"
fi
CANDIDATE="$(mktemp -d "${TMP_ROOT}/unleashed-preflight.XXXXXXXX")" ||
	die "could not create a private directory under ${TMP_ROOT} for the ping; nothing was pinged"
if ! [[ ${CANDIDATE%/*} == "${TMP_ROOT}" && ${CANDIDATE##*/} =~ ^unleashed-preflight\.[A-Za-z0-9]{8}$ && -d ${CANDIDATE} && ! -L ${CANDIDATE} && -O ${CANDIDATE} ]] ||
	! MODE="$(find "${CANDIDATE}" -maxdepth 0 -perm 0700 -print)" || [[ ${MODE} != "${CANDIDATE}" ]] ||
	! FIRST="$(find "${CANDIDATE}" -mindepth 1 -print -quit)" || [[ -n ${FIRST} ]]; then
	printf -v CANDIDATE '%q' "${CANDIDATE}"
	die "${CANDIDATE} is not a fresh private directory this run created; it is left as it is, and nothing was pinged"
fi
SCRATCH="${CANDIDATE}"
mkdir "${SCRATCH}/ping" || die "could not create the ping's working directory in ${SCRATCH}; nothing was pinged"

BEFORE=""
BEFORE_STATUS=""
if [[ -n ${REPO_ROOT} ]]; then
	BEFORE="$(tree_fingerprint "${REPO_ROOT}")" || die "FAILED — could not fingerprint the checkout before the ping"
	# THROUGH THE NEUTRALIZING HELPER (COREDEV-3527, round 5, codex Q1): a plain `status` runs configured git filters,
	# and a filter script under a temporary root may have been replaced by an earlier Antigravity round's reviewer.
	BEFORE_STATUS="$(_u_git -C "${REPO_ROOT}" status --porcelain 2>/dev/null)"
fi

PROMPT="This is a connectivity check, not a planning task: do not create a plan, an artifact or a file, and do not call any tool. Reply with exactly the single word: pong"
# ONE RETRY, ONLY FOR A PLAN ARTIFACT (plan §2.4, F11): plan mode sometimes answers a ping with "I have created the
# implementation plan …" instead. A clean, asserted run that did that is retried once, and says so; anything else is
# final.
ATTEMPT=0
while :; do
	ATTEMPT=$((ATTEMPT + 1))
	PING="$(mktemp "${RUN_DIR}/antigravity-ping.XXXXXX")" || die "could not allocate a ping path"
	printf '%s\n' "${PING}"
	CAPTURE_RC=0
	(cd "${SCRATCH}/ping" && python3 "${SCRIPTS_DIR}/pty-capture.py" --timeout 300 "${PING}" -- \
		python3 -I -B "${SCRIPT_DIR}/antigravity-review-run.py" --model "${MODEL}" --label "${LABEL}" \
		--print-timeout 240 --diagnostics "${PING}.diag" --agy-log "${PING}.agylog" --response "${PING}.response" \
		${REPO_ROOT:+--reviewed-root "${REPO_ROOT}"} -- "${PROMPT}") || CAPTURE_RC=$?
	# THE ANSWER IS IN THE RESPONSE FILE, never the PTY (§2.3, round 12): it is read from there. A ping is never
	# persisted, so it needs no later publication step.
	python3 -c 'import os, stat, sys
source, ping = sys.argv[1], sys.argv[2]
try:
    held = os.lstat(source)
except FileNotFoundError:
    sys.exit(0)
if stat.S_ISREG(held.st_mode):
    os.replace(source, ping)' "${PING}.response" "${PING}"
	if [[ ${CAPTURE_RC} -eq 0 ]] && [[ ${ATTEMPT} -eq 1 ]] && grep -qi 'implementation.plan' "${PING}" 2>/dev/null; then
		printf 'gemini preflight (antigravity, %s): the ping answered with a plan artifact (plan mode); retrying once\n' "${MODEL}" >&2
		continue
	fi
	break
done

if [[ -n ${REPO_ROOT} ]]; then
	AFTER="$(tree_fingerprint "${REPO_ROOT}")" || die "FAILED — the CLI left the checkout unreadable. Do not run a review with this build."
	if [[ ${BEFORE} != "${AFTER}" ]]; then
		printf 'gemini preflight (antigravity, %s): FAILED — the CLI MUTATED the working tree during a ping:\n' "${MODEL}" >&2
		tree_fingerprint_report "${REPO_ROOT}" "${BEFORE_STATUS}" "${BEFORE%%$'\n'*}"
		printf 'This is the COREDEV-2607 failure mode. Do not run a review with this CLI build.\n' >&2
		exit 1
	fi
fi

if [[ ${CAPTURE_RC} -ne 0 ]]; then
	REFUSAL="$(grep -a '^GEMINI ARM FAILED' "${PING}.diag" 2>/dev/null | tail -1)"
	[[ -n ${REFUSAL} ]] || REFUSAL="the ping $(reviewer_ending "${CAPTURE_RC}"); see ${PING}.diag"
	die "the capture exited ${CAPTURE_RC} — ${REFUSAL}. The gate is FAIL-CLOSED; do not self-waive."
fi
if python3 -c 'import re, sys; sys.exit(0 if re.fullmatch(r"(?i)pong[.!]?", open(sys.argv[1], encoding="utf-8", errors="replace").read().strip()) else 1)' "${PING}"; then
	printf 'gemini preflight: healthy (antigravity, %s, attempt %s)\n' "${MODEL}" "${ATTEMPT}"
	exit 0
fi
die "no pong in ${PING} — the Gemini arm is unavailable. The gate is FAIL-CLOSED: do not count this as APPROVE, and do not self-waive."
