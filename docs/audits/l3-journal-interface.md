# Mycelium L3 durable attempt journal

Activation research-activation-1-13. Offline infrastructure; no dispatch or CLI.

`eval.l3_journal.Journal` stores session identities, captures, raw JSON-compatible
responses, partial states, counted traces and terminal records inline in SQLite.
Artifacts carry SHA256 of canonical JSON. Reads verify these hashes; they detect
accidental artifact changes, not malicious rewriting of both content and hashes.
Caller-supplied identity describes inputs/configuration; actual external file hashes
still need runner verification. The journal is evaluator-side data, never core input.

Create each session once before initial retrieval. `reserve` commits a numbered
attempt before returning, derives invocation budget from all reservations, checks
state continuity and blocks simultaneous/uncertain reservations. SQLite IMMEDIATE
transactions with synchronous FULL serialize competing writers. A final-slot
request has zero reads. The future gated runner must use only the returned request
and call `allow_read` before decoding. `complete` also detects forbidden decoding,
but cannot undo a read performed by a caller that bypasses that precondition.

`complete` retains raw output and partial state, derives a counted trace and writes
a terminal record atomically for finish, failure or exhaustion. Invalid transitions
retain supplied data with a validation failure and no invented trace. Ordinary
running attempts can continue. This API uses abort-on-first-failure; no automatic
retry is implemented. A reserved interrupted attempt counts even when delivery is
unknown. `terminate` records initial failure or interruption, including supplied
partial state/output; identical repeated termination is idempotent. Conflicting
terminal records, duplicate completions and additional dispatch reservations after
termination are rejected. Pending reservations remain visible after interruption.

The future runner must promptly persist returned output, call termination after
recovery, map terminal envelopes into session/initial-failure scoring and capture
costs/versions. A crash between provider output and journal completion can lose
uncaptured output; mark it unknown. Exactly one persisted terminal record is an API
invariant, not a guarantee every crashed process eventually creates one. This is
not exactly-once provider delivery, durable service supervision, power-loss fault
injection or D11 fresh-core equivalence. Database schema migration and cross-host
writers are outside this helper's contract. No gate or core request code changed.

Twelve synthetic tests cover reopen recovery, competing reservations, final-slot
finish/exhaustion/read rejection, raw failure and partial-state retention, initial
failure, terminal idempotence, duplicate completion, hash corruption, invalid caps,
state continuity and transaction rollback. Full suite output and provenance are
preserved in l3-journal-mechanical-results.json and its referenced log. These
checks supply no scientific retrieval, semantic learning or storage comparison.
