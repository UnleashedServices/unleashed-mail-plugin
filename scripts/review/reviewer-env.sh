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

# Succeeds when the physical path $1 is the root $2 or lies under it — by spelling, and by IDENTITY (COREDEV-3527 codex
# diff review, P2). bash's `pwd -P` keeps the spelling it was given, so on a case-insensitive volume (APFS's default)
# `~/.CACHE` is `~/.cache` under another name and a string comparison misses it; `-ef` compares device and inode, so $1
# and each of its parents is checked against $2 by identity (a path that does not exist yet is caught through its
# nearest existing ancestor). A root that does not exist has no identity: on Darwin its spelling is then compared
# case-insensitively, ASCII letters only (`antigravity-location.py`'s `inside` also NFD-normalizes and casefolds).
# The fold runs `/usr/bin/tr` by its absolute path: this runs inside the PATH filter below, BEFORE PATH is safe, so a
# bare `tr` would be looked up through the very entries being filtered (COREDEV-3527 delta review: a `tr` committed in
# the checkout's `bin/` ran as the arm). `/usr/bin/tr` is part of every macOS install.
_re_under() {
	local _re_p="$1" _re_r="$2"
	[[ ${_re_p} == "${_re_r}" || ${_re_p} == "${_re_r%/}"/* ]] && return 0
	if [[ -e ${_re_r} ]]; then
		while [[ -n ${_re_p} ]]; do
			[[ ${_re_p} -ef ${_re_r} ]] && return 0
			[[ ${_re_p} == */* ]] || return 1
			_re_p="${_re_p%/*}"
		done
		return 1
	fi
	[[ ${OSTYPE:-} == darwin* ]] || return 1
	_re_p="$(printf '%s' "${_re_p}" | LC_ALL=C /usr/bin/tr '[:upper:]' '[:lower:]')"
	_re_r="$(printf '%s' "${_re_r%/}" | LC_ALL=C /usr/bin/tr '[:upper:]' '[:lower:]')"
	[[ ${_re_p} == "${_re_r}" || ${_re_p} == "${_re_r}"/* ]]
}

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
# Succeeds when the physical path $1 lies under one of THE REVIEWER-WRITABLE ROOTS above: the fixed temporary roots,
# the physical TMPDIR, and the home roots. Antigravity backend only (the caller checks `_re_drop_tmp`).
_re_writable() {
	local _re_w_root _re_w_list
	for _re_w_root in /tmp /private/tmp /var/tmp /private/var/tmp /var/folders /private/var/folders; do
		_re_under "$1" "${_re_w_root}" && return 0
	done
	[[ -n ${_re_tmp} ]] && _re_under "$1" "${_re_tmp}" && return 0
	_re_w_list="${_re_home_roots}"
	while [[ -n ${_re_w_list} ]]; do
		_re_w_root="${_re_w_list%%
*}"
		_re_w_list="${_re_w_list#*
}"
		_re_under "$1" "${_re_w_root}" && return 0
	done
	return 1
}
_re_kept=""
_re_rest="${PATH-}:"
while [[ -n ${_re_rest} ]]; do
	_re_entry="${_re_rest%%:*}"
	_re_rest="${_re_rest#*:}"
	[[ ${_re_entry} == /* ]] || continue
	_re_real="$(CDPATH='' cd -P -- "${_re_entry}" 2>/dev/null && pwd -P)" || _re_real="${_re_entry}"
	if [[ -n ${_re_top} ]] && _re_under "${_re_real}" "${_re_top}"; then
		continue
	fi
	[[ -n ${_re_drop_tmp} ]] && _re_writable "${_re_real}" && continue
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
# THE XCRUN CACHE (COREDEV-3527 diff audit, F20). On macOS `/usr/bin/git` and `/usr/bin/python3` are `xcode-select`
# shims: each executes the developer tool its lookup cache names, and that cache is `xcrun_db` in the Darwin user
# temporary directory — under `/var/folders`, a reviewer-writable root — with no integrity check (measured: a byte-
# patched copy made `/usr/bin/git` run a script). So on this backend the shims read a PRIVATE cache, `xcrun_db` under
# the plugin's state directory, which a sandboxed command cannot write; where that directory cannot be made under
# `$HOME` and outside every root, they read none (`xcrun_nocache`, which costs a developer-directory lookup — about a second — per call).
# An operator's own `xcrun_db` is replaced: it could name any file. `antigravity-location.py` verifies the result.
# Harmless off macOS, where nothing reads either variable. The cache directory must also lie OUTSIDE the live checkout
# and be the user's own at mode 0700 (COREDEV-3527 delta review): with `XDG_STATE_HOME` inside the checkout, a cache the
# reviewed branch commits there would otherwise choose what `/usr/bin/git` runs (reproduced).
if [[ -n ${_re_drop_tmp} ]]; then
	unset xcrun_db xcrun_nocache
	_re_state="${XDG_STATE_HOME:-}"
	[[ ${_re_state} == /* ]] || _re_state="${_re_home}/.local/state"
	_re_real=""
	# The plugin's own state directory is made private, as the transcript allocator makes it (`pty-capture.py` refuses
	# a store whose nearest existing parent is writable by others): every level is created under umask 077, since
	# `mkdir -p -m` would leave every level but the last at the caller's umask (0775 under umask 002).
	if [[ ${_re_state} == /* ]] && (umask 077 && mkdir -p -- "${_re_state}") 2>/dev/null &&
		{ [[ -d ${_re_state}/unleashed-mail ]] || mkdir -m 700 -- "${_re_state}/unleashed-mail" 2>/dev/null; } &&
		{ [[ -d ${_re_state}/unleashed-mail/xcrun ]] || mkdir -m 700 -- "${_re_state}/unleashed-mail/xcrun" 2>/dev/null; }; then
		_re_real="$(CDPATH='' cd -P -- "${_re_state}/unleashed-mail/xcrun" 2>/dev/null && pwd -P)" || _re_real=""
	fi
	# shellcheck disable=SC2312 # a find that fails prints nothing, which reads as "not private": the cache goes off
	if [[ -n ${_re_real} && -n ${_re_home} ]] && _re_under "${_re_real}" "${_re_home}" && ! _re_writable "${_re_real}" &&
		! { [[ -n ${_re_top} ]] && _re_under "${_re_real}" "${_re_top}"; } &&
		[[ -O ${_re_real} && -O ${_re_real%/*} ]] &&
		[[ -n "$(find "${_re_real%/*}" "${_re_real}" -prune -perm 0700 2>/dev/null | sed -n '2p')" ]]; then
		xcrun_db="${_re_real}/xcrun_db"
		export xcrun_db
	else
		xcrun_nocache=1
		export xcrun_nocache
	fi
fi
unset _re_top _re_kept _re_rest _re_entry _re_real _re_tmp _re_drop_tmp _re_sys _re_home _re_home_roots _re_state
unset -f _re_writable

python3() { command python3 -I -B "$@"; }

# HOW A CAPTURE ENDED, from its status, when the adapter recorded no reason (COREDEV-3527 diff audit F19; delta review:
# one wording for the harness and both preflights, so they cannot drift). Prints a phrase that follows "the review" or
# "the ping": `pty-capture.py`'s timeout (124) and output cap (125), a signal (128+n), or any other status.
reviewer_ending() {
	if [[ $1 -eq 124 ]]; then
		printf 'timed out (exit 124)'
	elif [[ $1 -eq 125 ]]; then
		printf 'overflowed the capture (exit 125)'
	elif [[ $1 -gt 128 ]]; then
		printf 'was killed by signal %s (exit %s)' "$(($1 - 128))" "$1"
	else
		printf 'ended (exit %s) without a recorded adapter refusal' "$1"
	fi
}

unset BASH_ENV ENV

# Prints the physical temporary directory, and succeeds when it is inside (or is) the directory `$1`.
reviewer_tmp_inside() {
	local tmp top
	tmp="$(CDPATH='' cd -P -- "${TMPDIR:-/tmp}" 2>/dev/null && pwd -P)" || tmp="${TMPDIR:-/tmp}"
	top="$(CDPATH='' cd -P -- "$1" 2>/dev/null && pwd -P)" || top="$1"
	printf '%s\n' "${tmp}"
	_re_under "${tmp}" "${top}"
}
