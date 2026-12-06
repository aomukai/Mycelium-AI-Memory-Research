"""Offline durable L3 attempt journal. No provider, dispatcher or execution CLI.

A future gated runner must dispatch only a newly returned reservation, use its
request, and consult allow_read BEFORE decoding. Recovery never redispatches an
uncertain attempt. This journal does not establish exactly-once provider delivery.
"""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import sqlite3

from .l3_counted_trace import complete_counted_trace


def _pack(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _artifact(value):
    raw = _pack(value)
    return {'sha256': hashlib.sha256(raw.encode()).hexdigest(), 'value': value}


def _value(artifact):
    value = artifact['value']
    if _artifact(value)['sha256'] != artifact['sha256']:
        raise ValueError('Artifact hash mismatch')
    return value


class Journal:
    """SQLite FULL transactions serialize writers and retain captures inline.

    One journal file may hold multiple identities. Each identity is created once;
    no reset/delete API is offered. Costs other than reserved calls stay unknown.
    """
    def __init__(self, path):
        self.path = str(path)
        with self._db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sessions '
                       '(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS terminal_scores '
                       '(id TEXT PRIMARY KEY, artifact TEXT NOT NULL)')

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('PRAGMA synchronous=FULL')
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db
        finally:
            db.close()

    def create(self, session_id, max_attempts, identity):
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError('Session ID required')
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError('Positive integer attempt cap required')
        if not isinstance(identity, dict) or not identity:
            raise ValueError('Input/configuration identity required')
        body = dict(schema=1, session_id=session_id, max_attempts=max_attempts,
                    identity=_artifact(identity), attempts=[], terminal=None)
        with self._db() as db:
            db.execute('INSERT INTO sessions VALUES (?, ?)', (session_id, _pack(body)))

    def _load(self, db, session_id):
        row = db.execute('SELECT body FROM sessions WHERE id=?', (session_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown session')
        body = json.loads(row[0])
        _value(body['identity'])
        for attempt in body['attempts']:
            _value(attempt['capture'])
            if attempt.get('provider_artifacts') is not None:
                _value(attempt['provider_artifacts'])
            if attempt.get('received') is not None:
                _value(attempt['received'])
            if attempt['outcome'] is not None:
                _value(attempt['outcome'])
        if body['terminal'] is not None:
            _value(body['terminal'])
        return body

    def _save(self, db, body):
        db.execute('UPDATE sessions SET body=? WHERE id=?',
                   (_pack(body), body['session_id']))

    def snapshot(self, session_id):
        with self._db() as db:
            return self._load(db, session_id)

    def persist_score(self, session_id, result, scoring_inputs):
        """Commit one evaluator-only result bound to the exact terminal snapshot.

        Identical writes are idempotent; revisions require a separately designed
        adjudication workflow, never an overwrite. Hidden scoring inputs live in
        this evaluator journal and must not be forwarded to a core.
        """
        result, scoring_inputs = deepcopy(result), deepcopy(scoring_inputs)
        if not isinstance(scoring_inputs, dict) or not scoring_inputs:
            raise ValueError('Scoring input identity required')
        with self._db() as db:
            body = self._load(db, session_id)
            if body['terminal'] is None:
                raise ValueError('Session has no terminal record')
            if (result.get('session_id') != session_id
                    or result.get('retained_journal') != body):
                raise ValueError('Score does not bind current terminal snapshot')
            artifact = _artifact(dict(result=result, scoring_inputs=scoring_inputs))
            row = db.execute('SELECT artifact FROM terminal_scores WHERE id=?',
                             (session_id,)).fetchone()
            if row is not None:
                existing = json.loads(row[0])
                _value(existing)
                if existing != artifact:
                    raise ValueError('Conflicting terminal score')
            else:
                db.execute('INSERT INTO terminal_scores VALUES (?, ?)',
                           (session_id, _pack(artifact)))
            return deepcopy(artifact)

    def saved_score(self, session_id):
        """Verify score integrity and journal binding on every read."""
        with self._db() as db:
            body = self._load(db, session_id)
            row = db.execute('SELECT artifact FROM terminal_scores WHERE id=?',
                             (session_id,)).fetchone()
            if row is None:
                return None
            artifact = json.loads(row[0])
            value = _value(artifact)
            if (body['terminal'] is None
                    or value['result']['session_id'] != session_id
                    or value['result']['retained_journal'] != body):
                raise ValueError('Saved score does not bind current terminal snapshot')
            return artifact

    def reserve(self, session_id, capture):
        """Commit before returning; failures/reservations both consume the cap."""
        capture = deepcopy(capture)
        with self._db() as db:
            body = self._load(db, session_id)
            attempts = body['attempts']
            if body['terminal'] is not None or any(a['outcome'] is None for a in attempts):
                raise ValueError('Terminal session or unresolved reservation')
            count = len(attempts)
            before = capture['before_state']
            if (count >= body['max_attempts'] or before['max_rounds'] != body['max_attempts']
                    or type(before['rounds']) is not int or not 0 <= before['rounds'] <= count
                    or before['status'] != 'running'):
                raise ValueError('Invalid reservation budget/state')
            if attempts:
                previous = _value(attempts[-1]['outcome'])['after_state']
                if before != previous:
                    raise ValueError('Capture does not continue persisted state')
            reads = before['max_cells'] - len(before['evidence'])
            if reads < 0 or capture['request']['remaining_reads'] != reads:
                raise ValueError('Inconsistent read budget')
            remaining = body['max_attempts'] - count
            capture['request']['remaining_invocations'] = remaining
            capture['request']['remaining_reads'] = reads if remaining > 1 else 0
            reservation = dict(index=count, capture=_artifact(capture), outcome=None)
            attempts.append(reservation)
            self._save(db, body)
            return deepcopy(reservation)

    def allow_read(self, session_id, index):
        """Runner must call before a decode; this helper does not perform reads."""
        body = self.snapshot(session_id)
        if body['terminal'] is not None or not body['attempts']:
            return False
        current = body['attempts'][-1]
        return (type(index) is int and current['index'] == index
                and current['outcome'] is None
                and _value(current['capture'])['request']['remaining_reads'] > 0)

    def bind_provider_artifacts(self, session_id, index, artifacts):
        """Bind provider files to a pending reservation, including failed calls."""
        artifact = _artifact(deepcopy(artifacts))
        with self._db() as db:
            body = self._load(db, session_id)
            if body['terminal'] is not None or not body['attempts']:
                raise ValueError('No pending attempt')
            attempt = body['attempts'][-1]
            if attempt['index'] != index or attempt['outcome'] is not None:
                raise ValueError('Reservation mismatch or completed')
            if attempt.get('provider_artifacts') not in (None, artifact):
                raise ValueError('Conflicting provider artifacts')
            attempt['provider_artifacts'] = artifact
            self._save(db, body)

    def record_response(self, session_id, index, raw_response):
        """Commit returned output before parsing/applying it; never overwrite it."""
        received = _artifact(raw_response)
        with self._db() as db:
            body = self._load(db, session_id)
            if body['terminal'] is not None or not body['attempts']:
                raise ValueError('No pending attempt')
            attempt = body['attempts'][-1]
            if (type(index) is not int or attempt['index'] != index
                    or attempt['outcome'] is not None):
                raise ValueError('Reservation mismatch or already completed')
            if attempt.get('received') is not None and attempt['received'] != received:
                raise ValueError('Conflicting received output')
            attempt['received'] = received
            self._save(db, body)
            return deepcopy(attempt)

    def recover(self, session_id):
        """After external ownership checks, terminate without replay or redispatch.

        This method cannot establish that the original worker has stopped. The
        service supervisor must establish that before requesting recovery.
        """
        with self._db() as db:
            body = self._load(db, session_id)
            if body['terminal'] is None:
                body['terminal'] = _artifact(dict(
                    status='failed', trial_denominator=1,
                    attempt_count=len(body['attempts']),
                    failures=['interrupted'], recovery=True))
                self._save(db, body)
            return deepcopy(body)

    def complete(self, session_id, index, after_state, raw_response, *, failures=(), accounting=None):
        """Persist even invalid transitions, then fail closed as one terminal trial.

        Normal running attempts may continue; any provider/adapter failure ends
        this session. There are no automatic retries. Caller must supply captured
        raw output and partial state immediately after an attempt.
        """
        with self._db() as db:
            body = self._load(db, session_id)
            if body['terminal'] is not None or not body['attempts']:
                raise ValueError('No pending attempt')
            attempt = body['attempts'][-1]
            if type(index) is not int or attempt['index'] != index or attempt['outcome'] is not None:
                raise ValueError('Reservation mismatch or already completed')
            if (attempt.get('received') is not None
                    and attempt['received'] != _artifact(raw_response)):
                raise ValueError('Completion differs from received output')
            capture = _value(attempt['capture'])
            reasons = list(failures)
            try:
                if (len(after_state['evidence']) > len(capture['before_state']['evidence'])
                        and capture['request']['remaining_reads'] == 0):
                    raise ValueError('Read beyond reserved budget')
                trace = complete_counted_trace(capture, after_state, raw_response,
                                              attempts_before=index, failures=reasons,
                                              accounting=accounting)
                if trace['status'] not in ('running', 'finished', 'failed', 'budget_exhausted'):
                    raise ValueError('Unsupported terminal status')
                status = trace['status']
            except (ValueError, KeyError, TypeError) as exc:
                trace = None
                status = 'failed'
                reasons.append('adapter_validation: '+str(exc))
            outcome = dict(after_state=after_state, raw_response=raw_response,
                           failures=reasons, accounting=accounting, trace=trace)
            attempt['outcome'] = _artifact(outcome)
            if status != 'running':
                body['terminal'] = _artifact(dict(status=status, attempt_count=len(body['attempts']),
                                                  trial_denominator=1, failures=reasons))
            self._save(db, body)
            return deepcopy(body)

    def terminate(self, session_id, reason, *, partial_state=None, raw_response=None):
        """Explicit initial failure/interruption; preserve an uncertain reservation.

        Repeating identical termination is idempotent; conflicting terminal data
        is rejected. A reserved but interrupted call is counted, never retried.
        """
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError('Termination reason required')
        with self._db() as db:
            body = self._load(db, session_id)
            terminal = _artifact(dict(status='failed', trial_denominator=1,
                                      attempt_count=len(body['attempts']), failures=[reason],
                                      partial_state=partial_state, raw_response=raw_response))
            if body['terminal'] is not None and body['terminal'] != terminal:
                raise ValueError('Conflicting terminal record')
            body['terminal'] = terminal
            self._save(db, body)
            return deepcopy(body)
