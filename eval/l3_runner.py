"""Guarded, single-owner L3 trial integration. No retry or recovery entry point.

The scientific command supplies its module name and experimental callbacks.
Scoring inputs remain here; only a reserved request reaches the core adapter.
"""
from contextlib import contextmanager
from copy import deepcopy
import fcntl
import hashlib
import json
from pathlib import Path
import time

from training import wiki_gate
from .l3_dispatch import dispatch_attempt, verify_artifacts
from .l3_journal import Journal
from .l3_journal_score import persist_terminal_score


@contextmanager
def exclusive(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'worker.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run_trial(*, module, root, directory, session_id, max_attempts, identity,
              initialize, capture, apply, read_state, core, rubric):
    """Create identity before retrieval, retain failures, persist initial score.

    initialize returns incremental retrieval accounting. core is the bounded
    LunaCore adapter (synthetic doubles in tests). No hidden input is passed to
    it. All attempts abort on first failure. Existing identities cannot restart.
    Host interruption leaves a journal for supervisor inspection, never replay.
    """
    wiki_gate.guard(module)
    root = Path(root).resolve(strict=True)
    directory = Path(directory).resolve()
    if not directory.is_relative_to(root) or directory == root:
        raise ValueError('Trial output must be inside project')
    identity = deepcopy(identity)
    with exclusive(directory):
        journal = Journal(directory / 'journal.sqlite3')
        journal.create(session_id, max_attempts, identity)
        initial = {}
        provider_files = {}
        begin = time.monotonic()
        try:
            verify_artifacts(root, identity['external_artifacts'])
            initial = initialize()
            verify_artifacts(root, identity['external_artifacts'])
        except Exception as exc:
            journal.terminate(session_id, 'initial_retrieval_failure: '+str(exc))
            initial = {'elapsed_seconds': time.monotonic()-begin, 'core_invocations': 0}

        def dispatch(request):
            # Recheck the live gate immediately before each external invocation.
            wiki_gate.guard(module)
            core.last_run = None
            try:
                return core.decide(request)
            finally:
                files = {}
                if core.last_run is not None:
                    run = Path(core.last_run).resolve(strict=True)
                    if not run.is_relative_to(directory):
                        raise ValueError('Provider artifacts must be inside trial')
                    for path in sorted(run.iterdir()):
                        resolved = path.resolve(strict=True)
                        if not resolved.is_relative_to(run) or not resolved.is_file():
                            raise ValueError('Invalid provider artifact')
                        files[str(resolved.relative_to(root))] = hashlib.sha256(resolved.read_bytes()).hexdigest()
                if files:
                    index = len(journal.snapshot(session_id)['attempts'])-1
                    journal.bind_provider_artifacts(session_id, index, files)
                    provider_files.update(files)

        while journal.snapshot(session_id)['terminal'] is None:
            attempt_begin = time.monotonic()
            try:
                before = read_state()
            except Exception as exc:
                journal.terminate(session_id, 'state_unavailable: '+str(exc))
                break
            def accounting():
                after = read_state()
                usage = {}
                if core.last_run is not None and (Path(core.last_run)/'invocation.json').is_file():
                    usage = json.loads((Path(core.last_run)/'invocation.json').read_text())
                return {'elapsed_seconds': time.monotonic()-attempt_begin,
                        'input_tokens': usage.get('input_tokens'), 'output_tokens': usage.get('output_tokens'),
                        'provider_cost': usage.get('provider_cost'),
                        'weight_bytes_read': after['weight_bytes_read']-before['weight_bytes_read']}
            dispatch_attempt(journal, session_id, root=root, capture=capture,
                             dispatch=dispatch, apply=apply, read_state=read_state,
                             accounting=accounting)
        if provider_files:
            verify_artifacts(root, provider_files)
        if journal.snapshot(session_id)['terminal']['value']['status'] != 'failed':
            verify_artifacts(root, identity['external_artifacts'])
        score = persist_terminal_score(journal, session_id, rubric,
                                       initial_accounting=initial)
        wiki_gate.durable(directory / 'score.json', wiki_gate.encoded(score))
        return score
