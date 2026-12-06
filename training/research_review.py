"""Post-filing scientific review. Attested reasoning, not proof of model identity.

The gate verifies freshness and workflow; an LLM's scientific judgment still needs
periodic independent audit. No model calls, training, or operator approval here.
"""
import argparse
import json
from training import wiki_gate as gate

JOURNAL = '.lab/research-review/journal.json'
REASONS = ('question_and_value', 'prerequisites', 'design_and_scoring',
           'outcomes_and_next_decision', 'filing_fidelity')


def journal(root):
    path = root / JOURNAL
    return json.loads(path.read_text()) if path.exists() else {
        'schema': 1, 'reviews': [], 'investigations': {}}


def fingerprint(record):
    return gate.digest(gate.encoded({
        **{key: record.get(key) for key in gate.PLAN_FIELDS},
        'plan_receipt': record['plan_receipt']}))


def pending(data):
    return [key for key, value in data['investigations'].items()
            if value['status'] == 'open']


def status(root):
    data = journal(root)
    latest = {}
    for review in data['reviews']:
        latest[review['campaign_id']] = {
            key: review[key] for key in ('id', 'verdict', 'plan_fingerprint', 'at')}
    return {'latest_reviews': latest, 'open_investigations': pending(data),
            'journal': JOURNAL}


def text_fields(value, keys):
    for key in keys:
        if not isinstance(value.get(key), str) or not value[key].strip():
            raise ValueError('substantive review field required: ' + key)


def evidence(root, supplied):
    if not isinstance(supplied, dict) or not supplied:
        raise ValueError('review requires inspected evidence paths and SHA256 hashes')
    for path, expected in supplied.items():
        if gate.digest(gate.inside(root, path).read_bytes()) != expected:
            raise ValueError('review evidence changed or wrong hash: ' + path)
    return dict(supplied)


def packet(root, rid):
    with gate.locked(root):
        record = gate.validate_filed_plan(root, gate.state(root), rid)
        return {'campaign_id': rid, 'plan_fingerprint': fingerprint(record),
                'plan_receipt': record['plan_receipt'], 'page': record['page'],
                'page_sha256': record['page_sha256'], 'command': record['command'],
                'configuration': record['configuration'], 'controls': record['controls'],
                'sources': record.get('sources', []),
                'input_hashes': record['input_hashes'],
                'implementation_hashes': record['implementation_hashes'],
                'source_handoff_hashes': gate.check_receipt(
                    root, gate.state(root), record['plan_receipt'], False)['inputs'],
                'required_reasoning': REASONS, **status(root)}


def submit(root, rid, supplied):
    with gate.locked(root):
        record = gate.validate_filed_plan(root, gate.state(root), rid)
        if supplied.get('plan_fingerprint') != fingerprint(record):
            raise ValueError('review must name the current post-filing plan fingerprint')
        if supplied.get('reviewer_model') != 'gpt-6-astra':
            raise ValueError('the configured post-filing reviewer is gpt-6-astra')
        text_fields(supplied, ('reviewer_run_id', *REASONS))
        verdict = supplied.get('verdict')
        if verdict not in ('approve', 'revise', 'research_theater'):
            raise ValueError('verdict must be approve, revise, or research_theater')
        refs = evidence(root, supplied.get('evidence'))
        # The actual filed page must be among the evidence explicitly read.
        if refs.get(record['page']) != record['page_sha256']:
            raise ValueError('review must cite the actual filed wiki page and its hash')
        if len(refs) < 2:
            raise ValueError('inspect supporting source/data/code as well as the wiki page')
        data = journal(root)
        if verdict == 'approve' and pending(data):
            raise ValueError('resolve the open research investigation before approval: '
                             + ', '.join(pending(data)))
        item = {key: supplied[key] for key in
                ('reviewer_model', 'reviewer_run_id', 'plan_fingerprint', *REASONS)}
        item.update(campaign_id=rid, verdict=verdict, evidence=refs)
        if verdict == 'research_theater':
            text_fields(supplied, ('investigation_question',))
            item['investigation_question'] = supplied['investigation_question']
        # Retrying identical submissions does not create duplicate investigations.
        for old in reversed(data['reviews']):
            if old['campaign_id'] == rid:
                if all(old.get(key) == value for key, value in item.items()):
                    return old
                break
        item.update(id=gate.secrets.token_hex(12), at=gate.now(),
                    plan_receipt=record['plan_receipt'])
        if verdict == 'research_theater':
            text_fields(supplied, ('investigation_question',))
            investigation = 'RI-' + item['id']
            item['investigation_id'] = investigation
            data['investigations'][investigation] = {
                'id': investigation, 'status': 'open', 'opened_at': item['at'],
                'campaign_id': rid, 'review_id': item['id'],
                'question': supplied['investigation_question'],
                'next_action': 'Trace proposal, source evidence, Luna filing and prior '
                    'research context; identify the failure mechanism and verify a repair. '
                    'File the investigation with Luna. No human scientific approval required.'}
        data['reviews'].append(item)
        # Review and investigation commit together; a crash cannot lose the work item.
        gate.durable(root / JOURNAL, gate.encoded(data))
        return item


def resolve(root, investigation_id, supplied):
    with gate.locked(root):
        data = journal(root)
        if investigation_id not in data['investigations']:
            raise ValueError('unknown investigation')
        item = data['investigations'][investigation_id]
        text_fields(supplied, ('cause_analysis', 'correction', 'verification', 'researcher_run_id'))
        refs = evidence(root, supplied.get('evidence'))
        # Luna must have filed the investigation conclusion; a made-up receipt is insufficient.
        receipt_id = supplied.get('finding_receipt')
        receipt = gate.check_receipt(root, gate.state(root), receipt_id, False)
        records = gate.state(root)['records']
        findings = [p for p in receipt['pages'] if records.get(p['id'], {}).get('kind') == 'finding'
                    and records[p['id']].get('last_receipt') == receipt_id
                    and p['sha256'] == refs.get(p['path'])
                    and investigation_id in gate.inside(root, p['path']).read_text()]
        if not findings:
            raise ValueError('cite a current Luna-filed finding naming this investigation')
        resolution = {key: supplied[key] for key in
                      ('cause_analysis', 'correction', 'verification', 'researcher_run_id')}
        resolution.update(evidence=refs, finding_receipt=receipt_id)
        if item['status'] == 'resolved':
            if item['resolution'] != resolution:
                raise ValueError('resolved investigation is immutable; preserve its history')
            return item
        item.update(status='resolved', resolved_at=gate.now(), resolution=resolution)
        gate.durable(root / JOURNAL, gate.encoded(data))
        return item


def require_approval(root, record):
    data = journal(root)
    if pending(data):
        raise ValueError('open research investigation: ' + ', '.join(pending(data)))
    latest = next((r for r in reversed(data['reviews'])
                   if r['campaign_id'] == record['id']), None)
    if not latest or latest['verdict'] != 'approve':
        raise ValueError('Astra must review and approve the filed plan; see docs/RESEARCH_REVIEW.md')
    if latest['plan_fingerprint'] != fingerprint(record):
        raise ValueError('scientific review is stale; reread and review the refiled plan')
    evidence(root, latest['evidence'])
    return latest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    p = sub.add_parser('prepare'); p.add_argument('--id', required=True)
    p = sub.add_parser('submit'); p.add_argument('--id', required=True); p.add_argument('--review', required=True)
    p = sub.add_parser('resolve'); p.add_argument('--investigation', required=True); p.add_argument('--resolution', required=True)
    sub.add_parser('status')
    args = parser.parse_args()
    try:
        gate.require_execution_host()
        if args.action == 'prepare': result = packet(gate.ROOT, args.id)
        elif args.action == 'submit':
            result = submit(gate.ROOT, args.id, json.loads(gate.inside(gate.ROOT, args.review).read_text()))
        elif args.action == 'resolve':
            result = resolve(gate.ROOT, args.investigation, json.loads(gate.inside(gate.ROOT, args.resolution).read_text()))
        else: result = status(gate.ROOT)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit('Research review blocked: ' + str(exc))


if __name__ == '__main__': main()
