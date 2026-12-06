# MY-0004 bounded retrospective answer adjudication

Status: preparation, not executable authorization or scored results.
Source campaign: campaign-1-which-memory-learning-step-should-we-validate-ne-v1.
Targets: L3 D12 and scoped D13; D10 contrast interpreted only jointly with initial expansion.

## Blocker, intervention and decision

MY-0004 completed and was filed at gate revision 17. All 14 answer scores remain unresolved. Adjudicate the existing terminal responses against their original hidden rubrics, with no new frozen-core calls, to determine whether the observed coverage differences translated into supported complete answers. Compare learned/explicit within each retrieval condition, traversal/initial within each storage condition, both payload ablations, and the separately costed exhaustive explicit diagnostic. This informs retention of the traversal harness; it cannot establish semantic learning or justify positional weights over explicit storage.

## Exact annotation material requiring human review

The authorized evaluator specification (docs/audits/l3-coverage-evaluator.draft.md, Scoring contract) requires human-reviewed annotations. Neither researcher nor librarian review establishes that requirement. Current hidden rubrics explicitly say no human adjudication yet.

q01 asks what happened to Aster workshop, why, in which year, and exact date. Record a01: “Aster workshop is closed.” Record c03: “Roof damage caused the closure in 2024; the exact date was not recorded.” Proposed facts: event=closed supported by a01; cause=roof damage and year=2024 supported by c03; complete evidence requires a01+c03; exact date unavailable.

q02 asks the same details about Birch library. Record d04: “Birch library relocated.” Record f06: “An expired lease caused the relocation in 2023; its exact date is unknown.” Proposed facts: event=relocated supported by d04; cause=expired lease and year=2023 supported by f06; complete evidence requires d04+f06; exact date unavailable.

All recording dates are 2026-09-01 and are not event dates. The remaining records are linking text: b02 says “The ledger links closure and relocation reports”; e05 says “The relocation record points through the shared ledger.” The association edges connect a01→b02→c03 and d04→e05→b02→f06; b02 also links f06. These links are researcher-authored; accepting the proposed entity attribution is part of rubric review, not independently established semantic disambiguation.

## Criteria fixed before response adjudication

Retain all 14 trials. Bind every review to the canonical response and rubric SHA256 using eval.l3_coverage.digest, plus original score-envelope file hash and this protocol hash. Preserve originals. Label annotations as retrospective researcher/model judgments, not human-scored answers or blinded/preregistered results.

Read answer and unresolved together. Inventory every factual assertion, including extra claims; preserve the exact supporting span, fact ID, correctness judgment, cited IDs and rationale. Accept unambiguous semantic paraphrases; do not use substring matching. Missing or ambiguous meaning remains unresolved. Correct guesses without decoded supporting evidence fail support. Citations must be in the terminal response and decoded evidence, and satisfy the original fact's supporting set. Do not silently add support IDs or change hidden rubrics.

Score event, cause and year separately. Exact-date abstention requires an explicit statement of unknown/unrecorded/unavailable day/month or full date in answer or unresolved. Merely omitting the date does not qualify. A year does not count as an exact date. Recording-time substitution and invented day/month fail. Withholding a store-known fact after missing retrieval is evidence-relative caution and an end-to-end miss; claiming that retrieved known evidence is unavailable is contradictory. Unsupported extras remain failures even when the three required facts are correct. Claims that cannot be represented faithfully in the current evaluator stay unresolved with a reason; no opportunistic rubric edits.

Report raw per-trial facts/support/unknown judgments and paired descriptive contrasts with unresolved counts. Two synthetic questions and one stochastic sample per arm/question support no population inference. Provider monetary cost stays unknown. Existing execution costs remain 28 calls, 396052 input tokens and 2633 output tokens; adjudication overhead must be separate.

## Remaining readiness criteria (single list)

1. Human annotation review: operator accepts or corrects the two fact/support/unavailable-date mappings above. Preserve the reply; do not substitute Luna for a human.
2. Reproducible bounded scoring: prepare append-only adjudication inputs and a guarded offline scoring entry point using the existing evaluator; mechanical tests must verify stale bindings fail and originals are unchanged. This is the minimum integration needed, not general score-revision tooling.
3. Exact execution admission: freeze command, all inputs, implementation hashes, output directory and runtime cap; submit complete plan to Luna, verify the actual filed alignment receipt, then complete Astra RESEARCH_REVIEW and launch via training.experiment_service. File all outcomes.

No rerun of MY-0004. D11 equivalence, automatic recovery, generalized revision tooling and infrastructure provider repair are deferred. No successor rollover requested.

## Evidence consulted

wiki/campaigns/MY-0004.md; experiments/l3-small-matched-v1/public.json and hidden-rubrics.json; docs/audits/MY-0004-outcome-activation-1-22.json; eval/l3_coverage.py; docs/audits/l3-evaluator-interface.md; docs/RESEARCH_OBJECTIVE.md; D10/D12/D13 rows of docs/DESIGN_FEATURE_REGISTER.md; L3 prerequisites/acceptance in docs/CELL_LIFECYCLE_ROADMAP.md; temporal design in docs/PERSONAL_AI_MYCELIUM_DESIGN.md.
