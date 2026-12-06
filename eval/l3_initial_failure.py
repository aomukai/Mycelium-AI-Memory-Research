"""Offline failed-trial record when initial retrieval has no decision trace.

Unknown partial retrieval is not empty evidence. This record intentionally leaves
coverage and stopping unresolved. It must never become a frozen-core input.
"""
from copy import deepcopy
import math

from .l3_session import ADDITIVE_COSTS


def score_initial_failure(*, session_id, failures, initial_accounting,
                          retained_artifacts):
    """Retain a pre-decision failure in the common all-trial denominator.

    Artifact references are caller-supplied provenance, not verified persistence.
    A session with decision attempts must instead use score_session. Unknown
    costs remain null; no zero invocation or retrieval count is inferred.
    """
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError('A session identity is required')
    if (not isinstance(failures, (list, tuple)) or not failures
            or any(not isinstance(f, str) or not f.strip() for f in failures)):
        raise ValueError('Explicit failure reasons are required')
    if not isinstance(initial_accounting, dict) or not isinstance(retained_artifacts, dict):
        raise ValueError('Accounting and artifact references must be mappings')
    totals = {}
    for key in ADDITIVE_COSTS:
        value = initial_accounting.get(key)
        if value is not None and (type(value) not in (int, float)
                                  or not math.isfinite(value) or value < 0):
            raise ValueError('Invalid incremental cost: '+key)
        totals[key] = value
    scored = {'status': 'failed', 'failure_stage': 'initial_retrieval',
              'trial_denominator': 1,
              'failures': ['initial_retrieval_failure', *failures, 'no_finished_answer'],
              'coverage': None, 'relevant_decoded': None,
              'navigation_visits': None, 'unique_navigation_visits': None,
              'read_visits': None, 'unique_reads': None, 'sufficient_evidence': None,
              'factual_completeness': None, 'supported_complete_answer': None,
              'unsupported_assertions': None, 'unknowns': None,
              'stopping': None, 'accounting': totals}
    return deepcopy({'session_id': session_id, 'score': scored,
                     'attempt_count': 0, 'attempts': [],
                     'initial_accounting': initial_accounting,
                     'retained_artifacts': retained_artifacts})
