# Mycelium L3 offline evaluator interface

Implementation: `eval/l3_coverage.py`. Mechanical fixtures:
`tests/test_l3_coverage.py`. These are infrastructure, not scientific evidence.
The module has no execution CLI or provider calls. A future scientific entry point
must call `training.wiki_gate.guard` and use every existing execution gate.
Nothing in this implementation authorizes a scientific run.

## Inputs and separation

`score(rubric, trace, adjudication=None)` takes JSON-compatible dictionaries and
returns a JSON-compatible score without changing its inputs. Persist all three
inputs with trial IDs outside core-accessible requests. `digest` uses canonical
JSON, SHA256, UTF-8, sorted keys, compact separators and unescaped Unicode.

The hidden rubric has `nodes` (all legal store IDs), `relevant_ids`, `facts`
(fact ID to alternative nonempty supporting-ID lists), `required_facts`,
`answer_support_sets` (alternative jointly sufficient sets), and
`unavailable_details` (requested details absent from the full store). Facts can
include admissible partial temporal facts. Annotators must human-review these
sets: the validator checks structural consistency, not their semantic truth or
exhaustiveness. An empty answer-support list means no annotated available answer;
empty support sets are rejected. Requested unavailable details are separate from
required available facts. Recording dates never supply event-date facts implicitly.

The trace has `read_ids`, `decoded_ids`, `navigation_ids`, `permitted_graph`,
`remaining_reads`, `remaining_invocations`, `links_enabled`, `payload_enabled`,
`status`, `response`, `failures` and optional `accounting`. Arrays can preserve
duplicate visits, while coverage counts unique decoded payload IDs. Metadata
visits and citations do not count as decoded evidence. `permitted_graph` is the
actual directed graph after relation/access filtering, not the raw graph.
Every read node exposes its permitted outgoing edges; navigation-only visits do
not expose extra edges. This models one new payload read per recall invocation.

Budgets describe the instant BEFORE the final decision, including the invocation
that chooses finish. Reading one more node and answering needs two invocations.
For a finished legacy recall-session state, derive remaining invocations as
`max_rounds - rounds + 1`; remaining reads are `max_cells - len(evidence)`.
The session's filtered frontier excludes `older` relations; an integration must
apply that same filter to the whole offline graph. Do not pass raw session state
directly: it is not this interface. No session adapter or scientific runner has
been added in this change.

Adjudication retains reviewer, rationale, verdict (`resolved` or `unresolved`),
`response_sha256`, `rubric_sha256`, `complete_assertion_inventory`, `assertions`
and `abstained_details`. Each assertion has `fact_id`, boolean `correct` and
`citations`. Every factual extra must appear, including false or unannotated
assertions. An assertion needs a complete fact-support set within its citations,
and those citations must occur in the response and decoded evidence. No substring
matching is performed. The reviewer attests that the inventory covers the whole
response; the scorer cannot independently certify an adjudicator's semantics.
Missing, stale or ambiguous adjudications produce null answer scores with reasons.
The retained response uses the recall-session finish format: action, answer,
evidence_ids and unresolved. Failed raw outputs remain in the trace even when
they do not match that format.

## Outputs and limits

Coverage, sufficiency, factual completeness, unsupported assertions, supported
complete answer and detail-level unknowns are separate. Correct guesses count
toward factual completeness but fail evidence support. Available details withheld
after failed retrieval are evidence-relative caution and end-to-end misses.
Unavailable exact dates can be honestly withheld while a supported year succeeds.
No relevant records means null coverage with an explicit zero denominator.

The stopping oracle enumerates reachable read sets, handling cycles and shared
bridges. Joint sufficiency must fit one legal sequence, not a union of separately
reachable nodes. It returns separate coverage and answer opportunities and labels
read/invocation limits, disabled links/payloads and disconnected relevant evidence.
Only `finished` traces receive a premature-stop verdict. At the default 100,000
state cap, unproved opportunities are null, not false. Proven opportunities remain
true. This bounded exhaustive oracle is suitable for small-store diagnostics;
its cost is evaluation overhead, never core search cost.

`summarize` retains all trials in its denominator, explicitly separates unresolved
answer scores, and retains failure reasons. Costs and model/interface versions
belong in `accounting` and are carried through without inventing unknown values.
Keep physical weights, logical payload, metadata, retained originals, elapsed time,
invocations, token usage and provider cost separate; unknown cost must be null.

The fresh-process test verifies evaluator snapshot replay only. It does not prove
D11 recall-session restart equivalence, core behavior, learned-memory utility,
automatic associations, semantic learning, compression or scaling. Those remain
separate gated scientific questions. The eventual comparison still requires equal
metadata, graph, inputs and budgets for learned versus explicit-record storage,
crossed traversal policies, payload/link ablations and a separately costed exhaustive
explicit-record diagnostic.
