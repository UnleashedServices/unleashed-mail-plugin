# shellcheck shell=bash
# The Gemini arm's own process environment (COREDEV-2887, PR #124 review). Sourced FIRST — before any external
# command runs — by every entrypoint: `capture-gemini-review.sh`, `isolated-gemini-review.sh` and
# `preflight-gemini.sh`. The working directory of almost everything they run is a checkout of the reviewed branch,
# so nothing that resolves FROM the working directory may decide what runs:
#
# 1. PATH KEEPS ONLY ABSOLUTE ENTRIES OUTSIDE THE LIVE CHECKOUT. A relative entry (`.`, `bin`, an empty one)
#    resolves from the working directory, and an absolute entry inside the checkout (a direnv `PATH_add bin`) is
#    the branch's to populate; through either, a committed `python3`, `git` or `gemini` would run as the arm's
#    own. The checkout is found from `.git` with shell builtins alone, because nothing may be looked up on PATH
#    before PATH is safe.
# 2. EVERY `python3` THIS SHELL RUNS IS ISOLATED, including those inside the libraries it sources
#    (`tree-fingerprint.sh`), because a function outranks PATH lookup. `python3 -c` and a `python3 -` heredoc put
#    the working directory FIRST on the import path, so a `json.py` or `hashlib.py` committed at the repository
#    root replaced the standard library inside the context-file scan and the tree fingerprints (reproduced on
#    3.14). `-I` drops that entry and ignores `PYTHONPATH`, `PYTHONHOME` and the user's site directory; `-B` keeps
#    the no-bytecode rule, which `-I` would otherwise drop because it also ignores `PYTHONDONTWRITEBYTECODE`.
#    A process that is not this shell — the adapter, which `pty-capture.py` executes — passes `-I -B` itself.
# 3. NO SHELL STARTUP FILE FOR CHILD SHELLS. A non-interactive `bash` reads `$BASH_ENV` before its script, so the
#    harness, the allocator and every nested `bash` would run it, and a relative or in-checkout value names the
#    branch's file (PR #124 review, P1). It is unset here for every child. The shell sourcing this has ALREADY read
#    it; starting the entrypoint itself without it is the skill's invocation (COREDEV-2892).
# 4. `reviewer_tmp_inside`: the arm's temporary files belong outside the checkout (PR #124 review, P2). `mktemp`
#    places them under `TMPDIR`, and one inside the checkout puts the ping, the diagnostics and the disposable tree
#    inside the tree being fingerprinted; each entrypoint refuses that in its own words.
#
# NOT COVERED: a symlinked `python3` or `git` in an outside PATH directory whose TARGET is inside the checkout
# (the adapter checks the resolved target of the `gemini` it runs), and a separate `bash` process this shell starts
# (`allocate-transcript.sh`), which does not inherit the function. The same inline-Python exposure elsewhere in the
# plugin — the other arms' harnesses, the hook libraries — is COREDEV-2891.

_re_top="$(pwd -P)"
while [[ -n ${_re_top} && ! -e ${_re_top}/.git ]]; do
	_re_top="${_re_top%/*}"
done
# THE REVIEWER-WRITABLE ROOTS, physically, on the ANTIGRAVITY backend (COREDEV-3527 plan §2.3 item 1; round 1, codex
# Q1; revision 7). agy's sandbox lets a command write the temporary roots, `~/.cache`, `~/Library/Caches` and agy's
# scratch directory (plan §1 F28). The reviewer runs no command (a deny rule, F29); this is defence in depth, so that a
# round in which one ran cannot steer what the next one resolves. The SAME roots as `antigravity-location.py`'s list
# (a cell compares them). The gemini-cli reviewer has no shell and no write tool, so its entries are kept, as before.
_re_tmp=""
_re_home_roots=""
_re_drop_tmp=""
if [[ ${UNLEASHED_GEMINI_BACKEND:-antigravity} != gemini-cli ]]; then
	_re_drop_tmp=1
	# A TMPDIR that does not exist is taken as written, as `antigravity-location.py` takes it (pre-gate review).
	_re_tmp="$(CDPATH='' cd -P -- "${TMPDIR:-/tmp}" 2>/dev/null && pwd -P)" || _re_tmp="${TMPDIR:-/tmp}"
	_re_tmp="${_re_tmp%/}"
	_re_home="$(CDPATH='' cd -P -- "${HOME:-/}" 2>/dev/null && pwd -P)" || _re_home="${HOME:-}"
	for _re_entry in "${_re_home}/.cache" "${_re_home}/Library/Caches" "${_re_home}/.gemini/antigravity-cli" \
		"${XDG_CACHE_HOME:-}"; do
		[[ ${_re_entry} == /* ]] || continue
		_re_real="$(CDPATH='' cd -P -- "${_re_entry}" 2>/dev/null && pwd -P)" || _re_real="${_re_entry}"
		_re_home_roots="${_re_home_roots}${_re_real}
"
	done
fi
_re_kept=""
_re_rest="${PATH-}:"
while [[ -n ${_re_rest} ]]; do
	_re_entry="${_re_rest%%:*}"
	_re_rest="${_re_rest#*:}"
	[[ ${_re_entry} == /* ]] || continue
	_re_real="$(CDPATH='' cd -P -- "${_re_entry}" 2>/dev/null && pwd -P)" || _re_real="${_re_entry}"
	if [[ -n ${_re_top} ]] && [[ ${_re_real} == "${_re_top}" || ${_re_real} == "${_re_top}"/* ]]; then
		continue
	fi
	[[ -n ${_re_drop_tmp} ]] && case "${_re_real}" in
	/tmp | /tmp/* | /private/tmp | /private/tmp/* | /var/tmp | /var/tmp/* | /private/var/tmp | /private/var/tmp/* | \
		/var/folders | /var/folders/* | /private/var/folders | /private/var/folders/*)
		continue
		;;
	*) ;;
	esac
	if [[ -n ${_re_tmp} ]] && [[ ${_re_real} == "${_re_tmp}" || ${_re_real} == "${_re_tmp}"/* ]]; then
		continue
	fi
	_re_drop=""
	_re_list="${_re_home_roots}"
	while [[ -n ${_re_list} ]]; do
		_re_root="${_re_list%%
*}"
		_re_list="${_re_list#*
}"
		if [[ ${_re_real} == "${_re_root}" || ${_re_real} == "${_re_root}"/* ]]; then
			_re_drop=1
			break
		fi
	done
	[[ -n ${_re_drop} ]] && continue
	_re_kept="${_re_kept:+${_re_kept}:}${_re_entry}"
done
# SYSTEM DIRECTORIES FIRST on the antigravity backend (round 2, codex Q1): every standard utility the harness runs after
# the review then resolves from a root-owned directory, which neither the user nor a reviewer command can write, and
# a symlink in a later entry pointing into a temporary root is never reached for them. `antigravity-location.py`
# verifies it for each command the harness uses.
if [[ -n ${_re_drop_tmp} ]]; then
	_re_sys=""
	for _re_entry in /usr/bin /bin /usr/sbin /sbin; do
		[[ -d ${_re_entry} ]] && _re_sys="${_re_sys:+${_re_sys}:}${_re_entry}"
	done
	_re_kept="${_re_sys}${_re_kept:+:${_re_kept}}"
fi
PATH="${_re_kept}"
export PATH
unset _re_top _re_kept _re_rest _re_entry _re_real _re_tmp _re_drop_tmp _re_sys _re_home _re_home_roots _re_drop \
	_re_list _re_root

python3() { command python3 -I -B "$@"; }

unset BASH_ENV ENV

# Prints the physical temporary directory, and succeeds when it is inside (or is) the directory `$1`.
reviewer_tmp_inside() {
	local tmp top
	tmp="$(CDPATH='' cd -P -- "${TMPDIR:-/tmp}" 2>/dev/null && pwd -P)" || tmp="${TMPDIR:-/tmp}"
	top="$(CDPATH='' cd -P -- "$1" 2>/dev/null && pwd -P)" || top="$1"
	printf '%s\n' "${tmp}"
	[[ ${tmp} == "${top}" || ${tmp} == "${top}"/* ]]
}
