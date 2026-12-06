# Personal Mycelium on trainbox — 2026-09-26

Canonical project: `/path/to/mycelium` on `mycelium` (SSH alias
`mycelium-trainbox`). Execution, scheduler, SQLite database, wiki, learned cells,
reports and Codex invocations live there. The workstation tree is a paused
migration snapshot; never sync it over the remote tree after research resumes.

The single local activation and three retrospective wiki records were preserved.
Campaign 1 continues with its existing TODO. Researcher is saved gpt-6-astra with
3600-second cadence; librarian/checker and isolated experimental core are gpt-6-luna.
Filament remains paused and its librarian timer stopped.

Remote user services, enabled at boot with user lingering:
- personal-mycelium-api.service
- personal-mycelium-daemon.service
- personal-mycelium-librarian.timer (content check every minute)

The workstation runs only personal-mycelium-ui-tunnel.service, forwarding
127.0.0.1:8770 to the remote API. Existing Lab login works. Workstation downtime
removes local UI access but does not stop remote research. Local legacy hub and
librarian scheduling units are stopped/disabled. pipeline/switch.py refuses the
obsolete workstation switching flow after migration.

Use the Lab pause/resume control for routine research operation. Pausing blocks
new work; accepted work may finish. Do not copy stale local database or wiki files
back to trainbox. For diagnosis, inspect remote systemd journal and canonical
.lab state. Do not start a competing librarian or repeat an accepted invocation.

Validation before resume: 39 gate/review tests plus 22 prototype/transport tests
passed on trainbox; all 317 runtime files matched release manifest; SQLite
integrity_check returned ok; wiki audit verified 3 records and 1 receipt. Codex
was already signed in via ChatGPT. Only NumPy was installed in the new virtualenv;
optional historical LFM dependencies were not needed. No training launched as a
migration check. Execution guards now reject workstation launches.

## Dispatch compatibility repair

The first remote activation (research-activation-1-2) was rejected before model
execution because trainbox's existing CLI 0.147.0 did not support gpt-6-astra.
That failure and transcript remain in the database. The known-working local
standalone Codex 0.156.1 package was copied to the remote versioned tools directory;
its binary SHA256 matched exactly. Only this project's dispatch wrapper selects
that executable; Filament's existing CLI symlink was left unchanged. One fresh
activation was requested after the repair. This is an operational retry, not
new scientific evidence.
