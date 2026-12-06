# Mycelium L3 trace adapter

Activation research-activation-1-9. Synthetic infrastructure only.

`eval/l3_trace.py` adds two offline integration functions. It does not change
recall behavior, invoke a provider, or add a scientific entry point.

Call `capture_decision(store, state)` immediately before a recall-session decision
while the state is running. It copies the exact request and decision-time budgets
and reads the directed graph from metadata, excluding `older` relations as the
current session frontier does. Disabled links produce an empty edge set. This
capture contains the full graph and session metadata: it is evaluator-only and
must never be passed to a core. Only the original session request goes to a core.

After the attempt, call `complete_trace(capture, persisted_state, raw_response,
failures=..., accounting=...)`. Retain the capture and trace for every attempt.
Provider, parsing, validation and decode errors must be supplied as failure reasons;
the adapter does not catch execution exceptions or persist artifacts itself.
Failures override the status to failed even when the session remains running.
Raw output, including malformed strings, is copied unchanged. Successfully decoded
IDs come only from saved evidence whose text is non-null. Frontier visits and
attempted reads do not establish decoding. Input objects are copied, not mutated.

The returned trace describes one attempt. Use a terminal attempt for final answer
and premature-stopping scoring. Intermediate running traces are for the retained
attempt log; their reachability output is not a final decision score. Navigation
IDs represent that attempt's frontier exposure, not total session visits. A future
runner must retain all captures and aggregate exposures and costs across attempts,
without counting attempts as independent scientific trials. Initial retrieval
failure before a running state exists needs a separate failed-trial record.

No annotations, answer keys, rubrics or human adjudications are accepted by the
adapter. It applies the existing session policy only; it is not an implementation
of future task permissions. A future harness with a different permitted graph
must update this contract and its tests before use. No scientific runner, held-out
inputs, explicit-record backend or D11 fresh-core restart measurement is included.
