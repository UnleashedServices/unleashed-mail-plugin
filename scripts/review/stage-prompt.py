#!/usr/bin/env python3
"""Authenticate the bound prompt snapshot and stage it into a disposable review checkout.

WHY THIS IS SHARED AND NOT INLINE IN EACH HARNESS
Both isolation harnesses did this with `sed "s#$REPO#$TREE#g"` plus an inline python guard-prepend.
Two independent defects came out of that (PR #63 recheck):

  * NO AUTHENTICATION. `bind-prompt.py` writes `<transcript>.prompt` (the O_EXCL snapshot) and
    `<transcript>.promptsha256` (its digest), but the staging path re-read the snapshot NAME and never
    compared it to the recorded digest. A same-account process that rewrote `.prompt` after the binder
    returned and restored it before synthesis had the reviewer read substituted instructions while
    `review-verdict` later hashed the restored bytes and accepted them. The post-run `PROMPT_TREE_SHA`
    check does not close this: it anchors the already-substituted copy inside the tree.
  * THE `sed` EXPRESSION WAS ASSEMBLED FROM A PATH. A checkout whose path contains the `#` delimiter
    made the expression invalid — `sed: bad flag in substitute command` — and every capture aborted
    with an empty prompt. Reproduced from a checkout named `repo#x`. Regex metacharacters and
    backslashes in the path could likewise change the match rather than break it loudly.

Doing it in one place means the codex and gemini arms cannot drift apart again, which is the failure
mode that left the codex arm reading the live plan for a whole release.

WHAT IT GUARANTEES
  1. The snapshot is read ONCE through an `O_NOFOLLOW` descriptor and refused unless it hashes to the
     digest `<transcript>.promptsha256` records.
  2. The repository path is replaced by the tree path as a LITERAL BYTE substring — no regex, no
     delimiter, no escaping to get wrong — and the result is refused if any reference survives.
  3. The optional read-only guard is prepended to the authenticated body (read before write, so a
     truncating open cannot yield a guard-only prompt).
  4. The result is written through a no-follow descriptor walk, so a symlink materialized in the
     detached checkout is removed as a link rather than written through.

Prints the sha256 of the staged bytes, which the caller uses as its post-run basis anchor.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import sys

READ_ONLY_GUARD = (
    "READ-ONLY REVIEW — CONSTRAINT, NOT A TASK. You have READ access only: do NOT create, modify, "
    "delete or move any file, and do NOT implement any part of the plan. Producing the written "
    "review demanded by the instructions that follow is your ONLY deliverable. If you find "
    "yourself editing a file, stop — that is a failed review.\n"
    "The full task follows immediately below; read on.\n\n"
)
# The guard's closing line. A `--guard-note` is inserted before it, so the note is part of the guard and the task
# still begins right after "read on".
_GUARD_TAIL = "The full task follows immediately below; read on.\n\n"


#: `<64 hex digits><two spaces><prompt identity><newline>` — what `bind-prompt.py` writes and what
#: `review-verdict._PLAN_BINDING` re-parses. Duplicated here rather than imported (this runs as a
#: standalone script from shell); `test_doc_gates` pins the spellings together.
_PROMPT_BINDING = re.compile(rb"\A([0-9a-f]{64})  (.+)\n\Z")


def _refuse(message: str):
    print(f"stage-prompt: {message}", file=sys.stderr)
    raise SystemExit(1)


def _read_nofollow(path: str, label: str) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as error:
        _refuse(f"cannot read the {label}: {path}: {error}")
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            _refuse(f"the {label} is not a regular file: {path}")
        chunks = []
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks)


def _stage_no_follow(tree_root: str, rel: str, payload: bytes) -> None:
    """Write `payload` to tree_root/rel without traversing ANY symlink component."""
    components = [c for c in rel.split("/") if c and c != "."]
    if not components or ".." in components:
        _refuse(f"refusing an unsafe staging path: {rel}")
    dir_fd = os.open(tree_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for component in components[:-1]:
            try:
                os.mkdir(component, 0o755, dir_fd=dir_fd)
            except FileExistsError:
                pass
            next_fd = os.open(
                component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dir_fd
            )
            os.close(dir_fd)
            dir_fd = next_fd
        leaf = components[-1]
        try:
            os.unlink(leaf, dir_fd=dir_fd)
        except FileNotFoundError:
            pass
        fd = os.open(
            leaf,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=dir_fd,
        )
        try:
            written = 0
            while written < len(payload):
                written += os.write(fd, payload[written:])
        finally:
            os.close(fd)
    finally:
        os.close(dir_fd)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot", required=True, help="the bound <transcript>.prompt snapshot"
    )
    # REQUIRED. The comment below claimed a missing record was refused; the code merely skipped the
    # check, so the caller could authenticate or not by omitting a flag — and both harnesses did
    # exactly that when the sidecar was absent (PR #63 recheck, P1).
    parser.add_argument(
        "--record",
        required=True,
        help="<transcript>.promptsha256 to authenticate the snapshot against",
    )
    parser.add_argument("--tree", required=True, help="the disposable checkout root")
    parser.add_argument(
        "--rel", required=True, help="path under the tree to stage the prompt at"
    )
    parser.add_argument(
        "--repo", required=True, help="repository path to replace (literal bytes)"
    )
    parser.add_argument(
        "--guard", action="store_true", help="prepend the read-only guard"
    )
    parser.add_argument(
        "--guard-note",
        default="",
        help="one more paragraph appended to the guard (requires --guard; COREDEV-3527: the Antigravity backend "
        "names the instruction files it renamed in the copy)",
    )
    parser.add_argument(
        "--min-bytes", type=int, default=0, help="refuse an assembled prompt below this"
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=0,
        help="refuse an assembled prompt above this (the codex arm's argv cap)",
    )
    arguments = parser.parse_args(argv)

    payload = _read_nofollow(arguments.snapshot, "bound prompt snapshot")

    # AUTHENTICATE BEFORE TRANSFORMING. The digest names the bytes the binder validated; everything
    # below operates on those bytes or refuses. A missing record is refused rather than skipped —
    # "absent means unchecked" is the fail-open this whole family of bindings exists to close.
    # THE COMPLETE GRAMMAR, not just the first field (PR #63 recheck, P2). Taking `fields[0]` accepted
    # a record truncated to its digest alone, so both harnesses staged the snapshot and spent a full
    # 12-28 minute review — and `review-verdict.py`, which parses this same sidecar with `_PLAN_BINDING`
    # and requires `<digest>  <prompt identity>\n`, then rejected the approval. A round guaranteed to be
    # unusable must fail here, in milliseconds.
    #
    # THIS IS THE SIBLING I FAILED TO SWEEP. The identical defect was reported and fixed for
    # `<transcript>.plan` in `stage-bound-plan.py` one commit earlier; `.promptsha256` has the same
    # producer, the same consumer and the same grammar, and I fixed one of the two. Both staging
    # helpers now parse with the same pattern.
    record_bytes = _read_nofollow(arguments.record, "prompt binding record")
    match = _PROMPT_BINDING.fullmatch(record_bytes)
    if match is None:
        _refuse(
            "the prompt binding record is malformed — expected '<64 hex digits>  <prompt path>' and a "
            f"newline: {arguments.record}"
        )
    expected = match.group(1).decode("ascii")
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected:
        _refuse(
            "the bound prompt snapshot does not match its recorded digest — refusing to review "
            f"substituted instructions: {arguments.snapshot} hashes {actual[:12]}…, "
            f"{arguments.record} records {expected[:12]}…"
        )

    # LITERAL BYTES, NOT A `sed` EXPRESSION. `bytes.replace` has no delimiter to collide with and no
    # metacharacters to escape, so a repository path containing `#`, a backslash or a regex character
    # is substituted correctly instead of breaking or mis-matching.
    repo = os.fsencode(arguments.repo)
    tree = os.fsencode(arguments.tree)
    if repo:
        # COMPLETE PATH COMPONENTS ONLY (PR #63 recheck, P2 — live in this project's own layout). A raw
        # substring replace rewrote any path merely PREFIXED by the repository root: with the checkout
        # at `…/Unleashed Mail`, a prompt naming `…/Unleashed MailTests/AuthTests.swift` became
        # `<tree>Tests/AuthTests.swift`, which does not exist. The reviewer then silently reads nothing
        # while the residue and digest checks both pass and the round stays valid — the "audit section
        # produces nothing while the reviewer reports a complete review" failure this repo keeps
        # closing. `Unleashed Mail`, `Unleashed MailTests` and `Unleashed Mail.worktrees` are all real
        # sibling directories here, so this is the ordinary case, not a contrived one.
        #
        # THE BOUNDARY IS `/` OR END-OF-INPUT, and nothing else. My first form also treated "any byte
        # outside `[A-Za-z0-9._-]`" as a boundary, which makes a SPACE one — and a space is a legal
        # path character here: `…/Unleashed Mail Helper/notes.md` was rewritten to
        # `<tree> Helper/notes.md`, the very defect this fix exists to close, one character class over.
        # Caught in review of the fix itself.
        #
        # The suggested repair was a smarter lookahead around the space, but that question is not
        # decidable from text: `<repo> Helper/x.md` (a sibling directory) and `<repo> is dirty` (prose
        # about the checkout) are the same bytes. `/` and end-of-input are the only boundaries a
        # component definitively ends at, so those are the only ones rewritten — and the real prompts
        # always spell the plan as `<root>/docs/planning/…`, which is the `/` case.
        #
        # What that gives up: a bare `<repo>` mentioned in prose keeps naming the live path. That is a
        # MENTION, not a file the reviewer opens, and leaving it is the conservative direction — a
        # stale mention is visible, a silently corrupted sibling path is not.
        # THE BOUNDARY RULE, DERIVED ONCE. It was patched four times from reported cases — every byte
        # outside a name class, then `/` and end only, then a sentence period, then the punctuation
        # class — and each patch was still a guess about the next spelling. Reviewers then found two
        # more: a LEFT boundary was missing entirely, and stacked closing punctuation was not handled.
        # So the rule is stated rather than accumulated:
        #
        #   A match must be a COMPLETE path token denoting the checkout root.
        #     * LEFT  — the character before it cannot continue a path from the left. Without this,
        #       `/Volumes/backup/Users/me/app/docs/plan.md` — the root as a SUFFIX of a longer path —
        #       became `/Volumes/backup<tree>/docs/plan.md`.
        #     * RIGHT — the token ends at `/`, at end-of-input, or at ONE OR MORE closing/sentence
        #       punctuation bytes followed by whitespace or end. `one or more` is what allows
        #       ``Review `<repo>`.`` and `Review "<repo>".`, which ordinary Markdown produces; and
        #       requiring at least one is what keeps a SPACE out of the class, because
        #       `<repo> Helper/x.md` (a sibling) and `<repo> is dirty` (prose) are the same bytes and
        #       nothing can separate them.
        #
        # Everything left alone is left alone deliberately: `<repo>Tests/…`, `<repo>.worktrees/…`,
        # `<repo>,archive/…` and `<repo> Helper/…` are all OTHER directories, and rewriting them
        # silently points the reviewer at a path that does not exist.
        boundary = re.compile(
            rb"(?<![A-Za-z0-9._/-])"
            + re.escape(repo)
            + rb"""(?=/|\Z|[.,;:!?)\]}"'`]+(?:\s|\Z))"""
        )
        # A CALLABLE, NOT A TEMPLATE STRING (review of this fix). `Pattern.sub` interprets the
        # replacement as a template, so a backslash in the scratch-tree path — legal in a Unix path and
        # reachable through `TMPDIR` — is expanded: `\1` raises `invalid group reference` and aborts
        # staging, `\t` silently inserts a TAB and produces a path that does not exist. Verified both.
        # A callable returns the bytes literally.
        payload = boundary.sub(lambda _match: tree, payload)
        # THE CHECK LOOKS AT THE RESIDUE, NOT THE WHOLE PAYLOAD (PR #63 recheck, P2). When `TMPDIR`
        # points inside the checkout — which both harnesses honour, so it is a configuration, not an
        # exotic state — the scratch worktree lands beneath the repository and the REPLACEMENT value
        # itself contains the repository path (`<repo>/tmp.x/tree`). Scanning the rewritten payload for
        # `repo` then found the bytes this substitution had just INSERTED and aborted every otherwise
        # valid review, after its transcript had already been allocated. Reproduced.
        #
        # Removing the inserted `tree` occurrences leaves exactly the references the substitution did
        # not reach; `repo` surviving THERE is the failure this guard names.
        #
        # HONEST ABOUT REACHABILITY: `bytes.replace` is TOTAL, so with the inserted occurrences
        # discounted this can no longer fire for its stated cause — a reference the substitution missed
        # is one spelled differently (through a symlink, `..`, a trailing slash), and such a reference
        # does not contain `repo` literally, so neither form of the check ever saw it. The whole-payload
        # version could therefore only ever fire on its own substitution, which is exactly the false
        # refusal that was reported. It is kept as a cheap invariant against a future non-total
        # rewrite, NOT presented as an active defence, and no test claims to exercise it — a test that
        # cannot fail is not evidence.
        # The residue check asks the same boundary question, or it would fire on the references the
        # substitution CORRECTLY left alone (`…/Unleashed MailTests/…` still contains the root).
        if boundary.search(payload.replace(tree, b"")):
            _refuse("the prompt still references the real worktree after rewriting")

    uncounted = 0  # bytes the floor does not count: a guard note, below
    if arguments.guard:
        # Read-then-write: the body is already in memory, so there is no truncating open to evaluate
        # before the read — the bug that once produced a guard-only prompt and wasted two rounds.
        if not payload.strip():
            _refuse(
                f"refusing to write a guard-only prompt: {arguments.snapshot} is empty"
            )
        note = arguments.guard_note.strip()
        guard = (
            READ_ONLY_GUARD
            if not note
            else READ_ONLY_GUARD[: -len(_GUARD_TAIL)] + note + "\n" + _GUARD_TAIL
        )
        payload = guard.encode("utf-8") + payload
        # THE NOTE IS NOT COUNTED TOWARD THE FLOOR (PR #127, local Codex review, P2). The floor was set for the guard
        # plus a real task. The Antigravity backend's note is about 600 bytes, so counting it let a 24-byte stub that
        # only names the plan clear a floor that needs about 620 bytes of task without it. The cap below still counts
        # every byte, since it guards an argv limit.
        uncounted = len(guard.encode("utf-8")) - len(READ_ONLY_GUARD.encode("utf-8"))
    elif arguments.guard_note:
        _refuse("--guard-note requires --guard")

    if arguments.min_bytes and len(payload) - uncounted < arguments.min_bytes:
        _refuse(
            f"assembled prompt is only {len(payload) - uncounted} bytes"
            f"{' (the guard note is not counted)' if uncounted else ''} — below the {arguments.min_bytes}-byte "
            "floor. A real gate prompt plus the read-only guard exceeds it; a short assembly usually "
            "means the prompt file is a stub (see the skill's documented floor) or was truncated"
        )
    # The codex arm hands the assembled prompt to `codex exec` as ONE argv element, and Linux caps a
    # single argument at `MAX_ARG_STRLEN` (128 KiB) whatever `ARG_MAX` says. Without this the `execvp`
    # fails with E2BIG after a leaf has been reserved and a worktree built (PR #63 recheck).
    if arguments.max_bytes and len(payload) > arguments.max_bytes:
        _refuse(
            f"assembled prompt is {len(payload)} bytes, over the {arguments.max_bytes}-byte limit — "
            "the reviewer receives it as a single argument, which Linux caps at 128 KiB. Shorten the "
            "prompt or reference files instead of inlining them."
        )

    _stage_no_follow(arguments.tree, arguments.rel, payload)
    print(hashlib.sha256(payload).hexdigest())
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
