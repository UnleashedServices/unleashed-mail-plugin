#!/usr/bin/env python3
"""`mutation_platform`: how the executed mutation tables tell a row this platform cannot kill from a survivor.

COREDEV-3527, PR #127 review. A row whose code never runs here, or whose every cell is skipped here, passes its cells
under the mutation; without these checks it read as a survivor with no reason given, or (with a misspelled selection)
as "0 of 0" and a clean exit. Each check below is driven against a scratch test package, never a real table.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutation_platform as platform_check  # after the path entry it needs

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
    """)


class TheBaselineReportsWhatThisPlatformSkips(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="mutation-platform-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "pkg" / "test_x.py").write_text(SCRATCH_TESTS, encoding="utf-8")

    def test_a_cell_counts_as_skipped_only_when_all_of_it_is(self) -> None:
        """A skipped test, a `skipTest` in its body and a skipped class are reported, each with its own reason. A
        test that runs, and one where only a subtest skipped, are not: part of such a cell still runs.
        """
        _run, green, skipped = platform_check.baseline(
            [
                "pkg.test_x.A.test_runs",
                "pkg.test_x.A.test_skipped",
                "pkg.test_x.A.test_skip_in_body",
                "pkg.test_x.A.test_one_subtest_skipped",
                "pkg.test_x.B",
            ],
            self.root,
            120,
        )
        self.assertTrue(green)
        self.assertEqual(
            {
                "pkg.test_x.A.test_skipped": "no zsh here",
                "pkg.test_x.A.test_skip_in_body": "a case-sensitive volume",
                "pkg.test_x.B": "darwin only",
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
