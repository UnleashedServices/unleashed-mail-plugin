#!/usr/bin/env python3
"""Refuse an Antigravity-backend round whose evidence or verifier a reviewer command could write (COREDEV-3527).

The Antigravity CLI's terminal sandbox lets a command write the temporary roots, `~/.cache`, `~/Library/Caches` and
the CLI's own scratch directory, and denies the rest of `$HOME` and the other PATH directories measured (plan §1 F28).
Since plan revision 7 the reviewer runs NO command (a `command(*)` deny rule, F29), so this rule is DEFENCE IN DEPTH:
a round in which the deny failed to hold is refused, but what its command wrote stays written, and this keeps the
next round's evidence, checkout, scripts and executables away from that set (the REVIEWER-WRITABLE ROOTS, below —
one list; `reviewer-env.sh` drops the same roots from PATH). So, before a review or a preflight ping:

* the transcript store (or the preflight's evidence directory), the live checkout and this plugin's scripts must each
  resolve under `$HOME` and outside every reviewer-writable root — otherwise a reviewer could rewrite its own transcript or
  sidecars, the checkout, or the harness a later round runs (plan §2.3 item 1);
* every external command the harness and its fingerprints run after the review (`COMMANDS`) must resolve, through
  this process's PATH (the harness's own, system directories first), to a file outside every temporary root — a
  symlink in a kept PATH directory pointing into one would otherwise let a reviewer command replace `grep` between the
  review and the checks (round 2, codex Q1). The temporary roots are the measured set a reviewer command can write
  (plan §1 F15); a user-owned tool directory such as Homebrew's is accepted, because the sandbox denies writing it
  (round 3, gemini: requiring root-owned directories would refuse common setups);
* on macOS, the lookup cache through which `/usr/bin/git` and `/usr/bin/python3` (`xcode-select` shims) choose the tool
  they execute must lie under `$HOME` and outside them, or be switched off (`xcrun_db`, `xcrun_nocache`; diff audit F20);
* every configuration file git reads for the live checkout (includes included) must lie outside them — a reviewer
  could otherwise change what the post-review probes read — and a checkout with submodules refuses (`status` recurses
  into each, under that submodule's own configuration). The post-review probes run no configured filter at all:
  `_u_git` in `tree-fingerprint.sh` neutralizes every driver (rounds 3 and 4).

One authority for the rule, called by `isolated-gemini-review.sh` and `preflight-gemini.sh`.

Usage: antigravity-location.py --home H --tmpdir T --store DIR [--checkout DIR] --scripts DIR
       antigravity-location.py --home H --tmpdir T --print-roots
Exit:  0 every location passes · 1 the first failing one is named on stderr as `GATE FAILED — …`
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess  # nosec B404 — `git config` (reads only) with a fixed argv
import sys
import unicodedata

# PATHS STAY STRINGS (`os.path`, not `pathlib`; the `# noqa: PTH…` below): every path here is compared as a string
# after `os.path.realpath`, and `pathlib` would normalise some spellings before that comparison is made.

# The temporary roots are named here to REFUSE paths under them; nothing is ever written to one (bandit B108).
_ROOTS = (
    "/tmp",  # nosec B108
    "/private/tmp",
    "/var/tmp",  # nosec B108
    "/private/var/tmp",
    "/var/folders",
    "/private/var/folders",
)
# Under `$HOME`, as whole trees (F28 measured `.cache`, `Library/Caches` and `.gemini/antigravity-cli/scratch` writable;
# the CLI's whole state directory is taken, since only part of it was measured). `$XDG_CACHE_HOME` measured denied, but it
# names a cache by intent, so it is taken too when set to an absolute path.
_HOME_ROOTS = (".cache", "Library/Caches", ".gemini/antigravity-cli")
# A plain bool, not an inline `sys.platform` comparison: mypy evaluates those for the platform it runs on, so on Linux
# (CI) the macOS-only code after `if sys.platform != "darwin": return` reads as unreachable.
_DARWIN: bool = sys.platform == "darwin"
# The external commands of `isolated-gemini-review.sh`'s post-run section and of `tree-fingerprint.sh` (a cell checks
# the sources against this list, so a new one cannot be added to them silently).
COMMANDS = (
    "python3",
    "git",
    "grep",
    "sed",
    "tail",
    "tr",
    "wc",
    "diff",
    "find",
    "stat",
    "sort",
    "ls",
    "readlink",
    "realpath",
    "dirname",
    "env",
    "rm",
    "mktemp",
)


def _git_config(checkout: str, roots: list[str]) -> str:  # noqa: PLR0911
    """'' when no configuration git reads for `checkout` can come from a temporary root, and it has no submodules.

    Three sources are checked (advisory Neon review): every file `--show-origin` names, a RELATIVE one resolved against
    the checkout (git's own base for `-C`); every `include.path` / `includeIf.*.path` VALUE, present or absent — an
    absent or empty include contributes no origin, yet a reviewer could create it — resolved against the directory of
    the file that names it, `~` expanded; and `core.attributesFile`, which selects which drivers apply. A submodule —
    `.gitmodules`, a gitlink in the index, or a `submodule.*` key — refuses: `status` recurses into it under that
    submodule's own configuration.
    """
    if os.path.lexists(os.path.join(checkout, ".gitmodules")):  # noqa: PTH118
        return "the live checkout has submodules, whose own git configuration this check does not read"
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("GIT_")
    }
    git = shutil.which("git")
    if git is None:
        return "git is not on PATH"
    try:
        listed = subprocess.run(  # nosec B603 — fixed argv; `git config --list` reads configuration, runs nothing
            [
                git,
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "-C",
                checkout,
                "config",
                "--list",
                "--show-origin",
                "-z",
            ],
            env=env,
            capture_output=True,
            check=True,
            timeout=30,
        ).stdout.decode(
            "utf-8", "surrogateescape"
        )
        staged = (
            subprocess.run(  # nosec B603 — fixed argv; lists the index, runs nothing
                [
                    git,
                    "--no-optional-locks",
                    "-c",
                    "core.fsmonitor=false",
                    "-C",
                    checkout,
                    "ls-files",
                    "--stage",
                    "-z",
                ],
                env=env,
                capture_output=True,
                check=True,
                timeout=60,
            ).stdout
        )
    except (OSError, subprocess.SubprocessError) as error:
        return f"could not read the live checkout's git configuration: {error}"
    if any(entry.startswith(b"160000 ") for entry in staged.split(b"\0")):
        return "the live checkout has a submodule (a gitlink in its index)"
    fields = listed.split("\0")
    for index in range(0, len(fields) - 1, 2):
        origin, entry = fields[index], fields[index + 1]
        key, _, value = entry.partition("\n")
        base = checkout
        if origin.startswith("file:"):
            source = origin[len("file:") :]
            source = (
                source
                if os.path.isabs(source)  # noqa: PTH117
                else os.path.join(checkout, source)  # noqa: PTH118
            )
            path = os.path.realpath(source)
            base = os.path.dirname(path)  # noqa: PTH120
            for root in roots:
                if inside(path, root):
                    return f"git reads configuration from {path}, under {root}, which a reviewer command can write"
        lowered = key.lower()
        if lowered.startswith("submodule."):
            return f"the live checkout's configuration names a submodule ({key[:80]!r})"
        if (
            lowered == "include.path"
            or (lowered.startswith("includeif.") and lowered.endswith(".path"))
            or lowered == "core.attributesfile"
        ):
            # git honours a leading `:(optional)` on a pathname value (measured for `core.attributesFile` on 2.54) and
            # reads the path after it; strip it first, or `:(optional)/private/tmp/x` resolved as a RELATIVE path
            # under the config's directory and passed (COREDEV-3527 delta review). Harmless where git ignores it.
            optional = ":(optional)"
            target = value.removeprefix(optional)
            target = os.path.expanduser(target)  # noqa: PTH111
            target = os.path.realpath(
                target
                if os.path.isabs(target)  # noqa: PTH117
                else os.path.join(base, target)  # noqa: PTH118
            )
            for root in roots:
                if inside(target, root):
                    return f"git configuration {key}={value[:120]!r} points under {root}, which a reviewer command can write"
    return ""


def writable_roots(home: str, tmpdir: str, xdg_cache_home: str = "") -> list[str]:
    """The reviewer-writable roots (plan §2.3 item 1), physical, sorted: the ONE list."""
    # An unset or empty TMPDIR means `/tmp`, never `realpath("")` (the working directory).
    temporary = tmpdir or "/tmp"  # nosec B108
    roots = {os.path.realpath(root) for root in (*_ROOTS, temporary)}
    roots.update(
        os.path.realpath(os.path.join(home, relative))  # noqa: PTH118
        for relative in _HOME_ROOTS
    )
    if os.path.isabs(xdg_cache_home):  # noqa: PTH117
        roots.add(os.path.realpath(xdg_cache_home))
    return sorted(roots)


def inside(path: str, root: str) -> bool:
    """`path` is `root` or lies under it — by spelling, and by IDENTITY (COREDEV-3527 codex diff review, P2).

    `os.path.realpath` keeps the spelling it was given, so on a case-insensitive volume (APFS's default) `~/.CACHE` is
    `~/.cache` under another name, and a Unicode-normalization alias is another; a string comparison misses both. So
    `path` and each of its parents is also compared with `root` by (device, inode), which no alias changes — a path
    that does not exist yet is caught through its nearest existing ancestor. A root that does not exist has no
    identity: on Darwin its spelling is then compared normalized and case-folded (refusing a path that differs only in
    case is the safe error on a case-sensitive volume). One predicate for every containment check of the rule; the
    adapter loads it from here.
    """
    prefix = root if root.endswith("/") else root + "/"
    if path == root or path.startswith(prefix):
        return True
    try:
        target = os.stat(root)  # noqa: PTH116
    except OSError:
        target = None
    if target is not None:
        node = path
        while True:
            try:
                found = os.stat(node)  # noqa: PTH116
            except OSError:
                found = None
            if found is not None and (found.st_dev, found.st_ino) == (
                target.st_dev,
                target.st_ino,
            ):
                return True
            parent = os.path.dirname(node)  # noqa: PTH120
            if parent == node:
                return False
            node = parent
    if not _DARWIN:
        return False
    folded, folded_root = (
        unicodedata.normalize("NFD", text).casefold() for text in (path, root)
    )
    folded_prefix = folded_root if folded_root.endswith("/") else folded_root + "/"
    return folded == folded_root or folded.startswith(folded_prefix)


def _xcrun_cache(  # noqa: PLR0911
    home: str, roots: list[str], checkout: str = ""
) -> str:
    """'' unless the macOS developer-tool shims could read a lookup cache a reviewer command can write (F20).

    `/usr/bin/git` and `/usr/bin/python3` are `xcode-select` shims on macOS: each executes the tool its `xcrun_db` cache
    names, and by default that cache lies in the Darwin user temporary directory (under `/var/folders`). `reviewer-env.sh`
    points them at a private cache under `$HOME` or at none (`xcrun_nocache`); this verifies it. A set `xcrun_db` is
    checked on every platform; an unset one refuses only on macOS, where the default is the writable one. A cache inside
    the live checkout refuses too: the reviewed branch could commit it (delta review). Only `xcrun_nocache=1`, the value
    `reviewer-env.sh` writes, counts as "no cache": xcrun still reads its cache under `0` or `no` (measured).
    """
    # xcrun reads these two names in lower case (SIM112 would rename them).
    nocache = os.environ.get("xcrun_nocache", "")  # noqa: SIM112
    if nocache == "1":
        return ""
    if nocache:
        return f"xcrun_nocache is set to {nocache[:40]!r}; only '1' is known to turn the developer-tool shims' cache off"
    cache = os.environ.get("xcrun_db", "")  # noqa: SIM112
    if not cache:
        if not _DARWIN:
            return ""
        return (
            "xcrun_db is unset: on macOS `/usr/bin/git` and `/usr/bin/python3` execute the tool their lookup cache in "
            "the user temporary directory names, which a reviewer command can write"
        )
    real = os.path.realpath(cache) if os.path.isabs(cache) else ""  # noqa: PTH117
    if not real or not inside(real, home):
        return f"the xcrun cache ({cache[:200]!r}) is not under HOME ({home}); a reviewer command could write there"
    for root in roots:
        if inside(real, root):
            return f"the xcrun cache ({real}) is under {root}, which a reviewer command can write"
    if checkout and inside(real, os.path.realpath(checkout)):
        return f"the xcrun cache ({real}) is inside the live checkout, whose branch could commit it"
    return ""


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0911, PLR0912
    """Refuse (exit 1, naming the reason) unless every tree and command lies outside the reviewer-writable roots."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("--home", "--tmpdir"):
        parser.add_argument(name, required=True)
    parser.add_argument("--store", default="")
    parser.add_argument("--scripts", default="")
    parser.add_argument("--checkout", default="")
    parser.add_argument("--print-roots", action="store_true")
    args = parser.parse_args(argv)

    home = os.path.realpath(args.home) if args.home else ""
    if home in ("", "/"):
        return _refuse(
            "HOME is unset or '/'; the antigravity backend needs a real home directory"
        )
    roots = writable_roots(home, args.tmpdir, os.environ.get("XDG_CACHE_HOME", ""))
    if args.print_roots:
        print("\n".join(roots))
        return 0
    if not args.store or not args.scripts:
        parser.error("--store and --scripts are required")
    trees = [
        ("the transcript store", args.store),
        ("the plugin's scripts", args.scripts),
    ]
    if args.checkout:
        trees.append(("the live checkout", args.checkout))
    for label, given in trees:
        real = os.path.realpath(given)
        if not inside(real, home):
            return _refuse(
                f"{label} ({real}) is not under HOME ({home}); a reviewer command could write there"
            )
        for root in roots:
            if inside(real, root):
                return _refuse(
                    f"{label} ({real}) is under {root}, which a reviewer command can write"
                )
    if args.checkout:
        problem = _git_config(args.checkout, roots)
        if problem:
            return _refuse(problem)
    for name in COMMANDS:
        found = shutil.which(name)
        if not found:
            return _refuse(f"the command {name!r} the harness runs is not on PATH")
        real = os.path.realpath(found)
        for root in roots:
            if inside(real, root):
                return _refuse(
                    f"the command {name!r} the harness runs resolves to {real}, under {root}, which a reviewer command "
                    "can write"
                )
    problem = _xcrun_cache(home, roots, args.checkout)
    if problem:
        return _refuse(problem)
    return 0


def _refuse(reason: str) -> int:
    print(f"GATE FAILED — {reason}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
