# Personal AI: Frozen Core + Episodic Mycelium

Date: 2026-09-25 (Japan)

Revision: 2 — incorporates the discussion through 22:03 JST.

Status: exploratory design proposal and candidate next prototype. Interest in this direction has increased, but the current project has not been abandoned. This document does not authorize a research pivot or claim an implemented capability.

Origin: the author's design discussion on 2026-09-25. Architectural intent comes from that discussion; interface details and experiments below are proposed implementation choices. The March exocortex specifications were subsequently read as historical design context. Their ICM orchestration and permanent-archive requirements are not inherited. The repository and the referenced experiment 36B were not inspected when preparing this document.

## 1. Purpose

Build a personal AI whose accumulated memories survive changes of foundation model, device, and available capabilities.

The personal system is **X + mycelium**: an interchangeable frozen transformer core, plus a persistent network of learned memories and associations. Continual learning happens at the level of the whole system. It does not require continual modification of the core or continual retraining of every memory branch.

The central shift is from maintaining universally current knowledge to preserving experiences. A memory records what was encountered, said, believed, or inferred in a particular context. A later experience may supersede an earlier belief for present-day reasoning without overwriting the memory of having held it.

The design has four main pieces:

| Piece | Responsibility |
| --- | --- |
| Frozen transformer core | Interpret retrieved memories, reason, request further evidence, and produce answers. |
| Learned memory cells (hyphae) | Encode experiences and associations in trainable local state. |
| Mycelium graph | Connect memories, entities, media, relationships, and temporal context. |
| Traversal harness | Select and activate small graph regions, maintain working state, enforce capability and resource limits, and coordinate memory writing. |

The lookup/index layer belongs to the harness, independently of the core. In this document, “lookup” is a functional requirement, not a commitment to a particular Engram implementation.

## 2. Motivation and current evidence

The current research asks whether learned answers can be revised without disturbing other answers. The user-supplied report dated 2026-09-25 19:17 states:

| Condition | Initial acquisition | Requested corrections | Unchanged answers retained |
| --- | --- | --- | --- |
| Delta correction | All 20 answers in all 5 runs | 10/10 | 59/90 |
| RLS correction | All 20 answers in all 5 runs | 3/10 | 90/90 |

Delta lost 3–9 unchanged answers per run, totalling 31/90. Neither method met the combined correction-and-retention requirement. Rehearsal with matched teaching controls was proposed next. These are reported results, not independently reproduced measurements in this document.

Episodic memory changes the requirement: retain “I was told A then” and add “I was told B later.” Present-day interpretation can happen during inference. It may therefore reduce the need for destructive factual correction.

The revised allocation rule is appendage: once a hypha is sealed, new experiences do not modify its weights. With stable shared readers/encoders, this prevents direct overwriting of sealed memories during new learning. Interference may still occur inside a writable hypha before sealing, while changed routing can make an unchanged memory harder to find. Existing acquisition, retention, isolation, and growth experiments remain relevant, but in-place correction is no longer the central requirement. Neither success nor failure of the present correction experiment alone decides this proposal.

## 3. Intended properties and boundaries

- The core remains frozen during ordinary memory learning.
- New learning writes to unsealed cells or newly allocated hyphae; sealed cells remain unchanged. A full hypha is sealed and another allocated.
- Only selected cells or a bounded branch participate in each local learning or recall operation.
- There are no ICMs or spawned prompt-role experts. Optional downloaded specialist cores are separate from memory cells.
- The entire mycelium is never required in accelerator memory for a query or teaching step.
- Persistent memory grows through new cells and links; active computation is selected separately from total stored capacity.
- Several branches may contribute to one answer, without simultaneous loading of all their learned parameters.
- Newer information is usually a useful first retrieval candidate; older retained memories remain reachable. Deliberate abstraction and forgetting are allowed.
- Missing modalities limit access to particular payloads, not the existence of those memories.
- Storage pressure triggers an explicit choice; it does not silently destroy personal history.
- “The state is the model” refers to the persistent personal state: cell parameters, graph, indices, provenance, and lifecycle policies. Behaviour still depends on the chosen core.

This is not a claim of consciousness, unlimited storage, guaranteed identity preservation across cores, or proven superiority to retrieval over documents. It is not a plan to train a new general-purpose foundation model.

## 4. Memory semantics

### 4.1 Preserve experience before reconciling belief

An accurate memory of an inaccurate belief is still useful. “As a child I believed Santa existed” can remain accessible after adulthood. The memory of two Monchichi guarding a pillow from ghosts is an episode, not a factual defect to repair. Neither example imposes a duty to preserve it forever; the user explicitly considers the Monchichi memory dispensable.

An incoming assertion should retain its source and status. These are different experiences:

- The user explicitly reported something.
- The model observed something in an image.
- The assistant inferred or guessed something.
- A retrieved source asserted something.
- The assistant recalled a prior memory.

Recalling or repeating an inference must not automatically turn it into independent confirmation. Link the new occurrence to its origin.

### 4.2 Time is part of the graph

The conceptual “four-dimensional mycelium” is an association network with temporal structure, not a requirement for a literal four-dimensional coordinate embedding.

Distinguish at least:

- **Recorded time:** when this system encountered the information.
- **Event time:** when the described event occurred, possibly an interval or unknown.
- **Validity context:** when a claim applies, if known.

An old event discussed today is not a new event. A photograph uploaded in 2026 is not necessarily a photograph taken in 2026. Missing dates must remain missing or explicitly uncertain.

“What do we currently think?” and “What did I think at different stages of my life?” use different traversal policies over the same history. Newest-first is a default heuristic, not an automatic truth rule.

### 4.3 Duplication and context

The same concept can participate in multiple branches. “Hot” can appear in food, weather, and fever memories. Contextual duplication is permitted. Identical repetitions can later be consolidated, while retaining important occurrences and provenance.

Branches need not be exclusive categories. Shared concepts and cross-links make this a graph, with cycles and multiple parents. “Deeper” may mean an older episode or additional associative detail; it need not mean a fixed position in one global tree.

### 4.4 Useful continuity, not a permanent archive

Not every experience must remain recoverable. A retained abstraction can replace detailed memories, and some memories can be forgotten entirely. The system should not imply that deeper traversal will recover detail that no longer exists.

The user's example of remembering a father's stubble, glasses, and aftershave without a complete visual impression illustrates the desired tolerance for partial recollection. It is a design analogy, not proof of a particular biological compression mechanism.

Protection and fidelity are distinct choices: preserve a concept and its meaningful associations, preserve selected episodes at high fidelity, or permit consolidation. Cherished memories such as those of ミルク need not force permanent preservation of every incidental detail. The system must acknowledge incomplete recall instead of filling gaps with invented specificity.

## 5. Representation and interfaces

The following is a proposed logical contract, not a prescribed on-disk schema:

| Record | Minimum useful contents |
| --- | --- |
| Memory cell | Stable ID, format version, parameter/payload references, required reader or adapter, modality requirements, training provenance, lifecycle state. |
| Episode/source | Session and event IDs, recorded/event times, source role, assertion/observation/inference status, source references. |
| Concept/entity | Stable ID, names/aliases, ambiguity information, links to relevant cells and episodes. |
| Association | Endpoints, relationship type, temporal context, provenance, and confidence/status where applicable. |
| Retrieval descriptor | Compact entry-point information, compatible encoding version, references to candidate cells. |
| Protection rule | Protected seeds, relationship scope, traversal radius, exclusions, and user-approved policy version. |
| Working state | Original prompt, subquestions, retrieved evidence IDs, intermediate contributions, unresolved candidates, visited links, and budgets. |

Learned weights are the proposed memory substrate, but exact IDs, dates, provenance, and links may use ordinary explicit storage. This does not require forcing every bookkeeping field into weights.

Memories themselves are learned weights, not a collection of summary documents serving as the primary recall store. Explicit metadata and temporary session logs remain legitimate infrastructure. Permanent originals are optional, user-selected artifacts rather than a required R5 archive. A source ID can identify the origin of a memory even after the source content has been deleted; retrieval must report that the original is unavailable. Learned visual recall must not be represented as exact recovery of an original image unless demonstrated.

### Cells, semantic regions, and physical files

A hypha is a unit of learned state. A semantic region is an overlapping set of related hyphae and connections. A file is a storage container; it is not a definitive category such as “dog” or “cat.”

The region associated with ココア might span 500 files, overlapping the region associated with ミルク. The number 500 is illustrative, not a capacity estimate. A broad question may need very few cells; a detailed question may traverse many more.

Sealed hyphae may be grouped into stable packs to reduce file overhead and scattered I/O without merging or retraining their weights. Preserve cell IDs and offsets so logical associations survive repacking and the harness can read a subset. Physical grouping is an optimisation, not a change in what a memory means.

### Core independence

Core independence requires a durable boundary. For an initial prototype, the core could submit text/structured memory queries and receive text/structured recollections with evidence IDs. A separate stable memory reader/writer would interpret the cells.

Cells trained directly against one core's hidden states, tokenizer, or image embeddings are not automatically portable to another core. Such a design needs an adapter, a shared representation, or migration. LFM, Gemma, and Qwen are examples of intended interchangeable core families, not a claim that every variant has matching capabilities.

Changing the core may change reasoning, style, retrieval choices, and error rates even if the stored memories are unchanged. Portability means continuity of accessible history, not identical output.

### Modality access

A text-only core may still access an image's date, entity links, and previous textual observations while being unable to inspect its pixels. It should distinguish remembered visual descriptions from current visual inspection.

Example: “I remember discussing pictures of both dogs, but I cannot compare the images with my current capabilities.” If a prior sourced description exists, it can report that description without claiming to have looked again.

## 6. Inference by rounds

### 6.1 Independent branch consultation

For “Warum ist die Banane krumm?”, lookup might nominate fruit, evolutionary, and cultivation-related branches. Each selected branch is consulted separately using the original prompt and a clearly scoped request. Its contribution is saved before the next branch is activated. The core then synthesizes the contributions.

This is **core + one branch, repeated**, not core + all branches resident together. Every memory region need not supply the whole answer, and the procedure is not merely a search for one winning expert.

### 6.2 Following associations

Deeper traversal may use discoveries from earlier rounds to formulate a new subquestion. Preserve the original prompt as the anchor while keeping independent branch results distinct from subsequent synthesis.

```text
persist original prompt and initialize working state
find initial entry points using the external index
while useful candidates remain and the resource budget permits:
    choose a candidate cell or bounded branch
    check payload and reader capabilities
    activate only that local memory region
    recall against the original question or an explicit subquestion
    save contribution, source IDs, uncertainty, and possible next links
    unload or evict the region according to the working-set policy
    decide: follow a link, revisit an alternative, or finish
produce an answer from accumulated evidence; acknowledge unresolved gaps
```

The core must be able to abstain. Plausible output from a branch is not proof of relevance. Cycles need visited-state handling; previously rejected paths should remain recoverable where the budget permits.

Accumulated working state also consumes memory. Keep compact evidence references and bounded summaries rather than loading every saved latent state indefinitely. Core-specific caches are temporary acceleration artifacts, not the portable form of personal memory.

### 6.3 Entry points and scaling

Two candidate policies are retained from the discussion:

1. Consult the first hypha of each branch, retain promising paths, and progressively narrow traversal.
2. Use an independent index to nominate relevant entry points, with round robin as a fallback or experimental baseline.

Exhaustively checking B branch entrances costs work proportional to B. Sequential loading bounds simultaneous residency, not total latency or I/O. Indexing must therefore be evaluated separately from learned memory quality.

Set practical limits on rounds, bytes read, latency, and working-state size. “As many steps as needed” expresses adaptive reasoning depth; actual execution must stop or report an incomplete search when resources are exhausted.

### 6.4 Dog example

In the illustrative scenario, ココア and ミルク have individual image links, a relationship, shared photographs, and episodic conversations. The scenario includes a report that ミルク died in 2025; this is example input, not independently verified biographical data.

A photograph reliably dated as taken in 2026 could rule out ミルク under that history. An upload date alone could not. The core may inspect individual images, then a shared image, and compare available evidence. If evidence remains insufficient, the appropriate result is that the image shows a Cavalier but cannot confidently be assigned to ココア, ミルク, or another dog.

## 7. Learning and graph growth

Every interaction or inference event can become an experience available for learning. This does not require an immediate weight update on every generated token or internal inference round. Capture events first; choose the write granularity and consolidation schedule experimentally.

Proposed write lifecycle:

1. Capture the experience with its source ID, role, dates, and modality references.
2. Find related entities and episodes; preserve ambiguity rather than forcing a match.
3. Select a bounded unsealed cell group or allocate new hyphae. Never reopen sealed cells merely to append an experience. Define capacity/fullness operationally using learning quality and resource limits, rather than assuming weights have an obvious byte-like fullness indicator.
4. Train the local memory representation while the core, sealed cells, and shared interpretation components remain frozen. Seal completed hyphae and allocate successors as needed.
5. Check acquisition and retention on the affected scope, including paraphrased recall where relevant.
6. Commit the memory and its graph/index updates consistently, or retain the captured event as pending if training fails.

Ten unrelated experiences should not be forced into the same writable branch. Conversely, every extra fact need not create a new branch. Allocation, sharing, splitting, and size limits are open research questions.

Adding a new experience about an existing entity generally extends its history. A contradiction may create an explicit “later account differs from earlier account” link rather than overwriting either record. Wrong entity assignments, encoding errors, and false provenance still require repair; append-only experience does not make bookkeeping infallible.

If writable cells share encoders or other trainable components, those components can reintroduce global interference. All such dependencies must be included in the locality claim and measured.

### 7.1 Delayed training: the dream round

Conversation and memory training are separate activities. A small phone model may conduct a session while a stronger configured model later analyses its portable record and proposes what to learn and where to connect it. The harness executes actual cell training; the reviewing model does not directly mutate weights.

Store messages, relevant observations, accessed cell IDs, model identity, and pending candidates. Core-specific hidden states or caches may be supplementary, but cannot be assumed interpretable by a different core.

During idle periods:

1. Review queued sessions, distinguishing user statements, observations, model guesses, and repeated recollections.
2. Select useful experiences and proposed links; leave unsupported interpretations labelled as such.
3. Train new/unsealed cells under the writer's permissions.
4. Validate acquisition and sealed-cell integrity, then publish the new cells and graph changes together.
5. Retain or delete staging logs according to the agreed policy after successful incorporation; failed writes remain explicitly pending within a bounded queue.

Use stable session/event IDs to avoid accidentally treating replayed sessions as independent evidence. Reading a memory during inference does not itself authorise permanent learning. Pending sessions should remain available to immediate conversation when needed, clearly distinguished from committed learned memories.

The conversational core, dream reviewer, and harness training engine can be different components, on different machines and schedules. Data stays local if review and training are local. A cloud reviewer necessarily receives whichever session material is sent for analysis, even when weight training remains local.

The prototype should use simple capture, write, and recall boundaries. It need not introduce a large review pipeline to run a small experiment. Existing research safeguards remain applicable where already required by the repository.

## 8. Capacity and user-directed pruning

### 8.1 Visible storage limits

Track actual bytes for cell weights, indices, graph metadata, source media, checkpoints, pending writes, and temporary training needs. Tiny cells alone do not establish a small system footprint.

Before capacity is exhausted, report recent growth and remaining usable storage, for example: “Our last ten sessions used X. This device has Y available. I can pause learning, you can free space, or we can review memories for pruning.” Reserve headroom for finishing writes and recovery.

If learning pauses, conversation and existing-memory recall may continue. Any temporary capture must also have a stated bound and retention policy; an unbounded pending queue is not a storage solution.

### 8.2 Protection

Ask whether any memories should be protected. Protecting ココア and ミルク can begin from their concept IDs and expand through selected relationship types up to N hops. Preview the resulting set and storage cost before approval. Unrestricted graph expansion can protect most of a densely connected graph unintentionally.

Protection applies to distributed semantic regions, not just a name cell or one assumed “dog file.” Translate the selected region into the cell IDs, packs, and links to preserve. Excluding entire files, including a few related packs, is a valid conservative implementation even if it retains incidental material. Repacking must preserve protection membership. Protection must include the artifacts and links needed to retrieve the protected memories. Define how future related memories inherit protection. Neither age nor low access frequency alone is sufficient grounds for deletion.

### 8.3 Reviewable pruning lifecycle

Ask what can safely be forgotten, then prepare a concrete proposal:

1. **Summarise or consolidate:** propose what should remain and which details may be lost. In the learned-memory design, consolidation creates a smaller learned representation, not a mandatory permanent summary document. A human-readable proposal can be used for review. Validate retained associations before replacing the old cells, and record the new fidelity limits.
2. **Disconnect:** remove selected originals from normal traversal, retaining a reversible quarantine and restoration map.
3. **Delete:** after acceptance, reclaim the specified artifacts and repair dependent links and indices.

Disconnection does not itself reclaim the original storage. Summarization and verification may initially require extra space, so pruning should start before the device is completely full.

Offer distinct intents: “keep the gist” permits a summary; “forget this entirely” includes derived summaries and associations within the agreed deletion scope. Backups, other devices, and retained sources must be included or explicitly identified as outside that scope.

If one cell entangles protected and deletable memories, do not delete it wholesale. Split or retrain retained content into a replacement and verify it, or report that selective removal cannot currently be guaranteed. Deleting a link alone does not erase an association encoded in surviving weights.

Cold storage is another option: it reduces local residency while preserving history, but does not reduce total stored bytes.

## 9. Model selection, permissions, and deployment

### 9.1 Interchangeable reasoning capacity

The active model is the frozen core plus Mycelium. A lightweight router may choose a basic local reasoner, a locally loaded specialist, or an external model. It may start with a small model and escalate, carrying the question, recollections, unresolved issues, and permissions forward.

A future catalogue of downloadable specialists is a deployment hypothesis, not an assumed available service. The architecture should accommodate both a general-purpose core and many specialist cores through compatible interfaces. Downloaded core models may be cached and removed later without deleting personal memory. Reasoning, modality, latency, and quality depend on the selected core and available adapters.

API or headless-agent integrations are possible reasoning backends. They would request recall and traversal operations through the harness, which executes the learned cells and returns recollections. They do not need to execute arbitrary Mycelium weights themselves. Text exchanged across this interface does not make the underlying memory store a document archive.

### 9.2 Learning permissions belong to the harness

Separate permissions for reading memory, following links, proposing learning, authorising training, and pruning. A trusted local model may be allowed to request learning directly; an external endpoint may be read-only or restricted to proposals. The harness enforces these policies regardless of model output.

Bind trust to configured model/endpoint identities, not a model's claimed name. Frozen inference does not change the core's weights. Poor output can still contaminate later memory if the harness admits it without appropriate attribution or review.

A future shared protocol could convey personal-entity identity, authorising account, capability declarations, and session permissions. A provider could offer its own compatible harness and provider-side controls, while the personal harness retains local controls. This is a possible future integration, not a claim about existing provider support and not a prerequisite for a local prototype.

### 9.3 Hosting choices

The phone may run the complete local system, a small core with remote memory access, or only a chat client. The harness and central memory store may run on a home desktop, another owned machine, or a rented host. Use authenticated encrypted transport when crossing untrusted networks; a private connection changes reachability, not the need to identify clients.

Example: phone client → home harness → selected local memory recall and cloud reasoning → home harness → phone response. The home harness can initiate cloud requests without exposing its memory store directly to the provider. Selected recollections supplied to the provider do leave the host; the complete store need not.

A central store can avoid multi-device learning conflicts initially. The configured reviewer processes sessions and starts local training during idle periods. Disconnected or unavailable hosts should produce an explicit reduced-memory mode rather than pretend the history was consulted.

### 9.4 Backup and recovery

Sealed cells permit incremental backup: copy new packs plus a consistent snapshot of graph/index state, protection policies, reader compatibility information, and pending sessions. Stable packing avoids rewriting all history on every addition. A recovery check must restore both accessible weights and the paths needed to find them.

Lossless compression is an empirical question for actual cell files; measure size and restoration cost without assuming a compression ratio. Weight quantisation is a different, potentially lossy change requiring recall validation.

Git may track manifests and metadata; large binary payloads may require separate storage or Git LFS. A manifest-only clone is not a complete backup unless all referenced payloads are preserved. Encrypted incremental backups to another owned machine are another implementation option. These are deployment choices, not requirements to use any particular hosting service.

Backup retention must respect the agreed meaning of deletion. A pruning operation does not automatically erase historical backup copies.

## 10. What must outperform ordinary retrieval?

A graph over transcripts, images, and summaries already provides a meaningful baseline. Merely storing information in weights does not establish an advantage.

The learned-cell hypothesis is that local training can offer useful associative recall, compact representation, or cross-context access that justifies its cost and error profile. If a cell only reconstructs a chat fragment less faithfully and more expensively than storing that fragment, it has not justified itself.

Use the same core, source experiences, query set, and comparable resource budgets to compare:

- Raw records with ordinary retrieval.
- Explicit graph traversal over records and summaries.
- Learned memory cells with the same graph and traversal policy.

Keep exact metadata available equally across conditions. Do not let the learned-cell condition secretly answer from full transcripts while attributing success to weights. Separate payload-disabled and link-disabled checks can establish what each part contributes.

## 11. Staged experiments for a later decision

These are proposed gates, not additions to the active campaign. Set concrete thresholds and budgets before each experiment; preserve failed acquisition attempts in the results.

| Stage | Small experiment | Decision it informs |
| --- | --- | --- |
| 1. Local memory | Teach a few episodes; test literal and paraphrased recall, source identity, and time. | Can cells preserve experiences faithfully enough to proceed? |
| 2. Independent growth | Add unrelated episodes to new branches while old branches and the core stay frozen; verify sealed-weight hashes, existing recall, and measured residency. | Does growth preserve old memories without whole-model training/loading? |
| 3. Linked recall | Supply the correct entry point, then test one- and multi-link questions, ambiguity, and abstention. | Can traversal combine memories before routing quality becomes a confound? |
| 4. Entry-point selection | Compare known entry points, exhaustive branch-head scans, and indexed candidates. | Where do retrieval misses and scaling costs arise? |
| 5. History | Store changing beliefs and ask both present-oriented and historical questions; include misleading recent repetition. | Does recency coexist with provenance and temporal reasoning? |
| 6. Core/device changes | Recall the same store through two frozen cores; then remove visual capability while preserving image-linked metadata. | Is the interface portable, with honest capability degradation? |
| 7. Delayed learning | Capture with a small core, review later with a stronger one, resume interrupted writes, and replay an already-processed session. | Can learning be deferred without losing useful experiences or duplicating evidence? |
| 8. Pruning | Protect designated episodes, consolidate repetition, disconnect and restore, then delete approved content. | Can storage shrink while protected recall and deletion scope remain correct? |

The first user-value demonstration should be teaching through correction: the frozen core fails a task, the user explains a method, the system learns the episode, and the same core later handles a different instance. Compare no memory, ordinary retrieval, and learned cells; distinguish recalling the correction from applying it successfully.

Begin text-only. The dog/photo example is a later demonstration, after local learning and linked recall work. Treat a scan-all policy as a diagnostic baseline, not a solved scalability result.

Record acquisition/retention, factual recollection fidelity, source attribution, unsupported assertions, temporal mistakes, retrieval coverage, rounds, latency, peak RAM/VRAM, bytes read, total durable bytes, and training cost. Report averages and worst cases where feasible.

For the first gates, strict small-set recall can be useful. Broader evaluation must include unseen phrasings and composite questions so exact training-answer reproduction is not mistaken for useful memory.

## 12. Main unresolved choices

- What is the smallest useful cell, and how much parameter and optimizer overhead does it require?
- How are episodes distributed, branches split, and cross-links learned or assigned?
- Can a stable reader/writer remain independent of the replaceable core?
- What cell format preserves useful experiences in weights while keeping bookkeeping explicit and avoiding dependence on retained transcripts?
- What defines when a hypha is full, and how are partially learned cells handled before sealing?
- How can a cell indicate relevance or insufficient evidence without inventing a recollection?
- How are index representations versioned if the model producing them changes?
- How much state can be carried between rounds without uncontrolled context growth or summary drift?
- How are offline device writes reconciled while maintaining IDs, protection rules, and deletion state?
- Can meaningful sub-memories be pruned when representations overlap?
- What prevents the system's own repeated speculation from becoming apparently corroborated memory?

## 13. Revisit criteria

This is now a serious candidate for the next bounded prototype, because it separates personal learning from developing general reasoning and perception from scratch. Current experiments should inform the decision; updating this document does not itself switch the active campaign.

Proceed if a small prototype shows separately writable memories, useful linked recall, bounded active residency, and a credible benefit over graph-based retrieval of explicit records. Continue to measure total work and storage as the graph grows.

Revise or shelve the learned-cell component if memory fidelity remains poor, portable interfaces require retraining the whole store, traversal becomes prohibitively expensive, or ordinary retrieval offers the same benefit more reliably at lower cost. The personal graph and user-directed lifecycle may remain useful even in that outcome.

The proposal's central claim to test is: **a frozen, replaceable core can reason over a growing personal history encoded in small learned cells, consulting only the relevant parts in successive rounds, while the user retains control over what is preserved or forgotten.**


## 14. Revision notes and relationship to the March exocortex

Revision 2 replaces several assumptions from the first draft:

- New learning appends capacity; sealed memories are not revised in place. Explicit consolidation/pruning is a separate lifecycle operation.
- Memory is distributed across overlapping regions and many files. Files are containers rather than semantic categories.
- Memories live in learned weights. Temporary logs and optional originals do not constitute a mandatory lifelong archive.
- Useful partial recollection and user-approved forgetting are acceptable. Protection does not automatically require maximal fidelity forever.
- No ICMs or spawned prompt-role experts are required. The frozen core reasons; the harness mediates learned-memory access.
- Conversation, review, and training can be separated by time, model, and machine.
- Routing, permissions, provider protocols, hosting, and backups are modular engineering around the learning/retrieval research.

From the March documents, retain the aims of personal continuity across cores, retrieval in small successive steps, source awareness, and honest uncertainty. Do not import their “never delete,” permanent raw-log recovery, ICM runtime, or ego-layer mechanisms as requirements. Their broader identity philosophy is historical context, not an implementation dependency.
