# Guarded L3 comparison integration — activation 1-17

Implemented the authorized minimal scientific runner preparation and matched
backend integration. No scientific execution or model invocation occurred.
111 synthetic mechanical tests pass; the exact command, log, source hashes and
development failures are preserved in l3-runner-mechanical-results.json.

`eval.l3_runner.run_trial` calls the existing gate, acquires exclusive trial
ownership, creates journal identity before retrieval, retains initial failures,
uses committed dispatch reservations, binds provider artifact hashes and persists
terminal scores. It never recovers or retries. Interruptions leave pending state
for supervisor inspection. The guard is rechecked before each provider call.

`mycelium.luna_core` retains partial stdout/stderr and invocation identity on
timeout/interruption without changing the experimental prompt, model, sandbox or
effort. Recognized completed-turn usage is recorded; unsupported costs remain null.
`Journal.bind_provider_artifacts` binds immutable raw-file references to a pending
reservation. `dispatch_attempt` now accepts incremental accounting and retains
accounting failures. Hidden scoring data never enters provider requests.

`eval.l3_comparison` is the guarded command. It builds separate learned and
explicit databases with shared metadata/graph, uses callback-injected read-only
backends, crosses storage with graph policy, adds payload ablations and a separate
exhaustive diagnostic. Existing recall_session defaults remain intact; optional
opener/initial_links parameters enable the matched comparison. Physical byte
counters are removed only from a deep-copied core request, not evaluator state.

The complete-command synthetic test caught shared request/state aliasing in that
counter removal; this was fixed before plan publication. A test-only missing
temporary directory was also corrected. No scientific input was used in these
tests and no scientific failure is concealed as a mechanical test.

Known limits: file hashes are checked at boundaries, not adversarial filesystem
immutability; no automatic recovery; no later score overwrites; no D11 equivalence
claim. A service interruption may leave nonterminal journals and must be diagnosed
and filed without redispatch. Semantics are unresolved absent retained adjudication.
New frozen inputs and the exact proposal live under experiments/l3-small-matched-v1
and .lab/research-review/proposals/l3-small-matched-v1.md. They require Luna's exact
alignment/filing and Astra's subsequent review before experiment_service launch.
