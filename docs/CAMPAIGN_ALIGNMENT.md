# Required next-step context and Luna target-alignment check

Operator instruction, 2026-09-25: the pipeline must see the new architecture files
whenever deciding the next step, and Luna must check that a proposed campaign
actually targets what it claims. This narrow check is now required; the broader
MY-0251 checker/repair-loop pilot remains proposed and unrun.

## Researcher context

The workstation dispatcher and Luna assignment supply the current compact tech tree,
all feature names, and a SHA256 manifest for these full references:

- docs/RESEARCH_OBJECTIVE.md
- docs/ARCHITECTURE_TECH_TREE.md
- docs/CELL_LIFECYCLE_ROADMAP.md
- docs/DESIGN_FEATURE_REGISTER.md

At a next-step decision/check, read the objective, target feature rows and relevant
stage/dependency/acceptance sections, plus original supporting evidence. The entire
set is not a routine reading assignment. A feature index or hash is not evidence
of understanding. Ordinary filing needs its handoff/evidence, not another review
of the whole programme. Detailed files remain intact and accessible.

Missing/empty references fail before a researcher call. Context hashes bind all
four current references; refresh/refile if they change. `python -m
training.campaign_alignment context` provides a full snapshot when needed; avoid
dumping it merely to retrieve hashes. These are design instructions, not measured
capabilities. The researcher stores its exact assembled `effective-prompt.txt` and
prompt character count/hash beside its request; Luna stores `assignment.txt`.
These record application-supplied text, not hidden provider instructions or later
tool reads. Historical requests remain unchanged.

## One question for Luna

**Does the proposed work, as actually designed, address the named architectural
blocker and support its claimed target within its stated limits?**

Read the preserved proposal and original supporting design/data/code evidence;
do not merely repeat Astra's rationale. Identify what the work actually measures
or implements, and compare it with what it claims to establish. A narrow retention
test can be aligned; claiming kanji knowledge from kana-to-romaji retention is not.
A foundational test can be aligned if it resolves a concrete prerequisite. Do not
require a positive result or an immediately completed full feature. Do not judge
based on a campaign title alone or introduce broad unrelated review questions.

Luna returns `aligned`, `revise`, or `insufficient_evidence` with evidence and a
short explanation. A failure goes to Astra for clarification/revision; ordinary
scientific ambiguity does not require human approval. File the criticism so the
next activation can act on it; do not leave an unchanged request waiting forever.
This check is separate from Astra's post-filing scientific review and does not
replace it. It uses Luna's existing fresh filing invocation, not another scheduled
model call. Its reasoning quality is not yet validated by MY-0251.

## Successor campaign before announcement/rollover

Before returning `conclude_campaign`, preserve a proposal outside the cut inbox,
for example `.lab/research-review/proposals/<unique-name>.md`. It must include the
exact intended successor title/goal, current source campaign ID, stage, feature,
blocker, bounded initial method and what outcomes can establish. The current
activation data supplies `campaign_id`; copy it exactly as `source_campaign_id`.
A campaign proposal need not already contain the final executable command, but
must say enough about its intended work for Luna to assess its target.

Submit one complete handoff to the existing Luna watcher, which files a finding
with a `campaign_alignment` object in the record metadata. Use this shape:

```json
{
  "reviewer_model": "gpt-6-luna",
  "reviewer_run_id": "actual Luna invocation agent_id",
  "verdict": "aligned",
  "stage": "L1",
  "feature_ids": ["D01"],
  "blocker": "Specific unresolved problem preventing the next implementation step",
  "claimed_target": "What the campaign claims it will establish",
  "actual_test": "What its proposed method can actually establish",
  "scope_limits": "What this design cannot establish; assumptions and missing dependencies",
  "reason": "Evidence-based explanation for the verdict",
  "roadmap_hashes": {"each of the four context paths": "current SHA256"},
  "evidence": {"stable original proposal path": "SHA256 of bytes inspected"},
  "source_campaign_id": "exact current Lab campaign ID",
  "next_campaign_title": "exact title intended for the structured response",
  "next_campaign_goal": "exact goal intended for the structured response"
}
```

The enclosing metadata retains the existing actual Luna `librarian`/`agent_id`
attestation and normal finding fields/page/sources. The gate verifies fields,
current context and evidence hashes, and binds the check into the immutable filing
receipt. Stable evidence must not be a cut inbox source or merely the roadmap.
Cite additional implementation/data where needed to substantiate the judgment.

Before conclusion, verify:

```
python -m training.campaign_alignment check-successor --source-campaign-id CURRENT_ID --title EXACT_TITLE --goal EXACT_GOAL
```

The workstation dispatcher independently validates the exact successor fields in the
researcher's completed response before accepting a campaign rollover. A check from
another source campaign cannot be reused. A newer recorded rejection supersedes
an older pass for the same scoped successor. Missing, stale, rejected or unfiled
checks block rollover. While filing/revision is pending, continue preparation in
the current campaign using its normal structured continuation; do not falsely
announce an approved successor or send repeated human-review requests.

## Executable plan admission

For every new or refiled `kind: plan`, Luna independently includes `target_alignment`
in the record, with the same common fields above (the three successor-specific
fields are unnecessary). Inspect the actual executable design, command, controls,
inputs and scoring. The intake accepts a ready plan only with `aligned`, matching
Luna invocation identity, current architecture hashes and inspected evidence.

If it is not aligned, file the proposal/feedback as an idea or finding, preserving
its intent and verdict; do not manufacture a ready plan. Astra revises and resubmits.
The original source should already be preserved outside the inbox. When amending
an idea retain the feedback in its page and metadata. Executable implementation can
be built and mechanically checked before plan filing as under existing rules.

The plan's receipt binds `target_alignment` with the command and other authorization
fields. Launch checks current context/evidence again. Changed proposal, code, data
or architecture requires the relevant new filing/review; a plan check cannot be
borrowed from a different command. Astra still rereads and approves the filed plan
through `training.research_review`. Luna never writes Astra's approval.

Historical completed records do not acquire retroactive gates. An unchanged
running experiment is not repeatedly reviewed on every timer wake. The pipeline
checks presence/freshness/provenance, not the truth of the model's reasoning;
manual audits and the proposed blinded checker pilot remain valuable.
