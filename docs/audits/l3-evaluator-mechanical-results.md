# Mycelium L3 evaluator implementation — mechanical results

Activation: research-activation-1-7. Host: mycelium. Date: 2026-09-26 JST.
Classification: synthetic infrastructure verification, not scientific results.

The operator's explicit implementation authorization replaces the previous TODO's
request for legacy modify_code authorization. Implementation used the research
action. No scientific experiment or frozen-core invocation was launched.

## Change and verification

Added the pure offline scorer `eval/l3_coverage.py`, 17 synthetic tests in
`tests/test_l3_coverage.py`, and `docs/audits/l3-evaluator-interface.md`.
No existing runtime, gate, provider input, historical evidence or sealed weights
were edited. No scientific CLI was introduced.

Initial focused command:
`.venv/bin/python -m unittest discover -s tests -p test_l3_coverage.py -v`
passed 15 tests in 0.039 seconds before the final two cases and summary function
were added. Final command:
`.venv/bin/python -m unittest discover -s tests -v`
passed all 39 tests in 1.758 seconds, including the final 17 evaluator cases and
22 existing regression checks. Exit code 0; no test failures observed.

The cases cover one/multi-hop bridges; unique decoded coverage; alternative and
joint supporting sets; partial year versus missing exact date; fabricated
citations; correct unsupported guesses; unsupported extras; no relevant records;
cycles; directed/disconnected graphs; read and invocation budget boundaries;
disabled links/payload; malformed, truncated and failed trials; absent/stale or
ambiguous adjudications; oracle-cap uncertainty; and persisted scorer replay in
a fresh Python process. Costs remain unknown where not supplied. No paid model
call was made. The fresh-process case is evaluator replay, not scientific D11
session-restart evidence.

Current wiki gate check: revision 2, active null, ready empty. Live pipeline check
through training.pipeline_control.require_running succeeded on mycelium.
Infrastructure fixture tests are excluded from scientific evidence retrieval.
An attempted Git status check found that this project root has no Git repository;
no parent search or Git-based provenance claim was made. File hashes are retained
in `docs/audits/l3-evaluator-mechanical-results.json` instead.

## Limits and next step

The scorer trusts explicitly retained human factual adjudications and reviewed
support annotations. It does not resolve free-text semantics automatically. Its
offline graph oracle uses a documented one-read-per-invocation model and an
explicit state cap; inconclusive oracle outcomes stay null. A future trial runner
must construct decision-time traces with the same permitted graph and budgets.
No session adapter, held-out scientific input set or exact executable comparison
plan was created in this authorized implementation step.

The scientific blocker remains the lack of a matched test separating traversal
benefit from learned storage benefit. The intended comparison crosses traversal
policy with learned versus explicit-record storage under equal metadata, graph,
questions and budgets, plus payload/link ablations and a separately costed
exhaustive explicit-record diagnostic. This informs whether to continue frontier
search and whether learned storage contributes beyond explicit records. L2 intake
and automatic associations remain unresolved; no semantic-learning claim follows.

Hand off this infrastructure finding to the existing Luna watcher. Verify its
actual receipt on the next wake. Prepare the exact Mycelium comparison only after
the remaining runner/input prerequisites are concrete; obtain Luna alignment,
read the filed plan, complete Astra review, then use experiment_service with an
explicit runtime cap and durable receipt. Existing gates remain mandatory.
