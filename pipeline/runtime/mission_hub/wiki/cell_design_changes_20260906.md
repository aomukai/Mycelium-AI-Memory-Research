<!-- mycelium-wiki: {"schema_version":"mycelium_research_wiki_page_v1","page_id":"wiki-cell-design-change-journal","page_type":"operation_log","status":"active","updated":"2026-09-06","source_ids":["src-cell-design-20260906-consolidated-cell-design","src-cell-design-20260906-cell-design-implementation-audit","src-cell-design-20260906-final-handoff","src-cell-design-20260906-lab-integration-review"]} -->
# Cell design repair journal — 6 September 2026

The operator authorized integrating the reviewed cell-design branch into the actual Lab and continuing autonomous research. This journal records engineering changes separately from scientific results. The repairs make meaningful growth experiments possible; they do not establish natural growth, generalization, or biological fidelity.

## Source lineage

The integration branch is `codex/integrate-cell-design-lab-20260906`. Its base is the deployed Mission Hub source `3fb82681f050e4ac0a902c03359f869dd577cf77`, which includes the Trainbox source `508b7043689175762a727cea2a6651ea2b4e09a4`. The reviewed source branch is `codex/cell-design-consolidation-20260906` through `d17e72ba0`. Existing visual representations, bootstrap continuation, and Campaign 64 measurement features are retained.

| Original change | Integrated commit | Problem and resulting behavior |
| --- | --- | --- |
| `cbbc3975c` | `00c8a7c3f` | Development evidence was reset between records/blocks. Bounded dossiers now persist when explicitly enabled; low-ownership input does not train content weights, and reception is no longer mistaken for useful contribution. |
| `f68db1bac` | `f54c449c1` | Shadow trials could alter shared metadata or leave candidates connected after interruption. Trials restore scoped state and roll back interrupted admission. |
| `821f38cef` | `9acac0d47` | A local improvement proxy could admit a shadow that harmed the actual task. Admission now requires original-task evidence and checks established-task regression. |
| `2cf5aef0e` | `65f8dc185` | Text task evidence could not be reliably reconstructed across checkpoints. Bounded replay binds records to source identities, preserves candidate fitting/holdout roles, and supports matching interrupted research checkpoints. |
| `e144cdf47` | `acc874b3b` | Internal learning could update inappropriate content or invent individual credit. Content updates respect eligibility, aggregate outcome stays signed, and unsupported individual usefulness remains pending. |
| `d17e72ba0` | `223e03bb6` | Consolidated review findings, validation, and experiment limits are recorded for the next researcher. |

One decisive review example: an actual shadow improved its local proxy by 37.42% while original-task cross-entropy worsened from 8.9604 to 33.4736. Growth alone therefore cannot count as success. See the reviewed handoff (`docs/2026_09_06_campaign36c_final_handoff.md`), design (`docs/2026_09_06_campaign36c_consolidated_cell_design.md`), and implementation audit (`docs/2026_09_06_campaign36c_cell_design_implementation_audit.md`).

## Lab integration and experiment boundaries

Integration commit `25f2fb1b1` extends the Lab launch path to carry explicit persistent-development and task-improvement/regression controls into fresh external text experiments. Legacy launches retain their defaults. Bootstrap and image task replay are not supported by this repair and must fail clearly when requested. Research checkpoint recovery restores a matching interrupted epoch; it is not a general ability to continue a completed organism on a new course. Existing bootstrap continuation remains available.

Candidate holdouts are disjoint from that candidate's fitting records; they are not a globally untouched evaluation set. Older research spools are not implicitly migrated. Two-source-family evidence policy is not silently relaxed to force growth. An absent replay prerequisite must leave a proposal awaiting evidence, rather than allocate tissue.

The deployed Lab has independently advanced to Campaign 82, a paired picture-event learning experiment. Preserve that agenda; the repaired path is available for an appropriately prioritized future text experiment. Report actual task quality alongside evidence accumulation, proposals, admission/rejection reasons, resource use, and retention. Campaign-specific documentary-only restrictions expire with their research question. Operator restrictions remain binding: unfinished V8 material is excluded. Low-priority classroom-feedback and visual-praise ideas must not displace higher-priority questions.

## Local loss admission experiment and global evaluation

The research text replay adapter measures teacher-forced completion cross-entropy. During integration the operator clarified that local loss may be useful for cell admission even though global loss does not establish that Mycelium learned something. Both propositions can be true, and the Lab should test their relationship.

Explicitly opted-in fresh text experiments may therefore use local task loss for provisional cell admission with declared improvement and established-task regression tolerances. Ordinary runs retain disabled defaults. Global organism/campaign ranking, promotion, continuation, stopping and rollback remain outside this permission: loss remains telemetry for those decisions.

Record baseline, probation and final local loss, admission/rejection decisions, independent behavioral responses and retention. Track disagreement: a loss improvement without behavioral benefit; behavioral benefit without loss improvement; and harm to established tasks. Candidate replay alone is not independent behavioral validation or a globally untouched holdout. The experiment should determine whether local loss predicts subsequent cell usefulness, not assume it does. Add this as an explicit research question alongside the existing Campaign 82 agenda; it is distinct from the optional classroom-praise scratchpad.

## Requested experiment: does local loss identify useful cells?

Status: requested by the operator; no result yet. The scientist should select the next suitable opportunity alongside the existing agenda, with a completed authorized text fixture and bounded resources.

1. Begin with passive tracking: for each eligible candidate, save its local loss change and compare trial behavior with the intact organism on separate probes and established tasks. Include rejected candidates in the report, so usefulness is not inferred only from survivors.
2. Predeclare tolerances and an independent behavioral criterion before examining outcomes. Acceptable answer variants must be distinguished from exact-form compliance where the task permits variants; teacher-forced loss alone cannot make that distinction.
3. If passive results justify a causal comparison, compare the same initial state and input order with local admission enabled versus deferred. Preserve existing task supervision and other controls. Report divergent candidate histories rather than assuming later states remain matched.
4. Look for false positives (loss improves, behavior or retention worsens), false negatives (behavior improves without the required loss gain), and agreement. Report candidate counts and unresolved cases. No eligible candidates means the experiment did not yet test admission usefulness; trace missing evidence before weakening gates.

These are research design requirements, not automatic scoring, promotion, or stopping rules for the whole organism. A small fixture can validate the measurement and reveal counterexamples; broader claims require independent tasks and repetitions.

## Validation and release status

Independent integration review is clean: 166 mechanical/Campaign 64 checks, 67 Lab/control/legacy compatibility checks, and nine provider/conductor checks passed (242 total). Numeric controls were traced from the provider through stored input to the actual trainer parser; disabled legacy launches stayed unchanged. See `docs/2026_09_06_campaign36c_lab_integration_review.md`. Tests used temporary CPU fixtures and mocked operational consumers, not actual Lab training. This source journal is not a live deployment-status assertion. Mission Hub deployment events and the operator rollout receipts at `/path/to/.local/share/mycelium/cell-design-rollout-20260906/` identify installed/activated releases and health verification. Existing releases and checkpoints are retained for rollback and comparison.

Wiki maintenance note: the repository-wide wiki lint already reports missing archived/local sources, stale historical code hashes, and an outdated source census in this isolated checkout. This journal registers the new design sources independently; historical provenance is not rewritten to make those warnings disappear.

## Follow-up — bootstrap a provisional research foundation

The operator proposes teaching the integrated model the completed bootstrap course, evaluating it, and testing additional epochs before choosing a foundation for later research. In this pre-language phase, prediction loss is useful evidence even when conversational assessment is not yet usable. It is not the only possible measurement: target probability/accuracy, image–target discrimination, and retained-task probes can be measured before fluent generation exists.

Existing bootstrap support runs one declared-order epoch per Lab launch. A compatible completed-course continuation restores organism and optimizer state, increments `epoch_index`, and starts at session zero. A partial bounded course is not a completed-course checkpoint. Registered external-text continuation is a separate, currently unsupported helper contract. Persistent original-task replay remains unsupported for bootstrap/images; a bootstrap experiment must not silently claim it activates the repaired text-only admission path.

Research request: use completed authorized bootstrap material; preserve initialized and per-epoch checkpoints and exact exposure/continuity receipts; evaluate comparable fixed examples without weight, optimizer, or RNG mutation; distinguish training-fit loss from held-out loss; report text and image results separately with consistent objective/token weighting. Holdout material must not enter fitting or feedback. Repeated model selection can itself overfit a validation set, so retain a final untouched check when feasible and describe any unavoidable overlap.

Astra should choose bounded epochs and comparison criteria before inspecting outcomes, determine whether further exposure improves prediction beyond memorization or harms retained abilities, and explain a provisional foundation choice. Loss can inform that scoped research judgment; it is not proof of global language competence and does not install a general automatic loss-ranking or promotion policy. Preserve alternative checkpoints for later behavioral comparison. Scheduling clarified by the operator: perform the bootstrap foundation experiment after Campaign 82. Use Campaign 82 findings to inform bootstrap setup and retain compatible picture-event/text-response measurements during bootstrap; do not interrupt or replace Campaign 82. Keep the local-loss admission question in the research agenda. V8 and unfinished materials remain excluded. No bootstrap training or evaluation result is claimed by this entry.
