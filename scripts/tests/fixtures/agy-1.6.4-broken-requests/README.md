# Broken requests of the Antigravity CLI, recorded (COREDEV-3806)

Eight real runs in which the connection to the service broke. In six the fault ended and the CLI recovered; in two it
did not, and the CLI gave up.

- CLI: Antigravity CLI (`agy`) 1.6.4 on macOS (arm64), model `gemini-4-neon-xhigh`, `--output-format stream-json`.
- Recorded on 2026-12-26 in scratch directories, one run for each `<kind>`. The task was a short text about two
  invented files.
- The flags were those the review adapter builds: `--print`, `--model`, `--effort`, `--mode plan`, `--sandbox`,
  `--settings`, `--output-format`, `--print-timeout` and `--log-file`.
- A local CONNECT proxy broke the connection on purpose. It never looked into the TLS stream.

## Files

The lines were copied by a script, never typed. Do not edit or format them; a new recording is a new directory.

- `<kind>.stream.txt`: lines of the run's event stream (JSON lines; `.gitignore` ignores `*.jsonl`), in stream order:
  every `error_message` event, every `agent_response` event whose state is `ERROR` (an answer cut in the middle), and
  the `result` event, which is the last line. `reset-mid-answer` and `idle-timeout-after-read` hold every
  `agent_response` event of their run, so their recorded answers are whole: the pieces (`text_delta`) after the last
  `error_message` event join to exactly `result.response`.
- `<kind>.agylog.txt`: every `Run: attempt N failed (…), retrying in …` line of the same run's CLI log. The stream does
  not carry the reason.
- `<kind>.stderr.txt`: the CLI's whole stderr. The six recovered runs wrote none.

| `<kind>`                                   | Source run             | Lines of the run's stream | Lines of the run's log | Exit code of the CLI |
| ------------------------------------------ | ---------------------- | ------------------------- | ---------------------- | -------------------- |
| `idle-timeout-first-request`               | `r02-stall-turn1`      | 3, 102                    | 145                    | 0                    |
| `idle-timeout-after-read`                  | `r05-stall-after-read` | 3, 6, 7, 10-106           | 146                    | 0                    |
| `idle-timeout-mid-answer`                  | `r06-stall-midanswer`  | 50, 51, 142               | 152                    | 0                    |
| `reset-mid-answer`                         | `r03-reset-midanswer`  | 3, 6, 9-139               | 148                    | 0                    |
| `eof-mid-answer`                           | `r08-close-midanswer`  | 37, 38, 129               | 148                    | 0                    |
| `reset-then-refused-then-reset-mid-answer` | `r09-two-windows`      | 3, 4, 27, 28, 125         | 145, 146, 150          | 0                    |
| `refused-until-the-cli-gives-up`           | `r04-refuse-all`       | 3-12                      | 145-152                | 3                    |
| `idle-timeout-until-print-timeout`         | `r07-stall-all`        | 3-6                       | 145, 148, 150          | 3                    |

## Left out

- Every other event of the stream: `init`, `user_input`, the `tool` steps and, outside the two whole recordings, the
  other `agent_response` events. No file is a whole stream.
- Every other line of the CLI's log. The logs carry the account's address.

## Masked

- The conversation id, in every event.
- The id inside `error_id`, in `refused-until-the-cli-gives-up.stderr.txt`.

Both read `00000000-0000-4000-8000-000000000000`. Nothing else was changed, added, removed or put in another order.

## What a real failure would show differently

- `proxyconnect tcp:` before `dial tcp …` comes from the proxy. The adapter gives the CLI no proxy variable.
- The address `127.0.0.1:<port>` is the proxy's, or the CLI's own end of the connection to it.
- The wording of the idle timeout, `request failed: stream idle timeout (5m0s): context deadline exceeded`, was
  compared with one real outage round only (2026-12-23, CLI 1.6.3), and is the same there. The log of the other round
  of that outage ends before such a line, so its cause is not on record.

Not recorded here: a 503 or another HTTP error from the service, a quota stop, a sign-in fault, a content block, and
nine idle timeouts in a row.
