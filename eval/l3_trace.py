"""Offline recall-session to L3 scoring adapter; no provider or execution CLI.

Capture before calling advance, retain raw output even when advance fails, and
complete with the persisted post-attempt state. Never put this capture (which
contains the full permitted graph) into a frozen-core request.
"""
from copy import deepcopy

from mycelium.recall_session import request


def capture_decision(store, state):
    """Read metadata only, using the legacy session's exact directed edge policy."""
    if state['status'] != 'running':
        raise ValueError('Capture requires a running session before the decision')
    req = request(store, state)
    if req['remaining_reads'] < 0 or req['remaining_invocations'] < 1:
        raise ValueError('No legal decision budget')
    graph = {row['id']: [] for row in store.db.execute('SELECT id FROM memories ORDER BY id')}
    if state['follow_links']:
        for row in store.db.execute(
                "SELECT DISTINCT src,dst FROM links WHERE relation!='older' ORDER BY src,dst"):
            graph[row['src']].append(row['dst'])
    return deepcopy({'request': req, 'permitted_graph': graph,
                     'payload_enabled': state['payload'],
                     'links_enabled': state['follow_links'],
                     'before_state': state})


def complete_trace(capture, after_state, raw_response, *, failures=(), accounting=None):
    """Preserve failed attempts; successful decoding comes only from saved evidence.

    Caller persists this trace for every attempt, including provider/parse/decode
    failure. A failure may leave session state unchanged. The returned status is
    then failed, never a voluntary finish. No budget is reconstructed from rounds.
    """
    before = capture['before_state']
    for key in ('store_sha256', 'question', 'max_cells', 'max_rounds', 'payload', 'follow_links'):
        if before[key] != after_state[key]:
            raise ValueError('Session identity/configuration changed: '+key)
    if after_state['rounds'] not in (before['rounds'], before['rounds'] + 1):
        raise ValueError('Expected exactly one attempted decision')
    evidence = after_state['evidence']
    if evidence[:len(before['evidence'])] != before['evidence']:
        raise ValueError('Existing evidence changed')
    if len(evidence) > len(before['evidence']) + 1:
        raise ValueError('A decision can read at most one cell')
    req = capture['request']
    trace = {
        'read_ids': [m['id'] for m in evidence],
        'decoded_ids': [m['id'] for m in evidence if m.get('text') is not None],
        'navigation_ids': [m['id'] for m in req['frontier']],
        'permitted_graph': capture['permitted_graph'],
        'remaining_reads': req['remaining_reads'],
        'remaining_invocations': req['remaining_invocations'],
        'links_enabled': capture['links_enabled'],
        'payload_enabled': capture['payload_enabled'],
        'status': 'failed' if failures else after_state['status'],
        'response': raw_response,
        'failures': list(failures),
        'accounting': {} if accounting is None else accounting,
    }
    if not trace['payload_enabled'] and trace['decoded_ids']:
        raise ValueError('Disabled payload cannot contain decoded evidence')
    return deepcopy(trace)
