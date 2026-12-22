#!/usr/bin/env python3
"""The hook events that came with the current Claude Code pin are known to `validate-hooks.py` (COREDEV-3718).

A file of its own, because `test_validate_hooks.py` is not black-formatted, so an edit there is a new blocking
Trunk finding. Each event gets a matcher that the hooks reference lists for it.
"""

import tempfile
import unittest
from pathlib import Path

import test_validate_hooks as fixtures


def _validate(event, matcher):
    entry = {"matcher": matcher, "hooks": fixtures._GOOD_ENTRY["hooks"]}
    with tempfile.TemporaryDirectory() as folder:
        root = fixtures._make_root(Path(folder), {"hooks": {event: [entry]}})
        return fixtures._run(root)


class TheEventsOfTheCurrentPinAreKnown(unittest.TestCase):
    def test_each_new_event_passes_with_its_own_matcher(self):
        """`user` is an interrupt source, not a tool: a tool-name warning here means the wrong event set."""
        for event, matcher in (
            ("Interrupt", "user"),
            ("PreSkillShellCommand", "Bash"),
        ):
            with self.subTest(event=event):
                result = _validate(event, matcher)
                self.assertEqual(0, result.returncode, result.stdout)
                self.assertNotIn("is not a recognized tool", result.stdout)

    def test_a_wrong_tool_name_fails_on_PreSkillShellCommand(self):
        """Its matcher is a tool name, so a typo or a stale name is a hook that never fires."""
        for matcher, reason in (
            ("Bsh", "did you mean 'Bash'?"),
            ("Task", "is a stale/invalid tool name"),
        ):
            with self.subTest(matcher=matcher):
                result = _validate("PreSkillShellCommand", matcher)
                self.assertEqual(1, result.returncode, result.stdout)
                self.assertIn(reason, result.stdout)


if __name__ == "__main__":
    unittest.main()
