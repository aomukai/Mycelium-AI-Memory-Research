"""L3 dispatch integration, exercised with synthetic callbacks only.

No provider or CLI is exposed here. A scientific entry point must call
wiki_gate.guard before using this helper, under experiment_service. The capture
and evaluator graph stay local; dispatch receives only the committed request.
"""
from copy import deepcopy
import hashlib
from pathlib import Path


def verify_artifacts(root, artifacts):
    """Verify explicit immutable files, rejecting symlink escapes from root.

    Call before capture/dispatch/application. This is a boundary check, not a
    filesystem lock; scientific inputs must also be held immutable by the host.
    """
    root = Path(root).resolve(strict=True)
    if not artifacts:
        raise ValueError('External artifact identities required')
    for name, expected in artifacts.items():
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Artifact must be a project-local file')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('External artifact hash mismatch: ' + name)


def dispatch_attempt(journal, session_id, *, root, capture, dispatch, apply,
                     read_state, accounting=None):
    """Execute one newly reserved attempt; never recover or retry automatically.

    Identity must contain external_artifacts. Callbacks capture/read saved state;
    apply accepts one parsed action and must enforce adjacency/citation validation
    (e.g. recall_session.advance). dispatch returns an action object, as LunaCore
    currently does. Non-object returns are retained as malformed outputs.
    Provider exceptions terminate with uncertain delivery, not a known call count.
    Process interruptions propagate, leaving reservations for supervisor recovery.
    """
    body = journal.snapshot(session_id)
    if body['terminal'] is not None or any(a['outcome'] is None for a in body['attempts']):
        raise ValueError('Terminal session or unresolved reservation')
    artifacts = body['identity']['value']['external_artifacts']
    try:
        verify_artifacts(root, artifacts)
        captured = capture()
        verify_artifacts(root, artifacts)
    except Exception as exc:
        journal.terminate(session_id, 'capture_or_identity_failure: ' + str(exc))
        return journal.snapshot(session_id)

    # A rejected reservation is never interpreted as permission to terminate
    # another worker's pending call. Exclusive session ownership is required.
    reservation = journal.reserve(session_id, captured)
    index = reservation['index']
    try:
        raw = dispatch(deepcopy(reservation['capture']['value']['request']))
    except Exception as exc:
        # The call may have reached the provider. Do not invent known delivery.
        journal.terminate(session_id, 'provider_delivery_unknown: ' + str(exc))
        return journal.snapshot(session_id)
    # Commit before any parsing, validation or application. A staging failure
    # leaves an unresolved reservation and must not cause redispatch.
    journal.record_response(session_id, index, raw)
    failures = []
    try:
        response = deepcopy(raw)
        if not isinstance(response, dict) or response.get('action') not in ('recall', 'finish'):
            raise ValueError('Expected recall or finish object')
        verify_artifacts(root, artifacts)
        if response['action'] == 'recall' and not journal.allow_read(session_id, index):
            raise ValueError('Read disallowed by reserved budget')
        apply(response)
    except Exception as exc:
        failures.append('application_failure: ' + str(exc))
    try:
        after = read_state()
    except Exception as exc:
        journal.terminate(session_id, 'state_unavailable: ' + str(exc), raw_response=raw)
        return journal.snapshot(session_id)
    try:
        costs = None if accounting is None else accounting()
    except Exception as exc:
        costs = None
        failures.append('accounting_failure: ' + str(exc))
    return journal.complete(session_id, index, after, raw, failures=failures, accounting=costs)
