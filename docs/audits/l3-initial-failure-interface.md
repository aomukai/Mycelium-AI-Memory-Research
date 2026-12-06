# L3 initial retrieval failure record

Activation research-activation-1-11; offline infrastructure only.

`eval.l3_initial_failure.score_initial_failure` records a trial that failed during
initial retrieval, before a decision attempt exists. The caller supplies a nonempty
session ID, explicit failure reasons, initial incremental accounting and retained
artifact references. The result has the common `score` envelope and can enter
`eval.l3_coverage.summarize` alongside session scores: one failed trial remains in
the denominator, with no supported answer. Answer scoring remains unresolved.

Partial retrieval may already have occurred. Coverage, read counts, evidence
sufficiency and stopping therefore remain null, rather than invented zeros or
claims of disconnected evidence. Every omitted cost remains null; explicit known
zero remains zero. Original accounting and artifact references are copied.

This helper does not validate artifact existence, persist data, enforce invocation
caps or recover a session. The runner must durably preserve partial state/errors,
bind identities and hashes, and ensure exactly one terminal record per session.
Sessions with decision attempts use score_session instead; never count both.
A runner may separately audit recovered partial evidence without replacing unknown
values by guesses. No core prompt, provider adapter, scientific entry point or gate
is changed. This record is evaluator-only and must never enter core requests.

Four synthetic tests cover denominator retention, unknown partial evidence,
known-zero versus unknown costs, detached records, and invalid inputs.
