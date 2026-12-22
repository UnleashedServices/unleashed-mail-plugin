"""COREDEV-2503 doc-lint mutation proofs: F6 (swift-reviewer Step-4 fail-closed), F13 (CFR state-machine
contradictions), F9 (provider-parity gate drift), B7 (CFR protocol consistency across the 3 files). Each
assertion flips if the corresponding doc fix is reverted."""

import os
import re
import subprocess
import unittest
from pathlib import Path

import test_agy_recipe_gate as recipe  # the shared agy-unit declaration (COREDEV-2875)

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _read(rel):
    with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _valid_agents():
    """Read capture.VALID_AGENTS from the source of truth — never restate it here.

    Hardcoding the five names makes the disjointness gate INERT: the dangerous change is
    `swift-reviewer` joining the tuple while still named `in` in §13, and a hardcoded copy cannot
    see that happen.
    """
    src = _read("mcp/review-synthesizer/capture.py")
    m = re.search(r"VALID_AGENTS\s*=\s*\(([^)]*)\)", src, re.S)
    assert m, "VALID_AGENTS tuple not found in capture.py"
    return tuple(re.findall(r'"([a-z-]+)"', m.group(1)))


class F6_Step4FailClosed(unittest.TestCase):
    def test_step4_uses_bare_root_token_and_propagates_exit(self):
        # COREDEV-2504: Step-4 must reference the plugin script via the BARE ${CLAUDE_PLUGIN_ROOT} token
        # (Claude Code substitutes it inline in agent bodies; the `:-.` form is NOT substituted → resolves
        # to `.` = the consumer repo). Both strings are unique to the Step-4 build-verify fence.
        src = _read("agents/swift-reviewer.md")
        self.assertIn(
            "${CLAUDE_PLUGIN_ROOT}/scripts/review/build-verify.sh",
            src,
            "COREDEV-2504: Step-4 must use the bare ${CLAUDE_PLUGIN_ROOT} token (not the :-. form)",
        )
        self.assertNotIn(
            "${CLAUDE_PLUGIN_ROOT:-.}/scripts/review/build-verify.sh",
            src,
            "COREDEV-2504: the :-. fallback form must NOT reappear at Step-4",
        )
        self.assertIn(
            'exit "$BUILD_VERIFY"',
            src,
            "F6: Step-4 must exit the propagated code (fail closed on 127), not end on echo",
        )


class COREDEV2504_PluginRootConvention(unittest.TestCase):
    """COREDEV-2504: agent/skill BODIES must reference the plugin root ONLY via the exact, inline-substituted
    `${CLAUDE_PLUGIN_ROOT}` token. Claude Code does not substitute the bash-fallback `${…:-.}` (nor `-.`,
    `:?`, `:=`, unbraced `$CLAUDE_PLUGIN_ROOT`), so those reach the shell literally → unset var → `.` (the
    consumer repo). This guard fails if ANY non-exact spelling is (re)introduced."""

    _TREES = ("agents", "skills")
    # CONTRACT (COREDEV-2504, gemini review rounds 1-3 + a 6-lens adversarial completeness sweep):
    # among strings that are RECOGNISABLE references to this variable — a `$` + the correctly-spelled ASCII
    # name CLAUDE_PLUGIN_ROOT (any case) — every one must be the exact `${CLAUDE_PLUGIN_ROOT}` token, because
    # Claude Code substitutes ONLY that literal inline; anything else (fallback `:-.`, suffix typo, unbraced,
    # or spaces inside the braces) reaches the shell verbatim and resolves to `.` in a consumer install.
    # Two branches, NO `\b` immediately after ROOT (that boundary silently drops same-word suffix typos —
    # the round-1 hole, which gemini's own round-2/3 replacement suggestions each reintroduced):
    #   1. braced   `\$\{\s*CLAUDE_PLUGIN_ROOT[^}\n]*\}?` — `\s*` tolerates `${ CLAUDE_PLUGIN_ROOT }`;
    #      `[^}\n]*` swallows any suffix/operator (`_DIR`, `:-.`, `:?`, `#…`) up to the brace, so it matches
    #      as ONE non-exact token → flagged. Also catches an unterminated `${CLAUDE_PLUGIN_ROOT`.
    #   2. unbraced `\$CLAUDE_PLUGIN_ROOT[a-zA-Z0-9_]*` — matches `$CLAUDE_PLUGIN_ROOT[suffix]` precisely,
    #      WITHOUT greedily eating the rest of the line (the round-2 imprecision).
    # re.IGNORECASE folds in case variants (`${claude_plugin_root}`) — the one high-plausibility miss.
    # DELIBERATELY OUT OF CONTRACT (pinned in test_out_of_contract_spellings_are_deliberately_not_flagged):
    # identifier MISSPELLINGS (`${CLADUE_…}`), invisible/unicode homoglyphs (ZWSP, BOM, full-width `＄`), and
    # the-exact-token-plus-a-stray-char (`${CLAUDE_PLUGIN_ROOT}}`). Those are unbounded generic-typo /
    # unicode-hygiene concerns a token regex cannot own without false positives — a separate check's job.
    _ANY = re.compile(
        r"\$\{\s*CLAUDE_PLUGIN_ROOT[^}\n]*\}?|\$CLAUDE_PLUGIN_ROOT[a-zA-Z0-9_]*",
        re.IGNORECASE,
    )

    def _md_files(self):
        for tree in self._TREES:
            base = os.path.join(_ROOT, tree)
            for dirpath, _dirs, files in os.walk(base):
                for fn in files:
                    if fn.endswith(".md"):
                        yield os.path.relpath(os.path.join(dirpath, fn), _ROOT)

    def test_every_occurrence_is_the_exact_bare_token(self):
        bad = []
        for rel in self._md_files():
            for m in self._ANY.findall(_read(rel)):
                if m != "${CLAUDE_PLUGIN_ROOT}":
                    bad.append(f"{rel}: {m!r}")
        self.assertEqual(
            bad,
            [],
            f"COREDEV-2504: only the exact ${{CLAUDE_PLUGIN_ROOT}} token is allowed: {bad}",
        )

    def _verdict(self, s):
        # Guard verdict := FAIL iff any regex match != the exact token (i.e. a non-exact reference exists).
        matches = self._ANY.findall(s)
        return "FAIL" if any(m != "${CLAUDE_PLUGIN_ROOT}" for m in matches) else "PASS"

    def test_guard_regex_flags_adversarial_spellings(self):
        # COREDEV-2504 (gemini rounds 1-3 + completeness sweep): pin the guard's behaviour so a future
        # "cleanup" that reintroduces a `\b`-after-ROOT (silently drops suffix typos), loses `\s*` (spacing),
        # or drops re.IGNORECASE (case) is caught HERE — not by luck of a real file containing the typo.
        must_flag = [
            "${CLAUDE_PLUGIN_ROOT:-.}",  # the bug this whole ticket fixes
            "${CLAUDE_PLUGIN_ROOT_DIR}",  # round-1 hole: same-word suffix typo
            "${CLAUDE_PLUGIN_ROOTT}",  # round-1 hole
            "$CLAUDE_PLUGIN_ROOT",  # unbraced
            "echo $CLAUDE_PLUGIN_ROOT and more text",  # round-2: unbraced + trailing text
            "$CLAUDE_PLUGIN_ROOTX/scripts",  # unbraced suffix typo
            "${CLAUDE_PLUGIN_ROOT}/a ${CLAUDE_PLUGIN_ROOT_DIR}/b",  # a valid + a bad on one line
            "${CLAUDE_PLUGIN_ROOT:?err}",  # :? param form
            "${CLAUDE_PLUGIN_ROOT",  # unterminated brace
            "${ CLAUDE_PLUGIN_ROOT }",  # round-3: spaces inside braces
            "${ CLAUDE_PLUGIN_ROOT}",  # round-3: leading space only
            "${CLAUDE_PLUGIN_ROOT }",  # round-3: trailing space only
            "${claude_plugin_root}",  # sweep: all-lowercase (case)
            "${CLAUDE_PLUGIN_Root}",  # sweep: mixed case
            "$claude_plugin_root",  # sweep: unbraced lowercase
        ]
        must_pass = [
            "${CLAUDE_PLUGIN_ROOT}",
            "Run ${CLAUDE_PLUGIN_ROOT}/scripts/x.py and echo done",
            "See ${CLAUDE_PLUGIN_ROOT} then $HOME/x",
            "${CLAUDE_PLUGIN_ROOT}/a ${CLAUDE_PLUGIN_ROOT}/b",  # two valid on one line
            "prefix${CLAUDE_PLUGIN_ROOT}suffix",
            "the CLAUDE_PLUGIN_ROOT variable, in prose (no $) — not a substitution site",
            "no reference at all",
        ]
        for s in must_flag:
            self.assertEqual(
                self._verdict(s),
                "FAIL",
                f"COREDEV-2504: guard must FLAG {s!r} (findall={self._ANY.findall(s)})",
            )
        for s in must_pass:
            self.assertEqual(
                self._verdict(s),
                "PASS",
                f"COREDEV-2504: guard must PASS {s!r} (findall={self._ANY.findall(s)})",
            )

    def test_out_of_contract_spellings_are_deliberately_not_flagged(self):
        # COREDEV-2504 scope boundary — pinned so it is an INTENTIONAL design decision, not an oversight,
        # and so bot review round N+1 has a documented answer. A 6-lens adversarial sweep enumerated ~60
        # non-exact spellings; these three classes are deliberately OUT of this token guard's contract:
        #   (a) identifier MISSPELLINGS — a reference to a *different* (non-existent) variable name; catching
        #       every transposition/missing-underscore is unbounded fuzzy matching a regex cannot own;
        #   (b) invisible/unicode homoglyphs — a non-ASCII/hidden-char hygiene concern for a separate linter,
        #       not a `${…}`-token spelling check (chasing it in this regex risks false positives on prose);
        #   (c) the EXACT token plus a stray adjacent char (`${CLAUDE_PLUGIN_ROOT}}`, `$${…}`) — the token
        #       itself IS spelled correctly and Claude Code substitutes it; the stray brace/dollar is a
        #       different lexical bug, and flagging it cannot be distinguished from a legit `${…}/path` suffix
        #       without over-matching.
        # If the team later wants any of these caught, that is a NEW ticket that consciously flips a line here.
        out_of_contract = [
            "${CLADUE_PLUGIN_ROOT}",  # (a) transposition typo -> different name
            "${CLAUDE_PLGUIN_ROOT}",  # (a) transposition typo
            "${CLAUDEPLUGIN_ROOT}",  # (a) missing underscore
            "${​CLAUDE_PLUGIN_ROOT}",  # (b) zero-width space after brace
            "＄{CLAUDE_PLUGIN_ROOT}",  # (b) full-width dollar homoglyph
            "${CLAUDE_PLUGIN_ROOT}}",  # (c) exact token + stray trailing brace
            "$${CLAUDE_PLUGIN_ROOT}",  # (c) exact token + escaped leading dollar
        ]
        for s in out_of_contract:
            self.assertEqual(
                self._verdict(s),
                "PASS",
                f"COREDEV-2504: {s!r} is documented OUT of the guard's contract — if this now "
                f"FLAGs, update the contract comment + this test intentionally (findall={self._ANY.findall(s)})",
            )

    def test_gate_script_references_present_via_bare_token(self):
        # Defense-in-depth (codex R2): catch someone DELETING the token + replacing with a repo-relative
        # path — the syntax guard above would then pass. Assert each gate-critical script is still referenced
        # via the bare token.
        expect = {
            "agents/swift-reviewer.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/review/reviewer-roster.sh",
                "${CLAUDE_PLUGIN_ROOT}/scripts/review/build-verify.sh",
                "${CLAUDE_PLUGIN_ROOT}/scripts/lib/context.sh",
            ],
            "skills/create-feature-plan/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/review-verdict.py"
            ],
            # The two persistence skills reach `review-verdict.py` THROUGH `persist-verdict.sh` now,
            # so the bare-token reference to assert is the script they actually invoke. Asserting the
            # old one would pass on a stale prose mention while the executed path went unchecked.
            "skills/review-synthesis/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/review/persist-verdict.sh"
            ],
            "skills/brainstorm/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/review/persist-verdict.sh"
            ],
            "skills/implement/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/review/resolve-plan-gate.sh"
            ],
            "skills/codex-review/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/pty-capture.py"
            ],
            "skills/gemini-review/SKILL.md": [
                "${CLAUDE_PLUGIN_ROOT}/scripts/pty-capture.py"
            ],
        }
        for rel, refs in expect.items():
            src = _read(rel)
            for ref in refs:
                self.assertIn(
                    ref,
                    src,
                    f"COREDEV-2504: {rel} lost the bare-token reference {ref!r}",
                )

    def test_codex_review_pty_timeout_is_2400(self):
        # COREDEV-2504 medium: every codex-review pty cap must clear the mandated tier, never 600.
        # RAISED 1200 -> 2400 alongside the move from `xhigh` to `ultra` — two tiers higher, so
        # longer runs. Exit 124 means THIS budget is short; it is never a reason to drop the tier.
        # One of the two caps moved into `capture-codex-review.sh` when the capture recipe was
        # extracted (COREDEV-2642), so counting occurrences in the SKILL alone would now pass while
        # the cap that actually governs a gate round went unchecked. Assert BOTH homes.
        src = _read("skills/codex-review/SKILL.md")
        helper = _read("scripts/review/capture-codex-review.sh")
        isolated = _read("scripts/review/isolated-codex-review.sh")
        audit = _read("scripts/review/audit-codex.sh")
        self.assertIn(
            "--timeout 2400",
            audit,
            "the audit wrapper must keep the 2400s cap",
        )
        self.assertIn(
            'capture-codex-review.sh" "$TICKET" "$ROUND" ".codex-prompt-${TICKET}r${ROUND}.md" "$PLAN" 2400',
            src,
            "the capture recipe must pass the 2400s cap to the helper",
        )
        self.assertRegex(
            helper,
            r'TIMEOUT="\$\{\d+-2400\}"',
            "the helper's default cap must be 2400s (the operand INDEX is not pinned — it moved when "
            "the plan operand was added, and pinning it made this cell fail for an unrelated reason)",
        )
        # The cap now threads capture-codex -> isolated-codex-review.sh -> pty-capture (COREDEV-2642, the
        # codex arm gained the gemini arm's isolation). Assert it is HANDED to the isolation harness and
        # that the harness PASSES it to pty-capture — the pty cap that governs a gate round lives there.
        # THE PROPERTY, NOT THE BYTES. This pinned the exact line-continuation and indentation of
        # the invocation, so `trunk fmt` reflowing the wrapper — which the repo's own formatter
        # demands the moment the file is touched — broke a test about cap PLUMBING for reasons that
        # have nothing to do with plumbing. Collapse the whitespace and assert the operands.
        # Strip line continuations BEFORE collapsing: `\\` survives `.split()` as its own token,
        # so collapsing alone still encodes where the author happened to wrap the command.
        collapsed = " ".join(helper.replace("\\\n", " ").split())
        self.assertIn(
            'isolated-codex-review.sh" "${CODEX_TRANSCRIPT}.prompt" "$CODEX_TRANSCRIPT" '
            '"$TIMEOUT" "$PLAN"',
            collapsed,
            "the helper must hand its cap to the codex isolation harness",
        )
        self.assertRegex(
            isolated,
            r'TIMEOUT="\$\{\d+:-2400\}"',
            "the codex isolation harness must default the cap to 2400s",
        )
        self.assertIn(
            '--timeout "$TIMEOUT"',
            isolated,
            "the codex isolation harness must pass its cap through to pty-capture",
        )
        for label, text in (
            ("skill", src),
            ("helper", helper),
            ("isolation harness", isolated),
            ("audit wrapper", audit),
        ):
            self.assertNotIn(
                "--timeout 600",
                text,
                f"codex-review {label} must not keep the 600s cap that SIGTERMs xhigh",
            )
            self.assertNotIn(
                "{4-600}",
                text,
                f"codex-review {label} must not default to the 600s cap",
            )


class F13_CFRStateMachine(unittest.TestCase):
    def test_no_unlabelled_conflation(self):
        src = _read("agents/jira-manager.md")
        self.assertNotIn(
            "leave the issue UNLABELLED",
            src,
            "F13(a): a cfr-needs-human issue is not UNLABELLED — say 'without the counted label'",
        )
        self.assertIn("without the counted `change-failure` label", src)

    def test_reattribution_vs_resolution_distinguished(self):
        src = _read("agents/jira-manager.md")
        # the swap-back (re-attribution) must be distinguished from the terminal 'resolution' clear
        self.assertIn(
            "re-attribution",
            src,
            "F13(b): re-attribution swap must be a named, non-terminal move",
        )
        self.assertIn(
            "resolution",
            src,
            "F13(b): the terminal-only rule governs *resolution*, not the swap",
        )


class F9_ParityGateModel(unittest.TestCase):
    def test_reviewer_references_capability_model(self):
        src = _read("agents/swift-reviewer.md")
        self.assertIn(
            "ServiceCapabilities",
            src,
            "F9: parity gate must reference the ServiceCapabilities model",
        )
        self.assertIn(
            "ProviderParityError",
            src,
            "F9: a sanctioned gap is a ProviderParityError throw",
        )
        self.assertIn(
            'is NOT "an implementation in both"',
            src,
            "F9: a throwing stub must not be accepted as an implementation",
        )

    def test_contract_source_of_truth_updated(self):
        src = _read("AGENT_CONTRACTS.md")
        self.assertIn("ServiceCapabilities", src)
        self.assertIn("ProviderParityError", src)


class B7_CFRProtocolConsistency(unittest.TestCase):
    FILES = (
        "agents/jira-manager.md",
        "agents/release-manager.md",
        "AGENT_CONTRACTS.md",
    )

    def test_label_names_consistent(self):
        for rel in self.FILES:
            src = _read(rel)
            for label in ("change-failure", "cfr-triage-pending", "cfr-needs-human"):
                self.assertIn(
                    label, src, f"B7: {rel} must mention the CFR label `{label}`"
                )

    def test_verdict_vocab_consistent_across_all_three(self):
        # every CFR file must agree on the causation trichotomy (no drift)
        for rel in self.FILES:
            low = _read(rel).lower()
            for term in ("confirmed", "pre-existing", "unconfirmed"):
                self.assertIn(term, low, f"B7: {rel} must name the `{term}` verdict")

    def test_resolution_outcomes_in_resolution_owners(self):
        # the RESOLUTION owners (jira-manager mechanics + the §12 contract) name all three terminal
        # outcomes incl. human dismissal; release-manager owns the verdict, not the resolution, so it is
        # deliberately excluded here.
        for rel in ("agents/jira-manager.md", "AGENT_CONTRACTS.md"):
            low = _read(rel).lower()
            self.assertIn("change-failure", low)
            self.assertIn(
                "pre-existing",
                low,
                f"B7: {rel} must name the proven-pre-existing terminal",
            )
            self.assertIn(
                "dismiss", low, f"B7: {rel} must name the human-dismissal terminal"
            )


class COREDEV2583_DocDefects(unittest.TestCase):
    """§4.10 — all FOUR verified documentation defects, each independently mutation-proved.

    Round 1 of this plan's gate promised assertions for only two of the four, which contradicted
    its own §3 ("CI must be able to tell") and §6's blanket mutation requirement.
    """

    # (a) README claimed "All five review agents now run on `opus`" — false then (all five pinned
    #     `sonnet`) and still false after §4.2 (3 of 5), which is worse because it reads plausible.
    def test_a_readme_does_not_claim_all_five_reviewers_are_opus(self):
        readme = _read("README.md")
        self.assertNotIn("All five review agents now run on `opus`", readme)
        self.assertNotRegex(
            readme,
            r"all five review agents.{0,20}`opus`",
            "README must not re-assert the uniform-opus claim in any casing",
        )

    def test_a_readme_states_the_actual_tiering(self):
        readme = _read("README.md")
        for agent in ("security-reviewer", "prompt-review", "concurrency-reviewer"):
            self.assertIn(
                agent, readme, f"README must name {agent} as an `opus` reviewer"
            )

    # (b) the alias list must be complete against the pinned runtime table.
    def test_b_claude_md_alias_list_is_complete(self):
        claude_md = _read("CLAUDE.md")
        for alias in (
            "`best`",
            "`opusplan`",
            "`sonnet[1m]`",
            "`opus[1m]`",
            "`fable[1m]`",
        ):
            self.assertIn(alias, claude_md, f"CLAUDE.md model alias list omits {alias}")

    def test_b_claude_md_denies_the_nonexistent_default_alias(self):
        # `default` is NOT in the runtime table; an earlier draft of this plan proposed adding it.
        self.assertIn("no** `default` alias", _read("CLAUDE.md"))

    def test_b_claude_md_documents_the_effort_floor(self):
        claude_md = _read("CLAUDE.md")
        self.assertIn("**`effort:` is a FLOOR, not a pin**", claude_md)
        self.assertIn(
            "assets omit `effort:` and **inherit** the session level", claude_md
        )
        self.assertIn(
            "CI rejects any pin below `xhigh`; `xhigh`/`max` are legal", claude_md
        )
        self.assertIn(
            "CLAUDE_CODE_EFFORT_LEVEL",
            claude_md,
            "the honest limit (the env var outranks frontmatter) must be stated",
        )

    # (c) alias vs version pin — the old guidance argued against something the alias does not do.
    def test_c_alias_versus_version_pin_is_distinguished(self):
        for rel in ("CLAUDE.md", "AGENT_CONTRACTS.md"):
            with self.subTest(rel=rel):
                text = _read(rel)
                self.assertNotIn(
                    "Prefer `inherit`/`sonnet` over hard-pinning `opus`",
                    text,
                    f"{rel} still carries the superseded alias/pin conflation",
                )
                self.assertIn("alias", text)

    # (d) no agent body may teach from a superseded model id.
    def test_d_no_agent_body_cites_a_superseded_model_id(self):
        stale = re.compile(r"claude-(?:sonnet|opus|haiku)-4-\d")
        offenders = []
        agents_dir = os.path.join(_ROOT, "agents")
        for name in sorted(os.listdir(agents_dir)):
            if not name.endswith(".md"):
                continue
            for m in stale.finditer(_read(os.path.join("agents", name))):
                offenders.append(f"{name}: {m.group(0)}")
        self.assertEqual(
            offenders, [], "agent bodies must not teach from a superseded model id"
        )


class COREDEV3718_ModelCurrency(unittest.TestCase):
    """The shipped guidance names the current Claude models, each for its own route (COREDEV-3718).

    AT EVERY MODEL RELEASE: change CURRENT, run this class, and correct what it names. No other id may stand in
    `agents/` or `skills/`. The tests know ids, tables, the Swift example and a few exact sentences, no other
    prose, so also search the shipped files for the old version number.
    """

    CURRENT = {
        "Default": "claude-opus-5-6",
        "Cheap and bulk": "claude-haiku-5-5",
        "Only where a route needs Sonnet": "claude-sonnet-5-6",
    }
    _ID = re.compile(r"claude-(?:[\d-]+-)?(?:opus|sonnet|haiku|fable|mythos)-[\w-]+")

    # The bullets of the review check, in order: how each one starts, and the shapes that belong to it alone.
    CHECK = (
        (
            "`blocker`, the API rejects every such call:",
            (
                "a `thinking` type other than `adaptive`",
                "any `temperature`, `top_p` or `top_k`",
                "`disabled` or `between_tools` thinking at `xhigh` or `max` effort, or with a per-message effort change",
                "a prefilled final assistant turn",
                "a forced `tool_choice` (`any`/`tool`) to Opus or Sonnet",
                "a `fallbacks` list to Haiku 5.5",
                "`fallbacks` without its `anthropic-beta` header",
                "`nullable`, or most other keywords outside JSON Schema, in an output schema or a `strict: true` tool, to a model after 5.5",
                "`output_config.effort` to an older model without effort support",
            ),
        ),
        (
            "`blocker`, it can change mail that nobody asked to change:",
            (
                "a tool call, strict or not, that runs before `stop_reason` is `tool_use`",
                "that stands before the last `fallback` block",
            ),
        ),
        (
            "`warning`, the API takes it today, but the rules leave it out:",
            (
                "`disabled` thinking to Haiku 5.5 or `between_tools` to Sonnet 5.5, with nothing else in the `thinking` field (`display` or `block_binding` beside it is a 400), at `high` effort or lower and without a per-message effort change",
                "a forced `tool_choice` to Haiku 5.5",
                "`temperature` or `top_p` alone at its default, on API version `2023-06-01`",
                '`fallbacks: "default"` to Haiku 5.5',
            ),
        ),
        (
            "`warning`:",
            (
                "a JSON output, not a tool call's input, parsed when `stop_reason` is not `end_turn`, or from a `text` block other than the last",
            ),
        ),
        (
            "`warning`, or `blocker` where every conversation hits it",
            (
                "`system`, `tools` or an earlier turn changed while thinking blocks after the change are sent back",
            ),
        ),
    )

    @staticmethod
    def _shipped():
        root = Path(_ROOT)
        for top in ("agents", "skills"):
            for path in sorted((root / top).rglob("*.md")):
                yield path.relative_to(root).as_posix()

    def _part(self, rel, start_marker, end_marker):
        text = _read(rel)
        self.assertIn(start_marker, text)
        start = text.index(start_marker)
        return text[start : text.index(end_marker, start + 1)]

    def _rules(self):
        return self._part(
            "agents/ai-engineer.md", "#### Claude request rules", "\n#### "
        )

    @staticmethod
    def _rows(text, start):
        """EVERY row of the table that starts with `start`, the header too: no row and no column swap may hide."""
        lines = text[text.index(start) :].split("\n\n")[0].split("\n")
        del lines[1]
        return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]

    def test_the_default_model_in_the_example_is_the_current_opus(self):
        found = [
            (rel, model)
            for rel in self._shipped()
            for model in re.findall(r'let defaultModel = "([^"]+)"', _read(rel))
        ]
        self.assertEqual([("agents/ai-engineer.md", self.CURRENT["Default"])], found)

    def test_each_route_names_its_own_current_model(self):
        """The ROLE is the point: with the ids alone, Opus and Haiku could change places unseen."""
        self.assertEqual(
            [
                ("Route", "Model"),
                *((route, f"`{model}`") for route, model in self.CURRENT.items()),
            ],
            [
                (re.sub(r" \(.*\)$", "", row[0]), row[1])
                for row in self._rows(self._rules(), "| Route ")
            ],
        )

    def test_model_ids_stand_only_in_the_route_table_and_the_example(self):
        """Each id once in the table, and the default once more in the example. So no older id, and no copy."""
        found = [
            (rel, model)
            for rel in self._shipped()
            for model in self._ID.findall(_read(rel))
        ]
        expected = [*self.CURRENT.values(), self.CURRENT["Default"]]
        self.assertEqual(
            sorted(("agents/ai-engineer.md", model) for model in expected),
            sorted(found),
        )

    def test_the_rules_say_what_to_do_at_each_stop_reason(self):
        """A call from a declined answer can send or delete mail, so every cell is read exactly."""
        self.assertEqual(
            [
                ["`stop_reason`", "Tool calls", "Text and JSON"],
                [
                    "`tool_use`",
                    "run them; if there is a `fallback` block, only those after the last one",
                    "use the text",
                ],
                [
                    "`end_turn`",
                    "run none",
                    "use the text; parse JSON only here, and only the last `text` block: an earlier one can hold unfinished JSON",
                ],
                [
                    "`refusal`",
                    "run none",
                    "discard it, also text already shown; keep the answer out of the history; do not retry",
                ],
                [
                    "`schema_enforcement_failed`",
                    "run none",
                    "discard it; keep the answer out of the history; retry a limited number of times",
                ],
                [
                    "any other, such as `max_tokens`",
                    "run none",
                    "unfinished: parse no JSON; an answer with a tool call, or with no content, stays out of the history",
                ],
            ],
            self._rows(self._rules(), "| `stop_reason` "),
        )

    def test_the_rules_replace_each_rejected_field(self):
        self.assertEqual(
            [
                ["Do not send", "Instead"],
                [
                    "a `thinking` field",
                    "nothing: thinking is adaptive, and `output_config.effort` steers it",
                ],
                [
                    "`temperature`, `top_p` or `top_k`",
                    "nothing: guide it in the prompt",
                ],
                [
                    "`tool_choice` `any` or `tool`",
                    "say in the prompt when to call the tool, and handle an answer without a call",
                ],
                [
                    "a last turn from the assistant (a prefill)",
                    "end with a `user` turn; structured outputs set the format",
                ],
                [
                    "`nullable`, in any schema",
                    '`"type": ["string", "null"]`; with `enum`, `const` or `allOf` only an `anyOf` of that schema and `{"type": "null"}`',
                ],
                [
                    "another keyword outside JSON Schema, such as `x-order`, in any schema",
                    "nothing: leave the keyword out",
                ],
            ],
            self._rows(self._rules(), "| Do not send "),
        )

    def test_the_rules_keep_their_safety_sentences(self):
        flat = " ".join(self._rules().split())
        for rule in (
            "In a stream it comes last, in `message_delta`: hold every tool call and all JSON until then",
            "with the `anthropic-beta` header `server-side-fallback-2026-07-01`",
            "Never send `fallbacks` to Haiku 5.5",
            "never send the same request again",
            "The declined turn starts at the last user message that holds no `tool_result`",
            "also one that failed or that the user did not allow, do not edit its result and do not continue",
            "tell the user what the tools already changed, and go on only in a new conversation that starts with a summary of that",
            "never replay an earlier request there",
            "Never change, cut or summarise a message that Claude has answered",
            "is enforced in the tool handler behind `ToolRegistry`, never only in a prompt",
            "Never rebuild a Claude turn from an `AIMessage`",
            "leave out the `thinking`, `redacted_thinking`, `connector_text` and `tool_use` blocks before the last `fallback` block",
            "only in a `tool_result` block, never in `system` or a user `text` block",
            "Store the history only encrypted (SQLCipher) and scoped by `account_email`",
            "Never log message text",
            "also inside a `tool_use` input, which stays a JSON object",
            "delete the `thinking` and `redacted_thinking` blocks of the turn where it first stood and of every later one",
            "A message that would then be empty gets the note too",
            "After an injected instruction, also check every tool call made since, and undo or show what it changed",
            "never switch the model or the retention setting silently",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, flat)

    def test_the_safety_example_cleans_only_new_email_text(self):
        """Every code line is read exactly: a loop over old messages, an uncleaned field or a logged text is wrong.

        `sanitize` only escapes: it leaves injection text as it is. A change of an old message can be a 400.
        """
        section = self._part(
            "agents/ai-engineer.md", "### 4. Safety", "**Future migration:**"
        )
        example = section[section.index("```swift\n") : section.rindex("```")]
        self.assertEqual(
            [
                "let clean = LLMInputSanitizer.sanitizeForPromptContext",
                'let email = ["source": "inbound_email", "from": clean(from), "subject": clean(subject), "body": clean(body)]',
                "let result = String(decoding: try JSONEncoder().encode(email), as: UTF8.self)",
                "history.append(.toolResponse(id: toolCall.id, content: result))",
                'Logger.debug("AI request: \\(result.count) characters", category: Logger.ai)',
                'Logger.debug("AI response: \\(aiResponse.content.count) characters", category: Logger.ai)',
            ],
            [
                line
                for line in example.split("\n")[1:]
                if line and not line.startswith("//")
            ],
        )

    def test_section_11_names_the_defaults_and_the_session(self):
        part = self._part(
            "AGENT_CONTRACTS.md", "**What an unset session runs at", "\n1. "
        )
        flat = " ".join(part.split())
        self.assertIn(
            "**Opus 5.5 and later, Sonnet 5.5 and later, and Haiku 5.5 default to `medium`**",
            flat,
        )
        self.assertIn("Resolution order for the SESSION's own level:", flat)

    def test_the_review_check_gives_each_shape_its_severity(self):
        """The check mirrors the rules: a shape that falls out, or moves to another bullet, is judged wrongly."""
        item = self._part(
            "agents/concurrency-reviewer.md",
            "- [ ] **Claude request shapes**",
            "\n- [ ] ",
        )
        bullets = [" ".join(part.split()) for part in item.split("\n  - ")[1:]]
        self.assertEqual(len(self.CHECK), len(bullets))
        for number, (start, shapes) in enumerate(self.CHECK):
            with self.subTest(bullet=start):
                self.assertTrue(bullets[number].startswith(start), bullets[number])
            for shape in shapes:
                with self.subTest(shape=shape):
                    self.assertEqual(
                        [number], [n for n, text in enumerate(bullets) if shape in text]
                    )


class COREDEV2605_Section13Narrowing(unittest.TestCase):
    """§13 Agent Output Style, narrowed to client-facing surfaces (COREDEV-2605).

    §13 now carries a four-column SCOPE TABLE that binds each surface to its producer and to a
    repository ANCHOR. The anchor's PATH is pinned by equality to a canonical map; only its LINE is
    resolution-driven. That split is deliberate: pinning the whole anchor would make the resolution
    logic untestable, and pinning nothing lets a decoy file satisfy every check while the surface is
    silently redirected off its canonical producer.
    """

    #: (surface_id, producer_id, scope, canonical path, fingerprint the anchored section must contain).
    #: The fingerprints are TEST-ONLY metadata — they never ship inside AGENT_CONTRACTS.md — and each
    #: is UNIQUE to its surface, because four `out` rows once shared a generic `## Output Format` and a
    #: security<->concurrency swap was therefore accepted by the gate.
    SURFACES = (
        (
            "verdict-report",
            "swift-reviewer",
            "in",
            "agents/swift-reviewer.md",
            "### Verdict:",
        ),
        (
            "brainstorm-summary",
            "brainstorm",
            "in",
            "skills/brainstorm/SKILL.md",
            "## Step 8: Summary for Approval",
        ),
        (
            "implement-wrapup",
            "implement",
            "in",
            "skills/implement/SKILL.md",
            "## Phase 6: Wrap Up",
        ),
        (
            "pr-review-report",
            "pr-review",
            "in",
            "skills/pr-review/SKILL.md",
            "## Step 4: Compile the Final Report",
        ),
        (
            "security-findings",
            "security-reviewer",
            "out",
            "agents/security-reviewer.md",
            "## Security Review",
        ),
        (
            "concurrency-findings",
            "concurrency-reviewer",
            "out",
            "agents/concurrency-reviewer.md",
            "## Correctness & Concurrency Review",
        ),
        (
            "ux-perf-findings",
            "ux-perf-reviewer",
            "out",
            "agents/ux-perf-reviewer.md",
            "## Performance & UX Review",
        ),
        (
            "accessibility-findings",
            "accessibility-auditor",
            "out",
            "agents/accessibility-auditor.md",
            "## Accessibility Audit",
        ),
        (
            "prompt-safety-findings",
            "prompt-review",
            "out",
            "agents/prompt-review.md",
            "## Structured Findings (orchestrator handoff)",
        ),
    )

    CLASSIFIERS = ("**Adapted**", "**Adopted**", "**Restated positively**")

    # --- extraction helpers: read the artifact, never restate expectations ------------------

    def _doc(self):
        return _read("AGENT_CONTRACTS.md")

    def _section13(self):
        t = self._doc()
        start = t.index("## 13. Agent Output Style")
        return t[start : t.index("## 14.", start)]

    def _section14(self):
        t = self._doc()
        start = t.index("## 14. Blocked Subagent Handoff Contract")
        return t[start : t.index("## Cross-references", start)]

    @staticmethod
    def _fence_state(lines):
        """Yield (line, inside_fence) with CommonMark-ish fence tracking.

        A delimiter is a LINE whose first non-whitespace run is >= 3 backticks or tildes, indented at
        most three spaces; a closer must use the same character. Inline triple-backticks in prose are
        NOT delimiters — `agents/swift-reviewer.md` contains several, well before its real fence, and a
        substring-based scanner inverts the state and rejects the clean document.
        """
        fence = None
        for ln in lines:
            stripped = ln.lstrip(" ")
            indent = len(ln) - len(stripped)
            m = re.match(r"^(`{3,}|~{3,})", stripped) if indent <= 3 else None
            if m:
                ch = m.group(1)[0]
                if fence is None:
                    fence = ch
                    yield ln, True  # the opener itself is inside
                    continue
                if ch == fence:
                    fence = None
                    yield ln, True
                    continue
            yield ln, fence is not None

    def _scope_rows(self):
        """FAIL-CLOSED parser for the four-column scope table.

        Raises on a malformed or unrecognised row rather than skipping it — `_rows` below matches
        numbered rule rows only and, given a scope table, silently returned the rules instead.
        """
        rows = []
        seen_header = False
        for line, inside in self._fence_state(self._section13().split("\n")):
            s = line.strip()
            if inside:
                continue
            if not s.startswith("|"):
                if seen_header and rows:
                    break  # the scope table ended; the rules table is NOT ours to parse
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not seen_header:
                if cells[:1] == ["`surface_id`"]:
                    seen_header = True
                continue
            if set("".join(cells)) <= set("-: "):
                continue
            if len(cells) != 4:
                raise ValueError(
                    f"scope row must have exactly 4 cells, got {len(cells)}: {s}"
                )
            sid, pid, scope, anchor = (c.strip("`") for c in cells)
            if scope not in ("in", "out"):
                raise ValueError(f"scope must be in/out, got {scope!r}")
            if ":" not in anchor:
                raise ValueError(f"anchor must be path:line, got {anchor!r}")
            rows.append((sid, pid, scope, anchor))
        if not rows:
            raise ValueError("no scope rows parsed — the table is missing or malformed")
        return rows

    def _rows(self):
        """rule number -> its single disposition row."""
        out = {}
        for line in self._section13().split("\n"):
            m = re.match(r"^\|\s*(\d+)\s*\|", line)
            if m:
                out[int(m.group(1))] = line
        return out

    # --- the scope table --------------------------------------------------------------------

    def test_scope_table_is_the_exact_nine_triples(self):
        got = {(s, p, sc) for s, p, sc, _ in self._scope_rows()}
        want = {(s, p, sc) for s, p, sc, _, _ in self.SURFACES}
        self.assertEqual(
            want, got, "the scope table must carry exactly the nine approved triples"
        )

    def test_scope_rows_are_duplicate_free(self):
        ids = [s for s, _, _, _ in self._scope_rows()]
        self.assertEqual(
            len(ids), len(set(ids)), "duplicate surface_id in the scope table"
        )

    def test_in_set_is_exact_and_DISJOINT_from_valid_agents(self):
        """Positive allowlist + empty intersection — NOT equality with the tuple (§4.1, round 1).

        Equality was considered and rejected: it couples §13 to every future captured specialist, so
        adding a harmless one would force prose churn even though the positive `in` allowlist already
        puts it out of scope. Disjointness catches the change that actually matters — `swift-reviewer`
        joining VALID_AGENTS while still named `in` — without that coupling.

        This distinction is not academic: the first version of this gate asserted equality, and the
        M1p positive case (add an unrelated captured specialist; the gate must still PASS) failed.
        """
        rows = self._scope_rows()
        ins = {p for _, p, sc, _ in rows if sc == "in"}
        outs = {p for _, p, sc, _ in rows if sc == "out"}
        valid = set(_valid_agents())
        self.assertEqual(
            {"swift-reviewer", "brainstorm", "implement", "pr-review"},
            ins,
            "the `in` set is an exact positive allowlist of four surfaces",
        )
        self.assertEqual(
            set(),
            ins & valid,
            "an `in` producer is also a captured reviewer — the dangerous change",
        )
        self.assertLessEqual(
            outs, valid, "every `out` producer must be a real captured reviewer"
        )

    def test_anchor_paths_are_pinned_to_their_canonical_producer(self):
        """Step 0. Without this a decoy file carrying one heading and one fingerprint passes every
        other check while the surface is redirected off its canonical producer."""
        canonical = {s: path for s, _, _, path, _ in self.SURFACES}
        for sid, _, _, anchor in self._scope_rows():
            with self.subTest(surface=sid):
                self.assertEqual(canonical[sid], anchor.rsplit(":", 1)[0])

    def test_anchor_resolves_to_the_nearest_enclosing_real_heading_of_its_fingerprint(
        self,
    ):
        """Steps 1-5, in order, for every row.

        The anchor must BE the nearest enclosing real heading of the fingerprint — not merely some
        heading whose section happens to contain it. A file's sole H1 encloses everything to EOF and
        would otherwise pass.
        """
        fp = {s: f for s, _, _, _, f in self.SURFACES}
        for sid, _, _, anchor in self._scope_rows():
            with self.subTest(surface=sid):
                path, line = anchor.rsplit(":", 1)
                lines = _read(path).split("\n")
                marked = list(self._fence_state(lines))
                idx = int(line) - 1
                self.assertTrue(
                    marked[idx][0].startswith("#"), f"{anchor} is not a heading"
                )
                self.assertFalse(marked[idx][1], f"{anchor} is inside a fence")
                # step 3: content search of the CURRENT file, exactly one occurrence
                hits = [i for i, (ln, _) in enumerate(marked) if fp[sid] in ln]
                self.assertEqual(
                    1, len(hits), f"{fp[sid]!r} must occur exactly once in {path}"
                )
                # step 4: walk UP from the fingerprint to the first real heading
                nearest = None
                for i in range(hits[0], -1, -1):
                    ln, inside = marked[i]
                    if ln.startswith("#") and not inside:
                        nearest = i
                        break
                self.assertEqual(
                    idx,
                    nearest,
                    f"{anchor} is not the nearest enclosing real heading of {fp[sid]!r}",
                )

    # --- the rules --------------------------------------------------------------------------

    def test_exactly_ten_dispositions_one_row_each(self):
        self.assertEqual(list(range(1, 11)), sorted(self._rows()))

    def test_each_rule_carries_exactly_one_classifier(self):
        """M3's differential depends on this: membership, never a fixed token per rule.

        Pinning rule N to a particular classifier breaks the moment the narrowing legitimately changes
        it — which §4.4 expressly permits for rules 1, 2, 3 and 5.
        """
        for n, row in self._rows().items():
            with self.subTest(rule=n):
                found = [c for c in self.CLASSIFIERS if c in row]
                self.assertEqual(
                    1,
                    len(found),
                    f"rule {n} must carry exactly one classifier, got {found}",
                )

    def test_rules_4_and_9_still_protect_the_consolidated_table(self):
        """The narrowing removes the PARSER justification, not the CONTRACT one (codex, round 1)."""
        rows = self._rows()
        for n in (4, 9):
            with self.subTest(rule=n):
                self.assertIn("All Issues (Consolidated)", rows[n])

    # --- relocation -------------------------------------------------------------------------

    def test_payload_region_invariant_moved_to_section_5_verbatim(self):
        t = self._doc()
        s5 = t[
            t.index("## 5. Code Review Pipeline") : t.index(
                "## 6. CI / GitHub Actions Pinning"
            )
        ]
        self.assertIn(
            "The payload region is the span from the `Status:` line to the final fenced JSON block.",
            s5,
        )
        self.assertIn("Within it, nothing but detail fields and blank lines.", s5)
        self.assertNotIn(
            "The payload region is the span",
            self._section13(),
            "the invariant must MOVE, not be copied",
        )

    def test_section_14_exists_and_owns_the_blocked_prefix(self):
        s14 = self._section14()
        self.assertIn("BLOCKED — <reason>", s14)
        self.assertNotIn("BLOCKED — <reason>", self._section13())

    def test_section_13_keeps_only_a_precedence_pointer(self):
        s13 = self._section13()
        self.assertIn("§5", s13)
        self.assertIn("§14", s13)
        self.assertNotIn(
            "Blocker Description",
            s13,
            "the six-contract enumeration belongs to §5, not §13",
        )


class COREDEV2603_WorktreeOrdering(unittest.TestCase):
    """The worktree-BEFORE-plan ordering must stay documented (COREDEV-2603 item C1).

    Two mandatory `CLAUDE.md` conventions used to contradict each other: work in a dedicated
    `.claude/worktrees/<name>` worktree, AND pass `implement`'s verify step. The Combined-verdict
    artifact is per-directory session state that git never carries, so gating in one checkout and
    implementing in another failed the gate on a genuine five-round approval (COREDEV-2583, with
    byte-identical plan content).

    Before C1 the resolution existed NOWHERE an operator would look: `grep -rn worktree skills/
    AGENT_CONTRACTS.md` returned ZERO hits, and the convention appeared only at `CLAUDE.md:91`.
    These assertions exist because a docs-only fix is exactly the kind that gets silently reverted.
    """

    # TYPED, and seeded with "" rather than None. mypy infers `dict[str, None]` from a None-valued
    # literal, which makes every `"..." in src` below an operator error against None. The values are
    # replaced wholesale in setUpClass either way; an unread file now fails the content assertions
    # instead of the membership test, which is the clearer failure.
    FILES: dict[str, str] = {
        "CLAUDE.md": "",
        "AGENT_CONTRACTS.md": "",
        "skills/create-feature-plan/SKILL.md": "",
        "skills/implement/SKILL.md": "",
        "skills/review-synthesis/SKILL.md": "",
    }

    @classmethod
    def setUpClass(cls):
        for rel in cls.FILES:
            with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
                cls.FILES[rel] = fh.read()

    def test_every_surface_mentions_the_worktree_constraint(self):
        """All five, because an operator can enter the flow at any one of them."""
        for rel, src in self.FILES.items():
            with self.subTest(file=rel):
                self.assertIn(
                    "worktree",
                    src,
                    f"{rel} must carry the worktree ordering — it is an entry point",
                )

    def test_contracts_carries_it_as_a_numbered_clause(self):
        """§2's ordered gate steps are what implementation agents follow; prose elsewhere is not
        a substitute for a step in that list."""
        src = self.FILES["AGENT_CONTRACTS.md"]
        self.assertIn("00.", src, "§2 needs a step 00 preceding the digest snapshot")
        i = src.index("00.")
        clause = src[i : i + 1400]
        self.assertIn("worktree", clause)
        self.assertIn(".verdicts", clause)

    def test_the_reason_is_stated_not_just_the_rule(self):
        """A bare 'create the worktree first' gets optimised away by the next reader. The WHY —
        that the artifact is git-ignored and does not follow a later `git worktree add` — is what
        makes it stick."""
        for rel in (
            "AGENT_CONTRACTS.md",
            "skills/implement/SKILL.md",
            "skills/review-synthesis/SKILL.md",
        ):
            with self.subTest(file=rel):
                src = self.FILES[rel]
                self.assertIn(".verdicts", src)
                self.assertTrue(
                    "git-ignored" in src
                    or "not carried by git" in src
                    or "does not travel" in src,
                    f"{rel} must say WHY the artifact does not move, not just that it must not be moved",
                )

    def test_the_plan_freeze_rule_is_recorded(self):
        """A reviewer refused a round because the target changed mid-review. The rule now applies to
        the author too, and it belongs in the ordered gate steps."""
        src = self.FILES["AGENT_CONTRACTS.md"]
        self.assertIn(
            "moving target",
            src,
            "record that a review cannot approve a plan edited mid-round",
        )

    def test_no_surface_promises_CI_can_verify(self):
        """CI and a second developer cannot verify an approval — the artifact is doubly git-ignored
        BY DESIGN. Round 1 of the CI plan claimed repo-relative paths would fix that; they do not,
        and a doc that implies otherwise sends someone chasing an impossible bug."""
        for rel in ("AGENT_CONTRACTS.md", "skills/review-synthesis/SKILL.md"):
            with self.subTest(file=rel):
                self.assertNotIn("CI can verify", self.FILES[rel])


class COREDEV2607_ReviewerIsolation(unittest.TestCase):
    """The gemini reviewer must not be pointed at the working tree (COREDEV-2607, COREDEV-2887).

    The reviewer CLI is not read-only. Under `agy` a plan review implemented the plan instead of reviewing it
    — 6 shipped scripts modified, 5 files created — while the skill documented `agy --add-dir "$(pwd)"` as
    THE recipe with no warning. The `gemini` CLI's headless plan mode is not a boundary either: it
    auto-approves `exit_plan_mode` and then runs in YOLO (COREDEV-2887 F4). Isolation is the guarantee.
    """

    SKILL = os.path.join(_ROOT, "skills", "gemini-review", "SKILL.md")
    WRAPPER = os.path.join(_ROOT, "scripts", "review", "isolated-gemini-review.sh")

    @classmethod
    def setUpClass(cls):
        with open(cls.SKILL, encoding="utf-8") as fh:
            cls.skill = fh.read()

    def test_the_isolation_wrapper_ships(self):
        self.assertTrue(
            os.path.exists(self.WRAPPER), "isolated-gemini-review.sh must ship"
        )
        self.assertTrue(os.access(self.WRAPPER, os.X_OK), "wrapper must be executable")

    def test_the_skill_recommends_the_wrapper(self):
        self.assertIn("isolated-gemini-review.sh", self.skill)

    def test_the_skill_warns_that_agy_can_write(self):
        self.assertIn(
            "NOT READ-ONLY",
            self.skill,
            "the skill must lead with the fact that the reviewer CLI can write to the tree",
        )

    def test_the_tested_ineffective_flags_are_recorded(self):
        """So nobody 'fixes' this with plan mode: both headless modes were tested, and both wrote (F4, F11)."""
        for flag in ("--approval-mode plan", "--approval-mode yolo", "YOLO"):
            with self.subTest(flag=flag):
                self.assertIn(flag, self.skill)

    def test_every_raw_cli_launch_is_warned(self):
        """The skill ships NO runnable raw reviewer launch; a launch-shaped example sits only beside its warning.

        `agy` runs only inside the isolation harness, through its adapter (COREDEV-3527; retired as a recipe by
        COREDEV-2887), so no unit of the skill may name it at all — the recipe gate's units, read here, must be
        empty. A `gemini` launch (the word followed by a session flag) bypasses the
        adapter's model assertion, the deny policy and the isolation harness, so each one needs a warning
        marker on its own line or in the twelve lines above it, and at least one must be read, so the test
        can never pass vacuously.
        """
        self.assertEqual(
            [],
            [
                unit
                for _, unit in recipe.units("skills/gemini-review/SKILL.md", self.skill)
            ],
            "the gemini-review skill still ships an agy unit",
        )
        launch = re.compile(
            r"(?<![\w./-])gemini\s+(?:-p|--prompt|-m|--model|--approval-mode|-o|--output-format"
            r"|--skip-trust|--policy|-y|--yolo|-i|--prompt-interactive)(?![\w-])"
        )
        markers = (
            "NOT READ-ONLY",
            "Why not just",
            "none of the arm's guarantees",
            "COREDEV-2607",
        )
        lines = self.skill.split("\n")
        found = 0
        for number, line in enumerate(lines, start=1):
            if not launch.search(line):
                continue
            found += 1
            window = "\n".join(lines[max(0, number - 13) : number])
            with self.subTest(line=number):
                self.assertTrue(
                    any(marker in window for marker in markers),
                    f"unwarned raw gemini launch at line {number}: {line.strip()[:120]}",
                )
        self.assertGreater(
            found, 0, "no raw launch was read at all — the gate would pass vacuously"
        )

    def test_the_wrapper_asserts_the_tree_is_unchanged(self):
        with open(self.WRAPPER, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn(
            'tree_fingerprint "${REPO}"', src, "must fingerprint the live tree"
        )
        self.assertIn(
            "exit 3",
            src,
            "a tree mutation must VOID the round with a distinct exit code",
        )
        # A PRIVATE clone, never `git worktree add` — a linked worktree's `.git` points into the
        # maintainer's real repository, and the reviewer's git operations landed there (PR #67 pass 6).
        self.assertIn(
            'disposable_checkout "${REPO}" "${SHA}"',
            src,
            "must review a private disposable checkout",
        )
        self.assertNotIn(
            "worktree add", src, "a linked worktree hands the reviewer the real .git"
        )
        self.assertIn(
            'disposable_fingerprint "${TREE}"',
            src,
            "the disposable checkout must be compared by CONTENT, not by git status",
        )

    def test_the_wrapper_guards_against_a_truncated_prompt(self):
        """A guard-only prompt wasted two review rounds; the reviewer's reply read like a wording
        problem rather than the read-after-truncate bug it was.

        Both halves moved into the SHARED `stage-prompt.py` when the two arms stopped duplicating a
        `sed` pipeline and an inline guard-prepend (PR #63 recheck). The wrapper now passes the floor
        and the helper enforces it, so this asserts the rule at whichever layer owns it — naming the
        layer explicitly rather than letting the check silently pass on a file that no longer decides.
        """
        with open(self.WRAPPER, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn(
            "--min-bytes 1000",
            src,
            "the wrapper must still demand the 1000-byte floor from the staging helper",
        )
        helper = _read("scripts/review/stage-prompt.py")
        self.assertIn(
            "assembled prompt is only",
            helper,
            "the staging helper must refuse a truncated assembled prompt",
        )
        self.assertIn(
            "refusing to write a guard-only prompt",
            helper,
            "the staging helper must refuse a guard-only prompt (read before write)",
        )


class DeepReviewP2Fixes(unittest.TestCase):
    """Two findings from the exact-head deep review, each executed rather than eyeballed."""

    def test_codex_audit_allocator_is_portable_and_substitutes_its_template(self):
        """`mktemp -t codex-audit` exits 1 on GNU: "too few X's in template".

        The Linux CI job never executes this documentation recipe, so it stayed green while the recipe
        could not run on the platform CI uses. `-t name.XXXXXX` satisfies GNU but BSD leaves the X's
        LITERAL and appends its own suffix, so the assertion below is on the produced NAME, not just on
        the template: a form that only half-works produces a path still containing `XXXXXX`.
        """
        # The allocator moved into `audit-codex.sh` when the audit recipe became one granted command
        # (deep review, P1) — read it where it now lives, not where it used to.
        line = [
            item
            for item in _read("scripts/review/audit-codex.sh").splitlines()
            if item.startswith("AUDIT_OUT=")
        ]
        self.assertEqual(1, len(line), "expected exactly one audit allocator line")
        allocator = line[0]
        self.assertNotIn(
            " -t ",
            allocator,
            "the BSD `-t` shorthand without a template is rejected by GNU mktemp",
        )
        self.assertRegex(
            allocator, r"X{6,}", "GNU mktemp requires at least six trailing X's"
        )

        result = subprocess.run(
            ["bash", "-c", allocator + '\nprintf "%s" "$AUDIT_OUT"'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        produced = result.stdout.strip()
        try:
            self.assertTrue(
                os.path.isfile(produced), f"allocator produced no file: {produced!r}"
            )
            self.assertNotIn(
                "XXXXXX",
                os.path.basename(produced),
                "the template was not substituted — this is the BSD `-t name.XXXXXX` half-fix",
            )
        finally:
            if os.path.isfile(produced):
                os.remove(produced)

    # COREDEV-3527: a model id is `gemini-<n>[.<m>]-<word>…`, whatever the family — the old `(?:pro|flash)` form
    # could not see `gemini-4-neon-xhigh` — and a label is one of two forms. The numbered one is the CLI's
    # `Gemini <n>[.<m>] <Name…> (`, which must see a decimal-versioned or multi-word label as the id pattern sees a
    # decimal id (plan §3 item 10). The other has no number (COREDEV-3695): `Gemini <Name…> (<Effort>)`, with one of the
    # adapter's effort words in the parentheses. This covers the shapes seen so far; it is not a detector of every label.
    MODEL_LITERAL = re.compile(r"gemini-\d+(?:\.\d+)?-[a-z]+[\w.-]*")
    LABEL_LITERAL = re.compile(
        r"Gemini \d+(?:\.\d+)?(?: \w+)+ \(|Gemini(?: \w+)+ \((?:Low|Medium|High|XHigh|Max)\)"
    )
    # The preflight's own label pattern (plan §2.4); the harness's declaration must be readable by it.
    LABEL_DECLARATION = re.compile(
        r'^DEFAULT_MODEL_LABEL="([A-Za-z0-9][A-Za-z0-9 ._()-]*)"$', re.MULTILINE
    )

    def test_gemini_arm_default_is_one_literal_the_preflight_reads(self):
        """The models the arm runs are literals in ONE file, and each preflight pings exactly its own (COREDEV-2887, -3527).

        The harness declares `DEFAULT_MODEL` and its `DEFAULT_MODEL_LABEL` (the antigravity backend) and
        `FALLBACK_MODEL` (the gemini-cli fallback) once each. A second literal — in a preflight, which would then
        ping a model the gate never runs, or in an adapter — is a value that goes stale on its own schedule, so
        none of them may carry a model id or a label.
        """
        harness = _read("scripts/review/isolated-gemini-review.sh")
        preflight = _read("scripts/review/preflight-gemini.sh")
        preflight_antigravity = _read("scripts/review/preflight-antigravity.sh")
        for name, pattern in (
            ("DEFAULT_MODEL", r'^DEFAULT_MODEL="([^"]+)"$'),
            ("DEFAULT_MODEL_LABEL", r'^DEFAULT_MODEL_LABEL="([^"]+)"$'),
            ("FALLBACK_MODEL", r'^FALLBACK_MODEL="([^"]+)"$'),
        ):
            with self.subTest(declaration=name):
                self.assertEqual(
                    1,
                    len(re.findall(pattern, harness, re.MULTILINE)),
                    f"the harness must declare exactly one {name} literal",
                )
        self.assertEqual(
            1,
            len(self.LABEL_DECLARATION.findall(harness)),
            "the harness's DEFAULT_MODEL_LABEL must match the pattern the preflight reads it with",
        )
        # Each preflight READS its literal from the harness with `sed` — asserted on the reading line itself, not on
        # the name appearing somewhere (a comment naming `DEFAULT_MODEL=` satisfied the old `assertIn`).
        self.assertRegex(
            preflight,
            r"(?m)^MODEL=\"\$\(sed -nE 's/\^FALLBACK_MODEL=.*\"\$\{SCRIPT_DIR\}/isolated-gemini-review\.sh\"\)\"$",
            "the gemini-cli preflight must read the harness's FALLBACK_MODEL",
        )
        self.assertRegex(
            preflight_antigravity,
            r"(?m)^MODEL=\"\$\(sed -nE 's/\^DEFAULT_MODEL=.*\"\$\{HARNESS\}\"\)\"$",
            "the antigravity preflight must read the harness's DEFAULT_MODEL",
        )
        self.assertRegex(
            preflight_antigravity,
            r"(?m)^LABEL=\"\$\(sed -nE 's/\^DEFAULT_MODEL_LABEL=.*\"\$\{HARNESS\}\"\)\"$",
            "the antigravity preflight must read the harness's DEFAULT_MODEL_LABEL",
        )
        self.assertIn(
            'HARNESS="${SCRIPT_DIR}/isolated-gemini-review.sh"', preflight_antigravity
        )
        for name, rel in (
            ("the gemini-cli preflight", "scripts/review/preflight-gemini.sh"),
            ("the antigravity preflight", "scripts/review/preflight-antigravity.sh"),
            ("the gemini-cli adapter", "scripts/review/gemini-review-run.py"),
            ("the antigravity adapter", "scripts/review/antigravity-review-run.py"),
        ):
            text = _read(rel)
            with self.subTest(file=name):
                self.assertEqual(
                    [],
                    self.MODEL_LITERAL.findall(text),
                    f"{name} carries a second model literal",
                )
                self.assertEqual(
                    [],
                    self.LABEL_LITERAL.findall(text),
                    f"{name} carries a second model label",
                )

    def test_the_widened_literal_patterns_see_every_shape(self):
        """Controls: the widened patterns see the Neon id and label, and still see the 3.x ids they saw before."""
        for literal in (
            "gemini-4-neon-xhigh",
            "gemini-3.1-pro-preview",
            "gemini-3.6-flash-high",
            "gemini-2.5-pro",
        ):
            with self.subTest(literal=literal):
                self.assertEqual(
                    [literal], self.MODEL_LITERAL.findall(f"x {literal} y")
                )
        for label in (
            "Gemini 4 Neon (XHigh)",
            "Gemini 3.1 Pro (High)",
            "Gemini 4 Neon Flash (Low)",
            "Gemini Neon (XHigh)",
            "Gemini Neon Flash (Low)",
            "Gemini Neon (Max)",
        ):
            with self.subTest(label=label):
                self.assertTrue(self.LABEL_LITERAL.search(f'label="{label}"'))
        for prose in (
            "gemini-ping",
            "gemini-cli",
            "gemini-review",
            "Gemini 4 Neon at xhigh",
            "Gemini arm (the default)",
            "Gemini Neon at xhigh",
        ):
            with self.subTest(prose=prose):
                self.assertEqual([], self.MODEL_LITERAL.findall(prose))
                self.assertIsNone(self.LABEL_LITERAL.search(prose))

    def test_gemini_preflight_ping_is_allocated_per_run(self):
        """A shared ping path lets a dead CLI read as healthy.

        The preflight decides whether the mandatory gate can run at all. With one shared path, a
        preflight that dies before writing leaves the PREVIOUS run's `pong` in place and the next
        reader calls the CLI available; two concurrent preflights also overwrite each other
        (deep review, P2). Both surfaces that document it route through the granted wrapper, and the
        wrapper allocates per run and re-reads the path it allocated, never a re-derived name.
        """
        for rel in ("skills/gemini-review/SKILL.md", "AGENT_CONTRACTS.md"):
            with self.subTest(file=rel):
                source = _read(rel)
                for fixed in ("/tmp/agy-ping.txt", "/tmp/gemini-ping.txt"):
                    self.assertNotIn(
                        fixed, source, f"{rel} documents a fixed shared preflight path"
                    )
                self.assertIn(
                    "scripts/review/preflight-gemini.sh",
                    source,
                    f"{rel} must route the preflight through the granted wrapper",
                )
        wrapper = _read("scripts/review/preflight-gemini.sh")
        self.assertRegex(
            wrapper, r'PING="\$\(mktemp "\$\{TMPDIR:-/tmp\}/gemini-ping\.X{6,}"\)"'
        )
        self.assertIn(
            '"${PING}"', wrapper, "the answer must be read from the path allocated"
        )

    def test_gemini_skill_states_the_model_rule_and_quotes_no_model(self):
        """The skill and CLAUDE.md name the RULE the harness runs, never a model id (COREDEV-2875, -2887).

        Quoting the default is how the docs drifted before: the script moved models while the skill still
        quoted the old one and told operators to fall back by editing `settings.json`, a route the wrapper
        makes inert because it always passes the model (deep review, codex inline). So the docs point at
        the harness's `DEFAULT_MODEL`, and a model id in either fails here.
        """
        skill = _read("skills/gemini-review/SKILL.md")
        claude = _read("CLAUDE.md")
        rule = "model: the `DEFAULT_MODEL` that `isolated-gemini-review.sh` declares"
        description = [
            line for line in skill.splitlines() if line.startswith("description: ")
        ]
        self.assertEqual(
            1, len(description), "the skill has one frontmatter description"
        )
        self.assertIn(
            "through the Antigravity CLI (binary `agy`, " + rule,
            description[0],
            "the skill's frontmatter description must state the rule the default backend runs",
        )
        self.assertIn("the `gemini` CLI as an owner-selected fallback", description[0])
        self.assertIn(rule, claude)
        for name, text in (("the gemini-review skill", skill), ("CLAUDE.md", claude)):
            with self.subTest(file=name):
                self.assertEqual(
                    [], self.MODEL_LITERAL.findall(text), f"{name} quotes a model id"
                )
        self.assertNotIn(
            "temporarily edit settings.json and restore after",
            skill,
            "settings.json cannot choose a wrapper round's model — the adapter always passes it",
        )


class COREDEV3527_SynthesisMarksANonReviewMissing(unittest.TestCase):
    """A Gemini answer with no review in it is `MISSING` by the synthesizer's reading (plan §6, round 9 codex Q2).

    The adapter refuses only the provider's MEASURED block notice; any other verdict-less answer still becomes the
    transcript, and the harness keeps the capture's exit status. The synthesis skill's normalization table is what
    then reads it, so the row must ship, and its prose-inference rule must stay as it was for both arms.
    """

    SKILL = "skills/review-synthesis/SKILL.md"

    def test_the_no_review_row_maps_to_missing(self):
        rows = [
            line
            for line in _read(self.SKILL).splitlines()
            if line.startswith("| a transcript that holds NO REVIEW")
        ]
        self.assertEqual(1, len(rows), "exactly one no-review normalization row")
        self.assertIn("a provider block notice", rows[0])
        # A formatter pads table cells, so the canonical cell is matched with its padding, not as a fixed suffix.
        self.assertRegex(rows[0], r"\|\s*`MISSING`\s*\|\s*$")

    def test_the_backend_record_is_quoted(self):
        skill = _read(self.SKILL)
        self.assertIn("**Gemini backend (`.model`):**", skill)
        self.assertIn("`<model>\\t<source>\\t<backend>`", skill)

    def test_prose_inference_is_otherwise_unchanged(self):
        self.assertIn(
            "If it is absent, infer the verdict from\n   the prose **conservatively**",
            _read(self.SKILL),
        )


class DuplicatedGrammarsAgree(unittest.TestCase):
    """`pty-capture.py` copies two grammars from `review-verdict.py`; the copies must not drift.

    The copy is deliberate: `pty-capture.py` runs on the blocking hook path and imports nothing local,
    so it cannot share a module with the verdict writer. But a copy that drifts becomes a SECOND,
    softer authority — the preflight would accept a transcript the writer later rejects, which is
    exactly the wasted-round defect the preflight exists to prevent (PR #63 recheck, P2). Asserting the
    pattern text is identical is what keeps "duplicated" from meaning "diverged".
    """

    def test_the_launch_record_and_leaf_grammars_are_identical(self):
        capture = _read("scripts/pty-capture.py")
        verdict = _read("scripts/review-verdict.py")

        # Both must derive the run-id length from the same value.
        for source, label in ((capture, "pty-capture"), (verdict, "review-verdict")):
            self.assertIn(
                "_RUN_ID_HEX_LENGTH = 16 * 2",
                source,
                f"{label} changed the run-id length; the other file must change with it",
            )

        # The launch-record grammar: 32 hex digits, a space, the reviewer, a newline. The reviewer
        # field is what makes the gate's identity check read ALLOCATOR-ATTESTED evidence instead of a
        # filename the caller supplies — a rename defeated the two-arm quorum in both directions
        # without it (PR #63 recheck, P1). Both files must parse the same two fields.
        for source, name in (
            (capture, "_LAUNCH_RECORD_RE"),
            (verdict, "_LAUNCH_RECORD"),
        ):
            self.assertIn(
                r'rb"}) ([A-Za-z0-9][A-Za-z0-9-]*)\n\Z"',
                source,
                f"{name} no longer records/parses the reviewer field",
            )
            self.assertIn(
                r'rb"\A([0-9a-f]{"', source, f"{name} no longer anchors the run id"
            )

    def test_the_allocator_writes_the_reviewer_into_the_launch_record(self):
        """The record is the evidence the identity check reads, so it must actually contain it."""
        capture = _read("scripts/pty-capture.py")
        self.assertIn(
            '_write_all(fd, (run_id + " " + reviewer + "\\n").encode("ascii"))',
            capture,
            "the allocator no longer records the reviewer beside the run id",
        )
        verdict = _read("scripts/review-verdict.py")
        self.assertIn(
            '_run_id, attested, _info, problem = _read_launch_record(transcript + ".launch")',
            verdict,
            "the identity check no longer reads the allocator's record",
        )
        # ONE parser for the record, not one per field. The freshness check reads the run id and the
        # identity check reads the reviewer, and they briefly had a copy each — so the grammar had to
        # be tightened twice, which is the divergence-between-arms defect the shared staging helpers
        # exist to prevent, in the file that adjudicates them.
        self.assertEqual(
            1,
            verdict.count("_LAUNCH_RECORD.fullmatch("),
            "review-verdict.py must parse the launch record in exactly one place",
        )
        self.assertNotIn(
            "match = _ALLOCATOR_BASENAME.match(os.path.basename(transcript))\n        if match is None:\n            continue",
            verdict,
            "the identity check still skips a transcript whose FILENAME is not allocator-shaped — "
            "that is the rename bypass",
        )

        # The allocator leaf grammar: the round is `r[0-9]+` in BOTH, which is the precondition the
        # allocator's numeric-round check exists to guarantee.
        for source, label in ((capture, "pty-capture"), (verdict, "review-verdict")):
            self.assertIn(
                r"r[0-9]+-(?P<reviewer>[A-Za-z0-9][A-Za-z0-9-]*)-",
                source,
                f"{label}'s allocator-leaf grammar drifted from the other's",
            )

    def test_the_allocator_enforces_the_round_shape_the_leaf_grammar_requires(self):
        """The two must agree in DIRECTION too: a round the allocator accepts must be one the leaf
        grammar can match, or the review is spent on a transcript that can never validate.
        """
        capture = _read("scripts/pty-capture.py")
        self.assertIn(
            '_ROUND_COMPONENT_RE = re.compile(r"[0-9]+")',
            capture,
            "the allocator no longer constrains the round to digits",
        )
        # The rule lives in a NAMED shared validator, not inline in `allocate_transcript` — M1.5/M1.8
        # bind the allocator's decision to the validators so production logic cannot diverge from them.
        self.assertIn(
            "def is_valid_round_component(",
            capture,
            "the numeric-round rule must be a named shared validator, not inline logic",
        )
        self.assertIn(
            '"round": is_valid_round_component,',
            capture,
            "the round validator is defined but the allocator never applies it",
        )


class ContainedOperandsAreTheOnesUsed(unittest.TestCase):
    """Every entrypoint that validates an operand must pass ON what the validator returned.

    THE FINDING (PR #63 recheck, P1). `containment.py` emits the resolved path precisely so the caller
    builds from THAT — its own docstring says so, and `audit-codex.sh` follows it ("from the SNAPSHOT
    output rather than from the caller's argv"). The two plan-state wrappers instead sent the output to
    `/dev/null` and passed the caller's original operand to `review-verdict.py`, which resolves and
    OPENS it: the string that was proved contained and the string that was opened were two different
    things, so an alternate spelling — or a `docs/planning` swapped for a symlink after the check —
    reached an object containment never saw.

    Asserted structurally because the divergence has no single-process observable: with the `--under`
    base left physical, every accepted alternate spelling resolves to the same file, and what remains is
    a post-validation swap, which cannot be staged deterministically. The reproducible half of this
    finding — a symlinked ANCESTOR between validation and the read — is proven end-to-end in
    `test_plan_operand_containment.ContainedReadWalksEveryComponent`.
    """

    WRAPPERS = (
        ("scripts/review/snapshot-plan.sh", "PLAN_CONTAINED", "$PLAN"),
        ("scripts/review/persist-verdict.sh", "PLAN_PATH", "$PLAN_PATH"),
    )

    def test_neither_plan_wrapper_discards_the_containment_result(self):
        for path, captured, _raw in self.WRAPPERS:
            source = _read(path)
            self.assertIn(
                "--absolute",
                source,
                f"{path} no longer asks containment for the resolved path",
            )
            self.assertNotIn(
                '-- "$PLAN" >/dev/null',
                source,
                f"{path} discards the containment result again",
            )
            self.assertNotIn(
                '-- "$PLAN_PATH" >/dev/null',
                source,
                f"{path} discards the containment result again",
            )
            self.assertIn(
                f'{captured}="$(python3',
                source,
                f"{path} does not capture the validated path",
            )

    def test_the_captured_path_is_what_reaches_review_verdict(self):
        snapshot = _read("scripts/review/snapshot-plan.sh")
        self.assertIn(
            'review-verdict.py" snapshot --plan "$PLAN_CONTAINED"',
            snapshot,
            "snapshot-plan.sh passes an operand other than the validated one",
        )
        # `persist-verdict.sh` REPLACES `PLAN_PATH` rather than capturing into a new name, so there is
        # no unvalidated spelling left in scope for a later line to reach for. Assert the absence, which
        # is the property — a second variable would let both survive.
        persist = _read("scripts/review/persist-verdict.sh")
        self.assertNotIn(
            "PLAN_CONTAINED",
            persist,
            "persist-verdict.sh kept a second name, so the raw operand is still in scope",
        )

    def test_the_shared_reader_is_the_only_descriptor_walk(self):
        """The walk lived in `snapshot-operands.py` alone while `bind-prompt.py` kept a leaf-only read.

        One implementation, in `containment.py` beside the validator — the same "a rule that lives in
        one script is a rule the next entrypoint will not have" failure this module keeps recording.
        """
        self.assertIn(
            "def read_contained(",
            _read("scripts/review/containment.py"),
            "the shared descriptor walk is gone from containment.py",
        )
        for path in (
            "scripts/review/snapshot-operands.py",
            "scripts/review/bind-prompt.py",
        ):
            source = _read(path)
            self.assertNotIn(
                "O_DIRECTORY", source, f"{path} grew its own descriptor walk again"
            )
            self.assertIn(
                "read_contained(",
                source,
                f"{path} no longer reads through the shared walk",
            )


class EveryShippedPythonIsByteCompiledOn39(unittest.TestCase):
    """The 3.9 compile job protects an ENUMERATED list, so a new script joins it only if remembered.

    `stage-prompt.py` did not (PR #63 recheck, P3), and the two py_compile invocations had drifted from
    each other as well — the 3.9 job covered `cleanup_coredev_2619_leaks.py` and the default-Python job
    did not. macOS ships 3.9.6 as `/usr/bin/python3` and the review CLIs run these scripts under it, so
    an unlisted script is one whose 3.9 syntax nothing checks.

    Enumeration is not the class. This derives the class — every tracked non-test `.py` under `scripts/`
    — and requires both invocations to name all of it.
    """

    def _compile_lines(self) -> "list[str]":
        lines = [
            line.strip()
            for line in _read(".github/workflows/plugin-ci.yml").splitlines()
            if line.strip().startswith("run: python3 -m py_compile")
        ]
        self.assertEqual(
            2, len(lines), "the two py_compile invocations moved or multiplied"
        )
        return lines

    def test_both_invocations_cover_every_shipped_script(self):
        import subprocess

        tracked = subprocess.run(
            ["git", "ls-files", "*.py"],
            cwd=str(_ROOT),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        shipped = sorted(
            path
            for path in tracked
            if path.startswith("scripts/") and "/tests/" not in path
        )
        self.assertTrue(
            shipped, "the tracked-script query found nothing — the derivation is broken"
        )
        for line in self._compile_lines():
            for path in shipped:
                self.assertIn(
                    path, line, f"{path} is not byte-compiled by: {line[:80]}…"
                )

    def test_the_two_invocations_are_identical(self):
        first, second = self._compile_lines()
        self.assertEqual(
            first,
            second,
            "the default-Python and 3.9 compile jobs check different sets of files",
        )


class TheTwoStagingHelpersParseTheSameBindingGrammar(unittest.TestCase):
    """`.plan` and `.promptsha256` have one producer, one consumer and one grammar.

    Both are written by `bind-prompt.py` as `<64 hex>  <identity>\\n` and both are re-parsed by
    `review-verdict.py` with `_PLAN_BINDING`. Their staging helpers each validated the record before
    launching a 12-28 minute reviewer, and each originally took `fields[0]` — accepting a record
    truncated to its digest and spending the round on evidence the verdict writer would reject.

    The `.plan` case was reported and fixed first; the `.promptsha256` sibling was NOT swept and had to
    be reported separately. This gate is the sweep: the three spellings must stay identical.
    """

    PATTERN = r'rb"\A([0-9a-f]{64})  (.+)\n\Z"'

    def test_all_three_spell_the_binding_the_same_way(self):
        for rel, name in (
            ("scripts/review-verdict.py", "_PLAN_BINDING"),
            ("scripts/review/stage-bound-plan.py", "_PLAN_BINDING"),
            ("scripts/review/stage-prompt.py", "_PROMPT_BINDING"),
        ):
            source = _read(rel)
            self.assertIn(
                f"{name} = re.compile({self.PATTERN})",
                source,
                f"{rel}'s binding grammar drifted from the other two",
            )

    def test_neither_staging_helper_takes_only_the_first_field(self):
        """The defect itself: `fields[0]` accepts a record with no identity at all.

        Asserted against the ASSIGNMENT, not the bare token — both files explain the defect in a
        comment that names `fields[0]`, and a token search matched the explanation rather than the
        code. Grepping prose for a code property is the mistake this suite exists to catch elsewhere.
        """
        for rel in (
            "scripts/review/stage-bound-plan.py",
            "scripts/review/stage-prompt.py",
        ):
            source = _read(rel)
            self.assertNotIn(
                "expected = fields[0]", source, f"{rel} parses only the digest again"
            )
            self.assertIn(
                "fullmatch(record_bytes)",
                source,
                f"{rel} no longer validates the complete record",
            )


class COREDEV2780_TheEnforcedShellcheckGateMatchesTheDocumentedOne(unittest.TestCase):
    """CLAUDE.md publishes the gate a developer is told to run before committing; `plugin-ci.yml`
    runs the one that actually blocks. They drifted: the documented list named `scripts/ci/*.sh`
    and the enforced list did not, so the shared range resolver — the file the required check's
    guard pins by digest and then executes — was never shellchecked by CI.

    Both lists are DERIVED here rather than restated. A restated copy is a third thing to forget.
    """

    @staticmethod
    def _globs(command: str) -> set:
        return set(re.findall(r"\S+\*\.sh|\.githooks/pre-commit", command))

    def _documented(self) -> set:
        documented = next(
            candidate
            for candidate in _read("CLAUDE.md").splitlines()
            if candidate.strip().startswith("shellcheck ")
        )
        return self._globs(documented)

    def _enforced(self) -> set:
        workflow = _read(".github/workflows/plugin-ci.yml")
        enforced = next(
            candidate
            for candidate in workflow.splitlines()
            if "run:" in candidate and "shellcheck -s bash" in candidate
        )
        return self._globs(enforced)

    def test_the_enforced_gate_covers_everything_the_documentation_promises(self):
        missing = self._documented() - self._enforced()
        self.assertEqual(
            set(),
            missing,
            f"CLAUDE.md promises these are shellchecked and CI does not check them: {sorted(missing)}",
        )

    def test_the_documentation_promises_everything_the_gate_enforces(self):
        """Two-sided. A gate that checks MORE than the documentation says is also a drift — the next
        person to edit the docs will 'tidy' the extra path back out."""
        undocumented = self._enforced() - self._documented()
        self.assertEqual(
            set(),
            undocumented,
            f"CI shellchecks these and CLAUDE.md does not mention them: {sorted(undocumented)}",
        )

    def test_scripts_ci_is_in_both(self):
        """The specific omission this class was written for, named so a regression is legible."""
        self.assertIn("scripts/ci/*.sh", self._documented())
        self.assertIn("scripts/ci/*.sh", self._enforced())


class COREDEV2875_CodexNamesNoModel(unittest.TestCase):
    """The codex arm follows the operator's config; the skill pins no model (COREDEV-2875 §2.2, cell M6)."""

    def test_codex_review_assigns_no_model_value_anywhere(self):
        """A pin in a command goes stale silently: the skill pinned `gpt-6-astra`, then `gpt-6.1-sol`,
        each after the config had moved on. Commands AND setup text are checked; prose that names the
        keys without a value (`leave review_model unset`) passes."""
        skill = _read("skills/codex-review/SKILL.md")
        pins = re.findall(
            r"\b(?:review_)?model\s*=\s*[\"']?[A-Za-z0-9][^\s`\"']*", skill
        )
        self.assertEqual(
            [],
            pins,
            "codex-review assigns a model value; let ~/.codex/config.toml supply it",
        )
        self.assertIn("Leave `review_model` unset", skill)


if __name__ == "__main__":
    unittest.main()
