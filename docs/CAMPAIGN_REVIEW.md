# Campaign review and living roadmap

Current programme, roles, context-reading policy and evidence boundary are in
`AGENTS.md`; design commitments are in `docs/RESEARCH_OBJECTIVE.md` and the
linked lifecycle roadmap/register. This is an operation-specific reference, not
a document to read on every wake.



Operator direction, 2026-09-21. The aim is deliberate reconsideration, not
mandatory novelty. the researcher chooses the research direction; Luna maintains the record.

The scratchpad collects inspiration, including papers and ideas supplied by the
operator. Inclusion does not make an idea high priority, create a commitment to
run it, or require it to displace current research. the researcher determines priorities
and should stay with a productive question for as long as necessary. The review
guards against stale assumptions and overlooked possibilities, not sustained
focus. There is no topic-rotation quota or age-based promotion of waiting ideas.
An actionable idea is available to consider, not automatically next in line.

## When and what to read

At the end of each Lab campaign, before selecting and opening its successor,
read the current priority section and relevant entries in `wiki/roadmap.md`, plus relevant ideas from the scratchpad's
[additional user-proposed probes](../eval/TEST_PLAN.md#additional-user-proposed-probes),
the completed campaign's filed results, the relevant
proposal pages and new findings since the roadmap's last review. Evaluate these ideas against the ordered learning/retention and growth
goals in `docs/RESEARCH_OBJECTIVE.md`; access, correction and routing are useful
only insofar as they address a concrete blocker in that programme. Do not treat the current narrow diagnostic as
the entire programme. Follow the project evidence boundary.

Do not redo this on every wake. Finish an already approved or running experiment
normally. An unchanged continuation needs a brief justification, not a new topic.
Where practical, combine the review with the final result handoff so this does
not create an extra filing cycle merely for paperwork.

## Three required answers

Write a short, human-readable review in `reports/`, named with the Lab campaign
number and review date. Include the campaign identity and cited MF IDs.

1. **What did this campaign establish, and which uncertainty still blocks
   progress?** Separate measurements, interpretation, software failures and
   unanswered questions. Explain which capability or architectural choice is
   affected; do not merely report that an evaluator passed.
2. **Which scratchpad ideas have become actionable, obsolete, or already answered
   under another experiment ID?** Check the living roadmap against the evidence.
   Also retain blocked, deferred and partly answered ideas with their remaining
   question and revisit condition. Link original proposal IDs to later evidence;
   never pretend an unrun proposal itself ran. A broader question can remain open
   even when a narrow version has been answered. Explicitly say when no status
   changed. Do not mark an idea obsolete merely because another subject is active.
3. **Why does the chosen next experiment matter more than the strongest
   alternative?** Name a real alternative from the broader scratchpad, its value
   and readiness, and why it should wait. Explain what different plausible
   outcomes of the chosen test would change about the next research or
   architectural decision. For replication, name the uncertainty it resolves and
   what replication success or failure would enable or rule out. If neither
   outcome would affect a decision, reconsider the test or give a concrete reason
   its measurement is still necessary. Compare effort and prerequisites where
   relevant. Do not invent a weak alternative to justify the incumbent direction.

## Roadmap reconciliation and filing

Submit the review and proposed roadmap changes together in one complete,
atomically published `wiki/inbox/` handoff. Luna files a non-experiment finding
(or an appropriate amendment) and updates `wiki/roadmap.md` from that evidence.
Do not hand-edit the registry or fabricate results. Do not submit an incomplete
review merely to reserve a place in the inbox.

The roadmap must show:

- Last review date, Lab campaign, review path and filed finding reference.
- Current priority, why it wins, strongest alternative and its revisit trigger.
- A concise table of broader questions: original idea IDs, current assessment
  (actionable, blocked, deferred, partly answered, answered elsewhere or obsolete),
  supporting MF IDs and the next decision/prerequisite.
- Completed priorities removed from the open queue but retained with evidence;
  historical ordering labelled historical. Preserve unresolved scope explicitly.

Distinguish an available question from a gate-approved executable plan. Roadmap
labels do not change experiment states, grant launch permission or replace an
implementation-bound plan receipt. Preserve the original records and commands.
Keep unrelated experimental plans and measurements unchanged.

Verify Luna's receipt and the actual reconciled roadmap before rollover. If
filing fails, use the existing bounded librarian recovery procedure; never
silently clear the inbox or spend repeated wakes waiting for a suppressed retry.
In the concluding user-facing update, summarize the three answers in normal
adult English, with technical evidence available separately.

Carry the review reference, filed roadmap reference and strongest deferred
alternative/revisit condition into `updated_todo`, within its existing fields.
Keep these through successor handoff until replaced by the next boundary review.
This keeps broader goals visible without imposing a sweep or forced novelty.


## Post-filing check before execution

As of 2026-09-24, GPT-6 Astra fills the researcher role called the researcher above. The
boundary review justifies the next choice; it does not replace the critical pass
on the actual plan after Luna files it. Follow `docs/RESEARCH_REVIEW.md` and submit
a current evidence-bound scientific review before execution. Reuse this boundary
analysis as input, challenge its assumptions, and avoid a second copied essay.
An uninformative goal opens a tracked investigation; low expected yield alone
is not grounds for rejection. Scheduling follows live Lab settings.


## Campaign contribution rule — operator clarification, 2026-09-25

Ideally every campaign resolves a problem separating the project from the complete
design. At entry name one primary blocker, its lifecycle/feature ID, the decision
it prevents and how the proposed work could resolve it. Foundational research is
valid when that link is concrete. Use existing campaign rationale and review;
no extra form, human approval or novelty quota is introduced.

At exit state the answer and evidence, the implementation/next step it enables,
and what remains unknown. Negative results can rule out an approach. A failed or
inconclusive campaign must be labelled honestly; it does not count as solving the
blocker merely because a report was filed. Repeated campaigns on the same blocker
need a distinct unresolved hypothesis, necessary replication or justified repair,
with an explicit stopping or pivot condition. No manufactured certainty, mandatory
positive result, topic rotation, or endless measurement of already-settled details.

Every completed campaign should leave an inspectable contribution to reaching the
architecture. If neither outcome informs an implementation decision or necessary
prerequisite, reconsider the experiment. Keep all deferred design features visible.
