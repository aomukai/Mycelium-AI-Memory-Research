# Lab status and reporting

Every tab uses the same palette and a text status banner. Green means normal
operation, including cooldowns and asynchronous filing waits. Yellow means a
manual pause, maintenance, provider wait or a recoverable technical problem.
Red means operator intervention is required. Scientific rejection or an unexpected
but valid result is not a technical fault.

Operational status persists in the Lab database with an event history. New
experiments fail closed while a problem remains unresolved; repair decisions,
mechanical checks and filing can continue during a recoverable pause. The normal
pause button still stops all new research decisions. A stopped condition requests
that same safe pause; accepted work may finish. Recovery never silently overrides
an operator pause. A verified hardware emergency may need an external shutdown;
this feature does not claim to detect smoke or power faults itself.

From the canonical project root on trainbox:

```
.venv/bin/python pipeline/lab_condition.py status
.venv/bin/python pipeline/lab_condition.py paused --summary 'The lab is repairing a problem before continuing.' --evidence path/to/diagnostic.json
.venv/bin/python pipeline/lab_condition.py stopped --summary 'Training cannot continue because the disk is full.' --action 'Free space on trainbox, then resume the lab.' --evidence path/to/diagnostic.json
.venv/bin/python pipeline/lab_condition.py resolve --id EXACT_CONDITION_ID --reason 'The repair passed the relevant checks; evidence: path/to/report.json'
```

Use the true observed cause, or state that it is unknown. Nonzero experiment
termination automatically creates a repair pause. Preserve the failed run, diagnose
it, and resolve the condition only after a verified repair. The normal reviewed
plan still authorizes any rerun. Source-code changes invalidate prior implementation
hashes normally. Status controls never bypass those gates.

Only unresolved operational events affect the palette. Historical failures remain
in records without permanently turning the page red. Operator questions block their
campaign and show red until answered, then yellow while the reply is pending.
Blocked recovery and deployment mismatch also stop new dispatch. A stop with an
explicit condition offers “Resume after repair”; the button acknowledges the exact
shown condition before requesting running state. A stale acknowledgment cannot
clear a newer problem. Derived blockers must be fixed at their source.

The browser refreshes global status on every tab. Request failures/timeouts turn
an already-loaded page red and label it “Connection lost”; remote execution is
unknown. Controls are disabled and reconnection is retried. A newly opened page
cannot display this UI while its server is unreachable; the browser will show its
own connection error. The UI does not claim to stop an unreachable machine.

Visible thread prose describes research and operator-actionable problems. Routine
self-repair logs, error codes and verification details remain in technical notes.
Do not conceal lost results or meaningful limitations of scientific claims.
