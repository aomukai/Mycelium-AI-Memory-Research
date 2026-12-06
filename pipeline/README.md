# Current deployment

Migrated to trainbox on 2026-09-26; see ../docs/TRAINBOX_MIGRATION.md.
The workstation selector below is retired and refuses changes after migration.
The following preparation notes are historical, not live operating state.

# Selectable Personal Mycelium research pipeline

Prepared on 2026-09-26. **Not selected, not running.** Filament's live profile and
services were not modified. The new database is paused with zero activations,
zero jobs, an empty canonical wiki, and an unfiled retrospective pilot handoff.

## What carries over

The existing Lab UI, login account, campaign threads, settings, model routes,
hourly researcher cadence, compact briefings, TODO/decision workflow, on-call
machinery, Luna filing/receipts, narrow goal-alignment checks, Astra scientific
review, investigations, successor checks, single-run gate, durable execution,
late-result filing and bounded recovery. Runtime is a separate snapshot under
runtime/, so changing this profile cannot redeploy the old Lab accidentally.

Roles: saved researcher (initially gpt-6-astra/hourly), gpt-6-luna librarian and
alignment checker, and separate fresh gpt-6-luna experimental core invocations.
Experimental core calls never receive the researcher briefing or evaluation key.

## Switching later

From /path/to/mycelium:

```bash
python3 pipeline/switch.py mycelium           # preview only
python3 pipeline/switch.py mycelium --apply   # explicit future selection
python3 pipeline/switch.py filament --apply   # switch back later
```

Pause the currently selected Lab first and let accepted work finish. Switch checks
both databases, remote Filament gate/worker and local Mycelium gate. It does not
cancel or migrate jobs. It carries current editable settings to the destination,
preserving project-specific prompts, transport and librarian identity. Separate
databases retain separate campaign histories; the Lab login works in either.

An applied switch repoints the existing API/daemon services and the appropriate
librarian timer. The destination remains **paused**; resume through the Lab only
when ready. No service units or drop-ins have been installed by preparation.
If selection fails after service shutdown, keep both profiles paused, inspect the
reported failure, and reconcile the selector/drop-in before starting services.
There is no automatic rollback that could duplicate accepted work.

## Verification and runtime limits

- 39 copied/adapted gate, alignment and scientific-review tests passed.
- 22 prototype/staging tests passed; no model calls in these tests.
- Config validates; isolated deployment manifest records all 317 runtime files.
- The staged profile rejects researcher/core/experiment launches before execution.
- Librarian tick returns paused without invoking Luna.
- No paid headless calls, experiments, scheduler runs or GPU work were launched.

The local experimental adapter and role transport are mechanically prepared;
end-to-end paid headless execution is intentionally deferred until authorized.
Codex uses existing sign-in, ephemeral calls and structured output; see
[official non-interactive documentation](https://learn.chatgpt.com/docs/non-interactive-mode).
No new API key or provider billing setup was introduced.

## LFM retirement

LFM is no longer the configured core and has no model-path requirement in this
profile. Historical runs and the optional old adapter remain for reproducibility.
The shared 230M cache was not deleted because the old deployment explicitly lists
it as a required asset. This profile needs only the NumPy baseline plus Codex;
Torch/Transformers are optional historical-test dependencies.

## First research boundary

Actual Luna first files wiki/inbox/manual-pilots-bootstrap.md. Astra checks that
history, chooses a useful next dependency, obtains alignment, reads the filed
plan, and performs scientific review before launch. Setup did not manufacture a
Luna receipt, approve a new experiment, or claim semantic learning was solved.
