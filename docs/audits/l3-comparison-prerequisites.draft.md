# Mycelium L3 comparison prerequisites

## Current status — research-activation-1-17

Supersedes the historical remaining-work lists below. Guarded runner, matched
storage/policy callbacks, failure artifacts, accounting, ownership and terminal
score adoption are implemented; 111 mechanical tests pass. Verified Luna receipts:
MY-N0008 b49ada6f5bd56775a1eecd2a; MY-N0009 865ed166e290c2d5a9274bcf.
See l3-runner-interface.md and l3-runner-mechanical-results.json.

The exact two-question/fourteen-trial proposal is preserved at
.lab/research-review/proposals/l3-small-matched-v1.md, with a machine-readable
spec beside it. New public inputs and separate hidden rubrics are frozen under
experiments/l3-small-matched-v1; manifest and rubric schema validation passed.
No scientific inputs were executed. The proposal targets D10/D12 and scoped D13;
D11 equivalence, automatic recovery and score-revision tooling are deferred.

Remaining action: existing watcher files/alignment-checks the exact plan; Astra
reads the actual filed page, completes research_review and checks wiki_gate;
then launches through experiment_service with runtime-seconds 3600 and returns
after one launch verification. Do not duplicate a running/result-pending operation.
No further operator approval or unrelated infrastructure work is requested.

## Historical preparation record

Activation: research-activation-1-8. Preparation only, not a submitted plan.

The authorized evaluator implementation is complete. All four source hashes in
l3-evaluator-mechanical-results.json matched on this wake; its recorded 39 passing
mechanical tests were not rerun without a change. These are infrastructure checks.
The live pipeline guard passed on mycelium. Wiki status had no active or ready
experiment and the implementation handoff remained pending. The existing
personal-mycelium-librarian.service was processing a fresh Luna invocation,
mycelium-luna-b9f11ff4935c486eacde0eb7fcf71ff3; no competing worker was started.
Verify its receipt next wake. This observation is not evidence of completed filing.

## Scientific blocker and decision

D10-D12 lack a matched comparison distinguishing traversal from storage effects.
D13 needs partial temporal facts scored separately from missing dates. L3 permits
a bounded diagnostic while L2 intake and D09 automatic associations remain absent.
Use supplied metadata and links and label that limitation. The comparison informs
whether continued frontier exploration helps and whether learned literal storage
adds value beyond explicit records. No semantic-learning claim is available.

The original runs/005-linked-recall/report.json shows a linked cause answer and a
death-date abstention, but does not establish a storage advantage or held-out
coverage. Its questions remain development inputs, never held-out cases.

## Concrete remaining prerequisites

1. A trace adapter must capture the request-time budgets before the final action.
   mycelium/recall_session.py increments rounds before handling finish; for a
   finished state, remaining invocations are max_rounds - rounds + 1. Each further
   read requires an invocation and a later invocation for finish. Capture failed
   and exhausted attempts too, including their raw outputs.
2. Build the evaluator graph using the same permitted directed edges as frontier:
   the current session excludes older relations. Metadata-only navigation must
   not count as decoded evidence. Synthetic adapter checks must cover boundary
   budgets, filtering, duplicate reads, payload-disabled state and failed decode.
3. Bind explicit-record and learned storage to identical IDs, metadata, graph,
   initial candidates, questions, core interface and read/invocation caps. Cross
   storage with traversal policy; include payload/link ablations and separately
   account for an exhaustive explicit-record diagnostic. Bind the precise policy
   definitions and planned contrasts before plan publication.
4. Freeze new held-out questions and bridge configurations, hidden supporting
   sets and a factual rubric before scientific execution. Keep every answer key
   and researcher context outside fresh experimental gpt-6-luna inputs. Retain
   human adjudications; missing adjudications remain unresolved.
5. Specify D11 session restart checks separately from evaluator snapshot replay.
   Record logical payload, physical weights, metadata, retained originals, time,
   invocation/token/provider costs and model/interface versions; unknown is null.
6. Bind the runner, inputs and evaluator hashes, runtime/resource caps and durable
   result/log locations in the exact plan. The runner must call wiki_gate.guard.
   Submit atomically only when prerequisites are concrete, verify Luna filing and
   alignment, read the filed plan, complete Astra review, and launch exclusively
   through experiment_service. Preserve every failure and file before another plan.

No runner, scientific inputs, provider call, execution gate or historical evidence
was changed in this activation. No plan or successor was submitted. Existing
implementation filing is owned by the watcher; this incomplete draft is not an
additional inbox handoff.

## Activation research-activation-1-9 update

Verified implementation receipt 6c8cc5275ec6f1073ed41566 and current page MY-N0001;
registry audit verified four records and three receipts. The offline trace adapter
is now implemented with seven new synthetic tests; full suite: 46 passed.
See l3-trace-adapter-interface.md and l3-trace-mechanical-results.json. Handoff:
wiki/inbox/l3-trace-integration-activation-1-9.md; receipt remains to be verified
on the next wake. No competing librarian invocation or scientific run was started.

Items 1-2 now have a tested offline adapter. Actual runner wiring, all-attempt
retention, session-level aggregation and initial-retrieval failure handling remain.
Items 3-6 remain prerequisites; no exact plan or successor was submitted.

## Activation research-activation-1-10 update

Verified immutable Luna receipt a651c6b331b86088a34e772f and filed MY-N0002,
including all four trace implementation provenance hashes. Live host/pipeline
checks passed; wiki has no active/ready scientific operation.

Added offline session aggregation in eval/l3_session.py with six synthetic tests.
Full suite: 52 passed. See l3-session-interface.md and
l3-session-mechanical-results.json. Session scoring now retains all supplied
attempts, aggregates navigation and incremental costs (unknown stays null), and
scores final decision evidence/budgets as one trial. Actual runner persistence,
initial retrieval failure records and invocation accounting including failed
provider attempts remain required. Retry policy must be explicit; legacy rounds
alone are insufficient. No scientific runner or core input was changed.

Watcher handoff: wiki/inbox/l3-session-integration-activation-1-10.md. Verify its
immutable receipt next wake; submission is not proof of filing. Matched backends,
held-out inputs/rubrics, D11 restart checks and exact gated plan remain outstanding.

## Activation research-activation-1-11 update

Verified immutable Luna receipt 2413101cd5882a556346c8e1 and MY-N0003,
plus all four recorded session provenance hashes. Registry audit verified six
records and five receipts, with no active scientific operation.

Added eval/l3_initial_failure.py and four synthetic tests: initial retrieval
failures now have an explicit score envelope preserving one trial denominator,
reasons, session identity, supplied artifact references and unknown costs. Unknown
partial retrieval is not scored as empty evidence. Full suite: 56 passed. See
l3-initial-failure-interface.md and l3-initial-failure-mechanical-results.json.
This is offline infrastructure; actual runner persistence and exactly-once terminal
record selection remain required. No provider, scientific input or gate changed.

Handoff: wiki/inbox/l3-initial-failure-activation-1-11.md. Verify the watcher's
immutable Luna receipt next wake. No plan or successor submitted. Remaining work:
runner capture persistence and failed-call caps; matched backends and policies;
held-out inputs/hidden rubrics; D11 fresh-core checks; exact plan and all gates.

## Activation research-activation-1-12 update

Verified immutable Luna receipt 12527c5d098d2b083883c67c, MY-N0004 and all four
initial-failure provenance hashes. Registry audit verified seven records and six
receipts; no scientific operation active. Live pipeline guard passed on mycelium.

Added offline counted-trace adapter, separating all provider attempts from legacy
successful rounds. Four new synthetic tests; full suite 60 passed. See
l3-counted-trace-interface.md and l3-counted-trace-mechanical-results.json.
This corrects evaluator invocation opportunities after failed calls, but does not
enforce dispatch or persist a ledger. The runner still needs durable reservations,
consistent request budgets, last-slot read enforcement, artifact binding and one
terminal record. Matched backends, held-out inputs/hidden rubrics, D11 checks and
exact plan/gates remain outstanding. No scientific or frozen-core invocation.

Watcher handoff: wiki/inbox/l3-counted-trace-activation-1-12.md. Verify its immutable
Luna receipt next wake; submission is not filing. No successor or plan submitted.

## Activation research-activation-1-13 update

Verified immutable Luna receipt 3261ede45291bf631bdb50e8, filed MY-N0005 and
all four counted-trace provenance hashes. Live pipeline running on mycelium;
initial wiki status had no active or ready scientific operation.

Added offline eval/l3_journal.py: SQLite durable reservations, corrected request
budgets, inline hashed captures/outcomes, retained partial failures and one terminal
record per session. Twelve new synthetic tests; full suite 72 passed. Command,
log and hashes: l3-journal-mechanical-results.json. See l3-journal-interface.md
for the API and limits. No provider call, scientific run or gate modification.

Actual gated runner wiring remains: dispatch only new committed reservations,
enforce allow_read before decoding, persist raw output promptly, terminate recovered
interruptions and map journal envelopes into session/initial-failure scoring. Abort
on first failure is the journal policy; changing this requires explicit design and
checks. Hashes bind inline content, not external file identities or provider delivery.
Matched backends/policies, held-out inputs/hidden rubrics, D11 fresh-core checks,
exact plan, Luna alignment and Astra review remain prerequisites.

Watcher handoff: wiki/inbox/l3-journal-activation-1-13.md. Verify the immutable
Luna receipt next wake; submission is not filing. No plan or successor submitted.

## Activation research-activation-1-14 update

Verified receipt 64c2dd893ad32aa4ad63ef07, MY-N0006 and prior journal hashes.
Added output staging, explicit interruption recovery and terminal journal scoring;
seven new synthetic checks, full suite 79 passed. See
l3-journal-recovery-interface.md and l3-journal-recovery-mechanical-results.json.
These APIs still require runner adoption, guarded dispatch, pre-decode enforcement,
external artifact verification and supervisor ownership checks. All scientific
prerequisites above remain. Watcher handoff:
wiki/inbox/l3-journal-recovery-activation-1-14.md; verify Luna receipt next wake.
No provider call, scientific run, plan or successor submitted.

## Activation research-activation-1-15 update

Verified immutable Luna receipt 92f68d15ecdee19ed43696b5, filed MY-N0007 and
all prior recovery source hashes. Host mycelium and live pipeline checks passed;
no active or ready scientific operation was reported.

Added offline dispatch integration with ten synthetic tests, including actual
recall_session callbacks. Full suite: 89 passed; command/log/hashes are in
l3-dispatch-mechanical-results.json. Reservations precede dispatch, action returns
are staged before application, allow_read gates recall, and external artifacts are
checked at boundaries. Provider exceptions retain unknown delivery; interruptions
are never automatically retried or recovered. See l3-dispatch-interface.md.

The scientific entry point remains unfinished: guard wiring, initial retrieval and
identity creation, raw provider failure artifact binding, cost/version capture,
terminal score persistence and supervisor ownership checks are still required.
Matched backends/policies, held-out inputs and hidden rubrics, D11 checks and exact
plan/alignment/review remain outstanding. No scientific/core call, plan or successor.
Watcher handoff: wiki/inbox/l3-dispatch-activation-1-15.md; verify its immutable
Luna receipt next wake. Existing watcher owns filing.

## Activation research-activation-1-16 update

Host and live pipeline checks passed. Initial wiki status showed no active or ready
scientific operation; l3-dispatch-activation-1-15.md remained pending filing, so no
new receipt is claimed. The existing watcher retains exclusive filing ownership.

Added evaluator-only terminal score persistence and seven synthetic checks. Full
suite: 96 passed, exit code 0; command/log/hashes are recorded in
l3-score-persistence-mechanical-results.json. Scores bind the exact terminal journal,
rubric, adjudication, accounting, search cap and evaluator hashes; conflicting writes
are rejected. See l3-score-persistence-interface.md for limits. No scientific/core
call, gate change, exact plan or successor. The prior 89-test suite was rerun because
journal and scoring integration changed.

Remaining runner work: guard wiring and journal identity before initial retrieval;
provider raw/failure artifact binding; costs/model/interface versions; immutable
inputs and exclusive session ownership; supervisor-confirmed termination before
recovery; adoption of terminal score persistence. A separate versioned workflow is
needed for subsequent adjudication of initially unresolved scores. All matched
comparison, held-out, D11 and plan/alignment/review prerequisites remain.
Watcher handoff: wiki/inbox/l3-score-persistence-activation-1-16.md. Verify this and
the preceding dispatch handoff's immutable Luna receipts next wake.
