# Manual prototype decisions — 2026-09-26

The operator authorized a separate workstation project. This does not pivot,
pause, or otherwise alter the autonomous Mycelium_Filament Lab. The design document
remains the original proposal; this file describes the narrower implementation.

## Reused lessons

The previously inspected Filament experiments motivate acquisition checks before
retention/transfer claims, separating correction from collateral loss, immutable
parent state, and checking inference for writes. MF-0253 and MF-0254 belong to
that separate project; they are not experiments on this implementation. Existing
Mycelium and Filament code and records have not been deleted or modified.

This baseline uses the same broad idea of local linear associative learning, but
is newly implemented fixed-position ridge regression, not a copy or port of the
Filament recurrent byte model. It cannot establish that either model's properties
transfer. It removes shared mutable reader state so append isolation is explicit.

## Contract clarified in this conversation

Sealing freezes learned weights, not metadata. Event time precedes added time in
default ranking; a recently added childhood episode does not become current belief.
Links can connect conflicting experiences without resolving them by overwriting.
An explicit historical question can start at an older cell. Unknown times remain
unknown. Approximate temporal intervals still need implementation.

## Why this first baseline is intentionally weak

Position-to-byte fitting is an associative memory with trained parameters, but
no semantic abstraction or language generalisation. It is much larger than the
original strings. Its purpose is to make learned payloads, immutable append,
metadata edits, traversal budgets and the replaceable-core interface concrete.
A claim of useful learned episodic memory requires stronger cells and held-out
queries. Do not attribute core-language ability or metadata lookup to the cells.

For the three-episode pilot, predeclared checks are exact decoded bytes after
reopening, all prior weight hashes unchanged after every append, expected event
ordering, no weight mutation during recall, no text from disabled payloads and
one entry only when graph links are disabled. All must hold. Failure is reported;
there are no automatic retries or width/seed sweeps.

Latency counters measure Python retrieval/decoding with warm OS caches, excluding
core generation; weight byte counts are logical blobs read, not physical disk
traffic. SQLite file size includes metadata and page overhead. No scaling or
perceptual-latency conclusion follows from this tiny run.

## Core interface

The official Liquid model card documents local serving and chat-completions use:
https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct
The interface here only sends text/structured recollections; it does not couple
memory weights to LFM hidden states or train the core. An existing local server is
required for that HTTP adapter. The first three-episode experiment did not run a core.

The subsequent dog pilot ran the already cached LFM2.5-230M through a separate
foreground offline CPU Transformers adapter. Its weights stayed unchanged.
See DOG_TRIAL_PROTOCOL.md and runs/003-dogs-plain-interface/SUMMARY.md for
results, including retrieval failures and unreliable core answers.
