# Mycelium L3 coverage evaluator — preparation draft

Activation: research-activation-1-5
Source campaign: campaign-1-which-memory-learning-step-should-we-validate-ne-v1
Status: scoring design only; not an executable plan, aligned proposal or result.

## Verified foundation

Bootstrap receipt 5d9276569b051b45a75129be was verified with historical page checking disabled because the audit superseded two pages. Audit receipt 9f66d71e977625ecb08b6cfb and both current page hashes were verified through wiki_gate.check_receipt. Luna owns both receipts. Registry revision 2 has no active or ready experiment. Read the research objective, D10-D12 rows and L3 prerequisite/acceptance sections. L3 acceptance includes held-out questions, bounded multi-hop search, provenance, temporal accuracy, honest unknowns and payload/link ablations. L2 automatic intake and D09 automatic associations remain unresolved; use explicitly supplied records and links for this bounded diagnostic.

Original supporting evidence inspected: runs/005-linked-recall/report.json and death-date/request-00.json. Their hashes match the filed audit. The death-date case has four reads remaining and no exact day/month in the relevant m10 record. It cannot measure answer loss caused by early stopping. Original report and request are development evidence, not held-out inputs.

## Blocker and implementation decision

D10-D12 require distinguishing missing evidence from unsupported or incomplete answers and legitimate unknowns. Compare stopping and traversal policies to decide whether to continue searching an unpromising frontier. Literal learned storage needs an explicit-record alternative to isolate its contribution. D11 needs separate process-restart equivalence checks, not an inference from answer quality.

## Scoring contract to implement and mechanically test

Keep a hidden evaluator manifest outside every core request. For each question annotate relevant evidence IDs, required answer facts, alternative minimal supporting sets, unavailable requested details and admissible partial temporal facts. Human-reviewed annotations must distinguish relevance from sufficiency. Do not score free-form semantics by substring or citation presence alone; use an explicit factual rubric with retained adjudications, marking ambiguous responses unresolved.

1. Coverage: unique relevant payload IDs actually decoded divided by all annotated relevant IDs. Report null when that denominator is zero. Metadata visits and citations alone do not count. Report navigation visits separately.
2. Sufficiency: whether any complete supporting set is contained in decoded evidence. This is separate from all-relevant coverage, so redundant evidence cannot turn a supported answer into failure.
3. Supported complete answer: all required answer facts are correct, supported by decoded evidence and valid citations, without unsupported extra assertions. Report factual completeness and unsupported assertions separately. A lucky correct answer without retrieved support fails support.
4. Unknowns: distinguish unknown relative to retrieved evidence from unknown in the full store. Abstention on an answerable question after failed retrieval is evidence-relative caution plus an end-to-end miss. For partial temporal evidence, score the supported year independently from the unavailable exact date. Never infer event time from recording time.
5. Premature stopping: only voluntary finish with a relevant unread node reachable under remaining legal reads AND enough core invocations to retrieve and produce a final answer. Compute reachability offline with the actual permitted directed graph; do not expose the oracle to the core. Report separate reachable-coverage and reachable-answer-sufficiency opportunities. Budget exhaustion, disconnected evidence and disabled links are distinct outcomes. An irrelevant frontier tag does not prove irrelevance beyond that node.
6. Failures: preserve malformed outputs, adapter failures, truncation, budget exhaustion and missing adjudications. Report denominators and reasons; never silently drop failed trials.

Mechanical cases must include: one-hop and multi-hop answerable bridges, exact-date absent but year present, no relevant records, duplicate visits, alternative supporting sets, fabricated citations, correct unsupported guesses, cycles, disconnected targets, read-budget boundary, invocation-budget boundary, link-disabled ablation and resumed state equivalence. These are synthetic infrastructure checks, never scientific evidence.

## Comparison and accounting requirements

Pair explicit records and learned payloads under identical metadata, graph, questions, frozen gpt-6-luna interface, initial candidates and read/invocation caps. Cross storage with traversal policy; otherwise a graph benefit can be misattributed to weights. Include payload and link ablations. A separately costed exhaustive small-store explicit-record diagnostic establishes evidence availability; it is not a budget-matched winner. Hold out questions and bridge configurations before scientific execution; do not recycle the manual pilot as held-out data.

Record physical storage, logical payload bytes, metadata bytes where measurable, elapsed time, core invocations, available tokens/provider cost, and model/interface versions. Unknown cost stays null, never zero. Shared metadata and retained originals must be labelled separately. No semantic-learning, compression or general scaling claim follows from exact decoding.

## Pending work and gate sequence

Implement pure scoring functions and meaningful mechanical tests before any exact plan publication. Then bind the executable command, inputs, evaluator and adapter hashes, comparisons, resource caps and runtime cap in a stable plan; submit atomically through the existing Luna watcher. Read Luna's actual filed plan and alignment, complete Astra RESEARCH_REVIEW, and launch only if authorized through training.experiment_service. No successor rollover or scientific launch is requested by this draft. Current allowed actions do not include modify_code or launch_experiment; this activation performs research preparation only.
