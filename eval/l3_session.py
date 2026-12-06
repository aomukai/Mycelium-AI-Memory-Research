"""Offline aggregation of retained L3 attempts into one trial, never core input."""
from copy import deepcopy
import math

from .l3_coverage import score, validate


ADDITIVE_COSTS = ('elapsed_seconds', 'core_invocations', 'input_tokens',
                  'output_tokens', 'provider_cost', 'weight_bytes_read')


def score_session(rubric, attempts, *, initial_accounting, adjudication=None,
                  max_states=100000):
    """Score the last decision; retain failures, raw attempts and unknown costs.

    Accounting values are per-phase increments in consistent units, never
    cumulative snapshots. Include initial retrieval separately. Missing/null in
    any phase makes that total unknown. A failed last attempt ends this trial;
    earlier failed attempts may be followed by an explicitly retained retry.
    Caller must enforce total invocation caps including failed provider calls.
    """
    attempts = deepcopy(list(attempts))
    if not attempts:
        raise ValueError('No attempts: initial retrieval failures need a separate record')
    for index, attempt in enumerate(attempts):
        validate(rubric, attempt)
        if attempt['status'] not in ('running', 'failed', 'finished', 'budget_exhausted'):
            raise ValueError('Unknown attempt status')
        if index:
            previous = attempts[index-1]
            if previous['status'] in ('finished', 'budget_exhausted'):
                raise ValueError('Attempt after terminal session')
            for key in ('permitted_graph', 'links_enabled', 'payload_enabled'):
                if attempt[key] != previous[key]:
                    raise ValueError('Session policy changed: '+key)
            for key in ('read_ids', 'decoded_ids'):
                if not set(previous[key]) <= set(attempt[key]):
                    raise ValueError('Session evidence lost: '+key)
    terminal = deepcopy(attempts[-1])
    if terminal['status'] == 'running':
        raise ValueError('Session is still running; retain attempts without final scoring')
    terminal['navigation_ids'] = [node for a in attempts for node in a['navigation_ids']]
    terminal['failures'] = [reason for a in attempts for reason in a.get('failures', [])]
    phases = [initial_accounting, *(a.get('accounting', {}) for a in attempts)]
    totals = {}
    for key in ADDITIVE_COSTS:
        values = [phase.get(key) for phase in phases]
        for value in values:
            if value is not None and (type(value) not in (int, float)
                                      or not math.isfinite(value) or value < 0):
                raise ValueError('Invalid incremental cost: '+key)
        totals[key] = None if any(v is None for v in values) else sum(values)
    terminal['accounting'] = totals
    result = score(rubric, terminal, adjudication, max_states=max_states)
    return {'score': result, 'attempt_count': len(attempts), 'attempts': attempts,
            'initial_accounting': deepcopy(initial_accounting)}
