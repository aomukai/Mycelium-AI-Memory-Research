# Mycelium L3 dispatch integration

Activation research-activation-1-15; synthetic infrastructure only.

`eval.l3_dispatch.dispatch_attempt` connects the existing journal to supplied
capture, dispatch, apply and saved-state callbacks. It dispatches only a newly
committed reservation, passes only its request (not the full graph or identity),
commits the returned action before validation/application, checks allow_read before
calling apply for recall, and commits one outcome. It uses the journal's corrected
budgets, including zero available reads on the last invocation. The existing
recall_session.advance callback provides adjacency and citation validation.

Journal identity must include external_artifacts mapping relative filenames to
SHA256. Files are verified before capture, before reservation and before application;
resolved paths must remain within the supplied project root. These boundary checks
are not filesystem locking. Scientific callers must use the canonical project root
and immutable inputs, and establish exclusive worker ownership of the session.

Dispatch returns a JSON-compatible action object, matching the current LunaCore
interface. Non-object returns are retained and marked malformed. Provider errors
retain the reservation and unknown delivery, without inventing an exact invocation
count. Process interruptions propagate without automatic recovery or redispatch.
A failure reading saved state retains the response and an unresolved trace. Terminal
scoring remains the separate evaluator-only score_journal step; hidden rubrics are
never arguments to dispatch_attempt.

Ten synthetic tests cover transaction ordering and request isolation, terminal
scoring, final-slot enforcement, malformed outputs, uncertain provider failure,
interruption without retry, modified artifacts before/after dispatch, symlink escape,
state/application failures, and actual recall_session callbacks reading then finishing.
The full suite result and hashes are in l3-dispatch-mechanical-results.json.

This is an offline integration helper, not a scientific execution entry point or a
complete experiment runner. It imports no provider and exposes no CLI. A future
runner must call wiki_gate.guard under experiment_service, create identity before
initial retrieval, bind all inputs/code and model/interface versions, capture costs,
and persist terminal scores. Supervisor ownership/termination checks and durable
launch receipts remain required. LunaCore currently parses output before returning;
provider-side raw text and failure artifact references still need binding to this
journal. No claim of provider delivery guarantees, D11 equivalence, retrieval
performance, learned-storage benefit or semantic learning follows from these tests.
