"""Version 2 offline adjudication: verify envelopes using the journal producer contract."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from .l3_coverage import digest, summarize
from .l3_session import score_session
from .l3_journal import _value as journal_value


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inside(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Input escapes project')
    return path


def adjudicate(root, manifest):
    """Purely offline preparation of output, with every source byte bound."""
    for name, expected in manifest['source_hashes'].items():
        if file_hash(inside(root, name)) != expected:
            raise ValueError('Stale source: ' + name)
    if manifest['completed'] not in manifest['source_hashes']:
        raise ValueError('Unbound completed index')
    rows = manifest['trials']
    identities = [(r['question'], r['arm']) for r in rows]
    completed = json.loads(inside(root, manifest['completed']).read_text())
    expected_ids = {(r['question'], r['arm']) for r in completed}
    if len(set(identities)) != len(rows) or set(identities) != expected_ids:
        raise ValueError('Trial set mismatch')
    index = {(r['question'], r['arm']): r['score'] for r in completed}
    results = []
    for row in rows:
        source = row['source']
        if source not in manifest['source_hashes']:
            raise ValueError('Unbound source')
        envelope = json.loads(inside(root, source).read_text())
        body = journal_value(envelope)
        if envelope['sha256'] != index[row['question'], row['arm']]:
            raise ValueError('Score index mismatch')
        rubric = body['scoring_inputs']['rubric']
        original = body['result']
        response = original['attempts'][-1]['response']
        review = row['adjudication']
        if review['response_sha256'] != digest(response) or review['rubric_sha256'] != digest(rubric):
            raise ValueError('Stale adjudication')
        for item in row['observations']:
            if item['span'] not in response[item['field']]:
                raise ValueError('Observation span absent')
        scored = score_session(rubric, original['attempts'],
                               initial_accounting=original['initial_accounting'],
                               adjudication=review,
                               max_states=body['scoring_inputs']['max_states'])
        results.append(dict(question=row['question'], arm=row['arm'],
                            source=source, source_sha256=manifest['source_hashes'][source],
                            observations=row['observations'], score=scored['score']))
    # Inputs are read-only; detect concurrent changes before publishing output.
    for name, expected in manifest['source_hashes'].items():
        if file_hash(inside(root, name)) != expected:
            raise ValueError('Source changed while scoring: ' + name)
    return dict(trials=results, summary=summarize(r['score'] for r in results),
                manifest_sha256=digest(manifest),
                limitations=manifest['limitations'])


def main():
    from training.wiki_gate import guard, ROOT
    guard('eval.l3_adjudicate_v2')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    start = time.monotonic()
    manifest = json.loads(inside(ROOT, args.manifest).read_text())
    output = inside(ROOT, args.output)
    if output.exists():
        raise ValueError('Output already exists; never replace adjudication')
    result = adjudicate(ROOT, manifest)
    result['offline_elapsed_seconds'] = time.monotonic() - start
    result['new_core_calls'] = 0
    result['researcher_adjudication_cost'] = None
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
