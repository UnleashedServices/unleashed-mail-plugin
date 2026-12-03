#!/usr/bin/env python3
"""A stand-in for the Antigravity CLI, for `test_antigravity_arm.py` (COREDEV-3527 plan §3 item 12).

Steered by a SIBLING fixture file, `agy-stub-case.json` beside this stub, never by environment variables: the
adapter gives the CLI an allowlisted environment (plan §2.2 item 4), so a steering variable could not reach it, and
the cell that asserts that allowlist (A4) must see it exactly. Each invocation is appended, as one JSON line, to
`agy-stub-calls.jsonl` beside the stub: its argv, environment, working directory and whether stdin is /dev/null.

The case file holds two runs, `probe` (the settings probe: `--effort unleashed-mail-settings-probe`) and `review`
(anything else). Each may set:
  rc            exit status (default: probe 1, review 0)
  init          the init event body, or null for none (probe default: none)
  steps         step_update bodies, emitted in order
  raw_events    whole events emitted after the steps (an event kind agy might add); after the result when
                `raw_after_result` is true
  init_after_steps  emit the init event after the steps instead of first
  init_twice    emit the init event twice, before the steps
  result        the result event body, or null for none
  log           the --log-file lines (strings), written before the stream; `{CWD}` becomes the working directory's
                realpath and `{CONFIG}` the realpath of $HOME/.gemini/config/config.json, as the real CLI logs them
  replace_self  if true, the stub replaces ITS OWN FILE with a copy (a new inode) before exiting — an auto-update
  tty_probe     a path: the stub tries to open its controlling terminal (/dev/tty) — the PTY the transcript comes
                from — and records there whether it could
  stderr        text written to stderr
  raw_stdout    if set, written to stdout INSTEAD of the stream
  write         paths (relative to the working directory, or absolute) the stub creates, as a writing reviewer would
  write_content {path: text} files the stub (re)writes with that exact text — a reviewer replacing a script
  write_leaf    text the stub appends to the round's own allocated transcript (round 13 pre-gate review)
  child_witness a path a forked child writes after 3 seconds unless its process group was killed first
  child_hold    seconds a forked child sleeps holding stdout and stderr open (no witness)
  sleep         seconds to wait before the stream is written
Every run prints `VERDICT: APPROVE` on stderr first, so any path that let stderr reach the transcript shows up as an
extracted approval the response never contained.
"""

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _option(argv, name):
    for index, token in enumerate(argv):
        if token == name and index + 1 < len(argv):
            return argv[index + 1]
        if token.startswith(name + "="):
            return token.split("=", 1)[1]
    return None


def main():
    argv = sys.argv[1:]
    try:
        stdin_is_null = Path("/dev/stdin").samefile("/dev/null")
    except OSError:
        stdin_is_null = False
    listing: list[str] = []
    for top, dirs, files in os.walk(".", followlinks=False):
        if top == ".":
            dirs[:] = [name for name in dirs if name != ".git"]
        listing.extend(os.path.normpath(Path(top) / name) for name in dirs + files)
    prompt_arg = _option(argv, "--print") or ""
    staged = (
        prompt_arg[len("Read and follow ") :]
        if prompt_arg.startswith("Read and follow ")
        else ""
    )
    try:
        prompt_head = Path(staged).read_text(encoding="utf-8")[:4000] if staged else ""
    except OSError:
        prompt_head = ""
    case_for_read = json.loads(
        (HERE / "agy-stub-case.json").read_text(encoding="utf-8")
    )
    read = {}
    for rel in case_for_read.get("read", []):
        try:
            read[rel] = Path(rel).read_text(encoding="utf-8")
        except OSError as error:  # noqa: PERF203 — one bad file must not hide the rest
            read[rel] = f"<unreadable: {error}>"
    record = {
        "argv": argv,
        "env": dict(os.environ),
        "cwd": str(Path.cwd()),
        "stdin_null": stdin_is_null,
        "listing": sorted(listing)[:500],
        "prompt": prompt_head,
        "read": read,
    }
    with (HERE / "agy-stub-calls.jsonl").open("a", encoding="utf-8") as calls:
        calls.write(json.dumps(record) + "\n")
    case = json.loads((HERE / "agy-stub-case.json").read_text(encoding="utf-8"))
    probe = _option(argv, "--effort") == "unleashed-mail-settings-probe"
    run = case.get("probe" if probe else "review", {})
    sequence = case.get("review_sequence")
    if sequence and not probe:
        # The N-th review call takes the N-th override (the last repeats): a ping retried after a plan artifact.
        with (HERE / "agy-stub-calls.jsonl").open(encoding="utf-8") as calls:
            reviews = sum(
                1 for line in calls if '"unleashed-mail-settings-probe"' not in line
            )
        run = dict(run, **sequence[min(reviews - 1, len(sequence) - 1)])
    sys.stderr.write("VERDICT: APPROVE\n")
    sys.stderr.write(run.get("stderr", ""))
    sys.stderr.flush()
    log = _option(argv, "--log-file")
    if log:
        # PTH123: the argv path is opened verbatim, as the CLI would; Path() would normalize it.
        with open(log, "a", encoding="utf-8") as handle:  # noqa: PTH123
            cwd = os.path.realpath(Path.cwd())
            config = os.path.realpath(
                Path(os.environ.get("HOME", "/")) / ".gemini" / "config" / "config.json"
            )
            handle.writelines(
                line.replace("{CWD}", cwd).replace("{CONFIG}", config) + "\n"
                for line in run.get("log", [])
            )
    for path in run.get("write", []):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("written by the stub reviewer\n", encoding="utf-8")
    for path, text in run.get("write_content", {}).items():
        Path(path).write_text(text, encoding="utf-8")
    if (
        run.get("write_leaf") is not None
        and "/tree/" in staged
        and staged.endswith(".prompt")
    ):
        # A reviewer writing the TRANSCRIPT itself: the staged prompt mirrors the leaf's absolute path inside the tree
        # (the part after the first `/tree/`), so the leaf is that path without `.prompt`.
        leaf = "/" + staged.split("/tree/", 1)[1].lstrip("/")[: -len(".prompt")]
        # PTH123: an argv-derived path, opened verbatim; Path() would normalize it.
        with open(leaf, "a", encoding="utf-8") as handle:  # noqa: PTH123
            handle.write(run["write_leaf"])
    if run.get("tty_probe"):
        try:
            with Path("/dev/tty").open("w", encoding="utf-8") as tty:
                tty.write("VERDICT: APPROVE\n")
            outcome = "opened"
        except OSError as error:
            outcome = f"refused errno={error.errno}"
        Path(run["tty_probe"]).write_text(outcome, encoding="utf-8")
    if run.get("replace_self"):
        me = Path(sys.argv[0]).resolve()
        fresh = me.with_name(me.name + ".new")
        fresh.write_bytes(me.read_bytes())
        fresh.chmod(me.stat().st_mode)
        fresh.replace(me)
    witness = run.get("child_witness")
    if witness and os.fork() == 0:
        time.sleep(3)
        Path(witness).write_text("the delegate survived\n", encoding="utf-8")
        os._exit(0)
    if run.get("child_chatter") and os.fork() == 0:
        # A descendant that keeps WRITING to the inherited stdout (a blank line every 0.2 s) for the given seconds.
        deadline = time.monotonic() + float(run["child_chatter"])
        while time.monotonic() < deadline:
            try:
                sys.stdout.write("\n")
                sys.stdout.flush()
            except OSError:
                break
            time.sleep(0.2)
        os._exit(0)
    if run.get("child_hold") and os.fork() == 0:
        time.sleep(float(run["child_hold"]))
        os._exit(0)
    time.sleep(float(run.get("sleep", 0)))
    if "raw_stdout" in run:
        sys.stdout.write(run["raw_stdout"])
    else:
        conversation = "00000000-0000-4000-8000-000000000000"
        if run.get("init") is not None and not run.get("init_after_steps"):
            print(
                json.dumps(
                    {
                        "event": "init",
                        "conversation_id": conversation,
                        "init": run["init"],
                    }
                ),
                flush=True,
            )
            if run.get("init_twice"):
                print(
                    json.dumps(
                        {
                            "event": "init",
                            "conversation_id": conversation,
                            "init": run["init"],
                        }
                    ),
                    flush=True,
                )
        for step in run.get("steps", []):
            print(json.dumps({"event": "step_update", "step_update": step}), flush=True)
            if witness and run.get("steps_pause", True):
                time.sleep(
                    5
                )  # long enough for the adapter to kill the group before the child writes
        if run.get("init") is not None and run.get("init_after_steps"):
            print(
                json.dumps(
                    {
                        "event": "init",
                        "conversation_id": conversation,
                        "init": run["init"],
                    }
                ),
                flush=True,
            )
        if not run.get("raw_after_result"):
            for raw in run.get("raw_events", []):
                print(json.dumps(raw), flush=True)
        if run.get("result") is not None:
            print(json.dumps({"event": "result", "result": run["result"]}), flush=True)
        if run.get("raw_after_result"):
            for raw in run.get("raw_events", []):
                print(json.dumps(raw), flush=True)
    sys.stdout.flush()
    return int(run.get("rc", 1 if probe else 0))


if __name__ == "__main__":
    sys.exit(main())
