#!/usr/bin/env bash
# Allocate a per-run transcript leaf and capture a gemini plan review into it. Fail-closed.
#
# WHY THIS EXISTS
# The last of the five inline recipes (PR #63 review, gaps 7-9 and bot thread 7). This was two `:`
# guards, an `if`/`else` around the allocator and a `case` on the marker — a compound command, which
# Claude Code decomposes and wants a rule per subcommand for, so it matched none of this skill's
# `allowed-tools` shapes and prompted on every gate round. As one committed script the recipe reduces
# to a single command covered by an exact-entrypoint grant.
#
# Usage:
#   capture-gemini-review.sh <ticket> <round> <prompt-file> <plan> [timeout-seconds] [model]
#
# Prints the allocator's `UNLEASHED_TRANSCRIPT=<path>` marker on stdout, byte-for-byte, BEFORE the
# capture starts: synthesis binds that exact path, and it must survive a capture that later times out.
#
# THE PROMPT FILE IS REQUIRED AND MUST BE PER-ROUND. It defaulted to a fixed `.agy-prompt.md`, which is
# the same MAJ-10 hazard as a fixed transcript: two concurrent rounds each get a unique transcript leaf,
# but the second overwrites the shared prompt before the first wrapper reads it, so the first round
# records a fresh, valid transcript OF THE OTHER PLAN under its own ticket and round (deep review, P1).
#
# `bind-prompt.py` records BOTH the prompt digest (`<transcript>.promptsha256`) and the plan this
# round reviews (`<transcript>.plan`). The plan binding is the ENFORCED one: `review-verdict.py
# write` refuses an approving verdict whose transcript reviewed different bytes. The earlier
# sidecar was written and read by nothing, so transcripts from an unrelated ticket still produced
# `GATE OK — APPROVE` (deep review, P1) — 'detectable' is only true if something looks.
#
# Exit: the allocator's own status if allocation fails · 1 on a missing operand, an unreadable or empty
#       prompt, or a malformed marker · otherwise the isolation harness's status (3 = the reviewer
#       MUTATED the working tree, round void).
set -uo pipefail
# THE ARM'S OWN ENVIRONMENT FIRST, before any command is looked up on PATH (`reviewer-env.sh`, PR #124 review):
# PATH keeps only absolute entries outside the checkout, and every `python3` this shell runs is isolated (`-I`).
case "${BASH_SOURCE[0]}" in */*) _env_dir="${BASH_SOURCE[0]%/*}" ;; *) _env_dir=. ;; esac
. "${_env_dir}/reviewer-env.sh" || exit 1

TICKET="${1-}"
ROUND="${2-}"
PROMPT="${3-}"
PLAN="${4-}"
TIMEOUT="${5-1800}" # the whole review's wall clock (the gemini CLI has no print-timeout of its own)
# MODEL AS AN OPERAND, not an assignment prefix. The documented one-run fallback read
# `MODEL=gemini-2.5-pro bash …/capture-gemini-review.sh …`, and an assignment-prefixed command does not
# match a `Bash(bash …/capture-gemini-review.sh *)` grant — so on this model-invocable skill the
# fallback reintroduced exactly the permission prompt these narrowed grants exist to remove (PR #63
# recheck, P2). Passing it as operand 6 keeps the fallback inside the one granted command shape.
MODEL_OVERRIDE="${6-}"

die() {
	printf 'gemini-review: %s\n' "$1" >&2
	exit 1
}

# Operands first, and BEFORE allocation: a round that cannot run must not consume a reserved leaf.
[ -n "$TICKET" ] || die "bind TICKET to the --ticket operand"
[ -n "$ROUND" ] || die "bind ROUND to the --round operand"
[ -n "$PROMPT" ] || die "name the PER-ROUND prompt file — there is no shared default"
[ -n "$PLAN" ] || die "name the plan this round reviews — the transcript is bound to it"
[ -r "$PROMPT" ] || die "prompt file is not readable: $PROMPT"
[ -s "$PROMPT" ] || die "prompt file is EMPTY: $PROMPT"
# The model operand is ONE TOKEN (COREDEV-2875 §2.1): it reaches the reviewer's argv and the round's `.model` record,
# so a newline, a space, a control byte or a leading `-` is refused here, before a leaf is consumed.
# isolated-gemini-review.sh checks the final value again, which also covers an environment MODEL.
if [[ -n ${MODEL_OVERRIDE} ]]; then
	case "${MODEL_OVERRIDE}" in
	[!A-Za-z0-9]* | *[!A-Za-z0-9._-]*)
		die "the model operand is not one token ([A-Za-z0-9][A-Za-z0-9._-]{0,127})"
		;;
	*) ;;
	esac
	[[ ${#MODEL_OVERRIDE} -le 128 ]] || die "the model operand is longer than 128 characters"
fi

# THE BACKEND AND THE TIMEOUT, checked BEFORE a leaf is reserved (COREDEV-3527 plan §2.1; round 1, codex Q1): an
# unknown backend, or a timeout bash arithmetic could evaluate (`a[$(…)]`), must consume nothing. The harness checks
# both again, for a direct call.
case "${UNLEASHED_GEMINI_BACKEND:-antigravity}" in
antigravity | gemini-cli) ;;
*) die "UNLEASHED_GEMINI_BACKEND is not a backend (antigravity or gemini-cli)" ;;
esac
[[ ${TIMEOUT} =~ ^[1-9][0-9]{0,4}$ ]] || die "the timeout operand is not a whole number of seconds (1-99999)"
if [[ ${UNLEASHED_GEMINI_BACKEND:-antigravity} == antigravity ]] && ((TIMEOUT < 120)); then
	die "the antigravity backend needs a timeout of at least 120 seconds"
fi
# NO MODEL OPERAND ON THE ANTIGRAVITY BACKEND: it runs exactly `DEFAULT_MODEL`, so ANY sixth operand — one equal to it
# too — is refused here, before a leaf is reserved; the harness separately refuses an inherited MODEL that differs.
if [[ ${UNLEASHED_GEMINI_BACKEND:-antigravity} == antigravity ]] && [[ -n ${MODEL_OVERRIDE} ]]; then
	die "the antigravity backend takes no model operand (it runs the harness's DEFAULT_MODEL)"
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
# AN INHERITED `MODEL` THAT DIFFERS IS REFUSED HERE TOO (diff audit F3), before a leaf is reserved: the harness refuses it
# in any case, and a round that cannot run must not consume one. `DEFAULT_MODEL` is read as the preflight reads it.
if [[ ${UNLEASHED_GEMINI_BACKEND:-antigravity} == antigravity ]] && [[ -n ${MODEL:-} ]]; then
	_default_model="$(sed -nE 's/^DEFAULT_MODEL="([A-Za-z0-9][A-Za-z0-9._-]*)"$/\1/p' "${SCRIPT_DIR}/isolated-gemini-review.sh")"
	if [[ ${MODEL} != "${_default_model}" ]]; then
		printf -v _shown_model '%q' "${MODEL:0:80}"
		die "the environment sets MODEL (${_shown_model}); the antigravity backend runs only ${_default_model:-its DEFAULT_MODEL} and refuses it — unset MODEL"
	fi
fi

# RETRIES MUST RE-ALLOCATE, and must never delete the reserved leaf. The allocator creates it 0-byte
# and `pty-capture.py --allocated` opens it WITHOUT O_CREAT, so removing it makes the final write fail
# on a missing file AFTER the full review has run — the round is lost (PR #63 review, gap 14). The rule
# lives HERE, above the allocation, rather than beside the capture: re-allocation is what a retry does.
#
# The reviewer identity is a LITERAL, never a variable. It is what the allocator names the leaf after,
# so a runtime-derived value would let one arm allocate under the other's name and let a single review
# satisfy both halves of the gate.
if TRANSCRIPT_MARKER="$(bash "${SCRIPT_DIR}/allocate-transcript.sh" "$TICKET" "$ROUND" gemini)"; then
	:
else
	status="$?"
	exit "$status"
fi
case "$TRANSCRIPT_MARKER" in
UNLEASHED_TRANSCRIPT=?*) ;;
*) die "allocator returned an invalid marker" ;;
esac
GEMINI_TRANSCRIPT="${TRANSCRIPT_MARKER#UNLEASHED_TRANSCRIPT=}"
printf '%s\n' "$TRANSCRIPT_MARKER"
# Bind the prompt AND the plan to THIS transcript, BEFORE the capture runs. `bind-prompt.py` also
# CONTAINS the operands: the `-r`/`-s` pair this replaced accepted any readable path, including
# `../secret`, whose bytes the capture below would then have sent to the reviewer CLI verbatim — and
# this entrypoint is pre-approved on a model-invocable skill, so the model chooses that operand
# (deep review, P1). It writes both sidecars with O_NOFOLLOW|O_EXCL, which the shell redirect it
# replaced did not. A failed binding aborts here, before the reviewer launches.
python3 "${SCRIPT_DIR}/bind-prompt.py" \
	--prompt "$PROMPT" --transcript "${GEMINI_TRANSCRIPT}" --plan "$PLAN" ||
	die "refusing to review: the prompt/plan binding could not be established"

# FEED THE SNAPSHOT, NOT THE CALLER'S PATH. `bind-prompt.py` copied the validated bytes to
# `<transcript>.prompt` under O_EXCL. Re-reading "$PROMPT" here would reopen the name AFTER the binder
# blessed it, so replacing the file in between changed what the reviewer saw while both sidecars still
# described the old bytes; and because the prompt filename is only per-ROUND, two runs sharing a ticket
# and round shared that file outright. The snapshot carries the transcript's unique run identity, so
# neither is reachable (PR #63 recheck, P1).
# The PLAN travels too: the harness reviews a detached checkout of HEAD, so without this the reviewer
# reads the committed plan while the `.plan` sidecar describes the working-tree one.
if [ -n "$MODEL_OVERRIDE" ]; then
	MODEL="$MODEL_OVERRIDE" exec bash "${SCRIPT_DIR}/isolated-gemini-review.sh" \
		"${GEMINI_TRANSCRIPT}.prompt" "$GEMINI_TRANSCRIPT" "$TIMEOUT" "$PLAN"
fi
exec bash "${SCRIPT_DIR}/isolated-gemini-review.sh" "${GEMINI_TRANSCRIPT}.prompt" "$GEMINI_TRANSCRIPT" "$TIMEOUT" "$PLAN"
