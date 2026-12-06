# Mycelium L3 session aggregation

Activation research-activation-1-10. Offline synthetic infrastructure only.

`eval.l3_session.score_session` consumes an ordered, complete list of trace-adapter
attempts, an evaluator-only rubric, explicit `initial_accounting`, and optionally
retained human adjudication. It returns one trial score plus deep copies of all
attempts and initial accounting. No execution entry point or provider is added.
Never send this evaluator output, graph capture, rubric or adjudication to a core.

Final scoring uses the last attempt's evidence, response and request-time budgets.
Navigation exposures are concatenated across attempts, with unique visits reported
separately. Evidence lists are cumulative and therefore are not concatenated.
Earlier failures remain in the score's failure list even when a later answer
succeeds; each raw response and per-attempt accounting remains in `attempts`.
A last failed attempt yields a failed trial. Running sessions are rejected for
final scoring; their logs must still be persisted. Attempts after finish or budget
exhaustion, policy changes and evidence loss are rejected. This is structural
validation, not proof that the caller retained every attempt or matched identities.
The runner must bind a session identifier and capture/state hashes in its manifest.

Additive accounting fields are elapsed_seconds, core_invocations, input_tokens,
output_tokens, provider_cost and weight_bytes_read. Supply nonnegative finite
increments for initial retrieval and each attempt, not cumulative snapshots.
Use explicit zero only when known; any omitted or null phase makes that total
null. Currency and timing conventions must be fixed by the future plan. Storage
snapshots, metadata sizes, model/interface versions and retained-original sizes
belong in the runner manifest, not additive accounting. Raw accounting stays
available for audit. The function cannot establish measurement completeness.

The runner must count failed provider attempts against its invocation cap;
legacy persisted rounds alone do not count parse/provider failures. Retry policy
and adjusted decision-time budgets must be frozen before scientific execution.
Initial retrieval failure before an attempt exists still needs a separate failed
trial record. This helper intentionally rejects an empty log rather than inventing
zero retrieval or cost. It does not implement retry policy, persistence, initial
failure capture, explicit-record storage or D11 fresh-core restart checks.

Six new synthetic tests cover retries as one trial, failure retention, cumulative
navigation, final evidence/budgets, unknown costs, invalid costs and invalid session
sequences. These are infrastructure checks, not evidence of memory performance.
