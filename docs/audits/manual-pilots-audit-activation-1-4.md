# Retrospective pilot audit addendum — activation research-activation-1-4

Source campaign: campaign-1-which-memory-learning-step-should-we-validate-ne-v1.
Researcher audit of existing local artifacts only; no new scientific execution.
Please file through the existing Luna watcher as a finding linked to MY-0002 and
MY-0003, or an amendment preserving their retrospective status. This is neither
an executable plan nor a successor proposal. Luna independently owns filing.

## Control correction

Run 003 plain-evidence-v2 has identical raw `text` for metadata and none for all
10 question IDs (verified by pairing report answers by ID and condition). The
current local_core.py SHA256 matches the implementation hash in that report.
Its formatter includes only memories with nonempty text and renders their ID
and text, not metadata. Both conditions therefore deliver the same no-evidence
prompt. They are not independent evidence for metadata use or the benefit of
payloads over usable metadata. The report's generic label “metadata ablation”
must be interpreted with this interface limitation.

Both conditions hallucinate “Japanese Cactus” for q01 and ambiguously refer to
the dogs as brothers in q04 while saying the evidence does not mention brothers.
Neither condition establishes reliable abstention. These failures must remain
visible alongside the learned/direct answer review. The raw report records one
64-token-cap hit, q07 learned; do not treat truncated text as a complete response.

## Supporting diagnostics and costs

Run 002's three simple diagnostic prompts elicited the breed, including with a
Japanese name and a short evidence instruction. They diagnose sensitivity to the
tested interface; they do not demonstrate general local-model incapacity.
Run 003 identifies plain-evidence-v2, frozen LFM2.5-230M CPU inference and the
local snapshot revision 37b30cce3446f3f2e26a0d3f8c67c9167f5079d7. Per-answer
seconds, input/output tokens and cap hits are present. They are not end-to-end
costs or evidence of parity with a hosted core.

Run 004 reports gpt-6-luna via fresh Codex subagents, a different runtime and
system context; it is not a budget-matched model comparison. The direct q07
control is distinct from the ten retrieved-evidence trials. Seven of eight
answerable questions were fully answered; correct abstention on q07 still leaves
an end-to-end retrieval failure. Monetary cost, hosted token accounting and
immutable provider model revision are not supplied by these reports.

Run 005 reports one added hop for the cause answer, two fresh invocations and
five cells, 656000 logical weight bytes. The no-payload control visits six IDs
over three invocations but decodes zero weight bytes. These are different read
and invocation counts, not matched inference budgets. Its reported 14 passing
tests are historical claims, not tests rerun in this audit. No latency or monetary
accounting is provided. The historical absence of an unattended adapter concerns
that pilot, not a claim about the current implementation.

## Coverage versus answerability

The death-date request has four evidence cells, two frontier candidates (m06 and
m09), four remaining reads and six remaining invocations. It finishes unknown
without descent. The stored m10 gives only year and cause, not exact day/month.
Failure to retrieve m10 is a relevant-evidence coverage miss; returning unknown
for the exact date remains correct even under exhaustive retrieval. This case
alone cannot demonstrate a loss of answer accuracy from early stopping.

## Consequence for the next design

The blocker is inability to distinguish retrieval omissions, unsupported answers,
correct unknowns and stopping before useful evidence is found. An L3 D10-D12
bounded diagnostic can inform traversal and stopping policy while leaving L2
automatic intake and D09 automatic associations explicitly unresolved. Pair
learned payloads with ordinary explicit records under equal metadata, graph,
questions, core and budgets; include an exhaustive small-store diagnostic as a
separately costed coverage ceiling. Use answerable bridge cases as well as absent
facts and partial temporal evidence. Keep relevant-evidence coverage separate
from full-answer sufficiency; account separately for storage, logical bytes,
latency, invocations and provider cost (unknown when unavailable).

This is preparation, not an approved method or held-out benchmark. Implement and
mechanically test scoring before handing off an exact plan; require Luna alignment
and Astra review of the filed plan before execution. Literal positional decoding
still supplies no semantic-learning or ordinary-retrieval superiority claim.

## Evidence hashes
- `runs/002-dogs/core-diagnostic.json`: `4ccc292fafd9f1c34e5b624c6bd9a6c8bae3c63c9459a26691451c16c18e259c`
- `runs/003-dogs-plain-interface/report.json`: `853b2499cb740a1d0f6f2b1da45195a481cfc87617c246e2e99c396072602ecd`
- `runs/003-dogs-plain-interface/answer-review.json`: `9da59b2d0dafe1245129fdb3a713aa508abad5c1e5c9f0661cc70bdf0a5ba623`
- `mycelium/local_core.py`: `e04e583282677ad7429fc3b2b721f8d5ddaab34bdf2ef4294d3523925cbd69aa`
- `runs/004-luna-evidence-comparison/report.json`: `7fc2b73f91832f437bd31a0f96f751a8d212ee138fd20c36f4ce923f438dcf0d`
- `runs/005-linked-recall/report.json`: `eb1fced5dcea142212b7812fdf0091c91044bf124cb8f2149578778fbb06a081`
- `runs/005-linked-recall/death-date/request-00.json`: `941297390728f961ff69e4f4056eb2eec9797e07e35c6d1d88f62ffff9c990d0`
