# Personal Mycelium Lab handoff — trainbox

Canonical execution, database, wiki and artifacts live at the same project path
on trainbox (mycelium). The local copy is a snapshot. The local Lab URL is an
SSH forward to the remote API. Filament remains paused. One local activation
completed and Luna filed three retrospective records; continue Campaign 1 from
that state. See docs/TRAINBOX_MIGRATION.md for service operations.

## Components

- pipeline/runtime: isolated snapshot of deployed Mission Hub, retaining its Lab
  UI, threads, settings, jobs, recovery and scheduler. Separate fresh database.
- pipeline/profile.json: explicit project identity, models, host and selection.
- pipeline/settings-seed.json: adapted current settings and source draft identity.
- training/wiki_gate.py: receipt/hash binding and single active experiment.
- training/campaign_alignment.py: Luna target check and successor receipt.
- training/research_review.py: Astra post-filing review and investigations.
- training/lab_librarian.py: content-triggered Luna owner, locks and reconciliation.
- training/experiment_service.py: bounded durable trainbox experiment services.
- pipeline/codex_dispatch.py: local headless transport and compact research context.
- mycelium/luna_core.py: fresh frozen-core invocations with experimental inputs
  only and persisted tool events. No LFM dependency or download.

Luna librarian/checker and Luna experimental core are separate roles. Researcher
model and pacing use Lab settings; experimental model/interface versions are part
of the filed experiment. No model-effort overrides or automatic usage resets.

## Research continuation

Bootstrap filing is complete (revision 1, three history records). These pilots
are retrospective development evidence, not preregistered benchmarks. Then Astra
checks evidence and proposes work against the current design/roadmap. Use actual receipts and original reports; do not repeat bootstrap filing.

## Recovery

Inspect gate status and running services once. Never duplicate active/result-pending
work. Use wiki_gate recover for interrupted launch; file before new research.
Use lab_librarian reconcile --invocation ID for an abandoned librarian; inspect
its transcript, repair the cause, then authorize that exact retry. Never erase
retry history or manually clear inbox files. Preserve operational failures.

Pause blocks new dispatch/launch. Accepted work may finish. Switching profiles
requires an idle boundary, including old remote experiments and librarian workers.
No cancellation or migration of pending work. Canonical units run on trainbox.

Source hashes are in pipeline/import-manifest.json. Live runtime and live gate
code were reused, not the stale local Filament snapshot. Old science, wiki pages,
operational jobs and deployment secrets were not copied. Mechanical checks do not
certify future model judgments. All pipeline calls are blocked while unselected.
