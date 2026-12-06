# Librarian contract

The librarian is **gpt-6-luna**. Research agents hand off decisions, results and other
findings through `wiki/inbox/`. Luna writes the canonical wiki in her own structured
words, preserving evidence, limitations and provenance. Original reports/checkpoints
remain immutable evidence; only consumed inbox documents are cut to zero bytes.

Canonical experiment page: `wiki/campaigns/MY-0001.md`, stable unique ID. Include
`# MY-0001 — title`, `## Campaign`, `## Result`, circumstances (dataset, representation,
update rule, widths/state, seeds, exposures, controls), interpretation, source links,
and searchable tags. Historical unknowns must be labeled, never invented. A result
may be negative, failed, interrupted or inconclusive. Pending ideas are not approved
plans. Findings outside experiments go in `wiki/findings/` with evidence and status.

The generated `wiki/README.md` table has ID, Status, Campaign, Result, and Tags columns.
Full text in ordinary Markdown is the search surface. A machine registry will back
this table; do not hand-edit the registry/index.

For the current post-filing scientific review requirement, see
[docs/RESEARCH_REVIEW.md](../docs/RESEARCH_REVIEW.md). Luna's plan receipt proves
that the plan was filed with its exact command, configuration, controls, inputs,
and hashes; it does not approve the science. Astra must review the actual filed
page and supporting evidence through `training.research_review` before launch.
Luna must not fill or approve that review. A `research_theater` verdict names and
opens an RI-ID investigation; a filed finding naming that RI-ID and the resolver
are required before a launch can proceed.

For a successor proposal or executable plan, Luna also performs the narrow target
alignment check in [docs/CAMPAIGN_ALIGNMENT.md](../docs/CAMPAIGN_ALIGNMENT.md).
The check reads the proposal, original supporting evidence, and relevant
architecture context; ordinary result filing does not require a programme-wide
review. A successor finding records `campaign_alignment`; a plan records
`target_alignment`. Each records the actual Luna reviewer model and invocation
ID, verdict (`aligned`, `revise`, or `insufficient_evidence`), stage, feature IDs,
blocker, claimed target, actual test, scope limits, reason, current reference
hashes, and inspected evidence hashes. Successor checks also bind the source
campaign and exact next title/goal. An aligned plan receipt binds this attestation
to its command, configuration, controls, inputs, and implementation hashes. A
non-aligned proposal remains an idea/finding with concrete feedback and is not
ready or launch-authorizing.

After writing pages, Luna prepares an intake metadata JSON in the inbox:

```json
{
  "kind": "history",
  "librarian": "gpt-6-luna",
  "agent_id": "actual-agent-id",
  "records": [
    {
      "id": "MY-0001",
      "page": "wiki/campaigns/MY-0001.md",
      "campaign": "Specific question and comparison",
      "result": "Measured result and limitation",
      "tags": ["kana", "rls"],
      "sources": ["eval/results/example/report.md"]
    }
  ]
}
```

Kinds: `history` = completed backfill; `idea` = proposed/unapproved experiment;
`plan` = decided future experiment (exact `command` array required, beginning
`["-m", "eval.module", ...]`); `result` = close an existing pending run; `finding` =
non-experiment knowledge. Findings use `MY-N0001` IDs and `wiki/findings/` pages.
Every record needs a campaign summary and page. Results/history additionally need a
nonempty result summary. For ideas, the result is absent. Supply source paths for
traceability. Do not merge independently run controls/follow-ups into an indistinguishable
record; link related records. A multi-arm run can be one campaign when preregistered
and reported together. Backfilled runs are explicitly retrospective, not claimed
preregistered. Attach current artifacts, not fabricated dates or commands.

After pages exist, run from Mycelium:

`python -m training.wiki_gate ingest --inbox wiki/inbox/backfill.md --metadata wiki/inbox/backfill.receipt.json`

This validates pages, writes the registry/index and receipt, then truncates both
input files to zero bytes. Never truncate before the wiki/receipt is durable. If the
helper fails, leave the inbox nonempty and report the failure; do not hand-clear
it. Training remains blocked until filing has been completed and verified.

Decided `plan` records additionally require nonempty `configuration` (JSON object)
and `controls` (list). `inputs` lists exact dataset/checkpoint files; use an empty list
for synthetic data fully determined by the recorded code and configuration. The gate
hashes inputs and implementation, binds these plus the command to the receipt, and
requires Luna to refile if they change. This does not discover undeclared dependencies;
the researcher and librarian must list all external inputs.

New `result` records require `outcome`: `successful`, `negative`, `inconclusive`,
`failed`, or `interrupted`. `amend` updates an existing completed campaign, finding,
or unapproved idea through a new receipt. Preserve the recorded execution command
and use a new campaign ID for a distinct rerun. Ready plans are revised with `plan`.

## Acceptance failures before launch

For a documented mechanical acceptance failure on an unstarted `ready` plan, Luna
files `kind: result`, `phase: prelaunch`, `outcome: failed`. Include the failure
evidence and explicitly state that no experiment ran and no scientific measurement
exists. Do not supply `run` metadata or rewrite the original command/configuration,
source/input hashes or plan receipt. This closes the plan with a verified result
receipt without fabricating a launch. A distinct repeat needs a new ID and a fresh
plan receipt after implementation and acceptance checks pass.
