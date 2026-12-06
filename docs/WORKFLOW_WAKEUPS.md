# Completion-driven workflow continuations

One run includes its entire workflow and all follow-up work. The selected interval
comes from live Lab settings. The full cooldown starts after the final follow-up
finishes. While a registered filing or accepted experiment is pending, the run
stays open and no new research cycle can start, even after an older deadline.
The dashboard shows pending follow-up work instead of a cooldown countdown.

During the current activation, after publishing a complete handoff, register:

```
.venv/bin/python pipeline/workflow_wait.py --activation CURRENT_ACTIVATION_ID --handoff wiki/inbox/EXACT_HANDOFF.md
```

After gated durable launch, register the accepted experiment instead:

```
.venv/bin/python pipeline/workflow_wait.py --activation CURRENT_ACTIVATION_ID --experiment MY-NNNN
```

Use the actual activation ID from the task payload. Registration is one exact
wait per activation. Finish the activation promptly; do not poll. Filing binds
the handoff path and content hash to an actual verified Luna receipt. Register
before Luna consumes the handoff; if it has already been consumed, inspect the
receipt and handle completion in the current activation instead. Experiment waits
bind the run's start identity and detect success, failure or interruption. A
terminated service without a terminal ledger entry requests recovery, never success.

The ordinary scheduler checks completion every 15 seconds, with no model call for
polling. Dispatch normally adds another scheduler tick. Only a completed waiting
activation can wake. Events are consumed once in a durable database transaction;
paused state, operator questions and active invocations block automatic wakeups.
A regular activation cannot supersede a pending dependency. Restarting services
does not forget consumed events or a completion already committed for dispatch.
Unregistered events do not invent a reason for a wakeup.

Follow-up turns carry observation.workflow_continuation and remain part of the
same run. Complete related planning, implementation, review, experiment execution,
interpretation and filing through the existing gates. Register the next concrete
asynchronous dependency when needed. Do not open an unrelated research cycle or
new campaign. No substantive_not_before deadline applies during this workflow.

The former four-early-wake cap is replaced by once-only dependency consumption:
follow-ups are part of the run, not exceptions to a running cooldown. A completed
dependency cannot trigger repeated invocations in the same cycle. Failed turns
retain normal failure handling. Changing the interval recalculates the cooldown
from the last completed follow-up, never the first invocation's finish.

Validation: once-only events, exact receipt binding, terminal failures, pause and
operator waits, active-run exclusion, stale waits, duplicate-event exclusion and cooldown
after final follow-up are tested. A disposable copy of the real Lab database verifies both
job payloads against the actual coordinator/schema without dispatching a model.
