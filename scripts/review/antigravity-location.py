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
                if _inside(path, root):
                    return f"git reads configuration from {path}, under {root}, which a reviewer command can write"
        lowered = key.lower()
        if lowered.startswith("submodule."):
            return f"the live checkout's configuration names a submodule ({key[:80]!r})"
        if (
            lowered == "include.path"
            or (lowered.startswith("includeif.") and lowered.endswith(".path"))
            or lowered == "core.attributesfile"
        ):
            target = os.path.expanduser(value)  # noqa: PTH111
            target = os.path.realpath(
                target
                if os.path.isabs(target)  # noqa: PTH117
                else os.path.join(base, target)  # noqa: PTH118
            )
            for root in roots:
                if _inside(target, root):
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


def _inside(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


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
        if not _inside(real, home):
            return _refuse(
                f"{label} ({real}) is not under HOME ({home}); a reviewer command could write there"
            )
        for root in roots:
            if _inside(real, root):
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
            if _inside(real, root):
                return _refuse(
                    f"the command {name!r} the harness runs resolves to {real}, under {root}, which a reviewer command "
                    "can write"
                )
    return 0


def _refuse(reason: str) -> int:
    print(f"GATE FAILED — {reason}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
