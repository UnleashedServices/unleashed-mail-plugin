#!/usr/bin/env python3
"""What an executed mutation table needs from the platform it runs on (COREDEV-3527, PR #127 review).

Both tables (`mutate_antigravity_arm.py`, `mutate_gemini_cli_arm.py`) score a row KILLED when one of its cells fails
under the mutation. Where the mutated code never runs, or every cell that could catch it is skipped, the cells pass and
the row would read as a survivor with no reason given. So a table:

- DECLARES, per row, a requirement the platform must meet (`REQUIREMENTS`): a row whose code runs on one platform
  only. A declaration fails closed: an unmet one reports the row NOT RUN, and the table fails.
- runs its BASELINE through `baseline()`, which also reports the cells this platform SKIPPED. A row whose every cell
  was skipped is reported NOT RUN with the skip's own reason, whatever caused it (a case-sensitive volume, no zsh). A
  cell that names no test turns the baseline red.
- refuses a selected name that names no row, so a typo cannot pass as "0 of 0".

Not a unittest module (not named `test_*`); the tables import it from their own directory.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 — re-runs this interpreter's unittest with fixed arguments
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

#: requirement -> (whether this interpreter meets it, the reason a row needing it is NOT RUN when it does not)
REQUIREMENTS: dict[str, tuple[Callable[[], bool], str]] = {
    "darwin": (lambda: sys.platform == "darwin", "its code runs on macOS only"),
    "waitid": (
        lambda: hasattr(os, "waitid"),
        "its code needs os.waitid (Linux, or Python 3.13+ on macOS)",
    ),
}

# The baseline's driver: the cells' unittest run, plus a report of every cell this platform skipped as a whole. A
# cell names a test, a class or a module; it counts as skipped when every test under it was skipped: by a decorator, a
# `skipTest`, or a SkipTest raised in its class's `setUpClass` or its module's `setUpModule` (unittest reports those as
# one skip named after the class or module). A subtest's skip does not count: the test itself still ran.
#
# A CELL THAT NAMES NO TEST IS RED (PR #127 delta review). Zero tests run is a successful unittest result, so such a
# cell would pass every baseline, and on Python 3.12+ `-m unittest` exits 5 under the mutation, which a table scores as
# a kill: a row whose cells run nothing would read as killed.
_DRIVER = """
import json, re, sys, unittest
report, names = sys.argv[1], sys.argv[2:]
loader = unittest.defaultTestLoader
members = {}
def ids(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from ids(test)
        else:
            yield test.id()
suites = []
for name in names:
    suite = loader.loadTestsFromName(name)
    members[name] = list(ids(suite))
    suites.append(suite)
empty = sorted(name for name, ids_ in members.items() if not ids_)
for name in empty:
    print(f"cell names no test: {name}", file=sys.stderr)
result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(unittest.TestSuite(suites))
whole, scopes = {}, {}
for test, why in result.skipped:
    fixture = re.fullmatch(r"(?:setUpClass|setUpModule) \\((.+)\\)", test.id())
    if fixture:
        scopes[fixture.group(1) + "."] = str(why)
    else:
        whole[test.id()] = str(why)
def reason(test_id):
    if test_id in whole:
        return whole[test_id]
    return next((why for scope, why in scopes.items() if test_id.startswith(scope)), None)
skipped = {}
for name, ids_ in members.items():
    reasons = [reason(i) for i in ids_]
    if ids_ and None not in reasons:
        skipped[name] = reasons[0]
ok = result.wasSuccessful() and not empty
with open(report, "w", encoding="utf-8") as handle:
    json.dump({"ok": ok, "skipped": skipped}, handle)
sys.exit(0 if ok else 1)
"""


def unknown(only: Iterable[str], names: Iterable[str]) -> list[str]:
    """The selected names that name no row."""
    return sorted(set(only) - set(names))


def declaration_errors(needs: dict[str, str], names: Iterable[str]) -> list[str]:
    """A declared row that does not exist, or a requirement nobody defined: the declaration list is itself checked."""
    rows = set(names)
    errors = [f"no row is named {name!r}" for name in sorted(set(needs) - rows)]
    errors += [
        f"{name!r} needs {need!r}, which is not a requirement"
        for name, need in sorted(needs.items())
        if need not in REQUIREMENTS
    ]
    return errors


def unmet(needs: dict[str, str], name: str) -> str:
    """Why this interpreter cannot kill the declared row `name`, or "" when it can (or it declares nothing)."""
    need = needs.get(name)
    if need is None:
        return ""
    met, why = REQUIREMENTS[need]
    return "" if met() else why


def baseline(
    cells: list[str], root: Path, timeout: int
) -> tuple[subprocess.CompletedProcess, bool, dict[str, str]]:
    """Run the unmutated cells; (the run, whether every cell passed, {cell: skip reason} for each wholly skipped cell)."""
    with tempfile.TemporaryDirectory(prefix="mutation-baseline-") as scratch:
        report = Path(scratch) / "report.json"
        run = subprocess.run(  # nosec B603 — this interpreter, a fixed driver, cell names from the table
            [sys.executable, "-c", _DRIVER, str(report), *cells],
            cwd=root,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return (
                run,
                False,
                {},
            )  # no report: the driver itself failed, so the baseline is not green
    return run, run.returncode == 0 and bool(data.get("ok")), dict(data["skipped"])
