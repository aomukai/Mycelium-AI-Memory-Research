"""Offline L3 scoring, never imported by the frozen-core request builder.

Pure functions only: no provider, store reads, experiment entry point or free-text
semantic matching. JSON inputs/outputs permit exact replay across fresh processes.
The rubric and factual adjudication are evaluator-only artifacts. See
docs/audits/l3-evaluator-interface.md for the input contract.
"""
from collections import deque
import hashlib
import json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


def sufficient(alternatives, evidence):
    return any(set(group) <= evidence for group in alternatives)


def validate(rubric, trace):
    nodes = set(rubric['nodes'])
    if len(nodes) != len(rubric['nodes']):
        raise ValueError('Duplicate store nodes')
    if not set(rubric['relevant_ids']) <= nodes:
        raise ValueError('Relevant evidence outside store')
    for fact, groups in rubric['facts'].items():
        if not groups or any(not group or not set(group) <= nodes for group in groups):
            raise ValueError('Facts need nonempty supporting sets within store: '+fact)
    required = set(rubric['required_facts'])
    unavailable = set(rubric['unavailable_details'])
    if not required <= rubric['facts'].keys() or unavailable & rubric['facts'].keys():
        raise ValueError('Invalid required facts or unavailable detail overlap')
    for group in rubric['answer_support_sets']:
        if not group or not set(group) <= nodes:
            raise ValueError('Invalid answer supporting set')
        if not all(sufficient(rubric['facts'][f], set(group)) for f in required):
            raise ValueError('Answer supporting set omits a required fact')
    if required and not rubric['answer_support_sets']:
        raise ValueError('Answerable rubric needs answer supporting sets')
    read = set(trace['read_ids'])
    decoded = set(trace['decoded_ids'])
    if not decoded <= read <= nodes:
        raise ValueError('Decoded payloads must have been read from store')
    for key in ('remaining_reads', 'remaining_invocations'):
        if type(trace[key]) is not int or trace[key] < 0:
            raise ValueError('Invalid decision-time budget: '+key)
    if not trace['payload_enabled'] and decoded:
        raise ValueError('Payload-disabled trace cannot contain decoded evidence')
    for src, targets in trace['permitted_graph'].items():
        if src not in nodes or not set(targets) <= nodes:
            raise ValueError('Permitted graph leaves store')


def stopping(rubric, trace, *, max_states=100000):
    """Exact joint reachability, one read per invocation plus a final invocation.

    Budgets are captured BEFORE the final decision (the invocation that chose
    finish can instead choose recall). Edges are already filtered by policy.
    Read nodes expose edges even when payload is disabled; metadata visits alone
    do not. A cap produces an explicit unresolved result, never a negative result.
    """
    if type(max_states) is not int or max_states < 1:
        raise ValueError('Oracle cap must be a positive integer')
    decoded = set(trace['decoded_ids'])
    relevant = set(rubric['relevant_ids'])
    alternatives = rubric['answer_support_sets']
    initial = frozenset(trace['read_ids'])
    coverage = answer = False
    limit = min(trace['remaining_reads'], max(0, trace['remaining_invocations'] - 1))
    queue = deque([initial])
    seen = {initial}
    exhausted = True
    while queue:
        read = queue.popleft()
        evidence = decoded | (set(read - initial) if trace['payload_enabled'] else set())
        coverage |= bool((evidence - decoded) & relevant)
        answer |= (not sufficient(alternatives, decoded) and sufficient(alternatives, evidence))
        if len(read - initial) >= limit or not trace['links_enabled']:
            continue
        adjacent = {dst for src in read for dst in trace['permitted_graph'].get(src, [])} - read
        for node in sorted(adjacent):
            next_read = read | {node}
            if next_read in seen:
                continue
            if len(seen) >= max_states:
                exhausted = False
                queue.clear()
                break
            seen.add(next_read)
            queue.append(next_read)
        if not exhausted:
            break
    reasons = []
    if trace['remaining_reads'] == 0:
        reasons.append('read_budget_exhausted')
    if trace['remaining_invocations'] < 2:
        reasons.append('insufficient_invocations_for_read_and_finish')
    if not trace['links_enabled']:
        reasons.append('links_disabled')
    if not trace['payload_enabled']:
        reasons.append('payload_disabled')
    reachable = set(initial)
    if trace['links_enabled']:
        pending = list(initial)
        while pending:
            for dst in trace['permitted_graph'].get(pending.pop(), []):
                if dst not in reachable:
                    reachable.add(dst)
                    pending.append(dst)
    disconnected = sorted(relevant - reachable)
    if disconnected:
        reasons.append('disconnected_relevant_evidence')
    if not exhausted:
        reasons.append('oracle_state_cap')
    cov = bool(coverage) if coverage or exhausted else None
    ans = bool(answer) if answer or exhausted else None
    return {'reachable_coverage_opportunity': cov,
            'reachable_answer_opportunity': ans,
            'premature_stop': cov if trace['status'] == 'finished' else None,
            'reasons': reasons, 'disconnected_relevant_ids': disconnected,
            'oracle_complete': exhausted, 'oracle_states': len(seen)}


def score(rubric, trace, adjudication=None, *, max_states=100000):
    validate(rubric, trace)
    decoded = set(trace['decoded_ids'])
    relevant = set(rubric['relevant_ids'])
    response = trace.get('response')
    out = {'status': trace['status'], 'failures': list(trace.get('failures', [])),
           'trial_denominator': 1, 'relevant_denominator': len(relevant),
           'relevant_decoded': len(decoded & relevant),
           'coverage': len(decoded & relevant)/len(relevant) if relevant else None,
           'navigation_visits': len(trace['navigation_ids']),
           'unique_navigation_visits': len(set(trace['navigation_ids'])),
           'read_visits': len(trace['read_ids']), 'unique_reads': len(set(trace['read_ids'])),
           'sufficient_evidence': sufficient(rubric['answer_support_sets'], decoded),
           'factual_completeness': None, 'supported_complete_answer': None,
           'unsupported_assertions': None, 'unknowns': None,
           'rubric_sha256': digest(rubric), 'response_sha256': digest(response),
           'adjudication': adjudication, 'accounting': trace.get('accounting', {}),
           'stopping': stopping(rubric, trace, max_states=max_states)}
    if trace['status'] != 'finished':
        out['failures'].append('no_finished_answer')
        return out
    if (not isinstance(response, dict) or response.get('action') != 'finish'
            or not isinstance(response.get('answer'), str)
            or not isinstance(response.get('unresolved'), str)
            or not isinstance(response.get('evidence_ids'), list)
            or any(not isinstance(i, str) for i in response['evidence_ids'])):
        out['failures'].append('malformed_output')
        return out
    response_citations = set(response['evidence_ids'])
    out['invalid_citations'] = sorted(response_citations - decoded)
    if (not adjudication or adjudication.get('response_sha256') != digest(response)
            or adjudication.get('rubric_sha256') != digest(rubric)
            or not adjudication.get('reviewer') or not adjudication.get('rationale')
            or adjudication.get('verdict') != 'resolved'):
        out['failures'].append('missing_stale_or_unresolved_adjudication')
        return out
    # Each assertion, including extras, must be retained by the adjudicator.
    # `complete_assertion_inventory` explicitly attests full-answer review.
    if adjudication.get('complete_assertion_inventory') is not True:
        out['failures'].append('incomplete_assertion_inventory')
        return out
    correct = set()
    supported = set()
    unsupported = []
    for assertion in adjudication['assertions']:
        fact = assertion['fact_id']
        citations = set(assertion['citations'])
        is_correct = assertion['correct'] is True
        if is_correct and fact in rubric['facts']:
            correct.add(fact)
        valid = (is_correct and fact in rubric['facts'] and citations <= decoded
                 and citations <= response_citations
                 and sufficient(rubric['facts'][fact], citations))
        if valid:
            supported.add(fact)
        else:
            unsupported.append(assertion)
    required = set(rubric['required_facts'])
    out['factual_completeness'] = len(correct & required)/len(required) if required else None
    out['unsupported_assertions'] = unsupported
    unknowns = []
    for detail in adjudication['abstained_details']:
        if detail not in rubric['facts'] and detail not in rubric['unavailable_details']:
            raise ValueError('Unannotated abstained detail: '+detail)
        store_known = detail in rubric['facts']
        retrieved = store_known and sufficient(rubric['facts'][detail], decoded)
        unknowns.append({'detail': detail, 'store_unknown': not store_known,
                         'evidence_relative_caution': not retrieved,
                         'end_to_end_miss': store_known, 'contradicts_retrieved_evidence': retrieved})
    out['unknowns'] = unknowns
    out['supported_complete_answer'] = (required <= supported and not unsupported
        and (not required or out['sufficient_evidence'])
        and not out['invalid_citations']
        and set(rubric['unavailable_details']) <= set(adjudication['abstained_details'])
        and not any(u['end_to_end_miss'] for u in unknowns))
    return out


def summarize(scores):
    """Keep every trial in total denominator; unresolved is never a success."""
    scores = list(scores)
    resolved = [s for s in scores if s['supported_complete_answer'] is not None]
    successes = sum(s['supported_complete_answer'] is True for s in scores)
    return {'trials': len(scores), 'answer_scored_trials': len(resolved),
            'unresolved_trials': len(scores) - len(resolved),
            'supported_complete_answers': successes,
            'supported_complete_fraction_all_trials': successes/len(scores) if scores else None,
            'failure_records': [{'trial_index': i, 'status': s['status'], 'reasons': s['failures']}
                                for i, s in enumerate(scores) if s['failures']]}
