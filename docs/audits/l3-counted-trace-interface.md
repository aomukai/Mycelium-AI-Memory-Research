# L3 counted trace interface

Offline infrastructure, activation research-activation-1-12.

`eval.l3_counted_trace.complete_counted_trace` wraps the existing trace adapter.
`attempts_before` is the durable ledger count of all previously reserved provider
calls, including failed calls, excluding the current call. It must be an integer
at least as large as persisted session rounds and below max_rounds. Each trace
accounts for one provider attempt. Other unspecified costs remain unknown in
session aggregation. Raw response, partial evidence and failures are preserved.
The evaluator remaining invocation budget uses max_rounds minus attempts_before.
A still-running final allowed attempt becomes budget_exhausted; a finish remains
legal and a failure retains its failure status. Original captures are not mutated.

This is an offline accounting helper, not a dispatcher or a recovery mechanism.
It trusts the supplied count. The future runner must reserve calls durably before
dispatch, enforce caps including failures, use consistent request-time budgets,
and prohibit a final-slot recall from decoding another cell when no finish slot
remains. This helper cannot retroactively prevent an illegal decode or verify the
completeness of a caller-supplied ledger. Actual core requests were not changed.
Durable capture/artifact binding and exactly one terminal record remain required.
No D11 fresh-core equivalence, retrieval performance or storage benefit is shown.

Four synthetic tests cover changed premature-stop classification after failures,
last-slot finish/exhaustion, failed raw-output preservation and invalid accounting.
The full suite passed 60 tests. Command, elapsed time, source hashes and complete
output are in l3-counted-trace-mechanical-results.json and its referenced log.
No scientific execution or frozen-core invocation occurred.
