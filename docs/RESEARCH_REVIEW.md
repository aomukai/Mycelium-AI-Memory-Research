# Post-filing scientific review

Current programme, roles, context-reading policy and evidence boundary are in
`AGENTS.md`; design commitments are in `docs/RESEARCH_OBJECTIVE.md` and the
linked lifecycle roadmap/register. This is an operation-specific reference, not
a document to read on every wake.



Operator decision, 2026-09-24: the researcher is GPT-6 Astra on the saved 60-minute
cadence. Scheduling follows live Lab settings. Model/cadence settings
remain owned by Mission Hub; this workflow does not reschedule or resume the Lab.
Older references to the researcher describe the researcher role, not a requirement to use the researcher.
Astra also remains the distinct on-call operational role; these roles are not the
same conversation. Luna is still the librarian.

## Normal sequence

1. Read current state, relevant findings, prior attempts, and campaign-boundary
   review. Formulate a question and explain why answering it is useful. State the
   expected learning exposure, prerequisites, exact experiment, controls, scoring,
   limits, resource bound, and what different outcomes would change. Preserve the
   complete proposal outside the cut inbox, under
   `.lab/research-review/proposals/<unique-name>.md`, and reference it in Luna's
   source handoff. This is the pre-filing comparison copy, not a second wiki.
2. Luna files the complete plan through the existing watcher and receipt workflow.
   Do not invoke a second librarian. A ready plan alone no longer permits execution.
3. Astra performs a separate critical pass over the **actual filed wiki page** and
   underlying evidence. Use the existing researcher turn after filing, or its next
   normal activation; no additional scheduled reviewer or advisory panel is needed.
   Treat the original rationale as a claim to challenge, not proof. Compare Luna's
   filed version with the preserved proposal. Verify sources, not just its prose.
4. Record the review using the commands below. Approve only if the experiment can
   answer its stated question with some real value. A small pilot, replication,
   diagnostic, or likely negative result can qualify. Novelty and large gains are
   not required. Uncertainty is normal; contradictory prerequisites, unidentifiable
   targets, tautological interventions, or a metric that cannot support the claimed
   conclusion require correction. Check the strongest live alternative without
   imposing topic rotation or a novelty quota.
5. After approval, launch via `training.experiment_service` as before. The launcher
   and child guard require the current approval. A changed plan receipt, command,
   implementation, inputs, or cited review evidence invalidates approval. Refile
   material plan changes with Luna and reread/review; never copy an old approval.
   Result handoffs retain the review ID for later audits.

This is an automated research obligation, **not human approval**. Do not ask the
operator to validate vocabulary, choose ordinary scientific rules, or recruit a
reviewer. Handle scientific ambiguity autonomously, narrow the claim, or choose
another useful experiment. Operator escalation remains for concrete infrastructure,
access, budget, or repair-capability blockers under the existing rules.

## What to check

Keep reasoning concise and evidence-specific; filling a template is not a pass.

- **Question and value:** What unknown or decision does this address? Why this next
  experiment rather than the strongest live alternative? What prior result makes
  it necessary rather than repetitive activity?
- **Prerequisites:** What did this model actually encounter, in which representation,
  with what verified acquisition? Distinguish taught-item recall, generalization,
  zero-exposure baselines, and composition of known skills. A deliberate untaught
  baseline can be useful, but cannot establish recall of taught vocabulary. For
  kanji shiritori, first establish the relevant kanji/readings before claiming a
  failure to compose known readings. Do not conflate the researcher model's Japanese
  knowledge with the experimental model's learned state.
- **Design and scoring:** Inspect the actual input/target mapping, splits, intervention
  path, decoder assistance, and scoring implementation. Can the visible inputs
  distinguish the targets? Are held-out claims true? Can the intervention affect
  what is measured? Do thresholds exceed identifiable performance? Does the metric
  measure the claim (e.g. legal kana shape versus a particular learned word)?
- **Outcomes and next decision:** Describe the interpretation of plausible success,
  failure, and inconclusive outcomes. A necessary measurement may have modest value;
  avoid insisting that every result immediately changes architecture. Bound cost.
- **Filing fidelity:** Does Luna's page preserve the proposed question, design, caveats,
  controls, and limits? Cite the pre-filing proposal and actual page. Correct filing
  distortions before approving.

Review the original local pilot failure evidence when relevant. Do not add an impossible
acquisition gate to a contradictory dataset or compensate for missing design with
new bureaucratic requirements.

## Commands and record

Run on workstation from the project root using
`/path/to/mycelium/.venv/bin/python` (shown as `python` below).

```
python -m training.research_review prepare --id MY-NNNN
python -m training.research_review submit --id MY-NNNN --review .lab/research-review/review-UNIQUE.json
python -m training.research_review status
python -m training.wiki_gate check --id MY-NNNN
python -m training.experiment_service --id MY-NNNN --runtime-seconds SECONDS
```

`prepare` verifies filing and returns the exact fingerprint and file paths; it
**does not read or approve the science for you**. Read those artifacts yourself.
Write a JSON review with these fields, replacing every placeholder with real work:

```json
{
  "plan_fingerprint": "exact value from prepare, after reading this revision",
  "reviewer_model": "gpt-6-astra",
  "reviewer_run_id": "actual Lab activation or Codex task ID",
  "verdict": "approve",
  "question_and_value": "Evidence-based question, usefulness and alternative comparison",
  "prerequisites": "Actual exposure/acquisition evidence and scope of inference",
  "design_and_scoring": "Input/target identifiability, controls and metric checks",
  "outcomes_and_next_decision": "Interpretations, possible next steps, and resource bound",
  "filing_fidelity": "Comparison with the preserved proposal; any differences resolved",
  "evidence": {
    "wiki/campaigns/ACTUAL-PAGE.md": "sha256 of page actually read",
    ".lab/research-review/proposals/ACTUAL-PROPOSAL.md": "sha256 of preserved proposal actually read"
  }
}
```

Also cite relevant data, implementation, raw measurements or prior findings and
hashes, not merely those two documents. Use stable files, not truncated inbox
sources or a mutable registry/index. Changed cited evidence correctly requires
another review. Review records are appended in
`.lab/research-review/journal.json`; do not edit that journal by hand. The CLI
records an attestation of the model/run identity, not cryptographic proof or a
machine verdict on the correctness of the reasoning. Manual independent audits
remain valuable; use the last audited Lab campaign number (currently 171), keeping
Lab campaign numbers separate from MF experiment IDs.

## Rejection and investigation

`revise` means a fixable design or filing defect: preserve the criticism, repair the
proposal, have Luna refile, then review again. It blocks execution but does not
pretend every typo or weak draft proves a systemic Lab failure.

`research_theater` means the proposed goal has no defensible research value, rather
than merely being low yield or uncertain. Include `investigation_question` in the
review JSON. Submission atomically records rejection **and opens an RI-ID
investigation** in the journal. Both review status and wiki-gate status expose it.
All new experiment launches are blocked while it is open; read-only investigation,
mechanical repairs, Luna filing and revised planning remain available. Changing
campaign IDs cannot evade the investigation. Identical retries are idempotent.

Work on the investigation next, rather than repeatedly submitting the rejected
plan, waiting for a human, or multiplying approval forms. Inspect how the goal arose:
proposal and preserved context, raw prior evidence, acquisition assumptions,
input/target construction, metric semantics, prompt/rule conflicts, stale state,
Luna changes, and pressure to keep issuing campaigns. Treat these as hypotheses;
Astra's rejection itself may be mistaken. Establish the mechanism with evidence,
apply a bounded correction, and verify it. If a unique root cause cannot be proven,
state that and demonstrate that the particular failure is contained; do not invent
certainty. A correction can be abandoning a valueless proposal with an explained
alternative, not necessarily a code change. Do not count successful rejection as
new experimental learning.

Write the investigation report and send Luna one complete finding handoff naming
the RI-ID, cause analysis, correction, verification, remaining uncertainty and the
proposal disposition. Preserve the rejected plan and review. For an unstarted
ready plan that is abandoned, use the existing prelaunch closure, explicitly saying
"unrun, rejected by scientific review"; never describe this as a negative model
result or fabricate a run. Luna's existing prelaunch `failed` outcome is an
administrative closure. A replacement plan can instead be refiled under its unrun ID.

After Luna files the investigation finding, write a resolution JSON containing
`cause_analysis`, `correction`, `verification`, `researcher_run_id`, `finding_receipt`
and `evidence` (path to SHA256 map including that finding). Then run:

```
python -m training.research_review resolve --investigation RI-ACTUAL-ID --resolution .lab/research-review/resolution-UNIQUE.json
```

The resolver verifies the receipt and a current finding explicitly naming that
investigation. Resolution alone does not approve anything: Astra must still reread
and approve a valid filed plan. Keep diagnosis and correction bounded; reuse the
recorded review for an unchanged approved plan and do not spend successive wakes
reviewing a running experiment or repeating an unchanged blocker.
