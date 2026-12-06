"""Offline trace accounting for provider attempts, including failed calls.

No requests are emitted or changed. The runner must durably reserve every call
before dispatch and enforce this same cap; legacy successful rounds are not a
substitute for that ledger. This helper cannot verify the ledger's completeness.
"""
from .l3_trace import complete_trace


def complete_counted_trace(capture, after_state, raw_response, *, attempts_before,
                           failures=(), accounting=None):
    """Score one reserved attempt with the pre-dispatch all-attempt budget.

    attempts_before excludes the current attempt, includes prior failed calls,
    and is supplied by the runner's durable ledger. A final allowed attempt may
    finish; a nonterminal response at that boundary becomes budget exhaustion.
    Failure reasons/status remain preserved even at the boundary.
    """
    before = capture['before_state']
    if type(attempts_before) is not int or attempts_before < before['rounds']:
        raise ValueError('Invalid all-attempt count')
    remaining = before['max_rounds'] - attempts_before
    if remaining < 1:
        raise ValueError('Attempt exceeds invocation cap')
    costs = {} if accounting is None else dict(accounting)
    if costs.get('core_invocations', 1) != 1 or type(costs.get('core_invocations', 1)) is not int:
        raise ValueError('A counted trace represents exactly one provider attempt')
    costs['core_invocations'] = 1
    trace = complete_trace(capture, after_state, raw_response,
                           failures=failures, accounting=costs)
    trace['remaining_invocations'] = remaining
    trace['attempts_before'] = attempts_before
    if remaining == 1 and trace['status'] == 'running':
        trace['status'] = 'budget_exhausted'
    return trace
