# COREDEV-3806 — The Gemini arm keeps a round whose connection broke and that the CLI retried

**Status:** Planning (revision 5, after gate round 1)
**Created:** 2026-12-26
**Last Updated:** 2026-12-26
**Tickets:** COREDEV-3806 (Bug; parent Epic COREDEV-2485; Relates COREDEV-3650) and COREDEV-3816 (Bug, test-only; same
Epic), its own commit in the same PR
**Branch:** `fix/COREDEV-3806-stream-retry-steps` off `origin/alpha` (007f7ab, plugin 2.8.41), PR into `alpha`

## Overview

The plan gate's Gemini arm runs Gemini 4 Neon through the Antigravity CLI (`agy`). When the connection to the service
breaks, the CLI waits a few seconds, sends the request again and goes on. It marks each broken request with a step of
type `error_message` in its event stream. The adapter does not know that type, stops the CLI at the first one and
refuses the round. Two of the 73 recorded rounds ended that way, both during one outage on 2026-12-23, and each cost a
whole review and an owner decision.

This change lets such a round finish and be judged. It counts only when the CLI's log says that every broken request
was a broken connection, and when the published answer is the one complete answer that came after the last break.
Everything else that refuses today still refuses.

## Approach

Line pins cite `origin/alpha` at 007f7ab. Pins without a file name are in `scripts/review/antigravity-review-run.py`,
"the adapter". Facts are numbered R1 to R14 (§1).

### 0. Goal, and what "done" means

1. A round whose broken requests meet every condition of §2.1 and §2.2, and that then gives its whole answer in one step
   after the last break (§2.3), publishes that answer if every other check passes. Its `.diag` says how many requests
   broke and why.
2. A round that fails a condition of §2.1, §2.2 or §2.3 refuses as MISSING, and the reason says which one.
3. A round without an `error_message` step is judged exactly as before: no new check can refuse it.
4. When the CLI gives up, the reason says that requests to the service failed, how many, and why, as far as the log and
   the CLI's own error tell. Today it says only `the CLI exited 3`.
5. The `CLAUDE.md` validation list passes, the mutation table has no survivor, and the local Codex diff review leaves no
   blocker or high (§4).
6. Plugin 2.8.42 in all version places and `CHANGELOG.md`, merged into `alpha`. The merge and the promotion to `main`
   each need the maintainer's word.

### 1. Facts (measured 2026-12-26 on macOS with Antigravity CLI 1.6.4, unless a fact names another source)

Nine real CLI runs in scratch directories, with the flags the adapter builds and a local proxy that broke the connection
on purpose without looking into the TLS stream: one without a fault, six where the fault ended, two where it did not.

- **R1. The step.** Each broken request gives exactly one step. In all 20 recorded steps the event is
  `{"event":"step_update","step_update":{"conversation_id":…,"step_index":N,"state":"DONE","step_type":"error_message","duration_seconds":0}}`.
  The last one before the CLI gives up has no `duration_seconds`. There is no text, code or tool field.
- **R2. The stream does not say why.** Only the CLI's log does, in one glog line of `machine_generate.go`:
  `Run: attempt N failed (<reason>), retrying in <duration>`. The line is written between 31 ms before and 20 ms after
  the step, so it can be read safely only after the run. N starts at 1 again for a later request.
- **R3. One line per step.** Steps and lines are equal in number in seven of the eight faulted runs. In the eighth the
  CLI gave up after one reset and eight refused connections, and logged the first eight.
- **R4. The recorded reasons.** They start with `request failed: ` or `stream reading error: `. After `request failed: `
  a connection error is also preceded by `Post "https://…": `. Then follows one of:
  - `stream idle timeout (5m0s): context deadline exceeded`: nothing arrived for five minutes;
  - `unexpected EOF`: the stream ended early;
  - `read tcp <address>-><address>: read: connection reset by peer`;
  - `proxyconnect tcp: dial tcp <address>: connect: connection refused`. `proxyconnect tcp: ` comes from the test proxy.
    The adapter gives the CLI no proxy variable (`:160`).
- **R5. The grammar of the last two.** They are Go's `net.OpError`, whose `Error()` writes the operation, a space, the
  network, then optionally a space and `<source>->` and the address, then `: ` and the cause (Go 1.25.0,
  `src/net/net.go:501-522`). The cause is the system's wording for its error number
  (`src/syscall/zerrors_darwin_arm64.go`), `i/o timeout`, or a failed name lookup, which stands without an address
  before it: `dial tcp: lookup <host>[ on <address>]: …` (`net.go:717-727`). HTTP/2 has its own wordings without an
  address (`src/net/http/h2_bundle.go:3773`, `:8540`, `:8547`).
- **R6. A retried run ends well.** In the six runs where the fault ended, the CLI exited 0 with one `result` event,
  status `SUCCESS`, no `error` and no `finished_reason`. The conversation id was the same from the first event to the
  last. A read completed before the break stayed valid, and the review went on from it.
- **R7. A cut answer is not kept.** When the connection broke in the middle of an answer (four runs), the cut answer's
  step ended in state `ERROR`, the `error_message` step followed, and the next `agent_response` step started the answer
  again from its beginning. `result.response` held only the new answer. This is 1.6.4: an older CLI stored one cut
  answer as `DONE`, directly followed by the error step (2026-11-14).
- **R8. The stream holds the whole answer.** An `agent_response` step carries the answer in pieces (`text_delta`) and
  ends `DONE`. In all seven runs that ended well, the joined pieces of the last such step equal `result.response`. In
  all 35 published rounds of this machine whose conversation the CLI still holds, exactly one model step has text, and
  it equals the published answer. In three older recorded streams (1.5.21 and 1.6.1, all with a sub-agent) two answer
  steps were completed, and `result.response` was both texts joined. In all 28 recorded streams on this machine that
  ended well with an answer (1.5.21 to 1.6.4), no event of another step came after the answer's last text step had
  begun.
- **R9. The model stays.** All 25 answers of the nine runs, and all 444 answers of those 35 rounds, name
  `gemini-4-neon-xhigh` in the CLI's stored conversation. After a retry the CLI logs no new model or label line. The
  changelog that 1.6.4 prints (its newest entry is 1.5.30) describes one change of model that the CLI makes by itself: a
  conversation whose model has left the catalog falls back to a default model (1.5.28). The binary holds two log
  wordings for it, which begin `Static model …` and `Inherited model …` and go on
  `is unavailable; falling back to default model …`. No stored log has either. What the CLI does after a capacity error
  was not measured.
- **R10. Giving up.** One reset and eight refused connections took 152 s. Then: exit 3, status `ERROR`,
  `finished_reason` `error`. With a service that stays silent, the CLI went on until its print timeout: exit 3,
  `finished_reason` `print_timeout`.
- **R11. The vendor's description.** Changelog of 1.5.12: turns no longer stop "after a brief connection problem, such
  as a connection the server reset, a model response that broke off partway through, or the network not being ready yet
  right after your computer wakes from sleep; the CLI now retries these requests automatically". Three other entries
  name wordings that the CLI now retries: `http2: client connection lost` "(for example after laptop sleep or a Wi-Fi
  change)" (1.4.1), `http2: timeout awaiting response headers` (1.5.3), and
  `http2: client connection force closed via ClientConn.Close` (1.5.8). Of 1.5.17: a long answer in several parts that
  meets a temporary capacity error (503) "resumes from where the response left off".
- **R12. The refusal today.** The recorded streams were given to the shipped `_Stream._event` one event at a time. The
  `error_message` step is the only event it refuses in every faulted run (`_step`, `:1522-1547`: a nameless step passes
  only for the three types of `_NAMELESS_STEPS`, `:185`). Of the 222 CLI logs in the review store, one has a `Run: `
  line, and that round was refused for its step. The other refused round of 2026-12-23 has no such line, because the
  adapter stopped the CLI at the step (R2). Its cause is not on record.
- **R13. Older error steps.** The CLI's stored conversations keep a text for each error step. In the eight faulted runs
  it equals the logged reason (19 of 19). The conversations of earlier months hold eight capacity errors,
  `UNAVAILABLE (code 503): No capacity available for model gemini-3.6-flash-high on the server` (October 2026), each
  followed by a model step about 4 s later; one `read tcp <address>-><address>: read: operation timed out`, without a
  proxy; and four steps that name no cause, `The stream was interrupted. Please continue the task you were working on.`
  (both November 2026). No log of those runs is kept.
- **R14. An answer continued inside one step.** The 1.6.4 binary holds two log wordings for it:
  `Resuming stream generation from continuation checkpoint after mid-stream error (…)` and
  `Retrying continuation stream dial after error (…)`. No log in the review store and none of the nine runs has either.

### 2. Design

#### 2.1 The step, at its event

Every `error_message` step is counted. It is accepted when it has exactly the measured shape (R1): `state` is `DONE`,
and it has no key beyond `conversation_id`, `step_index`, `state`, `step_type` and `duration_seconds`. The run goes on.
Any other shape stops the run as today, and the reason names the state or the first unexpected key. A CLI that starts to
put a text or a code into this step under a new key is then seen, not guessed at.

`_NAMELESS_STEPS` stays as it is. The new type has its own branch in `_event`, before the tool-name and delegate checks.

The settings probe is unchanged: it refuses any step at all (`:354-357`). For this type that line is from now on the
only guard, so it gets its own cell.

#### 2.2 The cause, from the log, after the run

This and §2.3 apply only when the stream had at least one `error_message` step, so a round without one meets no new
check (goal 3).

The log is read once for this, right after the review stream ended, under the same size cap as today and without judging
the posture. The reading keeps the glog-headed messages that begin `Run: `, or with a wording that condition 4 names,
and the header-less lines after each. It serves §2.4 and, after `_read_log` accepted the log, these four conditions. The
round goes on only if

1. every message that begins `Run: ` is wholly `Run: attempt <n> failed (<reason>), retrying in <duration>`;
2. there are exactly as many as the stream had `error_message` steps (R3);
3. every `<reason>` is wholly an accepted one;
4. no glog-headed message begins with `Resuming stream generation from continuation checkpoint` or
   `Retrying continuation stream dial` (an answer continued inside one step, R14), or with `Static model ` or
   `Inherited model ` (another model, R9).

A refusal gives the first of these that applies: a message of another shape or cause (1, 3), the number (2), a wording
of condition 4. A stop that the log names is then never reported as a wrong number.

An accepted reason, matched whole (`re.fullmatch`), and the number and the duration of condition 1. A name in angle
brackets stands for its line as one group, and no part takes free text:

```text
reason    (?:request failed|stream reading error): (?:Post "https://[^"\\\s]+": )?<cause>
cause     one of
  idle timeout      stream idle timeout \(<duration>\): context deadline exceeded
  early end         unexpected EOF
  connection error  (?:proxyconnect tcp: )?(?:dial|read|write) tcp(?: <pair>)?: (?:<net>|<lookup>)
  connection lost   http2: (?:client connection lost|client connection force closed via ClientConn\.Close|
                    timeout awaiting response headers)
net       (?:(?:connect|read|write): )?<system>|i/o timeout
system    broken pipe|can't assign requested address|connection refused|connection reset by peer|host is down|
          network dropped connection on reset|network is down|network is unreachable|no route to host|
          operation timed out|socket is not connected|software caused connection abort
lookup    lookup \S+(?: on <address>)?: (?:no such host|i/o timeout|(?:dial|read|write) udp <pair>: <net>)
pair      (?:<address>->)?<address>
address   (?:\d{1,3}(?:\.\d{1,3}){3}|\[[0-9A-Fa-f:.]+(?:%[^\s\]>]+)?\]):\d+
n         [1-9]\d*
duration  (?:\d+h)?(?:\d+m)?\d+(?:\.\d+)?(?:ns|µs|ms|s)
```

Every wording in it has a source: it was recorded (R4, R13), it is Go's or the system's for a TCP connection (R5), or
the vendor's changelog names it as a connection problem that the CLI retries (R11). The patterns accept all 19 recorded
lines.

The rule behind the list: these are the client's own words for a connection that was not made, went silent or broke. The
service did not answer such a request with a decision of its own. A reason that carries the service's words, such as an
HTTP status, a quota or capacity stop, a sign-in fault or a safety block, is not in the list and refuses. So does a TLS
or certificate failure, and any wording that is not listed. For a capacity error this matters twice: which model
answered afterwards is not recorded (R9, R13), and the CLI may continue an answer instead of starting it again (R11).
Condition 4 is there for both points: the CLI's own line is the only sign of an answer continued inside one step, or of
a model that the CLI changed after the start.

A refusal under condition 1, 3 or 4 shows the message, so the next wording can be judged from a real record. One
function masks every such text before it is printed, the CLI's own error of §2.4 included: first each `http://` or
`https://` run up to a double quote or whitespace (`<url>`), then each IPv6 address, bracketed or bare, with its zone
and port, and each IPv4 address with its port (`<address>`). Then `_echo` (`:734`) takes out the account's name and
address and cuts the text. The helper `keyed` (`:1687`) is not used for this family, because it prints the raw line. If
a message is cut at a line break, as a JSON error body is, the header-less lines after it, up to the next headed one and
at most 20, are joined to it with one space each, for the shown text only. A message that is wholly of the shape of
condition 1 was not cut, and nothing is joined to it.

#### 2.3 The answer, from the stream

`_Stream` keeps, for each `agent_response` step, its pieces (`text_delta`) and its states, and it notes when a step
event follows that is not its own: one with another type, or one whose `step_index` is not the same whole number. A
whole number is an integer from 0 up; a boolean, a negative number and a number written as a string are not. For the
memory over the breaks, steps are told apart by `str(step_index)`, as the pending set does (`:1550`). A step has text
when one of its pieces is not empty; a piece that is not a string, null included, counts as text. An accepted
`error_message` step discards the pieces and states kept so far. Only one thing outlives every break, to the end of the
run: which steps have had text. The bytes are bounded by `_STREAM_CAP`. Neither a piece nor a step number of an
unexpected type raises.

A round with at least one `error_message` step goes on only if all of this holds for what came after the last of them.
It is judged after the four conditions of §2.2, on the response as the CLI returned it, before the adapter normalizes
it:

1. every piece is a string, and stands in a step with a whole-number `step_index`;
2. exactly one `agent_response` step has text, and that step had no text before any break;
3. it is the last step of the stream: after it began, every step event has its number and the type `agent_response`;
4. it ended `DONE`, and none of its events said `ERROR`;
5. its joined pieces equal `result.response`.

A refusal gives the first of these reasons that applies: a piece of the answer is not text; its step has no number; no
answer followed the last broken request; how many steps have text; the answer went on in a step from before a broken
request; the run went on after the answer step, with the type and state of what followed; the answer step's state; the
response differs from its pieces.

This finds an answer finished before the break, one cut short and still reported as `SUCCESS`, a text beside a tool call
that stands in for a missing answer, and an answer glued together from several steps. No recorded run of 1.6.4 shows any
of these (R7, R8); the check keeps that true after an update. It cannot see an answer that the CLI continues inside one
step; that is condition 4 of §2.2.

#### 2.4 What is printed

One line in `.diag` when the stream had at least one `error_message` step, also one whose shape stopped the run. It
comes after the `READ DENIES` lines and before any refusal:

`GEMINI ARM BROKEN REQUESTS 3 (idle timeout: 1, connection error: 1, not logged: 1)`

The number is the number of steps. The causes stand in the order of §2.2. Then follow, each only when it is not 0:
`other: <n>`, every `Run: ` line that is not an accepted one, a line of another shape included; `not logged: <n>`, the
steps for which there is no line; or, when there are more lines than steps, `without a step: <n>`. After an `other`, the
first such text follows, masked as in §2.2: `GEMINI ARM BROKEN REQUESTS 1 (other: 1); the first other: '…'`. The line is
a report and refuses nothing; if the log cannot be read, everything is `not logged`. It does not begin with
`GEMINI ARM FAILED`, which the harness and both preflights look for.

When the CLI exits non-zero after such steps, today's reason goes on with the same count, the first `other` text if
there is one, and the CLI's own error if there is a `result` event and its `error` holds one, both masked as in §2.2:
`…; 9 requests to the service broke before that (connection error: 8, not logged: 1); the CLI's own error: '…'`. The
harness prints that reason on its last lines, so an outage can be told from a defect without opening a file.

#### 2.5 What does not change

- Every other check, for every round: the exit status, one `init` and one `result`, `SUCCESS`, no `error`, no
  `finished_reason`, no `denied_actions`, the tool rules, the reads, the bound plan's read, the block notice, the model
  id and label, the permission posture, the version and hooks ties, and the harness's tree checks.
- No retry by the adapter or the harness. The CLI retries; the arm only judges what came out.
- No new time limit and no longer one. A silent connection costs five minutes of the round's 30. The print timeout ends
  a round that cannot recover (R10).
- The preflight runs through the same adapter, so a ping that survives a short break is healthy. Its print timeout of
  240 s (`preflight-antigravity.sh:116`) is below the idle timeout, so a silent service still ends it with
  `print_timeout`. Refused connections end it after about 160 s, with the count.
- The fallback backend, the capture wrapper, the harness and `_MIN_VERSION`.

#### 2.6 COREDEV-3816: a test fixture that races git's own maintenance

`git commit` in a fixture repository can start `git maintenance run --auto` in the background. The cell
`test_a_checkout_under_tmpdir_refuses` then copies the repository (`scripts/tests/test_antigravity_arm.py:5436`), and
the copy failed once in CI (PR #138, `darwin-suite`) because `.git/objects/maintenance.lock` was listed and then gone.
The fixture's `git()` (`:4567`) passes `-c maintenance.auto=false -c gc.auto=0` on every call. A cell keeps it so: with
`GIT_TRACE2_EVENT` set, a commit through the fixture starts no `maintenance` or `gc` child, and as a control a commit
with `-c maintenance.auto=true` does. The control also passes `-c maintenance.autoDetach=false -c gc.autoDetach=false`,
so its child ends before the commit returns and cannot race the cell's own cleanup. No shipped script changes.

#### 2.7 Alternatives not adopted

- **Accept `error_message` and rely on the other checks.** They judge the end of the run, not what happened on the way.
  A capacity stop would pass, and with it the two unmeasured points of §2.2.
- **Refuse, and let the harness run the round again by itself.** It doubles the cost of a review that the CLI had
  already saved, and it would be an automatic retry, which the arm deliberately does not have.
- **Accept only the wordings recorded with this adapter.** A dropped network gives a different cause each time
  (`no such host`, `network is unreachable`, `http2: client connection lost` after sleep). All of them say that no
  usable connection existed; none carries an answer. Refusing them would keep the defect for the plainest outage.
- **Accept any text after `<operation> tcp <address>: `.** Then a status or a quota text in that place would pass. The
  closed list costs a refusal, as today, when the system gives a wording that is not in it, and the refusal shows it.
- **Accept several completed answer steps, joined (R8).** How the CLI treats text beside a tool call in
  `result.response` is not recorded. None of the 49 stored Neon reviews that hold a verdict has more than one step with
  text, so the stricter rule costs little.
- **Read the CLI's stored conversation** for the model and the text of every attempt. It is private, undocumented data
  of the operator, and the stream and the log are enough.

### 3. Changes

In this order, each behaviour test first.

1. **Commit A (COREDEV-3816).** `scripts/tests/test_antigravity_arm.py`: `_ReviewRepo.git()` and its cell (§2.6).
2. **Fixtures.** `scripts/tests/fixtures/agy-1.6.4-broken-requests/`: the recorded steps, log lines, `result` events and
   stderr of the eight faulted runs, with a `README.md` that names each source run and what is masked (only the
   conversation id). `reset-mid-answer` and `idle-timeout-after-read` also hold every `agent_response` event of their
   run, so the answer check is tested on two whole recorded answers. Copied by script from the measurement, never typed.
   The README compares the wording of the idle timeout with one real outage round only (R12). `.gitignore:47` ignores
   `*.jsonl`, so the event files are named `<kind>.stream.txt`. The README is formatted with the repository's prettier;
   the recorded files stay as they are.
3. **`scripts/tests/test_antigravity_arm.py`**, a new class `A14ABrokenRequestIsRetried(_Fixture)`. It names every
   fixture file, never a glob, and every cell that expects a refusal asserts its own words in the one `FAILED` line.
   Cells:
   1. each of the two whole recordings publishes exactly its recorded answer and prints its `BROKEN REQUESTS` line;
   2. the log lines of each of the six recovered runs, with its recorded steps and then a short written answer whose
      pieces equal the response (only the two whole recordings hold theirs), are accepted, each with its causes. One of
      these answers has CRLF line ends and an ANSI colour and publishes in its normalized form;
   3. both recorded give-ups refuse, and the reason ends with the count (`connection error: 8, not logged: 1`; the
      silent one `idle timeout: 3`) and the CLI's own error. A give-up on a reason outside the list shows that reason,
      and one whose reason is a JSON body over several lines shows its `503`, but nothing of the headed line after the
      body; of a body with 25 very short lines the 20th is shown and the 21st is not. A give-up whose `result.error` is
      the error text that the recorded run wrote to stderr shows `connection refused`, and neither the URL nor the
      address. A give-up without a `result` event ends with the count alone;
   4. the step with another state, with an extra key, with a delegate's `tool_name`, and with a `tool_info`: four
      refusals at the event. For the extra key, whose log line exists, the count is printed too;
   5. one log line fewer than steps, one more, and none at all: three refusals, each with its printed count. In one of
      them a reset is logged before an idle timeout, and the count still names the idle timeout first. Two steps with
      one line of a refused reason: the reason shows that line, not the number;
   6. a `Run: ` line of another shape beside the right ones: `other: 1`;
   7. refused reasons: the recorded capacity error of R13, and written ones: a certificate failure, a plain `EOF`, a
      known cause without its wrapper, `unexpected EOF: …`, `read tcp <pair>: 503 …`, `dial tcp: remote error: tls: …`,
      `read tcp <pair>: read: connection reset by peer: …`, `Post "https://h/a": 503 … "x": unexpected EOF`,
      `stream idle timeout (503 quota): …`, `dial tcp: lookup h: 503 Service Unavailable`, and an accepted cause behind
      an address that is none, `dial tcp 1.2.3.4:443:503:0: i/o timeout`;
   8. accepted reasons that no run of this adapter recorded: a name lookup with and without a DNS server's address,
      `network is unreachable`, an IPv6 address with `no route to host`, `write tcp` with `broken pipe`,
      `read: operation timed out`, and the three HTTP/2 wordings. The cell names the source of each (R5, R11, R13);
   9. each in its own short line, which `_echo` (160 characters) does not cut and whose last word is still shown: what a
      refusal shows of a reason outside the list and of a line of another shape: `<url>` and `<address>`, and
      none of the URL, a URL with an IPv6 host or with a bracket or an apostrophe in its query, an IPv4 pair, an IPv6
      pair with a zone, a bare IPv6 address with and without a zone, a DNS server's address, an email address or the
      fixture account's name. A whole line with a refused reason, followed by a line without a header, shows nothing of
      that line. Of two different refused lines the first is shown;
   10. each of the four wordings of condition 4 in the log. The strings come from the binary, not from a run, and the
       cell says so;
   11. the order: a complete `DONE` answer, then the break, then `SUCCESS` with that answer; the same with an answer
       step without text after the break; a break between two pieces of one step; a break, a complete answer, a second
       break, then `SUCCESS` with that answer; one piece, two breaks in a row, then a second piece of the same step,
       with only that second piece as the response; a piece that is not a string, a break, then the rest as a string in
       the same step, with only the rest as the response. Two orders publish: a piece that is not a string, a break,
       then a whole answer in a new step; and a step that began without text before the break and gives the whole answer
       after it;
   12. the answer after the break differs from the response: the response holds the cut half before the new answer; it
       is shorter; no piece at all. And two steps with text, where the response holds only the last one; a piece that is
       not a string, beside pieces that equal the response; two text steps without a `step_index`, where the response is
       both; one text step whose `step_index` is `true`, -1 or `"7"`. An empty piece in an earlier step after the break
       changes nothing;
   13. the answer step ends `ERROR` or stays `ACTIVE` while the result says `SUCCESS`; it says `ERROR` and then goes on
       to `DONE`; a text step that ended `DONE` is followed, with that text as the response, by a tool step that ended,
       by one that never ended, by one that ended and has the answer's own `step_index`, by a tool step and an
       `agent_response` step without text, or by the `ERROR` of an earlier `agent_response` step without text. And an
       answer step 7 whose `DONE` comes in an event with the `step_index` `"7"`;
   14. goal 3: a round with no `error_message` step publishes as before, prints no `BROKEN REQUESTS` line, and is not
       touched by a `Run: ` line, a wording of condition 4, a response that differs from its pieces, a piece that is not
       a string, or a `step_index` that is a list;
   15. a broken request does not excuse any other check: with one, a foreign label, a pending denied command and a
       missing plan read each refuse for their own reason, and the `BROKEN REQUESTS` line is there, after the
       `READ DENIES` lines;
   16. beside one recorded broken request and its line, a `Run: attempt …` text and a wording of condition 4 change
       nothing when they stand inside another glog message or on a line without a glog header, and the round publishes;
   17. an unreadable log: the count is all `not logged`, and the round refuses for the log.
   18. In the preflight's class `A5ThePreflight`: a ping with one recorded reset is healthy.
   19. In the probe's class `A2bTheSettingsProbeGatesTheReview`: a settings probe whose stream has one recorded
       `error_message` step and no `init` refuses with `the CLI started a model turn`, and no review is started.
4. **`scripts/review/antigravity-review-run.py`**: §2.1 to §2.4. The log reading at the top of `_read_log`
   (`:1666-1677`) moves into a helper that both readers use, so the size cap and the glog rule exist once. The comment
   above `_NAMELESS_STEPS` (`:182-184`) and the refusal text at `:1542-1543` also name the accepted `error_message`
   shape.
5. **`scripts/tests/mutate_antigravity_arm.py`**: rows, one control each, with the cells it must turn red. A row whose
   anchor item 4 moves is re-anchored in the same commit.
   - The step: any state accepted; extra keys accepted; its branch after the delegate check; a step in the settings
     probe allowed.
   - The lines: their number not compared; a line of another shape skipped; `Run: ` searched anywhere in a message;
     lines without a header counted; the log checked without an `error_message` step; the continued answer (R14) not
     looked for; the changed model (R9) not looked for; the wordings of condition 4 searched anywhere in a message; the
     number judged before the cause.
   - The reasons: not compared; matched at their beginning only; any text accepted after the address, as the address, as
     the duration, or as the lookup's cause; only the recorded connection wordings accepted.
   - The answer: pieces from before the last break kept; discarded at the first break only; a step from before the break
     allowed to go on; the steps with text remembered only since the previous break; every earlier step remembered, with
     or without text; a step whose only piece was not a string not remembered; an empty piece counted as text; a piece
     that is not a string ignored; the refusal for it kept over a break; a step without a number accepted; a boolean, a
     negative number or a string accepted as one; several steps with text accepted; a later `agent_response` step not
     looked at; a later step of another type not looked at; one that has the answer's number not looked at; `"7"` taken
     for 7; the last state not compared; an earlier `ERROR` of the answer step ignored; the pieces not compared;
     compared with the normalized response; the answer checked without an `error_message` step.
   - The texts: the URL not masked; masked only up to a bracket; masked only up to an apostrophe; an address not masked;
     an address's zone not masked; `_echo` left out; the CLI's own error not masked; the following lines of a cut
     message not joined; joined past the next headed line; more than 20 joined; joined to a message that was not cut.
   - The report: printed only when the stream was not refused; printed without a step; only accepted steps counted; the
     causes in the order of the log; `other` not counted; the last `other` text shown instead of the first; the line
     printed before the `READ DENIES` lines; the count, the `other` text or the CLI's own error left out of the non-zero
     exit's reason; the `result` event taken for granted there.
6. **`skills/gemini-review/SKILL.md`**, on existing physical lines only, because
   `docs/planning/COREDEV-2619_TRANSCRIPT_PATH_INVENTORY.json` pins the file by line: `:69-71` (what refuses), `:110` (a
   silent connection's five minutes come out of the one timeout), `:333` (the `BROKEN REQUESTS` line).
   `AGENT_CONTRACTS.md:132` is checked and stays, because it lists no step type.
7. **Version 2.8.42** in `.claude-plugin/plugin.json`, the `README.md` title and a `### v2.8.42` section, and
   `.claude-plugin/marketplace.json`; `CHANGELOG.md` with `### Fixed` and `### Tests`.
8. **`scripts/review/callers-scan-exemptions.tsv`**, regenerated last, in the same commit as any edit to a file that has
   records, this plan included.

### 4. Verification

- **V1. Red, then green.** Each cell of §3 item 3 is run first on the unchanged adapter, and none may fail there for an
  import error. What a red cell shows differs:
  - Cells 1, 2, 8, 16 and 18, the two orders of cell 11 that publish and the empty piece of cell 12 are red because a
    good round is refused. They reproduce the defect.
  - The cells that expect a refusal are red only because its words are not there yet: today every such round refuses at
    the first broken request. That does not show that the new check works. The row of §3 item 5 that takes the check
    away and names the cell shows it, so every new check has such a row.
  - Cell 14 guards what must not change. It is green before and after.
  - After the change `python3 -m unittest scripts.tests.test_antigravity_arm` is green, with no cell skipped that
    007f7ab did not skip.
- **V2. The mutation table, whole, once, on macOS:** `survivors/broken/not run: 0`.
- **V3. COREDEV-3816.** Its cell is red before the change to `git()` and green after it. The race itself is too rare to
  repeat on demand.
- **V4. The whole `CLAUDE.md` validation list**, in order, and
  `trunk check --index --no-fix --filter=-markdown-link-check` on the staged diff. `git ls-files` lists every fixture
  file.
- **V5. The local diff review:** `codex -c model_reasoning_effort=ultra review --base origin/alpha`, before
  `gh pr create` and before each push of a fix to the open PR.
- **V6. Live, from this worktree, on the installed CLI and the default backend.** The CLI's version is recorded first.
  - (a) `preflight-gemini.sh` from a scratch directory: healthy.
  - (b) A full round through `capture-gemini-review.sh` in a scratch repository under the home directory, without a
    fault: it publishes, and `.diag` has no `BROKEN REQUESTS` line.
  - (c) The same with the connection reset in the middle of the answer. The adapter passes no proxy variable, so a small
    `agy` script stands first on `PATH`, in a directory of its own under the home directory, outside the repository and
    outside every root the reviewer can write, because the arm drops `PATH` entries that lie there. It starts the
    measurement's proxy, runs the real CLI, passes its stdout through unchanged and line by line and uses it as the
    trigger: the reset comes in the answer's text and ends after the step. It leaves the settings probe alone. The round
    publishes, with `TREE=clean`, an anchored verdict and `connection error: 1`.
  - (d) The same script, with every connection refused from the review's first model request on, as in the recorded run:
    exit 4, an empty transcript, and the reason with its count.
  - If the CLI is not 1.6.4, (c) and (d) also show whether the step, the line and the wordings are still the recorded
    ones. If they are not, the work stops and this plan is revised.
  - Nothing is copied from the CLI's logs into the PR or a ticket; they carry the account's address.

### 5. Rollout

1. Gate this plan with both reviewers, the Gemini arm on the default backend. If an outage cuts that round, the owner
   chooses the recovery; nothing here selects the fallback.
2. After the approval, the gate check of `/unleashed-mail:implement` on the approved bytes, then §3 in order.
3. A DRAFT PR into `alpha`. Bot threads are read through GraphQL `reviewThreads`; blockers and highs are fixed.
4. The merge, and the promotion of `alpha` to `main`, each need the maintainer's word. Then the installs are updated and
   checked as for 2.8.41.

### 6. Out of scope, and residual risks

- **Other wordings still refuse a round:** a plain `EOF`, a TLS handshake timeout, other HTTP/2 wordings, a step for an
  interrupted stream without a cause (R13). The cost is today's, and the refusal now shows the wording. Each can be
  added by a small reviewed change once a real log shows it.
- **A capacity error (503) refuses on purpose** (§2.2), although the CLI retries it.
- **Text beside the answer.** In a round with a broken request, a second text after the last break refuses, whether or
  not it is part of the response. A text from before the last break refuses only if it is part of the response (§2.7) or
  if the answer goes on in the same step (§2.3).
- **An answer continued inside one step** in a round without an `error_message` step is judged as today (goal 3). The
  wordings of R14 were never seen in a log.
- **A model that the CLI changed by itself** (R9) is looked for only in a round with a broken request, for the same
  reason. COREDEV-3818 is the ticket for every other round.
- **A forged line.** A message over several lines that holds a whole glog header and an accepted `Run: ` line, such as a
  hook's stderr, is counted. It matters only if a real line is missing in the same round.
- **The CLI may change** the step, the retry's line or its reasons. Then a round with a broken request refuses, as
  today; a round without one is not affected. Condition 4 of §2.2 is different, because its wordings only ever refuse.
  If an update renames or drops one of them and keeps the step and the retry's line, the round is accepted, and an
  answer continued inside one step, or a model changed by the CLI, is not seen. Nothing in the arm notices that. The
  wordings can be looked up again in the binary of a new version (R9, R14).
- **What a retry does to the model is known from the CLI's own records only** (R9). Like the id and the label, they
  report; they do not prove what the service ran.
- **Two silent connections** in one round cost ten minutes, and a long review may then run into its print timeout. A
  longer timeout is the caller's fifth operand.
- **`git maintenance` in other fixtures.** Only the repository that a cell copies while git may still be working is
  changed. The other `copytree` calls of the suite do not copy a repository with commits.

## Milestones

- [ ] M1: gate approved (both reviewers), gate check run
- [ ] M2: §3 items 1 to 5, V1 to V3
- [ ] M3: §3 items 6 to 8, V4, V5
- [ ] M4: V6 live; DRAFT PR into `alpha`; Jira updated
- [ ] M5: after the promotion, the installed copy checked (§5 item 4)

## Progress Log

### 2026-12-26

- Measured R1 to R14. No file of this repository was changed except this plan.
- Four readers tried to break revision 1, and four others checked what they found. Revision 2 takes in: the answer must
  come after the last break (three of the four found this gap), the closed list of causes, the wordings of R14, one
  early reading of the log, the shown reason and the CLI's own error for a give-up, the masking rule, the fixture names,
  and the cells and rows for each.
- Three readers checked revision 2, one of them by building §2.1 to §2.4 on a copy of the adapter and running cells 1 to
  17 and all nine recorded runs on it. The design held. Revision 3 takes in: which steps have had text is remembered
  over every break, a later answer step without text refuses, the CLI's fallback to another model (R9 was wrong about
  it; COREDEV-3818 filed), the order of the reasons, the masking of URLs with a bracket and of the CLI's own error, and
  the cells and rows for each.
- Two readers checked the changed rules of revision 3, one with the prototype (95 sub-cells green, 48 wrong builds red),
  one with a model of §2.3 over 622,164 generated rounds. Revision 4 takes in: nothing may follow the answer step, a
  tool step included, and it never said `ERROR`; the order of the reasons in §2.2; what counts as text; when lines are
  joined; and the cells and rows for each.
- Gate round 1 on revision 4: Codex asked for changes (one medium point, two low), Gemini approved with notes. Both
  found the same gap: a later step of another type that reuses the answer's `step_index` was not seen. Revision 5 takes
  in: the type and the whole number of a step (§2.3), the address and the attempt number in the grammar (§2.2), a
  control commit that leaves no process behind (§2.6), what a red cell proves (V1), where the test script of V6 lies,
  the limit of condition 4 (§6), and the cells and rows for each. All 17 different recorded lines still match, and all
  28 recorded good streams pass the stricter rule.

## Files Changed

- `docs/planning/COREDEV-3806_AGY_REQUEST_RETRY_PLAN.md` (new)
- Planned: §3

## Testing

§4. Automated: `scripts/tests/test_antigravity_arm.py` (class `A14ABrokenRequestIsRetried` and one preflight cell) and
new rows in `scripts/tests/mutate_antigravity_arm.py`, on recorded fixtures.

## Notes

- The fault proxy and the raw runs stay outside the repository, because the raw logs carry the account's address.

## Review log

| Round          | Gemini             | Codex           | Combined     |
| -------------- | ------------------ | --------------- | ------------ |
| 1 (revision 4) | APPROVE_WITH_NOTES | REQUEST_CHANGES | DISAGREEMENT |
