"""Offline terminal journal scoring; hidden rubrics never enter core requests."""
from copy import deepcopy
import hashlib
from pathlib import Path

from .l3_initial_failure import score_initial_failure
from .l3_session import ADDITIVE_COSTS, score_session


def persist_terminal_score(journal, session_id, rubric, *, initial_accounting,
                           adjudication=None, max_states=100000):
    """Score locally and atomically retain inputs, evaluator hashes and result.

    No core calls or recovery occur here. Missing adjudication remains unresolved;
    later adjudication must not silently replace this initial score.
    """
    inputs = deepcopy(dict(rubric=rubric, initial_accounting=initial_accounting,
                           adjudication=adjudication, max_states=max_states))
    modules = ('l3_journal_score.py', 'l3_journal.py', 'l3_session.py',
               'l3_initial_failure.py', 'l3_coverage.py')
    directory = Path(__file__).resolve().parent
    inputs['evaluator_sha256'] = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in modules}
    result = score_journal(journal, session_id, inputs['rubric'],
                           initial_accounting=inputs['initial_accounting'],
                           adjudication=inputs['adjudication'], max_states=max_states)
    return journal.persist_score(session_id, result, inputs)


def score_journal(journal, session_id, rubric, *, initial_accounting,
                  adjudication=None, max_states=100000):
    """Retain every terminal trial, including uncertain/invalid attempts.

    Uncertain delivery is a reservation count, not a known provider invocation.
    Without a valid final trace, final evidence and all-phase costs stay unknown;
    partial captures and known phase costs remain available in the journal.
    """
    body = journal.snapshot(session_id)  # verifies every persisted artifact
    if body['terminal'] is None:
        raise ValueError('Session has no terminal record')
    terminal = body['terminal']['value']
    attempts = body['attempts']
    if not attempts:
        result = score_initial_failure(
            session_id=session_id, failures=terminal['failures'],
            initial_accounting=initial_accounting, retained_artifacts={'journal': body})
    else:
        traces = [None if a['outcome'] is None else a['outcome']['value']['trace']
                  for a in attempts]
        if (all(t is not None for t in traces)
                and traces[-1]['status'] == terminal['status']):
            result = score_session(rubric, traces, initial_accounting=initial_accounting,
                                   adjudication=adjudication, max_states=max_states)
        else:
            failures = list(terminal['failures'])
            for attempt in attempts:
                if attempt['outcome'] is not None:
                    failures.extend(attempt['outcome']['value']['failures'])
            scored = dict(status='failed', failure_stage='attempt_or_recovery',
                          trial_denominator=1,
                          failures=list(dict.fromkeys([*failures, 'terminal_trace_unavailable',
                                                       'no_finished_answer'])),
                          accounting={key: None for key in ADDITIVE_COSTS})
            for key in ('coverage', 'relevant_decoded', 'navigation_visits',
                        'unique_navigation_visits', 'read_visits', 'unique_reads',
                        'sufficient_evidence', 'factual_completeness',
                        'supported_complete_answer', 'unsupported_assertions',
                        'unknowns', 'stopping'):
                scored[key] = None
            result = dict(score=scored, attempt_count=len(attempts), attempts=traces,
                          initial_accounting=deepcopy(initial_accounting))
    result.update(session_id=session_id, reservation_count=len(attempts),
                  retained_journal=body)
    return result
