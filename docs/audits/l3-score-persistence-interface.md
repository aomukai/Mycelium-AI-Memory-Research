# Mycelium L3 terminal score persistence

Activation research-activation-1-16; synthetic infrastructure only.

`eval.l3_journal_score.persist_terminal_score` scores a terminal journal locally
and calls `Journal.persist_score` to retain one score per session in SQLite FULL
transactions. The record contains the result, exact retained terminal snapshot,
hidden rubric, adjudication (including null), initial accounting, search cap and
hashes of the scoring modules. `Journal.saved_score` verifies the record hash and
its binding to the current journal. Identical writes are idempotent; conflicting
results or scoring inputs are rejected, including concurrent competing writers.
Nonterminal sessions cannot be scored. Existing journals acquire the score table
without modifying existing session records. Unknown costs remain unknown.

The score table is evaluator-only: never pass this database or its hidden scoring
inputs to a frozen core. Dispatch continues to receive only the committed request.
This is corruption detection and API-level overwrite prevention, not protection
against a writer able to alter both values and hashes. Code hashes identify disk
files; the eventual gated runner must keep code and inputs immutable for its entire
lifetime. No new CLI, provider invocation, scientific entry point or gate change.

Seven synthetic tests cover reopen/idempotency, nonterminal/wrong-snapshot refusal,
changed scoring input refusal, finished answers with missing adjudication,
conflicting concurrent writers, corrupted score detection, and changed journal
binding. Results/log/hashes are in l3-score-persistence-mechanical-results.json.

Runner adoption remains required. Recovery must establish original worker
termination externally; this helper never recovers or redispatches. Persist only
a declared initial scoring artifact: later human adjudication requires a separately
designed versioned workflow rather than overwriting an unresolved score. Scientific
comparison still requires matched storage/policy alternatives, frozen held-out
inputs and rubrics, separate D11 fresh-core checks, exact Luna-aligned plan,
Astra review and experiment_service launch with runtime cap and durable receipt.
