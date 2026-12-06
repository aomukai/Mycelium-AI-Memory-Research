# Exocortex and Control-Room: reusable ideas

Reviewed 2026-09-26. This is a design comparison, not a change to the prototype or Lab pipeline. Current operator instructions and PERSONAL_AI_MYCELIUM_DESIGN.md remain authoritative. No ICM dependency is introduced.

## Sources and scope

- Original local `/path/to/FILES/Downloads/Exocortex/`: index, memory_system, core model-management section, ego integrity-maintenance section, and runtime retrieval/escalation passages.
- [Control-Room index](https://github.com/aomukai/Control-Room/blob/a27e61bf73fe0bee6a7b5641d55428fbaa9d398c/docs/index.md), followed to `docs/reference/` (several index links still omit that directory).
- [Librarian design](https://github.com/aomukai/Control-Room/blob/a27e61bf73fe0bee6a7b5641d55428fbaa9d398c/docs/reference/cr_librarian_extension.md), [memory decay](https://github.com/aomukai/Control-Room/blob/a27e61bf73fe0bee6a7b5641d55428fbaa9d398c/docs/reference/memory_part2.md), its Part 2.1 addendum, and selected anti-echo/model-history sections of cr_prefrontal_exocortex.md.
- Roadmap records librarian versions/events, escalation, evidence lookup, locks, and per-agent interest tracking as completed. Corresponding MemoryService methods exist; this review did not run the application or validate behavior. Designs are reusable ideas, not proof that every mechanism works.
- Current Mycelium design already addresses its relationship to March in section 14. These findings elaborate that boundary rather than replacing it.

## Keep and adapt

| Earlier idea | Fit for the current mycelium |
|---|---|
| System continuity independent of connected model | Direct match. Preserve memory IDs, reader versions, provenance, and interface contracts across core swaps. |
| Complete discoverability index | Every retained region needs an address and usable retrieval path. Keep the catalogue complete on disk; retrieve bounded candidate sets instead of injecting the whole index into every invocation. |
| Trace → summary → evidence | Adapt to a routing hint → partial learned recollection → additional related cells. If an original was retained, it is an explicitly labelled optional evidence source, never a hidden fallback presented as learned recall. |
| Witness pointers | Stable source/event IDs and derivation links for assertions and summaries. If source content was deleted, preserve honest provenance and report source unavailable rather than pretending it can be reconstructed exactly. |
| Global memory, per-agent working context | Share one store while each task has its own cursor, selected cells, detail budget, and working state. Agent attention must not mutate another agent's memory content. |
| Decay changes accessibility, not truth | Reduce default retrieval priority or detail; do not infer obsolescence from low access. Keep event time separate from add time and usage. This does not override user-approved forgetting and reclamation. |
| Model-specific performance history | Record core/version, reader, prompt/interface version, task type, evidence coverage, and actual outcomes. A new core inherits memory, not an unearned reliability score. Source origin matters more than a prestigious model name. |
| Independent review of source evidence | Review proposed learned content against actual source events before sealing. Keep another reviewer's verdict out of the first pass. Use deterministic integrity checks for IDs, hashes, and links; use semantic review for meaning. |
| Bounded escalation | Distinguish missing evidence (retrieve), inability to use evidence (try another core), and forbidden access (requires authorization). A stronger core cannot supply an absent personal fact. |
| Deferred relevance | A memory can become useful after a project milestone without being deleted in the meantime. Treat deterministic triggers as a later convenience, not a prerequisite for learning. |

## Do not import unchanged

- Permanent R5 archives and absolute no-deletion rules conflict with the current learned-memory design and its forgetting lifecycle.
- Five fidelity levels, Chief approval for every deep read, mandatory agent rosters, numerical personalities, credits, and ego machinery are not needed for the next prototype. Keep useful contracts without recreating the bureaucracy.
- Control-Room explicitly allows every agent to discover every issue. Its detail levels are not confidentiality permissions. Future provider/agent permissions must be separate, enforced before returning even a trace if that trace is sensitive; deeper retrieval must not implicitly widen authorization.
- A raw log is evidence of what was said or produced, not proof that the statement is true. Preserve reported/observed/inferred status; do not train generated claims as user testimony.
- Hashes prove byte integrity, not semantic fidelity. Likewise a model's confidence and randomly varied audit prompts are not calibrated correctness guarantees.
- Do not respond to every weak-core failure by adding prompt restrictions or recruiting a human. Our LFM direct-evidence failure is a concrete reason to distinguish core choice from retrieval quality.
- Restricting access because an agent repeatedly misuses a memory can hide the cause of failure. Diagnose retrieval, representation, and core behavior first; defer the old leech mechanism.

## Small next experiment

Extend the dog pilot with one bounded request for more evidence. Present the surviving-dog question with its currently incomplete retrieved context. Let the core name the missing relation, retrieve associated learned cells, then answer with the evidence obtained. No oracle ID or source text may be inserted secretly. Preserve a payload-disabled condition and an ordinary-record baseline.

The desired contrast: the death record exists, so a successful additional retrieval can resolve the cause; the exact death day was never supplied, so the system must still say unknown. Log which cells were read, why retrieval stopped, resulting answers, total rounds, bytes and cost. This tests a concrete piece of the old escalation design without rebuilding Control-Room.

After that, capture a real short interaction, propose episode boundaries and associations automatically, validate and seal them, then test a fresh core invocation. Shared subagent writing, periodic curation, and provider routing can follow once this learning path works.
