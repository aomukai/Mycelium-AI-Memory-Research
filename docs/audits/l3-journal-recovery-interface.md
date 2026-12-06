# Mycelium L3 output retention and terminal scoring

Activation research-activation-1-14. Authorized synthetic infrastructure only.

Journal.record_response commits a hashed JSON-compatible provider return before
parsing/application. Identical repeats are idempotent; conflicting replacements,
wrong reservations and writes after termination fail. complete rejects a raw
response different from the committed return. Existing journals without received
fields remain readable; legacy callers may still complete without staging output.
The future runner must call record_response immediately on return. A crash before
that commit still leaves output unknown. No provider delivery guarantee is made.

Journal.recover atomically terminates unfinished sessions without applying outputs
or redispatching reservations. Existing terminal records remain unchanged. The
supervisor MUST first establish that the original worker has stopped; this API
cannot detect process ownership. Recovery is abort-on-interruption, not continuation.
The full journal retains captures, staged output and partial completed outcomes.

score_journal verifies persisted hashes and maps completed terminal traces through
score_session, or zero-attempt failures through score_initial_failure. Interrupted
or invalid transitions without a matching final trace produce one failed trial
with unresolved evidence/stopping scores and unknown aggregate costs. Known phase
costs and partial evidence remain in retained_journal; no uncertain reservation is
reported as a known delivered call. reservation_count is separate. Hidden rubrics
and adjudications remain evaluator-only and are never part of captured requests.
Zero-attempt interruption is currently classified as initial retrieval failure;
it cannot distinguish failure before retrieval starts from during retrieval.

Seven synthetic tests cover crash after output commit, reopen recovery, idempotence,
output mismatch/corruption, current-reservation validation, successful terminal
scoring, initial/invalid failures and interruption between completed attempts.
They do not establish D11 fresh-core equivalence or scientific performance.

Remaining runner work: guarded entry point, provider dispatch from only newly
committed reservations, pre-decode allow_read enforcement, external input hash
verification, supervisor ownership checks, durable service receipt and cost/version
capture. No provider adapter, execution gate or historical evidence changed.
