#!/usr/bin/env python3
"""`mutation_platform`: how the executed mutation tables tell a row this platform cannot kill from a survivor.

COREDEV-3527, PR #127 review. A row whose code never runs here, or whose every cell is skipped here, passes its cells
under the mutation; without these checks it read as a survivor with no reason given, or (with a misspelled selection)
as "0 of 0" and a clean exit. The baseline checks run against a scratch test package, the declaration checks against
literal inputs, and the runners' wiring through each table's real `main()` with the platform and the cells stubbed: no
check mutates a file or runs a table's cells.
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutate_antigravity_arm  # after the path entry they need
import mutate_gemini_cli_arm
import mutation_platform as platform_check

SCRATCH_TESTS = textwrap.dedent("""
    import unittest

    class A(unittest.TestCase):
        def test_runs(self):
            pass

        @unittest.skip("no zsh here")
        def test_skipped(self):
            pass

        def test_skip_in_body(self):
            self.skipTest("a case-sensitive volume")

        def test_one_subtest_skipped(self):
            with self.subTest(x=1):
                self.skipTest("only this subtest")

    @unittest.skipUnless(False, "darwin only")
    class B(unittest.TestCase):
        def test_one(self):
            pass

        def test_two(self):
            pass

    class C(unittest.TestCase):
        def test_fails(self):
            self.fail("red")

    class D(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            raise unittest.SkipTest("no network")

        def test_one(self):
            pass

    class Helpers(unittest.TestCase):
        def helper(self):
            pass
    """)

# A module whose `setUpModule` skips: unittest reports one skip named after the module, not one per test.
SCRATCH_MODULE_SKIP = textwrap.dedent("""
    import unittest

    def setUpModule():
        raise unittest.SkipTest("no zsh")

    class E(unittest.TestCase):
        def test_one(self):
            pass

        def test_two(self):
            pass
    """)


class TheBaselineReportsWhatThisPlatformSkips(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="mutation-platform-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "pkg" / "test_x.py").write_text(SCRATCH_TESTS, encoding="utf-8")
        (self.root / "pkg" / "test_y.py").write_text(
            SCRATCH_MODULE_SKIP, encoding="utf-8"
        )

    def test_a_cell_counts_as_skipped_only_when_all_of_it_is(self) -> None:
        """A skipped test, a `skipTest` in its body, a skipped class, and a SkipTest from `setUpClass` or
        `setUpModule` are reported, each with its own reason. A test that runs, and one where only a subtest skipped,
        are not: part of such a cell still runs.
        """
        _run, green, skipped = platform_check.baseline(
            [
                "pkg.test_x.A.test_runs",
                "pkg.test_x.A.test_skipped",
                "pkg.test_x.A.test_skip_in_body",
                "pkg.test_x.A.test_one_subtest_skipped",
                "pkg.test_x.B",
                "pkg.test_x.D",
                "pkg.test_x.D.test_one",
                "pkg.test_y",
                "pkg.test_y.E.test_two",
            ],
            self.root,
            120,
        )
        self.assertTrue(green, _run.stderr[-2000:])
        self.assertEqual(
            {
                "pkg.test_x.A.test_skipped": "no zsh here",
                "pkg.test_x.A.test_skip_in_body": "a case-sensitive volume",
                "pkg.test_x.B": "darwin only",
                "pkg.test_x.D": "no network",
                "pkg.test_x.D.test_one": "no network",
                "pkg.test_y": "no zsh",
                "pkg.test_y.E.test_two": "no zsh",
            },
            skipped,
        )

    def test_a_red_or_unloadable_cell_is_not_green(self) -> None:
        for cells in (
            ["pkg.test_x.A.test_runs", "pkg.test_x.C.test_fails"],
            ["pkg.test_x.NoSuchCase"],
        ):
            with self.subTest(cells=cells):
                _run, green, _skipped = platform_check.baseline(cells, self.root, 120)
                self.assertFalse(green)

    def test_a_cell_that_names_no_test_is_not_green(self) -> None:
        """PR #127 delta review: zero tests is a successful unittest run, so a class with no tests passed the baseline,
        and on Python 3.12+ the row's `-m unittest` then exited 5 under the mutation, which scores as a kill. It must
        be red, alone and beside a cell that runs.
        """
        for cells in (
            ["pkg.test_x.Helpers"],
            ["pkg.test_x.A.test_runs", "pkg.test_x.Helpers"],
        ):
            with self.subTest(cells=cells):
                run, green, _skipped = platform_check.baseline(cells, self.root, 120)
                self.assertFalse(green)
                self.assertIn("cell names no test: pkg.test_x.Helpers", run.stderr)


class TheRunnersReportWhatTheyCannotKill(unittest.TestCase):
    """Each table's real `main()`, with the platform, the baseline and the per-row run stubbed: a refused selection, a
    declared row on a platform that cannot run it, and a row whose every cell was skipped never reach `_run_one`, and
    each fails the table. A row with one cell left runs.
    """

    TABLES = (mutate_antigravity_arm, mutate_gemini_cli_arm)

    def main(self, table, *names: str, ran: list | None = None) -> tuple[int, str]:
        out = io.StringIO()
        calls = [] if ran is None else ran

        def run_one(_root, mutant) -> bool:
            calls.append(mutant[0])
            return True

        # An ExitStack, not a parenthesized `with`: the suite also runs on the 3.9 floor.
        with contextlib.ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(sys, "argv", ["table", "/nonexistent-root", *names])
            )
            stack.enter_context(mock.patch.object(table, "_run_one", run_one))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            code = table.main()
        return code, out.getvalue()

    @staticmethod
    def green(skipped: dict[str, str]):
        def fake(cells, _root, _timeout):
            run = subprocess.CompletedProcess([], 0, "", "")
            return (
                run,
                True,
                {cell: why for cell, why in skipped.items() if cell in cells},
            )

        return fake

    def test_a_name_that_names_no_row_is_refused(self) -> None:
        for table in self.TABLES:
            with self.subTest(table=table.__name__):
                ran: list = []
                code, out = self.main(table, "no such row", ran=ran)
                self.assertEqual(2, code, out)
                self.assertIn("TABLE REFUSED — no row is named 'no such row'", out)
                self.assertEqual([], ran)

    def test_a_declaration_naming_no_row_is_refused(self) -> None:
        for table in self.TABLES:
            with self.subTest(table=table.__name__):
                with mock.patch.object(table, "NEEDS", {"ghost row": "darwin"}):
                    code, out = self.main(table, table.MUTANTS[0][0])
                self.assertEqual(2, code, out)
                self.assertIn("no row is named 'ghost row'", out)

    def test_a_declared_row_this_platform_cannot_run_is_not_run(self) -> None:
        row = "agy kqueue ESRCH taken as running"
        self.assertEqual("darwin", mutate_antigravity_arm.NEEDS[row])
        unmet = dict(platform_check.REQUIREMENTS, darwin=(lambda: False, "stubbed"))
        ran: list = []
        with mock.patch.dict(platform_check.REQUIREMENTS, unmet), mock.patch.object(
            mutate_antigravity_arm, "baseline", side_effect=AssertionError
        ):
            code, out = self.main(mutate_antigravity_arm, row, ran=ran)
        self.assertEqual(1, code, out)
        self.assertIn(f"NOT RUN            {row}: stubbed", out)
        self.assertEqual([], ran)

    def test_a_row_whose_every_cell_was_skipped_is_not_run(self) -> None:
        for table in self.TABLES:
            mutant = table.MUTANTS[0]
            with self.subTest(table=table.__name__, cells="all skipped"):
                ran: list = []
                fake = self.green(dict.fromkeys(mutant[4], "no zsh"))
                with mock.patch.object(table, "baseline", fake):
                    code, out = self.main(table, mutant[0], ran=ran)
                self.assertEqual(1, code, out)
                self.assertIn(f"{mutant[0]}: every cell is skipped here (no zsh)", out)
                self.assertEqual([], ran)
            several = next(m for m in table.MUTANTS if len(m[4]) > 1)
            with self.subTest(table=table.__name__, cells="one left"):
                ran = []
                fake = self.green(dict.fromkeys(several[4][1:], "no zsh"))
                with mock.patch.object(table, "baseline", fake):
                    code, out = self.main(table, several[0], ran=ran)
                self.assertEqual(0, code, out)
                self.assertNotIn("NOT RUN", out)
                self.assertEqual([several[0]], ran)


class TheDeclarationsAreThemselvesChecked(unittest.TestCase):
    def test_a_declared_row_must_exist_and_its_requirement_must_be_known(self) -> None:
        self.assertEqual(
            [
                "no row is named 'ghost'",
                "'real' needs 'linux-only', which is not a requirement",
            ],
            platform_check.declaration_errors(
                {"ghost": "darwin", "real": "linux-only"}, ["real"]
            ),
        )
        self.assertEqual(
            [], platform_check.declaration_errors({"real": "darwin"}, ["real"])
        )

    def test_a_selected_name_that_names_no_row_is_reported(self) -> None:
        self.assertEqual(
            ["a typo"], platform_check.unknown(["a typo", "real"], ["real", "other"])
        )

    def test_an_unmet_requirement_names_its_reason(self) -> None:
        needs = {"mac row": "darwin", "waitid row": "waitid"}
        self.assertEqual(
            "" if sys.platform == "darwin" else "its code runs on macOS only",
            platform_check.unmet(needs, "mac row"),
        )
        self.assertEqual(
            (
                ""
                if hasattr(os, "waitid")
                else "its code needs os.waitid (Linux, or Python 3.13+ on macOS)"
            ),
            platform_check.unmet(needs, "waitid row"),
        )
        self.assertEqual("", platform_check.unmet(needs, "an undeclared row"))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
