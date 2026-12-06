"""Project-local, content-triggered Luna filing; never launches research training."""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import time
import uuid
from training import wiki_gate as gate

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'gpt-6-luna'
CODEX = str(ROOT/'pipeline/codex_dispatch.py')


def local(root, path):
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f'Outside-project librarian input: {path}')
    return resolved


def reports(root):
    found = {}
    for base in ('eval/results', 'reports', 'eval/runs', 'runs'):
        for p in sorted((root/base).rglob('*')):
            if p.suffix not in ('.md', '.json') or not p.is_file():
                continue
            if base in ('eval/runs', 'runs') and 'report' not in p.name.lower():
                continue
            local(root, p)
            found[p.relative_to(root).as_posix()] = gate.digest(p.read_bytes())
    return found


def tracker(root):
    p = root/'.lab/librarian/state.json'
    if not p.exists():
        raise ValueError('Run prime once to baseline historical reports before enabling the watcher')
    return json.loads(p.read_text())


def save(root, value):
    gate.durable(root/'.lab/librarian/state.json', gate.encoded(value))


def pending_handoffs(root):
    # Metadata is also gate-blocking evidence, including after its .md was consumed.
    return [local(root, p) for p in sorted((root/'wiki/inbox').rglob('*'))
            if p.is_file() and p.stat().st_size and p.suffix in ('.md', '.json')
            and not p.name.endswith(('.draft.md', '.draft.json'))]


def prime(root):
    p = root/'.lab/librarian/state.json'
    if p.exists():
        raise ValueError('Librarian already primed; refusing to forget pending reports')
    save(root, {'reports': reports(root), 'attempts': {}, 'primed_at': gate.now()})


def tick(root=ROOT, *, runner=subprocess.run, settle_seconds=30):
    gate.require_execution_host()
    try:
        gate.require_pipeline_running()
    except ValueError as exc:
        if 'staged' in str(exc) or 'paused' in str(exc):
            return {'status': 'paused', 'reason': str(exc)}
        raise
    root = root.resolve()
    area = root/'.lab/librarian'
    area.mkdir(parents=True, exist_ok=True)
    with (area/'worker.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {'status': 'busy'}
        tracked = tracker(root)
        ledger = gate.state(root)
        if ledger['active'] and ledger['records'][ledger['active']]['state'] == 'running':
            return {'status': 'experiment_running'}
        snapshot = reports(root)
        changed = [p for p, sha in snapshot.items() if tracked['reports'].get(p) != sha]
        inbox = pending_handoffs(root)
        inputs = inbox + [root/p for p in changed]
        if not inputs:
            return {'status': 'idle'}
        if any(time.time()-p.stat().st_mtime < settle_seconds for p in inputs):
            return {'status': 'settling'}
        # A run's generated result handoff and its reports are one filing batch.
        if changed and not inbox:
            fingerprint = gate.digest(gate.encoded({p: snapshot[p] for p in changed}))[:20]
            p = root/f'wiki/inbox/late-report-{fingerprint}.md'
            text = '# New or revised project report\n\n' + '\n'.join(f'- {name} (sha256 {snapshot[name]})' for name in changed)
            text += ('\n\nFile the measured evidence under the matching MF ID. For a completed record, '
                     'use amend; do not reopen training or invent a new experiment. If no experiment '
                     'matches, file an evidence-bound finding. Outer Lab campaign closure does not '
                     'cancel this filing obligation. Preserve all original reports.\n')
            gate.durable(p, text.encode())
            inbox = [p]
        hashes = {p.relative_to(root).as_posix(): gate.digest(p.read_bytes()) for p in inbox}
        key = gate.digest(gate.encoded({'inbox': hashes, 'reports': snapshot}))
        if key in tracked['attempts']:
            attempt = tracked['attempts'][key]
            return {**attempt, 'request': key, 'retry_suppressed': True,
                    'action_required': attempt['status'] in ('blocked', 'started'),
                    'next_action': 'Inspect saved transcript; repair the cause, then explicitly retry. Waiting alone will not retry this handoff.'}
        invocation = 'mycelium-luna-' + uuid.uuid4().hex
        run = area/'runs'/invocation
        run.mkdir(parents=True)
        assignment = (
            f'You are the actual {MODEL} librarian for this Mycelium project. '
            f'Your invocation identity for agent_id is {invocation}. Research training is forbidden in this filing task. '
            'Read AGENTS.md and wiki/CONTRACT.md, then the original handoff and evidence. '
            'For a successor proposal or executable plan only, read docs/CAMPAIGN_ALIGNMENT.md '
            'and the relevant architecture sections: independently check whether its actual '
            'method addresses the claimed feature/blocker within stated limits. Use your '
            'actual invocation ID and current context hashes. File aligned/revise/insufficient_evidence '
            'with concrete reasons; a rejected plan remains an idea/finding, not ready. '
            'Do not broaden ordinary result filing into a programme-wide review. '
            'Formalize the complete handoffs below. '
            'Use only project-local evidence; never consult the parent repository, BDH wiki, outside reports or symlinks out of this project. '
            'Use wiki/README.md and registry.json to find existing MF IDs. For an exact decided experiment '
            'file a plan (not merely an idea), with command/configuration/controls and revision receipt; '
            'if incomplete file an idea/finding with the concrete missing evidence. For result_pending use result; '
            'for a documented acceptance failure before launch on a ready plan use result with phase="prelaunch" '
            'and outcome="failed", without run metadata. Preserve the filed plan and original failure evidence. '
            'If a proposal was rejected before any ready plan existed, do not fabricate a plan or use '
            'prelaunch result: file a retrospective history record for a new ID explicitly marked '
            'rejected before plan approval, unrun and scientifically unmeasured; amend an existing '
            'idea/history instead when applicable. This closure requires documented rejection, not '
            'merely an incomplete proposal. Preserve original intent and rejection evidence. '
            'for a later report about a completed experiment use amend, preserving the earlier result and command. '
            'No outer Lab campaign status prevents filing. Inspect the cited project reports, '
            'including failure evidence; do not treat an exit code as a scientific result. '
            'Merge related report evidence into the appropriate filing instead of inventing duplicate experiments. '
            'Use this Python executable: ' + str(Path(__import__('sys').executable)) + '. '
            'Create intake metadata and use training.wiki_gate ingest for every source handoff. '
            'Listed JSON files may be abandoned intake metadata, not committed receipts. Verify '
            'the registry and immutable wiki/receipts records. Consume abandoned metadata through '
            'a legitimate reconciliation intake using it as source and distinct fresh metadata; '
            'do not replay stale plan commands or manually truncate files. '
            'Never clear inbox files manually or self-approve a run. Verify receipts and audit before finishing. '
            'Preserve originals and report any unresolved filing.\n\n'
            + json.dumps({'project_root': str(root), 'handoffs': hashes, 'new_reports': changed}, indent=2)
        )
        from training.campaign_alignment import prompt_context
        assignment += prompt_context(root)
        gate.durable(run/'assignment.txt', assignment.encode())
        gate.durable(run/'request.json', gate.encoded({'handoffs': hashes, 'reports': snapshot}))
        command = [CODEX, 'exec', '--ephemeral', '--ignore-user-config', '--sandbox', 'workspace-write',
                   '--config', 'approval_policy="never"', '--skip-git-repo-check', '-C', str(root),
                   '--model', MODEL, '--output-last-message', str(run/'final.txt'), '-']
        tracked['attempts'][key] = {'status': 'started', 'invocation': invocation, 'at': gate.now()}
        save(root, tracked)  # A restart must not silently repeat an uncertain paid invocation.
        before = {x['id'] for x in ledger['receipts']}
        try:
            result = runner(command, input=assignment, text=True, capture_output=True, timeout=600, check=False)
            gate.durable(run/'process.json', gate.encoded({'command': command, 'returncode': result.returncode,
                         'stdout': result.stdout, 'stderr': result.stderr}))
            if result.returncode:
                raise ValueError(f'Luna process exited {result.returncode}')
            after = gate.state(root)
            gate.audit(root, after)
            consumed = set()
            for ref in after['receipts']:
                if ref['id'] not in before:
                    receipt = gate.check_receipt(root, after, ref['id'], check_pages=False)
                    consumed.update((x['path'], x['sha256']) for x in receipt['inputs'])
            if not all((path, sha) in consumed for path, sha in hashes.items()):
                raise ValueError('Luna did not file a verified receipt for every handoff')
            leftovers = pending_handoffs(root)
            if leftovers:
                raise ValueError('Unconsumed inbox after filing: ' + ', '.join(
                    p.relative_to(root).as_posix() for p in leftovers))
            tracked['reports'] = snapshot
            tracked['attempts'][key]['status'] = 'filed'
        except Exception as exc:
            tracked['attempts'][key].update(status='blocked', error=f'{type(exc).__name__}: {exc}')
        save(root, tracked)
        return {'request': key, **tracked['attempts'][key]}


def invocation_alive(run):
    """Check detached Codex children as well as the worker lock."""
    target = str(run/'final.txt').encode()
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            if target in path.read_bytes().split(b'\0'):
                return True
        except FileNotFoundError:
            continue
        except PermissionError:
            # Other users' processes cannot own this user's filing invocation.
            continue
    return False


def recover_invocation(root, invocation, *, retry=False):
    """Reconcile exactly one abandoned filing; never launch or approve training."""
    root = root.resolve()
    area = root/'.lab/librarian'
    with (area/'worker.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {'status': 'busy'}
        tracked = tracker(root)
        matches = [(key, a) for key, a in tracked['attempts'].items()
                   if a['invocation'] == invocation]
        if len(matches) != 1:
            raise ValueError('Expected exactly one tracked invocation')
        key, attempt = matches[0]
        run = local(root, area/'runs'/invocation)
        if invocation_alive(run):
            return {'status': 'busy', 'invocation': invocation}
        if retry:
            if attempt['status'] != 'blocked' or not attempt.get('reconciled_at'):
                raise ValueError('Reconcile this exact invocation before authorizing retry')
            gate.durable(run/'retry-authorized.json', gate.encoded({
                'at': gate.now(), 'request': key, 'attempt': attempt}))
            tracked.setdefault('attempt_history', {})[invocation] = dict(attempt)
            del tracked['attempts'][key]
            save(root, tracked)
            return {'status': 'retry_enabled', 'invocation': invocation, 'request': key}
        if attempt['status'] == 'filed':
            return dict(attempt)
        request_path = run/'request.json'
        if request_path.exists():
            request = json.loads(request_path.read_text())
        else:
            request = json.loads((run/'assignment.txt').read_text().rsplit('\n\n', 1)[1])
        hashes = request['handoffs']
        if not hashes:
            raise ValueError('Cannot reconcile an invocation without handoff hashes')
        ledger = gate.state(root)
        gate.audit(root, ledger)
        consumed = set()
        receipts = []
        for ref in ledger['receipts']:
            receipt = gate.check_receipt(root, ledger, ref['id'], check_pages=False)
            if receipt['agent_id'] == invocation:
                receipts.append(ref['id'])
                consumed.update((x['path'], x['sha256']) for x in receipt['inputs'])
        filed = all((path, sha) in consumed for path, sha in hashes.items())
        attempt.update(status='filed' if filed else 'blocked', reconciled_at=gate.now(),
                       verified_receipts=receipts)
        if filed:
            if 'reports' in request:
                tracked['reports'].update(request['reports'])
            attempt.pop('error', None)
        else:
            attempt['error'] = 'Orphaned invocation: no live worker or child, and no complete verified filing receipts'
        gate.durable(run/'reconciliation.json', gate.encoded({'request': key, **attempt}))
        save(root, tracked)
        return {'request': key, **attempt, 'action_required': not filed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prime', 'tick', 'status', 'retry', 'reconcile'])
    parser.add_argument('--invocation', help='Exact invocation for reconciliation or targeted retry')
    args = parser.parse_args()
    if args.action == 'reconcile' and not args.invocation:
        parser.error('reconcile requires --invocation')
    if args.action == 'prime':
        prime(ROOT)
        result = {'status': 'primed', 'historical_reports': len(tracker(ROOT)['reports'])}
    elif args.action == 'status':
        data = tracker(ROOT)
        result = {'historical_reports': len(data['reports']), 'attempts': data['attempts']}
    elif args.action == 'reconcile':
        result = recover_invocation(ROOT, args.invocation)
    elif args.action == 'retry' and args.invocation:
        result = recover_invocation(ROOT, args.invocation, retry=True)
    elif args.action == 'retry':
        data = tracker(ROOT)
        data['attempts'] = {k:v for k,v in data['attempts'].items() if v['status']=='filed'}
        save(ROOT, data)
        result = {'status': 'retry_enabled'}
    else:
        result = tick()
    print(json.dumps(result, indent=2))
    if result.get('status') == 'blocked' or result.get('action_required'):
        raise SystemExit(1)

if __name__ == '__main__':
    main()
