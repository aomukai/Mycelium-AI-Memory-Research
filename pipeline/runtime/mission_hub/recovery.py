"""Durable, machine-verifiable recovery state for bounded on-call work.

Natural-language incident threads are projections of these records.  They are
never accepted as evidence that a repair, deployment, retry, or health check
occurred.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
import sqlite3
import subprocess
from typing import Any
import uuid
from typing import Protocol

from .config import ConfigBundle, bundle_from_snapshot, machine_id_for_role
from .errors import NotFoundError, SafetyError, TransitionError
from .jsonutil import canonical_json, content_hash
from .operator_copy import plain_job_name
from .provider_guard import is_provider_outage_failure
from .store import MissionHubStore, utc_now


ACTIVE_STATES = {"detected", "classified", "monitoring", "repairing", "retrying", "verifying"}
TERMINAL_STATES = {"recovered", "blocked", "escalated"}

# These jobs each operate on one independently replaceable/retryable content
# unit. Provider refusal, malformed output, and other configured retryable
# failures are normal experimental throughput until the execution-attempt
# budget is exhausted. Fan-in, training, evaluation, and campaign decisions
# deliberately remain outside this class because their failure can invalidate
# a larger scientific boundary.
ATOMIC_CONTENT_JOB_TYPES = frozenset({
    "executor.generate",
    "visual.plan",
    "visual.generate",
    "visual.inspect",
    "visual.caption",
    "visual.decide",
    "visual.review",
    "visual.encode",
})

# A later successful decision from the same research lab proves these narrowly
# transient decision-path failures are no longer live.  Keeping the list
# explicit prevents a scientific or deterministic failure from being erased by
# an unrelated later decision.
RESEARCH_SUCCESSOR_TRANSIENT_CODES = frozenset({
    "lease_expired",
    "process_interrupted",
    "provider_capability_unavailable",
    "provider_rate_limited",
    "provider_timeout",
    "resource_temporarily_unavailable",
    "transport_unavailable",
})


def classify_failure(failure_class: str, failure_code: str, *, job_terminal: bool) -> tuple[str, bool, str | None]:
    """Map failure taxonomy to behavior, not merely a display label."""

    if failure_class in {
        "operational_transient", "capability_transient", "rate_limited",
    } and not job_terminal:
        return "transient", False, None
    if failure_code in {"transport_unavailable", "resource_temporarily_unavailable", "lease_expired", "disk_write_failed", "process_interrupted", "deployment_stale"}:
        return "infrastructure", True, None
    if failure_code in {"provider_rate_limited", "provider_capability_unavailable", "local_model_capability_unavailable"}:
        return ("infrastructure", True, None) if job_terminal else ("transient", False, None)
    if failure_code == "configuration_invalid":
        return "configuration", True, None
    if failure_code in {"output_schema_invalid", "artifact_contract_invalid", "artifact_corrupt", "checkpoint_mismatch"}:
        return "contract", True, None
    if failure_code in {"job_spec_invalid", "unexpected_internal_error", "dependency_missing"}:
        return "software", True, None
    if failure_class == "safety_policy":
        return "safety", False, "safety_invariant_refused"
    if failure_class in {"task_outcome", "operator_action"}:
        return "external", False, "non_repairable_task_outcome"
    return "software", True, None


class RecoveryManager:
    """Own incident transitions and immutable action evidence."""

    def __init__(self, store: MissionHubStore, bundle: ConfigBundle):
        self.store, self.bundle = store, bundle

    def correct_preserved_failure_classification(
        self, incident_id: str, *, evidence_artifact_id: str,
        corrected_failure_code: str, reason: str, actor: str,
    ) -> dict[str, Any]:
        """Correct taxonomy after preserved machine evidence disproves it.

        This changes neither the immutable job input nor the historical failure
        evidence.  It is intentionally limited to a terminal failed run with a
        run-bound failed-output artifact and no active repair attempt.
        """
        reason = reason.strip()
        if not reason or len(reason.encode("utf-8")) > 4096:
            raise ValueError("classification correction requires a bounded reason")
        configured = self.bundle.failure_codes.get(corrected_failure_code)
        if configured is None:
            raise NotFoundError(corrected_failure_code)
        corrected_class = configured["failure_class"]
        now = utc_now()
        with self.store.transaction() as db:
            incident = db.execute(
                "SELECT * FROM recovery_incidents WHERE id=?", (incident_id,),
            ).fetchone()
            if incident is None:
                raise NotFoundError(incident_id)
            if incident["state"] != "classified":
                raise SafetyError("only a classified incident can be taxonomy-corrected")
            run = db.execute(
                "SELECT * FROM runs WHERE id=? AND job_id=?",
                (incident["failed_run_id"], incident["job_id"]),
            ).fetchone()
            if run is None or run["status"] != "failed":
                raise SafetyError("classification correction requires its terminal failed run")
            latest = db.execute(
                "SELECT id FROM runs WHERE job_id=? ORDER BY attempt DESC LIMIT 1",
                (incident["job_id"],),
            ).fetchone()
            if latest is None or latest["id"] != run["id"]:
                raise SafetyError("classification correction requires the latest failed run")
            active_attempts = db.execute(
                """SELECT COUNT(*) FROM recovery_attempts WHERE incident_id=?
                   AND state NOT IN ('failed','succeeded')""", (incident_id,),
            ).fetchone()[0]
            if active_attempts:
                raise SafetyError("classification correction requires terminal recovery attempts")
            evidence = db.execute(
                """SELECT id,kind,producing_run_id,lifecycle,sha256 FROM artifacts
                   WHERE id=?""", (evidence_artifact_id,),
            ).fetchone()
            if (
                evidence is None or evidence["kind"] != "failed_output_evidence"
                or evidence["producing_run_id"] != run["id"]
                or evidence["lifecycle"] == "deleted"
            ):
                raise SafetyError("classification correction lacks preserved run-bound evidence")
            previous = {
                "failure_class": run["failure_class"],
                "failure_code": run["failure_code"],
            }
            if previous == {
                "failure_class": corrected_class, "failure_code": corrected_failure_code,
            }:
                return self.get(incident_id)
            failure = json.loads(run["failure_json"] or "{}")
            failure["original_classification"] = previous
            failure["classification_correction"] = {
                "evidence_artifact_id": evidence_artifact_id,
                "evidence_sha256": evidence["sha256"], "reason": reason,
                "corrected_at": now, "corrected_by": actor,
            }
            failure["class"] = corrected_class
            failure["code"] = corrected_failure_code
            category, repair_allowed, blocker = classify_failure(
                corrected_class, corrected_failure_code, job_terminal=True,
            )
            db.execute(
                """UPDATE runs SET failure_class=?,failure_code=?,failure_json=? WHERE id=?""",
                (corrected_class, corrected_failure_code, canonical_json(failure), run["id"]),
            )
            db.execute(
                """UPDATE recovery_incidents SET category=?,failure_class=?,failure_code=?,
                   repair_allowed=?,blocker_code=?,blocker_detail=NULL,updated_at=? WHERE id=?""",
                (category, corrected_class, corrected_failure_code, int(repair_allowed),
                 blocker, now, incident_id),
            )
            db.execute(
                """UPDATE campaign_blocks SET code=?,detail=? WHERE incident_id=? AND state='active'""",
                (corrected_failure_code, reason, incident_id),
            )
            correction = {
                **previous, "corrected_failure_class": corrected_class,
                "corrected_failure_code": corrected_failure_code,
                "evidence_artifact_id": evidence_artifact_id,
                "evidence_sha256": evidence["sha256"], "reason": reason,
            }
            self.store._event(
                db, "run", run["id"], "run.failure_classification_corrected", actor, correction,
            )
            self.store._event(
                db, "recovery_incident", incident_id,
                "recovery.failure_classification_corrected", actor, correction,
            )
        return self.get(incident_id)

    def capture_failure_db(
        self,
        db: sqlite3.Connection,
        *,
        job: sqlite3.Row,
        run: sqlite3.Row,
        failure: dict[str, Any],
        resulting_job_status: str,
        actor: str,
    ) -> str:
        existing = db.execute(
            "SELECT id FROM recovery_incidents WHERE failed_run_id=?", (run["id"],),
        ).fetchone()
        if existing is not None:
            return str(existing[0])
        verifying = db.execute(
            """SELECT i.id AS incident_id,i.repair_budget,i.attempts_started,a.id AS attempt_id
               FROM recovery_incidents i JOIN recovery_attempts a ON a.incident_id=i.id
               WHERE i.job_id=? AND i.state IN ('monitoring','verifying') AND a.state='verifying'
               ORDER BY a.ordinal DESC LIMIT 1""",
            (job["id"],),
        ).fetchone()
        if verifying is not None:
            if resulting_job_status == "queued":
                self._record_configured_retry_failure_db(
                    db, verifying, run=run, failure=failure, actor=actor,
                )
            elif (
                job["job_type"] in ATOMIC_CONTENT_JOB_TYPES
                and self.bundle.failure_codes[failure["code"]]["retryable"]
                and failure["code"] != "disk_write_failed"
            ):
                self._record_atomic_retry_exhausted_db(
                    db, verifying, job=job, run=run, failure=failure, actor=actor,
                )
            else:
                self._record_verification_failure_db(
                    db, verifying, run=run, failure=failure, actor=actor,
                )
                self.store._event(
                    db, "recovery_incident", verifying["incident_id"],
                    "recovery.execution_retry_budget_exhausted", actor, {
                        "attempt_id": verifying["attempt_id"], "job_id": job["id"],
                        "job_type": job["job_type"], "last_run_id": run["id"],
                        "failure_code": failure["code"],
                    },
                )
            if failure["code"] == "disk_write_failed" and resulting_job_status == "failed":
                now = utc_now()
                db.execute(
                    """UPDATE pipeline_control SET desired_state='paused',requested_by=?,requested_at=?
                       WHERE id='pipeline'""",
                    ("mission-hub:disk-capacity-recovery", now),
                )
                self.store._event(
                    db, "pipeline", "pipeline", "pipeline.paused_for_disk_cleanup", actor,
                    {
                        "incident_id": verifying["incident_id"], "job_id": job["id"],
                        "machine_id": job["requested_machine_id"],
                        "cleanup_retry_failed": True,
                    },
                )
            return str(verifying["incident_id"])
        category, allowed, blocker = classify_failure(
            failure["class"], failure["code"], job_terminal=resulting_job_status == "failed",
        )
        if (
            resulting_job_status == "failed"
            and job["job_type"] in ATOMIC_CONTENT_JOB_TYPES
            and self.bundle.failure_codes[failure["code"]]["retryable"]
            and failure["code"] != "disk_write_failed"
        ):
            allowed, blocker = False, "atomic_unit_retry_budget_exhausted"
        message_lower = str(failure.get("message", "")).lower()
        if failure["code"] == "provider_capability_unavailable" and "credential" in message_lower and "unavailable" in message_lower:
            category, allowed, blocker = "external", False, "unavailable_credentials"
        previous = None
        previous_rows = db.execute(
            """SELECT i.id,i.state,j.job_type,r.failure_json
               FROM recovery_incidents i
               JOIN jobs j ON j.id=i.job_id
               JOIN runs r ON r.id=i.failed_run_id
               WHERE j.job_type != 'operations.respond'
               ORDER BY i.created_at DESC,i.id DESC""",
        ).fetchall()
        for candidate in previous_rows:
            candidate_failure = json.loads(candidate["failure_json"] or "{}")
            if is_provider_outage_failure(
                self.bundle, candidate["job_type"], candidate_failure,
            ):
                continue
            previous = candidate
            break
        incident_id = f"inc-{uuid.uuid4()}"
        now = utc_now()
        configured_retry = resulting_job_status == "queued"
        # A configured retry needs the scheduler in order to verify recovery.
        # Pausing here would deadlock that retry behind its own breaker.
        breaker_tripped = (
            not configured_retry
            and previous is not None
            and previous["state"] != "recovered"
        )
        if configured_retry:
            # The job engine has already authorized an unchanged bounded
            # retry. Keep the incident in verification regardless of whether
            # the original category was transport or malformed output; a
            # successful successor must be able to close it without prose or
            # an unnecessary source mutation.
            state = "monitoring"
            blocker = None
        elif blocker:
            state = "blocked"
        elif failure["code"] == "disk_write_failed" and resulting_job_status == "failed":
            # Terminal disk failures are handled by the deterministic
            # protected-registry cleanup lane, not an ordinary delayed retry.
            state = "classified"
        elif category == "transient":
            state = "monitoring"
        else:
            state = "classified"
        definition = self.bundle.jobs[job["job_type"]]
        policy = self.bundle.retry_policies[definition["retry_policy"]]
        budget = int(policy["max_repair_attempts"])
        db.execute(
            """INSERT INTO recovery_incidents
               (id,failed_run_id,job_id,campaign_id,state,category,failure_class,failure_code,
                repair_allowed,repair_budget,blocker_code,blocker_detail,created_at,updated_at,closed_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                incident_id, run["id"], job["id"], job["campaign_id"], state, category,
                failure["class"], failure["code"], int(allowed), budget, blocker,
                failure.get("message") if blocker else None, now, now,
                now if state in TERMINAL_STATES else None,
            ),
        )
        self.store._event(db, "recovery_incident", incident_id, "recovery.detected", actor, {
            "job_id": job["id"], "run_id": run["id"], "category": category,
            "failure_class": failure["class"], "failure_code": failure["code"],
            "resulting_job_status": resulting_job_status,
        })
        self.store._event(db, "recovery_incident", incident_id, f"recovery.{state}", actor, {
            "repair_allowed": allowed, "repair_budget": budget,
            "repair_attempt_limit": budget,
            "repair_attempts_unbounded": False, "blocker_code": blocker,
        })
        if failure["code"] == "disk_write_failed" and resulting_job_status == "failed":
            db.execute(
                """UPDATE pipeline_control SET desired_state='paused',requested_by=?,requested_at=?
                   WHERE id='pipeline'""",
                ("mission-hub:disk-capacity-recovery", now),
            )
            self.store._event(db, "pipeline", "pipeline", "pipeline.paused_for_disk_cleanup", actor, {
                "incident_id": incident_id, "job_id": job["id"], "machine_id": job["requested_machine_id"],
            })
        if breaker_tripped:
            db.execute(
                """UPDATE pipeline_control
                   SET desired_state='paused',requested_by=?,requested_at=?
                   WHERE id='pipeline'""",
                ("mission-hub:incident-circuit-breaker", now),
            )
            breaker_evidence = {
                "previous_incident_id": previous["id"], "previous_state": previous["state"],
                "new_incident_id": incident_id, "new_job_id": job["id"],
                "pipeline_desired_state": "paused",
            }
            self.store._event(
                db, "recovery_incident", incident_id,
                "recovery.circuit_breaker_tripped", actor, breaker_evidence,
            )
            self.store._event(
                db, "pipeline", "pipeline", "pipeline.paused_by_incident_breaker",
                actor, breaker_evidence,
            )
        if job["campaign_id"] is not None and resulting_job_status == "failed":
            block_id = f"cblk-{content_hash({'campaign_id': job['campaign_id'], 'incident_id': incident_id})[:20]}"
            db.execute(
                """INSERT INTO campaign_blocks
                   (id,campaign_id,source_type,source_id,incident_id,code,detail,state,created_at)
                   VALUES(?,?,'recovery_incident',?,?,?,?,'active',?)""",
                (block_id, job["campaign_id"], incident_id, incident_id, failure["code"], failure.get("message", ""), now),
            )
            self.store._event(db, "campaign", job["campaign_id"], "campaign.blocked_by_incident", actor, {
                "block_id": block_id, "incident_id": incident_id, "job_id": job["id"], "failure_code": failure["code"],
            })
        if configured_retry:
            attempt_id = self._start_attempt_db(db, incident_id, "deterministic_retry", actor=actor, consumes_budget=False)
            self._record_action_db(db, attempt_id, "evidence_preserved", "succeeded", {
                "failed_run_id": run["id"], "failure_code": failure["code"],
                "failure_sha256": content_hash(failure),
            })
            self._record_action_db(db, attempt_id, "job_retry", "succeeded", {
                "job_id": job["id"], "mode": "configured_retry", "input_sha256": job["input_sha256"],
                "resulting_status": resulting_job_status,
            })
            db.execute("UPDATE recovery_attempts SET state='verifying' WHERE id=?", (attempt_id,))
        return incident_id

    def _record_configured_retry_failure_db(
        self, db: sqlite3.Connection, recovery: sqlite3.Row, *, run: sqlite3.Row,
        failure: dict[str, Any], actor: str,
    ) -> None:
        """Keep every intermediate execution retry inside one incident."""
        self._record_action_db(db, recovery["attempt_id"], "health_check", "failed", {
            "run_id": run["id"], "failure_code": failure["code"],
            "failure_class": failure["class"], "retry_scheduled": True,
        })
        db.execute(
            """UPDATE recovery_incidents SET state='monitoring',blocker_code=NULL,
               blocker_detail=NULL,updated_at=? WHERE id=?""",
            (utc_now(), recovery["incident_id"]),
        )
        self.store._event(
            db, "recovery_incident", recovery["incident_id"],
            "recovery.configured_retry_failed", actor, {
                "attempt_id": recovery["attempt_id"], "run_id": run["id"],
                "failure_code": failure["code"], "next_job_status": "queued",
            },
        )

    def _record_atomic_retry_exhausted_db(
        self, db: sqlite3.Connection, recovery: sqlite3.Row, *, job: sqlite3.Row,
        run: sqlite3.Row, failure: dict[str, Any], actor: str,
    ) -> None:
        """Surface one atomic unit only after all configured attempts fail."""
        now = utc_now()
        self._record_action_db(db, recovery["attempt_id"], "health_check", "failed", {
            "run_id": run["id"], "failure_code": failure["code"],
            "failure_class": failure["class"], "retry_scheduled": False,
        })
        db.execute(
            """UPDATE recovery_attempts SET state='failed',failure_code=?,summary=?,finished_at=?
               WHERE id=?""",
            (
                failure["code"], failure.get("message", "atomic unit retry budget exhausted"),
                now, recovery["attempt_id"],
            ),
        )
        db.execute(
            """UPDATE recovery_incidents SET state='blocked',repair_allowed=0,
               blocker_code='atomic_unit_retry_budget_exhausted',
               blocker_detail=?,updated_at=?,closed_at=? WHERE id=?""",
            (
                failure.get("message", "atomic unit retry budget exhausted"), now, now,
                recovery["incident_id"],
            ),
        )
        self.store._event(
            db, "recovery_incident", recovery["incident_id"],
            "recovery.atomic_unit_retry_budget_exhausted", actor, {
                "attempt_id": recovery["attempt_id"], "job_id": job["id"],
                "job_type": job["job_type"], "last_run_id": run["id"],
                "failure_code": failure["code"],
            },
        )
        if job["campaign_id"] is not None:
            block_id = f"cblk-{content_hash({'campaign_id': job['campaign_id'], 'incident_id': recovery['incident_id']})[:20]}"
            db.execute(
                """INSERT OR IGNORE INTO campaign_blocks
                   (id,campaign_id,source_type,source_id,incident_id,code,detail,state,created_at)
                   VALUES(?,?,'recovery_incident',?,?,?,?,'active',?)""",
                (
                    block_id, job["campaign_id"], recovery["incident_id"], recovery["incident_id"],
                    "atomic_unit_retry_budget_exhausted", failure.get("message", ""), now,
                ),
            )
            self.store._event(db, "campaign", job["campaign_id"], "campaign.blocked_by_incident", actor, {
                "block_id": block_id, "incident_id": recovery["incident_id"],
                "job_id": job["id"], "failure_code": failure["code"],
            })

    def _record_verification_failure_db(
        self, db: sqlite3.Connection, recovery: sqlite3.Row, *, run: sqlite3.Row,
        failure: dict[str, Any], actor: str,
    ) -> None:
        """Preserve a failed successor as an attempt result, not a second incident."""
        now = utc_now()
        self._record_action_db(db, recovery["attempt_id"], "health_check", "failed", {
            "run_id": run["id"], "failure_code": failure["code"],
            "failure_class": failure["class"], "failure_sha256": content_hash(failure),
        })
        db.execute(
            """UPDATE recovery_attempts SET state='failed',failure_code=?,summary=?,finished_at=?
               WHERE id=?""",
            (failure["code"], failure.get("message", "successor verification failed"), now, recovery["attempt_id"]),
        )
        exhausted = int(recovery["attempts_started"]) >= int(recovery["repair_budget"])
        next_state = "escalated" if exhausted else "classified"
        blocker = "repair_budget_exhausted" if exhausted else None
        db.execute(
            """UPDATE recovery_incidents SET state=?,blocker_code=?,blocker_detail=?,updated_at=?,closed_at=?
               WHERE id=?""",
            (
                next_state, blocker, failure.get("message") if blocker else None, now,
                now if exhausted else None, recovery["incident_id"],
            ),
        )
        self.store._event(db, "recovery_incident", recovery["incident_id"], "recovery.verification_failed", actor, {
            "attempt_id": recovery["attempt_id"], "successor_run_id": run["id"],
            "failure_code": failure["code"], "budget_exhausted": exhausted,
        })

    def incident_for_job(self, job_id: str) -> dict[str, Any] | None:
        with self.store._connect() as db:
            row = db.execute(
                "SELECT * FROM recovery_incidents WHERE job_id=? ORDER BY created_at DESC LIMIT 1", (job_id,),
            ).fetchone()
        return self._incident_row(row) if row is not None else None

    def get(self, incident_id: str) -> dict[str, Any]:
        with self.store._connect() as db:
            row = db.execute("SELECT * FROM recovery_incidents WHERE id=?", (incident_id,)).fetchone()
            if row is None:
                raise NotFoundError(incident_id)
            attempts = db.execute(
                "SELECT * FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal", (incident_id,),
            ).fetchall()
            result = self._incident_row(row)
            result["attempts"] = []
            for attempt in attempts:
                value = dict(attempt)
                actions = db.execute(
                    "SELECT * FROM recovery_actions WHERE attempt_id=? ORDER BY sequence", (attempt["id"],),
                ).fetchall()
                value["actions"] = [self._action_row(action) for action in actions]
                result["attempts"].append(value)
        return result

    def start_attempt(self, incident_id: str, strategy: str, *, actor: str) -> dict[str, Any]:
        with self.store.transaction() as db:
            attempt_id = self._start_attempt_db(db, incident_id, strategy, actor=actor, consumes_budget=True)
        return self.get(incident_id)["attempts"][-1]

    def start_external_repair(
        self, incident_id: str, strategy: str, *, authorization_reference: str, actor: str,
    ) -> dict[str, Any]:
        """Re-enter a budget-exhausted incident after independently authorized work.

        This does not enlarge autonomous repair authority or rewrite the failed
        attempt. It creates a distinct, auditable attempt whose patch, tests,
        deployment, and retry must satisfy the same machine-verifiable gates.
        """
        authorization_reference = authorization_reference.strip()
        if not authorization_reference or len(authorization_reference.encode("utf-8")) > 4096:
            raise ValueError("external repair requires a bounded authorization reference")
        with self.store.transaction() as db:
            incident = db.execute(
                "SELECT * FROM recovery_incidents WHERE id=?", (incident_id,),
            ).fetchone()
            if incident is None:
                raise NotFoundError(incident_id)
            if (
                incident["state"] != "escalated"
                or incident["blocker_code"] != "repair_budget_exhausted"
                or not incident["repair_allowed"]
            ):
                raise TransitionError(
                    "external repair re-entry requires a repairable budget-exhausted incident"
                )
            ordinal = int(incident["attempts_started"]) + 1
            attempt_id = f"rat-{uuid.uuid4()}"
            now = utc_now()
            db.execute(
                """INSERT INTO recovery_attempts(id,incident_id,ordinal,state,strategy,started_at)
                   VALUES(?,?,?,'planned',?,?)""",
                (attempt_id, incident_id, ordinal, strategy, now),
            )
            db.execute(
                """UPDATE recovery_incidents
                   SET state='repairing',attempts_started=?,blocker_code=NULL,blocker_detail=NULL,
                       updated_at=?,closed_at=NULL WHERE id=?""",
                (ordinal, now, incident_id),
            )
            self.store._event(db, "recovery_incident", incident_id, "recovery.external_repair_started", actor, {
                "attempt_id": attempt_id, "ordinal": ordinal, "strategy": strategy,
                "authorization_reference": authorization_reference,
                "autonomous_budget_extended": False,
            })
        return self.get(incident_id)["attempts"][-1]

    def start_authorized_repair(
        self, incident_id: str, strategy: str, *, authorization_reference: str, actor: str,
    ) -> dict[str, Any]:
        """Start or resume repair under a principal-tier operational decision.

        Execution and autonomous retry budgets limit unattended machinery; they
        are not an authority ceiling above the configured operational responder.
        A principal-authorized attempt therefore may re-enter a blocked or
        escalated incident while preserving every prior attempt and increasing
        the recorded budget only enough to represent the newly authorized work.

        This method authorizes repair work, not a successful outcome.  Tests,
        deployment identity, immutable input validation, retry, artifact checks,
        and health verification remain mandatory before recovery can close.
        """
        authorization_reference = authorization_reference.strip()
        if not authorization_reference or len(authorization_reference.encode("utf-8")) > 4096:
            raise ValueError("authorized repair requires a bounded authorization reference")
        strategy = strategy.strip()
        if not strategy:
            raise ValueError("authorized repair requires a strategy")
        with self.store.transaction() as db:
            incident = db.execute(
                "SELECT * FROM recovery_incidents WHERE id=?", (incident_id,),
            ).fetchone()
            if incident is None:
                raise NotFoundError(incident_id)
            if incident["state"] == "recovered":
                latest = db.execute(
                    "SELECT id FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal DESC LIMIT 1",
                    (incident_id,),
                ).fetchone()
                if latest is None:
                    raise TransitionError(f"recovered incident {incident_id} has no repair attempt")
                return self.get(incident_id)["attempts"][-1]
            if incident["state"] in {"repairing", "retrying", "verifying"}:
                latest = db.execute(
                    "SELECT id FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal DESC LIMIT 1",
                    (incident_id,),
                ).fetchone()
                if latest is None:
                    raise TransitionError(f"active incident {incident_id} has no repair attempt")
                return self.get(incident_id)["attempts"][-1]
            if incident["state"] not in {"classified", "monitoring", "blocked", "escalated"}:
                raise TransitionError(
                    f"incident {incident_id} cannot accept authorized repair from {incident['state']}"
                )
            ordinal = int(incident["attempts_started"]) + 1
            attempt_id = f"rat-{uuid.uuid4()}"
            now = utc_now()
            db.execute(
                """INSERT INTO recovery_attempts(id,incident_id,ordinal,state,strategy,started_at)
                   VALUES(?,?,?,'planned',?,?)""",
                (attempt_id, incident_id, ordinal, strategy, now),
            )
            db.execute(
                """UPDATE recovery_incidents
                   SET state='repairing',repair_allowed=1,repair_budget=?,attempts_started=?,
                       blocker_code=NULL,blocker_detail=NULL,updated_at=?,closed_at=NULL
                   WHERE id=?""",
                (max(int(incident["repair_budget"]), ordinal), ordinal, now, incident_id),
            )
            self.store._event(
                db, "recovery_incident", incident_id,
                "recovery.principal_authorized_repair_started", actor, {
                    "attempt_id": attempt_id,
                    "ordinal": ordinal,
                    "strategy": strategy,
                    "authorization_reference": authorization_reference,
                    "previous_state": incident["state"],
                    "previous_blocker_code": incident["blocker_code"],
                    "prior_attempts_preserved": int(incident["attempts_started"]),
                },
            )
        return self.get(incident_id)["attempts"][-1]

    def resolve_superseded_research_code_noop(
        self, incident_id: str, *, prior_experiment_id: str,
        authorization_reference: str, actor: str,
    ) -> dict[str, Any]:
        """Close an operator-confirmed duplicate code request without weakening its guard.

        Recovery may expose a decision twice after an older release already
        finalized its activation as failed.  A repeated research code request
        must still fail when Sol changes no files.  This narrow reconciliation
        proves that the clean no-op workspace started from the exact commit and
        active Trainbox deployment produced by a named successful experiment,
        then preserves the failed duplicate as superseded evidence.
        """
        authorization_reference = authorization_reference.strip()
        if not authorization_reference or len(authorization_reference.encode("utf-8")) > 4096:
            raise ValueError("superseded code resolution requires a bounded authorization reference")
        now = utc_now()
        with self.store.transaction() as db:
            row = db.execute(
                """SELECT incident.*,job.status AS job_status,job.job_type,
                          job.input_json,job.input_sha256,
                          failed.id AS failed_run_id,failed.status AS failed_run_status,
                          failed.failure_code AS run_failure_code,
                          failed.failure_json AS run_failure_json,
                          duplicate.id AS duplicate_experiment_id,
                          duplicate.lab_id AS duplicate_lab_id,
                          duplicate.state AS duplicate_experiment_state
                   FROM recovery_incidents AS incident
                   JOIN jobs AS job ON job.id=incident.job_id
                   JOIN runs AS failed ON failed.id=incident.failed_run_id
                   JOIN research_experiments AS duplicate
                     ON duplicate.launch_job_id=job.id
                   WHERE incident.id=?""",
                (incident_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(incident_id)
            if (
                row["state"] != "blocked"
                or row["failure_code"] != "safety_policy_refused"
                or row["blocker_code"] != "safety_invariant_refused"
                or row["job_type"] != "research.code_change"
                or row["job_status"] != "failed"
                or row["failed_run_status"] != "failed"
                or row["run_failure_code"] != "safety_policy_refused"
            ):
                raise TransitionError("incident is not a blocked research-code safety no-op")
            latest_run = db.execute(
                "SELECT id FROM runs WHERE job_id=? ORDER BY attempt DESC LIMIT 1",
                (row["job_id"],),
            ).fetchone()
            if latest_run is None or latest_run["id"] != row["failed_run_id"]:
                raise SafetyError("superseded code resolution requires the latest failed run")
            failure = json.loads(row["run_failure_json"] or "{}")
            if failure.get("message") != "research code change touched zero or too many files":
                raise SafetyError("research code failure is not the bounded zero-change guard")
            job_input = json.loads(row["input_json"])
            if content_hash(job_input) != row["input_sha256"]:
                raise SafetyError("duplicate research code input hash is inconsistent")

            prior = db.execute(
                """SELECT experiment.*,prior_job.status AS prior_job_status,
                          prior_job.input_sha256 AS prior_input_sha256,
                          prior_run.id AS prior_run_id,
                          prior_run.output_sha256 AS prior_output_sha256
                   FROM research_experiments AS experiment
                   JOIN jobs AS prior_job ON prior_job.id=experiment.launch_job_id
                   JOIN runs AS prior_run
                     ON prior_run.job_id=prior_job.id AND prior_run.status='succeeded'
                   WHERE experiment.id=?
                   ORDER BY prior_run.attempt DESC LIMIT 1""",
                (prior_experiment_id,),
            ).fetchone()
            if (
                prior is None or prior["lab_id"] != row["duplicate_lab_id"]
                or prior["state"] != "succeeded"
                or prior["prior_job_status"] != "succeeded"
                or not prior["result_json"] or not prior["prior_output_sha256"]
            ):
                raise SafetyError("named predecessor is not a successful experiment in the same Lab")
            prior_result = json.loads(prior["result_json"])
            prior_deployment = prior_result.get("deployment", {})
            if (
                prior_result.get("candidate_git_head") != job_input.get("expected_source_git_head")
                or prior_deployment.get("id") != job_input.get("expected_trainbox_deployment_id")
            ):
                raise SafetyError("duplicate code request did not start from the predecessor result")
            active_trainbox = db.execute(
                "SELECT * FROM deployments WHERE machine_id=? AND status='active'",
                (machine_id_for_role(self.bundle, "trainbox"),),
            ).fetchone()
            if active_trainbox is None or active_trainbox["id"] != prior_deployment.get("id"):
                raise SafetyError("predecessor research-code deployment is no longer active")

            workspace_root = (
                Path(self.bundle.base["hub"]["state_root"]).resolve()
                / "research-code" / "workspaces"
            )
            workspace = (workspace_root / str(job_input.get("change_id", ""))).resolve()
            if workspace == workspace_root or workspace_root not in workspace.parents:
                raise SafetyError("duplicate research-code workspace escapes its managed root")
            try:
                head = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=workspace,
                    capture_output=True, text=True, timeout=30, check=True,
                ).stdout.strip()
                status = subprocess.run(
                    ["git", "status", "--porcelain=v1", "--untracked-files=all"],
                    cwd=workspace, capture_output=True, text=True, timeout=30, check=True,
                ).stdout
            except (OSError, subprocess.SubprocessError) as exc:
                raise SafetyError(f"duplicate research-code workspace is unavailable: {exc}") from exc
            if head != job_input.get("expected_source_git_head") or status:
                raise SafetyError("duplicate research-code workspace is not the exact clean predecessor")

            tests = prior_result.get("tests")
            if not isinstance(tests, list) or {
                item.get("scope") for item in tests
                if isinstance(item, dict) and item.get("passed") is True
            } != {"targeted", "regression"}:
                raise SafetyError("predecessor experiment lacks complete successful test evidence")
            ordinal = int(row["attempts_started"]) + 1
            attempt_id = f"rat-{uuid.uuid4()}"
            db.execute(
                """INSERT INTO recovery_attempts
                   (id,incident_id,ordinal,state,strategy,summary,started_at,finished_at)
                   VALUES(?,?,?,'succeeded','operator_authorized_superseded_research_code_noop',?,?,?)""",
                (
                    attempt_id, incident_id, ordinal,
                    "The duplicate no-op was proven to start from the already-tested active predecessor.",
                    now, now,
                ),
            )
            self._record_action_db(db, attempt_id, "evidence_preserved", "succeeded", {
                "failed_run_id": row["failed_run_id"],
                "failure_code": row["failure_code"],
                "input_sha256": row["input_sha256"],
                "workspace_head": head,
                "workspace_status_sha256": hashlib.sha256(status.encode()).hexdigest(),
            })
            for test in tests:
                self._record_action_db(db, attempt_id, "tests", "succeeded", {
                    "scope": test["scope"], "command": test["command"],
                    "exit_code": test["exit_code"], "passed": test["passed"],
                    "transcript_uri": test["uri"], "transcript_sha256": test["sha256"],
                    "transcript_bytes": test["byte_size"],
                })
            self._record_action_db(db, attempt_id, "job_retry", "succeeded", {
                "job_id": prior["launch_job_id"],
                "input_sha256": prior["prior_input_sha256"],
                "mode": "operator_authorized_superseded_research_code_noop",
                "superseded_job_id": row["job_id"],
            })
            self._record_action_db(db, attempt_id, "health_check", "succeeded", {
                "passed": True, "job_id": prior["launch_job_id"],
                "run_id": prior["prior_run_id"], "job_status": prior["prior_job_status"],
                "output_sha256": prior["prior_output_sha256"],
                "active_deployment_id": active_trainbox["id"],
            })
            verification = {
                "mode": "operator_authorized_superseded_research_code_noop",
                "authorization_reference": authorization_reference,
                "superseded_job_id": row["job_id"],
                "superseded_run_id": row["failed_run_id"],
                "superseded_experiment_id": row["duplicate_experiment_id"],
                "prior_experiment_id": prior["id"],
                "prior_job_id": prior["launch_job_id"],
                "prior_successful_run_id": prior["prior_run_id"],
                "active_trainbox_deployment_id": active_trainbox["id"],
                "workspace_head": head,
            }
            db.execute(
                """UPDATE recovery_incidents
                   SET state='recovered',attempts_started=?,verification_json=?,
                       blocker_code=NULL,blocker_detail=NULL,updated_at=?,closed_at=?
                   WHERE id=?""",
                (ordinal, canonical_json(verification), now, now, incident_id),
            )
            db.execute(
                """UPDATE research_experiments
                   SET state='failed',result_json=?,updated_at=?,finished_at=? WHERE id=?""",
                (
                    canonical_json({
                        "result": "superseded_duplicate_noop",
                        "prior_experiment_id": prior["id"],
                        "incident_id": incident_id,
                    }),
                    now, now, row["duplicate_experiment_id"],
                ),
            )
            blocks = db.execute(
                "SELECT id,campaign_id FROM campaign_blocks WHERE incident_id=? AND state='active'",
                (incident_id,),
            ).fetchall()
            for block in blocks:
                resolution = {
                    "incident_id": incident_id,
                    "prior_experiment_id": prior["id"],
                    "verification_sha256": content_hash(verification),
                }
                db.execute(
                    """UPDATE campaign_blocks SET state='resolved',resolved_at=?,resolution_json=?
                       WHERE id=?""",
                    (now, canonical_json(resolution), block["id"]),
                )
                self.store._event(
                    db, "campaign", block["campaign_id"], "campaign.block_resolved", actor,
                    {"block_id": block["id"], **resolution},
                )
            self.store._event(
                db, "recovery_incident", incident_id,
                "recovery.superseded_research_code_noop_verified", actor,
                verification,
            )
        return self.get(incident_id)

    def retry_after_local_resource_restoration(
        self,
        incident_ids: list[str],
        *,
        machine_id: str,
        observed_free_bytes: int,
        required_free_bytes: int,
        observed_at: str,
        observation: str,
        expected_incident_count: int,
        actor: str,
    ) -> dict[str, Any]:
        """Atomically requeue an exact incident batch after local capacity returns.

        This is deliberately separate from repaired-job retry: a full local disk
        does not imply a source mutation or a replacement deployment.  The
        caller must prove a quiet paused boundary and name the complete batch.
        The method never resumes dispatch.
        """
        incident_ids = sorted(set(incident_ids))
        observation = observation.strip()
        observed_at = observed_at.strip()
        if not incident_ids or len(incident_ids) != expected_incident_count:
            raise SafetyError("resource restoration incident count does not match acknowledgement")
        if observed_free_bytes < required_free_bytes or required_free_bytes <= 0:
            raise SafetyError("observed local capacity does not satisfy the required safety floor")
        if not observed_at or not observation or len(observation.encode("utf-8")) > 4096:
            raise ValueError("resource restoration requires bounded timestamped observation evidence")
        if machine_id not in self.bundle.machines:
            raise NotFoundError(machine_id)
        active = self.store.active_config()
        if active["sha256"] != self.bundle.sha256:
            raise SafetyError("loaded configuration must be active before resource restoration retry")

        now = utc_now()
        attempts: list[dict[str, str]] = []
        suppressed_response_ids: list[str] = []
        with self.store.transaction() as db:
            control = db.execute(
                "SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'",
            ).fetchone()
            live = int(db.execute(
                "SELECT COUNT(*) FROM runs WHERE status IN ('leased','running')",
            ).fetchone()[0])
            if control is None or control["desired_state"] != "paused" or control["applied_state"] != "paused" or live:
                raise SafetyError("resource restoration retry requires a fully paused, globally quiet boundary")

            placeholders = ",".join("?" for _ in incident_ids)
            rows = db.execute(
                f"""SELECT i.*,j.status AS job_status,j.job_type,j.job_version,j.input_json,
                           j.input_sha256,j.requested_machine_id,j.config_snapshot_id,
                           r.status AS run_status,r.failure_code AS run_failure_code
                    FROM recovery_incidents i
                    JOIN jobs j ON j.id=i.job_id
                    JOIN runs r ON r.id=i.failed_run_id
                    WHERE i.id IN ({placeholders})""",
                incident_ids,
            ).fetchall()
            if len(rows) != len(incident_ids):
                found = {row["id"] for row in rows}
                raise NotFoundError(", ".join(sorted(set(incident_ids) - found)))

            target_jobs = {row["job_id"] for row in rows}
            allowed_codes = {"resource_temporarily_unavailable", "disk_write_failed"}
            for row in rows:
                definition = self.bundle.jobs.get(row["job_type"])
                latest = db.execute(
                    "SELECT id,status,failure_code FROM runs WHERE job_id=? ORDER BY attempt DESC LIMIT 1",
                    (row["job_id"],),
                ).fetchone()
                legacy_disk_reentry = (
                    row["state"] == "escalated"
                    and row["failure_code"] == "disk_write_failed"
                    and row["blocker_code"] == "repair_budget_exhausted"
                )
                if (
                    row["state"] != "classified" and not legacy_disk_reentry
                ) or row["failure_code"] not in allowed_codes:
                    raise SafetyError(f"incident {row['id']} is not an eligible local-resource failure")
                if row["job_status"] != "failed" or row["run_status"] != "failed":
                    raise SafetyError(f"incident {row['id']} no longer points to failed work")
                if latest is None or latest["status"] != "failed" or latest["failure_code"] != row["failure_code"]:
                    raise SafetyError(f"incident {row['id']} is not the latest preserved failure")
                if not legacy_disk_reentry and latest["id"] != row["failed_run_id"]:
                    raise SafetyError(f"incident {row['id']} is not the latest preserved failure")
                if row["requested_machine_id"] != machine_id:
                    raise SafetyError(f"incident {row['id']} belongs to another machine")
                if definition is None or definition["version"] != row["job_version"]:
                    raise SafetyError(f"incident {row['id']} no longer matches the active job contract")
                if machine_id_for_role(self.bundle, definition["executor_role"]) != machine_id:
                    raise SafetyError(f"incident {row['id']} is not routed to the observed machine")
                if content_hash(json.loads(row["input_json"])) != row["input_sha256"]:
                    raise SafetyError(f"incident {row['id']} has inconsistent immutable input")
                active_attempts = int(db.execute(
                    """SELECT COUNT(*) FROM recovery_attempts
                       WHERE incident_id=? AND state NOT IN ('failed','succeeded')""",
                    (row["id"],),
                ).fetchone()[0])
                successful_attempts = int(db.execute(
                    "SELECT COUNT(*) FROM recovery_attempts WHERE incident_id=? AND state='succeeded'",
                    (row["id"],),
                ).fetchone()[0])
                if active_attempts or successful_attempts:
                    raise SafetyError(f"incident {row['id']} already has a non-failed recovery attempt")

            workflow_ids = {
                row[0] for row in db.execute(
                    f"SELECT DISTINCT workflow_id FROM visual_workflow_jobs WHERE job_id IN ({placeholders})",
                    sorted(target_jobs),
                ).fetchall()
            }
            for workflow_id in workflow_ids:
                other = db.execute(
                    """SELECT j.id FROM visual_workflow_jobs w JOIN jobs j ON j.id=w.job_id
                       WHERE w.workflow_id=? AND (
                           j.status IN ('failed','blocked')
                           OR (
                               j.status='cancelled'
                               AND COALESCE(j.cancel_reason,'') !=
                                   'superseded by verified per-candidate workflow migration'
                           )
                       )""",
                    (workflow_id,),
                ).fetchall()
                unexpected = {row[0] for row in other} - target_jobs
                if unexpected:
                    raise SafetyError(f"visual workflow {workflow_id} has unrelated terminal work")

            restoration_evidence = {
                "machine_id": machine_id,
                "observed_free_bytes": observed_free_bytes,
                "required_free_bytes": required_free_bytes,
                "observed_at": observed_at,
                "observation": observation,
                "observation_sha256": content_hash({
                    "machine_id": machine_id,
                    "observed_free_bytes": observed_free_bytes,
                    "required_free_bytes": required_free_bytes,
                    "observed_at": observed_at,
                    "observation": observation,
                }),
            }
            for row in sorted(rows, key=lambda value: value["id"]):
                if row["state"] == "escalated":
                    db.execute(
                        """UPDATE recovery_incidents SET state='classified',blocker_code=NULL,
                           blocker_detail=NULL,updated_at=?,closed_at=NULL WHERE id=?""",
                        (now, row["id"]),
                    )
                    self.store._event(
                        db, "recovery_incident", row["id"],
                        "recovery.disk_capacity_reentry_authorized", actor, {
                            "previous_state": "escalated",
                            "previous_blocker_code": row["blocker_code"],
                            "prior_attempts_preserved": int(row["attempts_started"]),
                            "machine_id": machine_id,
                        },
                    )
                attempt_id = self._start_attempt_db(
                    db, row["id"], "local_resource_restored_retry",
                    actor=actor, consumes_budget=False,
                )
                self._record_action_db(db, attempt_id, "evidence_preserved", "succeeded", {
                    "failed_run_id": db.execute(
                        "SELECT id FROM runs WHERE job_id=? ORDER BY attempt DESC LIMIT 1",
                        (row["job_id"],),
                    ).fetchone()[0],
                    "failure_code": row["failure_code"],
                    "input_sha256": row["input_sha256"],
                    "resource_restoration": restoration_evidence,
                })
                db.execute(
                """UPDATE jobs SET status='queued',config_snapshot_id=?,requested_machine_id=?,
                       runtime_settings_id=?,available_at=NULL,updated_at=?,operator_restart_count=operator_restart_count+1
                       WHERE id=?""",
                    (active["id"], machine_id, self.store.active_runtime_settings_id(db), now, row["job_id"]),
                )
                self._record_action_db(db, attempt_id, "job_retry", "succeeded", {
                    "job_id": row["job_id"], "input_sha256": row["input_sha256"],
                    "mode": "local_resource_restored", "resulting_status": "queued",
                })
                db.execute("UPDATE recovery_attempts SET state='verifying' WHERE id=?", (attempt_id,))
                db.execute(
                    "UPDATE recovery_incidents SET state='verifying',updated_at=? WHERE id=?",
                    (now, row["id"]),
                )
                evidence = {
                    "incident_id": row["id"], "attempt_id": attempt_id,
                    "failed_run_id": row["failed_run_id"], "input_sha256": row["input_sha256"],
                    **restoration_evidence,
                }
                self.store._event(db, "job", row["job_id"], "job.requeued_after_local_resource_restoration", actor, evidence)
                self.store._event(db, "recovery_incident", row["id"], "recovery.local_resource_restored", actor, evidence)
                attempts.append({"incident_id": row["id"], "job_id": row["job_id"], "attempt_id": attempt_id})

            for workflow_id in workflow_ids:
                db.execute(
                    "UPDATE visual_workflows SET status='active',config_snapshot_id=?,updated_at=? WHERE id=?",
                    (active["id"], now, workflow_id),
                )
                self.store._event(db, "visual_workflow", workflow_id, "visual_workflow.reopened_after_local_resource_restoration", actor, restoration_evidence)

            response_rows = db.execute(
                f"""SELECT o.trigger_message_id,o.job_id,o.status
                    FROM operational_responses o
                    JOIN recovery_incidents i ON i.operational_thread_id=o.thread_id
                    WHERE i.id IN ({placeholders}) AND o.status IN ('pending','queued')""",
                incident_ids,
            ).fetchall()
            suppression = canonical_json({
                "applied": True,
                "summary": "Superseded by one verified, operator-authorized local resource restoration batch.",
                "incident_count": len(incident_ids),
                "pipeline_state": "paused",
            })
            for response in response_rows:
                if response["job_id"] is not None:
                    db.execute(
                        """UPDATE jobs SET status='cancelled',cancel_reason=?,updated_at=?
                           WHERE id=? AND status='queued'""",
                        ("superseded by verified grouped local-resource restoration", now, response["job_id"]),
                    )
                db.execute(
                    """UPDATE operational_responses SET status='blocked',disposition='automatic_recovery',
                       action='allow_automatic_recovery',action_result_json=?,finished_at=?
                       WHERE trigger_message_id=?""",
                    (suppression, now, response["trigger_message_id"]),
                )
                suppressed_response_ids.append(response["trigger_message_id"])

            group_evidence = {
                **restoration_evidence,
                "incident_ids": incident_ids,
                "job_ids": sorted(target_jobs),
                "suppressed_operational_response_ids": sorted(suppressed_response_ids),
                "pipeline_state": "paused",
            }
            self.store._event(db, "pipeline", "pipeline", "pipeline.local_resource_batch_requeued", actor, group_evidence)

        return {
            "incident_count": len(incident_ids),
            "requeued": attempts,
            "suppressed_operational_response_ids": sorted(suppressed_response_ids),
            "observed_free_bytes": observed_free_bytes,
            "required_free_bytes": required_free_bytes,
            "pipeline_state": "paused",
        }

    def _start_attempt_db(
        self, db: sqlite3.Connection, incident_id: str, strategy: str, *, actor: str, consumes_budget: bool,
    ) -> str:
        incident = db.execute("SELECT * FROM recovery_incidents WHERE id=?", (incident_id,)).fetchone()
        if incident is None:
            raise NotFoundError(incident_id)
        if incident["state"] in TERMINAL_STATES or incident["state"] not in {"classified", "monitoring"}:
            raise TransitionError(f"incident {incident_id} cannot start an attempt from {incident['state']}")
        ordinal = int(incident["attempts_started"]) + 1
        if consumes_budget and not incident["repair_allowed"]:
            raise SafetyError("incident does not permit autonomous repair")
        if consumes_budget and ordinal > int(incident["repair_budget"]):
            raise SafetyError("incident autonomous repair budget is exhausted")
        attempt_id = f"rat-{uuid.uuid4()}"
        now = utc_now()
        db.execute(
            "INSERT INTO recovery_attempts(id,incident_id,ordinal,state,strategy,started_at) VALUES(?,?,?,'planned',?,?)",
            (attempt_id, incident_id, ordinal, strategy, now),
        )
        db.execute(
            "UPDATE recovery_incidents SET state=?,attempts_started=?,updated_at=? WHERE id=?",
            ("repairing" if consumes_budget else "monitoring", ordinal, now, incident_id),
        )
        self.store._event(db, "recovery_incident", incident_id, "recovery.attempt_started", actor, {
            "attempt_id": attempt_id, "ordinal": ordinal, "strategy": strategy,
            "consumes_budget": consumes_budget,
            "repair_attempt_limit": incident["repair_budget"],
        })
        return attempt_id

    def record_action(
        self, attempt_id: str, kind: str, status: str, evidence: dict[str, Any], *, actor: str,
    ) -> dict[str, Any]:
        with self.store.transaction() as db:
            action_id = self._record_action_db(db, attempt_id, kind, status, evidence)
            incident_id = db.execute(
                "SELECT incident_id FROM recovery_attempts WHERE id=?", (attempt_id,),
            ).fetchone()[0]
            self.store._event(db, "recovery_incident", incident_id, f"recovery.action_{status}", actor, {
                "attempt_id": attempt_id, "action_id": action_id, "kind": kind,
                "evidence_sha256": content_hash({"kind": kind, "status": status, "evidence": evidence}),
            })
        return {"id": action_id, "kind": kind, "status": status, "evidence": evidence}

    def _record_action_db(
        self, db: sqlite3.Connection, attempt_id: str, kind: str, status: str, evidence: dict[str, Any],
    ) -> str:
        self._validate_action(kind, status, evidence)
        row = db.execute("SELECT 1 FROM recovery_attempts WHERE id=?", (attempt_id,)).fetchone()
        if row is None:
            raise NotFoundError(attempt_id)
        sequence = int(db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM recovery_actions WHERE attempt_id=?", (attempt_id,),
        ).fetchone()[0])
        body = {"attempt_id": attempt_id, "sequence": sequence, "kind": kind, "status": status, "evidence": evidence}
        digest = content_hash(body)
        action_id = f"rac-{digest[:20]}"
        db.execute(
            """INSERT INTO recovery_actions
               (id,attempt_id,sequence,kind,status,evidence_json,evidence_sha256,recorded_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (action_id, attempt_id, sequence, kind, status, canonical_json(evidence), digest, utc_now()),
        )
        return action_id

    def fail_attempt(self, attempt_id: str, *, code: str, summary: str, actor: str) -> dict[str, Any]:
        if not code or not summary:
            raise ValueError("failed recovery attempt requires a code and summary")
        now = utc_now()
        projection: dict[str, Any] | None = None
        with self.store.transaction() as db:
            attempt = db.execute("SELECT * FROM recovery_attempts WHERE id=?", (attempt_id,)).fetchone()
            if attempt is None:
                raise NotFoundError(attempt_id)
            incident = db.execute("SELECT * FROM recovery_incidents WHERE id=?", (attempt["incident_id"],)).fetchone()
            db.execute(
                "UPDATE recovery_attempts SET state='failed',failure_code=?,summary=?,finished_at=? WHERE id=?",
                (code, summary, now, attempt_id),
            )
            exhausted = int(incident["attempts_started"]) >= int(incident["repair_budget"])
            next_state = "escalated" if exhausted else "classified"
            blocker = "repair_budget_exhausted" if exhausted else None
            db.execute(
                """UPDATE recovery_incidents SET state=?,blocker_code=?,blocker_detail=?,updated_at=?,closed_at=?
                   WHERE id=?""",
                (next_state, blocker, summary if blocker else None, now, now if exhausted else None, incident["id"]),
            )
            self.store._event(db, "recovery_incident", incident["id"], "recovery.attempt_failed", actor, {
                "attempt_id": attempt_id, "failure_code": code, "budget_exhausted": exhausted,
            })
            actions = db.execute(
                "SELECT kind,status,evidence_json FROM recovery_actions WHERE attempt_id=? ORDER BY sequence",
                (attempt_id,),
            ).fetchall()
            projection = {
                "thread_id": incident["operational_thread_id"],
                "incident_id": incident["id"],
                "job_id": incident["job_id"],
                "attempt_id": attempt_id,
                "ordinal": attempt["ordinal"],
                "failure_code": code,
                "summary": summary,
                "next_state": next_state,
                "attempts_started": incident["attempts_started"],
                "repair_budget": incident["repair_budget"],
                "actions": [(row["kind"], row["status"], json.loads(row["evidence_json"])) for row in actions],
            }
        if projection and projection["next_state"] == "escalated":
            if projection["thread_id"]:
                self._project_recovery_attempt_failure(projection)
            else:
                self._project_exhausted_recovery(projection)
        return self.get(attempt["incident_id"])

    def _project_exhausted_recovery(self, failure: dict[str, Any]) -> None:
        """Open the operational thread only once autonomous recovery is spent."""
        try:
            from .lab import LabStore

            with self.store._connect() as db:
                job_type = db.execute(
                    "SELECT job_type FROM jobs WHERE id=?", (failure["job_id"],),
                ).fetchone()[0]
            task_name = plain_job_name(job_type)
            body = "\n".join([
                f"The Lab tried to repair the {task_name} {failure['attempts_started']} "
                f"time{'s' if int(failure['attempts_started']) != 1 else ''}, but it still did not work.",
                "Work is stopped here while Sol chooses another approach.",
                "",
                "Technical details:",
                f"Job: {failure['job_id']}",
                f"Recovery incident: {failure['incident_id']}",
                f"Last failure: {failure['failure_code']}",
                f"Detail: {failure['summary']}",
                f"Attempts used: {failure['attempts_started']} of {failure['repair_budget']}",
            ])
            thread_id = LabStore(self.store).system_notice(
                f"Automatic repair could not fix · {task_name}", body,
                sender="mission_hub", actor="mission-hub:recovery",
            )
            with self.store.transaction() as db:
                db.execute(
                    "UPDATE recovery_incidents SET operational_thread_id=?,updated_at=? WHERE id=? AND operational_thread_id IS NULL",
                    (thread_id, utc_now(), failure["incident_id"]),
                )
                self.store._event(
                    db, "recovery_incident", failure["incident_id"],
                    "recovery.thread_linked", "mission-hub:recovery", {"thread_id": thread_id},
                )
        except Exception:
            return

    def _project_recovery_attempt_failure(self, failure: dict[str, Any]) -> None:
        """Project an exhausted failed repair without treating prose as evidence."""
        passed_tests = [
            evidence.get("scope", "test")
            for kind, status, evidence in failure["actions"]
            if kind == "tests" and status == "succeeded"
        ]
        deployed = any(kind == "deployment" and status == "succeeded" for kind, status, _ in failure["actions"])
        remaining = max(0, int(failure["repair_budget"]) - int(failure["attempts_started"]))
        body = "\n".join([
            "The latest automatic repair did not work.",
            (
                f"Sol can try {remaining} more time{'s' if remaining != 1 else ''}."
                if remaining else "There are no automatic attempts left, so Sol must choose another approach."
            ),
            "",
            "Technical details:",
            f"Incident: {failure['incident_id']}",
            f"Repair attempt: {failure['attempt_id']} (attempt {failure['ordinal']})",
            f"Problem: {failure['summary']}",
            f"Completed before failure: tests={', '.join(passed_tests) if passed_tests else 'none'}.",
            f"Deployment: {'completed' if deployed else 'not completed'}; exact job retry: not started.",
            f"Current state: {failure['next_state']}; automatic repair attempts remaining: {remaining}.",
        ])
        try:
            from .lab import LabStore
            LabStore(self.store).add_thread_message(
                failure["thread_id"], body, sender="mission_hub", actor="mission-hub:on-call",
            )
        except Exception:
            return

    def mark_retrying(self, attempt_id: str, *, actor: str) -> None:
        with self.store.transaction() as db:
            attempt = db.execute("SELECT * FROM recovery_attempts WHERE id=?", (attempt_id,)).fetchone()
            if attempt is None:
                raise NotFoundError(attempt_id)
            self._require_action_kinds(db, attempt_id, self._repair_requirements(attempt["incident_id"], db, before_retry=True))
            now = utc_now()
            db.execute("UPDATE recovery_attempts SET state='verifying' WHERE id=?", (attempt_id,))
            db.execute("UPDATE recovery_incidents SET state='verifying',updated_at=? WHERE id=?", (now, attempt["incident_id"]))
            self.store._event(db, "recovery_incident", attempt["incident_id"], "recovery.retry_verification_started", actor, {"attempt_id": attempt_id})

    def require_ready_for_retry(self, attempt_id: str) -> dict[str, Any]:
        """Prove repair/deployment evidence before a terminal job may move."""
        with self.store._connect() as db:
            attempt = db.execute("SELECT * FROM recovery_attempts WHERE id=?", (attempt_id,)).fetchone()
            if attempt is None:
                raise NotFoundError(attempt_id)
            if attempt["state"] not in {"planned", "applying", "validating", "deploying"}:
                raise TransitionError(f"repair attempt {attempt_id} is {attempt['state']}")
            self._require_action_kinds(
                db, attempt_id, self._repair_requirements(attempt["incident_id"], db, before_retry=True),
            )
            category = db.execute(
                "SELECT category FROM recovery_incidents WHERE id=?", (attempt["incident_id"],),
            ).fetchone()[0]
            if category != "transient":
                self._require_test_scopes(db, attempt_id)
            return dict(attempt)

    def reconcile(self, *, actor: str) -> int:
        """Close only incidents whose authoritative job and artifact state prove health."""
        changed = 0
        with self.store._connect() as db:
            ids = [row[0] for row in db.execute(
                "SELECT id FROM recovery_incidents WHERE state IN ('monitoring','retrying','verifying') ORDER BY created_at",
            ).fetchall()]
        for incident_id in ids:
            if self._reconcile_one(incident_id, actor=actor):
                changed += 1
        # A terminal decision job cannot be retried after its activation has
        # failed.  Research resumes through a later activation instead.  Scan
        # only successful decisions on the current active deployment so that a
        # proven successor closes stale transient incidents before on-call can
        # start a redundant repair for them.
        with self.store._connect() as db:
            successor_ids = [row[0] for row in db.execute(
                """SELECT DISTINCT successor_job.id
                   FROM jobs successor_job
                   JOIN research_activations successor_activation
                     ON successor_activation.decision_job_id=successor_job.id
                   JOIN runs successor_run
                     ON successor_run.job_id=successor_job.id
                    AND successor_run.status='succeeded'
                   JOIN deployments successor_deployment
                     ON successor_deployment.id=successor_run.deployment_id
                   JOIN config_snapshots active_config
                     ON active_config.id=successor_job.config_snapshot_id
                    AND active_config.state='active'
                   WHERE successor_job.job_type='research.decide'
                     AND successor_job.status='succeeded'
                     AND successor_deployment.config_snapshot_id=active_config.id
                     AND EXISTS (
                       SELECT 1
                       FROM recovery_incidents incident
                       JOIN jobs failed_job
                         ON failed_job.id=incident.job_id
                        AND failed_job.job_type='research.decide'
                       JOIN research_activations failed_activation
                         ON failed_activation.decision_job_id=failed_job.id
                       WHERE failed_activation.lab_id=successor_activation.lab_id
                         AND failed_activation.sequence<successor_activation.sequence
                         AND incident.state IN (
                           'classified','monitoring','blocked','escalated'
                         )
                     )
                   ORDER BY successor_activation.sequence DESC"""
            ).fetchall()]
        for successor_id in successor_ids:
            changed += self.reconcile_research_decision_successor(
                successor_id, actor=actor,
            )
        return changed

    def reconcile_research_decision_successor(
        self, successor_job_id: str, *, actor: str,
    ) -> int:
        """Resolve superseded research-envelope failures from one proven successor.

        An oversized decision job cannot be retried byte-for-byte: its immutable
        input would construct the same invalid envelope.  This deliberately
        narrow exception accepts a later decision from the same research lab
        only when it ran successfully on a newer, clean, currently active
        deployment.  The failed job and run remain immutable evidence.
        """
        now = utc_now()
        resolved = 0
        with self.store.transaction() as db:
            successor = db.execute(
                """SELECT j.id AS job_id,j.status AS job_status,j.input_json,j.input_sha256,
                          j.config_snapshot_id,r.id AS run_id,r.deployment_id,r.output_sha256,
                          r.started_at AS run_started_at,r.finished_at AS run_finished_at,
                          a.id AS activation_id,a.sequence,a.lab_id,l.campaign_id
                   FROM jobs j
                   JOIN research_activations a ON a.decision_job_id=j.id
                   JOIN research_labs l ON l.id=a.lab_id
                   JOIN runs r ON r.job_id=j.id AND r.status='succeeded'
                   WHERE j.id=? AND j.job_type='research.decide' AND j.status='succeeded'
                   ORDER BY r.attempt DESC LIMIT 1""",
                (successor_job_id,),
            ).fetchone()
            if successor is None or not successor["output_sha256"]:
                return 0
            successor_input = json.loads(successor["input_json"])
            if content_hash(successor_input) != successor["input_sha256"]:
                raise SafetyError("research decision successor input hash is inconsistent")
            active_config = db.execute(
                "SELECT id FROM config_snapshots WHERE state='active'",
            ).fetchone()
            deployment = db.execute(
                "SELECT * FROM deployments WHERE id=?",
                (successor["deployment_id"],),
            ).fetchone()
            if (
                active_config is None
                or successor["config_snapshot_id"] != active_config["id"]
                or deployment is None
                or deployment["config_snapshot_id"] != active_config["id"]
            ):
                raise SafetyError("research decision successor did not use the active release configuration")
            replacement_during_run = db.execute(
                """SELECT 1 FROM deployments
                   WHERE machine_id=? AND activated_at IS NOT NULL
                     AND activated_at>? AND activated_at<=?
                   LIMIT 1""",
                (
                    deployment["machine_id"], deployment["activated_at"],
                    successor["run_finished_at"],
                ),
            ).fetchone()
            if (
                deployment["activated_at"] is None
                or deployment["activated_at"] > successor["run_started_at"]
                or replacement_during_run is not None
            ):
                raise SafetyError(
                    "research decision successor did not run entirely on its active deployment"
                )
            manifest = json.loads(deployment["manifest_json"])
            if manifest.get("source", {}).get("git_clean") is not True:
                raise SafetyError("research decision successor did not use a clean active deployment")

            compaction = successor_input.get("context_compaction")
            compaction_evidence = None
            if compaction is not None:
                if (
                    not isinstance(compaction, dict)
                    or int(compaction.get("compacted_input_bytes", 0))
                    > int(compaction.get("input_budget_bytes", -1))
                    or int(compaction.get("compaction_attempt", 0)) < 1
                    or int(compaction.get("compaction_attempt", 0))
                    > int(compaction.get("max_compaction_attempts", 0))
                ):
                    raise SafetyError("research decision successor has invalid compaction evidence")
                full_context = compaction.get("full_context", {})
                if not isinstance(full_context, dict):
                    raise SafetyError("research decision successor has invalid full-context evidence")
                source = Path(str(full_context.get("uri", ""))).resolve()
                allowed_root = (
                    Path(self.bundle.base["hub"]["state_root"]).resolve()
                    / "research-decision-contexts"
                )
                if not source.is_file() or (source != allowed_root and allowed_root not in source.parents):
                    raise SafetyError("research decision successor full context is unavailable")
                data = source.read_bytes()
                if (
                    len(data) != int(full_context.get("byte_size", -1))
                    or hashlib.sha256(data).hexdigest() != full_context.get("sha256")
                ):
                    raise SafetyError("research decision successor full context identity changed")
                compaction_evidence = {
                    "attempt": compaction["compaction_attempt"],
                    "max_attempts": compaction["max_compaction_attempts"],
                    "original_input_bytes": compaction["original_input_bytes"],
                    "compacted_input_bytes": compaction["compacted_input_bytes"],
                    "input_budget_bytes": compaction["input_budget_bytes"],
                    "full_context_sha256": full_context["sha256"],
                }

            artifacts = db.execute(
                "SELECT id,kind,sha256,byte_size FROM artifacts WHERE producing_run_id=? ORDER BY kind,id",
                (successor["run_id"],),
            ).fetchall()
            incidents = db.execute(
                """SELECT i.*,fr.deployment_id AS failed_deployment_id,
                          fr.status AS failed_run_status,fr.failure_json,
                          fj.input_sha256 AS failed_input_sha256,
                          fa.id AS failed_activation_id,fa.sequence AS failed_sequence
                   FROM recovery_incidents i
                   JOIN jobs fj ON fj.id=i.job_id AND fj.job_type='research.decide'
                   JOIN runs fr ON fr.id=i.failed_run_id
                   JOIN research_activations fa ON fa.decision_job_id=fj.id
                   WHERE i.campaign_id=?
                     AND i.state IN ('classified','monitoring','blocked','escalated')
                     AND fa.lab_id=? AND fa.sequence<?
                   ORDER BY fa.sequence,i.created_at""",
                (successor["campaign_id"], successor["lab_id"], successor["sequence"]),
            ).fetchall()
            for incident in incidents:
                failure = json.loads(incident["failure_json"] or "{}")
                envelope_failure = (
                    incident["failed_run_status"] == "failed"
                    and incident["failure_code"] == "job_spec_invalid"
                    and "job envelope exceeds configured maximum size"
                    in str(failure.get("message", ""))
                )
                transient_failure = (
                    incident["state"] in {
                        "classified", "monitoring", "escalated",
                    }
                    and incident["failed_run_status"] in {"failed", "expired"}
                    and incident["failure_class"] in {
                        "operational_transient", "capability_transient", "rate_limited",
                    }
                    and incident["failure_code"]
                    in RESEARCH_SUCCESSOR_TRANSIENT_CODES
                )
                if not envelope_failure and not transient_failure:
                    continue
                if (
                    envelope_failure
                    and incident["failed_deployment_id"] == successor["deployment_id"]
                ):
                    continue
                live_attempt = db.execute(
                    """SELECT 1 FROM recovery_attempts WHERE incident_id=?
                       AND state NOT IN ('failed','succeeded') LIMIT 1""",
                    (incident["id"],),
                ).fetchone()
                if live_attempt is not None:
                    continue

                ordinal = int(incident["attempts_started"]) + 1
                attempt_id = f"rat-{uuid.uuid4()}"
                successor_mode = (
                    "bounded_research_decision_successor"
                    if envelope_failure
                    else "healthy_research_decision_successor"
                )
                verification = {
                    "mode": successor_mode,
                    "failed_job_id": incident["job_id"],
                    "failed_run_id": incident["failed_run_id"],
                    "failed_activation_id": incident["failed_activation_id"],
                    "successor_job_id": successor["job_id"],
                    "successful_run_id": successor["run_id"],
                    "successor_activation_id": successor["activation_id"],
                    "output_sha256": successor["output_sha256"],
                    "artifact_ids": [row["id"] for row in artifacts],
                    "deployment_id": successor["deployment_id"],
                    "context_compaction": compaction_evidence,
                }
                db.execute(
                    """INSERT INTO recovery_attempts
                       (id,incident_id,ordinal,state,strategy,summary,started_at,finished_at)
                       VALUES(?,?,?,'succeeded',?,?,?,?)""",
                    (
                        attempt_id, incident["id"], ordinal, successor_mode,
                        (
                            "A later bounded decision succeeded on the clean active replacement release."
                            if envelope_failure
                            else "A later decision proved the transient research path healthy on the clean active release."
                        ),
                        now, now,
                    ),
                )
                self._record_action_db(db, attempt_id, "evidence_preserved", "succeeded", {
                    "failed_run_id": incident["failed_run_id"],
                    "failure_code": incident["failure_code"],
                    "input_sha256": incident["failed_input_sha256"],
                })
                self._record_action_db(db, attempt_id, "job_retry", "succeeded", {
                    "job_id": successor["job_id"],
                    "input_sha256": successor["input_sha256"],
                    "mode": successor_mode,
                    "superseded_job_id": incident["job_id"],
                    "successor_activation_id": successor["activation_id"],
                    "context_compaction": compaction_evidence,
                })
                self._record_action_db(db, attempt_id, "artifact_validation", "succeeded", {
                    "run_id": successor["run_id"],
                    "output_sha256": successor["output_sha256"],
                    "artifact_ids": [row["id"] for row in artifacts],
                    "required_artifact_types": self.bundle.jobs["research.decide"]["required_artifact_types"],
                })
                self._record_action_db(db, attempt_id, "health_check", "succeeded", {
                    "passed": True,
                    "job_id": successor["job_id"],
                    "run_id": successor["run_id"],
                    "job_status": successor["job_status"],
                    "output_sha256": successor["output_sha256"],
                })
                db.execute(
                    """UPDATE recovery_incidents
                       SET state='recovered',attempts_started=?,verification_json=?,
                           blocker_code=NULL,blocker_detail=NULL,updated_at=?,closed_at=?
                       WHERE id=?""",
                    (ordinal, canonical_json(verification), now, now, incident["id"]),
                )
                blocks = db.execute(
                    "SELECT id,campaign_id FROM campaign_blocks WHERE incident_id=? AND state='active'",
                    (incident["id"],),
                ).fetchall()
                for block in blocks:
                    resolution = {
                        "incident_id": incident["id"],
                        "successful_run_id": successor["run_id"],
                        "successor_job_id": successor["job_id"],
                        "verification_sha256": content_hash(verification),
                    }
                    db.execute(
                        "UPDATE campaign_blocks SET state='resolved',resolved_at=?,resolution_json=? WHERE id=?",
                        (now, canonical_json(resolution), block["id"]),
                    )
                    self.store._event(
                        db, "campaign", block["campaign_id"], "campaign.block_resolved", actor,
                        {"block_id": block["id"], **resolution},
                    )
                self.store._event(
                    db, "recovery_incident", incident["id"],
                    "recovery.research_decision_successor_verified", actor, verification,
                )
                resolved += 1
        return resolved

    def _reconcile_one(self, incident_id: str, *, actor: str) -> bool:
        now = utc_now()
        closure: dict[str, Any] | None = None
        with self.store.transaction() as db:
            incident = db.execute("SELECT * FROM recovery_incidents WHERE id=?", (incident_id,)).fetchone()
            job = db.execute("SELECT * FROM jobs WHERE id=?", (incident["job_id"],)).fetchone()
            if job["status"] == "cancelled":
                attempt = db.execute(
                    "SELECT * FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal DESC LIMIT 1",
                    (incident_id,),
                ).fetchone()
                detail = job["cancel_reason"] or "job was explicitly cancelled before recovery verification"
                if attempt is not None and attempt["state"] not in {"failed", "succeeded"}:
                    self._record_action_db(db, attempt["id"], "health_check", "failed", {
                        "run_id": incident["failed_run_id"], "passed": False,
                        "job_id": job["id"], "job_status": "cancelled",
                    })
                    db.execute(
                        "UPDATE recovery_attempts SET state='failed',failure_code='operator_cancelled',summary=?,finished_at=? WHERE id=?",
                        (detail, now, attempt["id"]),
                    )
                db.execute(
                    """UPDATE recovery_incidents SET state='blocked',blocker_code='operator_cancelled',
                       blocker_detail=?,updated_at=?,closed_at=? WHERE id=?""",
                    (detail, now, now, incident_id),
                )
                self.store._event(db, "recovery_incident", incident_id, "recovery.blocked", actor, {
                    "blocker_code": "operator_cancelled", "detail": detail, "job_id": job["id"],
                })
                return True
            if job["status"] != "succeeded":
                return False
            run = db.execute(
                "SELECT * FROM runs WHERE job_id=? AND status='succeeded' ORDER BY attempt DESC LIMIT 1", (job["id"],),
            ).fetchone()
            if run is None or run["id"] == incident["failed_run_id"] or not run["output_sha256"]:
                return False
            attempt = db.execute(
                "SELECT * FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal DESC LIMIT 1", (incident_id,),
            ).fetchone()
            if attempt is None or attempt["state"] not in {"verifying", "retrying"}:
                return False
            definition = self.bundle.jobs[job["job_type"]]
            artifacts = db.execute(
                "SELECT id,kind,sha256,byte_size FROM artifacts WHERE producing_run_id=? ORDER BY kind,id", (run["id"],),
            ).fetchall()
            produced = [row["kind"] for row in artifacts]
            valid = all(produced.count(kind) == 1 for kind in definition["required_artifact_types"])
            if not valid:
                return False
            if not self._has_action(db, attempt["id"], "artifact_validation"):
                self._record_action_db(db, attempt["id"], "artifact_validation", "succeeded", {
                    "run_id": run["id"], "output_sha256": run["output_sha256"],
                    "artifact_ids": [row["id"] for row in artifacts],
                    "required_artifact_types": definition["required_artifact_types"],
                })
            if not self._has_action(db, attempt["id"], "health_check"):
                self._record_action_db(db, attempt["id"], "health_check", "succeeded", {
                    "passed": True, "job_id": job["id"], "run_id": run["id"],
                    "job_status": job["status"], "output_sha256": run["output_sha256"],
                })
            required = self._repair_requirements(incident_id, db, before_retry=False)
            self._require_action_kinds(db, attempt["id"], required)
            verification = {
                "job_id": job["id"], "successful_run_id": run["id"],
                "output_sha256": run["output_sha256"], "artifact_ids": [row["id"] for row in artifacts],
                "required_action_kinds": sorted(required),
            }
            db.execute(
                "UPDATE recovery_attempts SET state='succeeded',summary=?,finished_at=? WHERE id=?",
                ("authoritative retry and output verification succeeded", now, attempt["id"]),
            )
            db.execute(
                """UPDATE recovery_incidents SET state='recovered',verification_json=?,blocker_code=NULL,
                   blocker_detail=NULL,updated_at=?,closed_at=? WHERE id=?""",
                (canonical_json(verification), now, now, incident_id),
            )
            blocks = db.execute(
                "SELECT id,campaign_id FROM campaign_blocks WHERE incident_id=? AND state='active'", (incident_id,),
            ).fetchall()
            for block in blocks:
                resolution = {"incident_id": incident_id, "successful_run_id": run["id"], "verification_sha256": content_hash(verification)}
                db.execute(
                    "UPDATE campaign_blocks SET state='resolved',resolved_at=?,resolution_json=? WHERE id=?",
                    (now, canonical_json(resolution), block["id"]),
                )
                self.store._event(db, "campaign", block["campaign_id"], "campaign.block_resolved", actor, {
                    "block_id": block["id"], **resolution,
                })
            self.store._event(db, "recovery_incident", incident_id, "recovery.recovered", actor, verification)
            actions = db.execute(
                "SELECT kind,evidence_json FROM recovery_actions WHERE attempt_id=? AND status='succeeded' ORDER BY sequence",
                (attempt["id"],),
            ).fetchall()
            closure = {
                "thread_id": incident["operational_thread_id"],
                "job_type": job["job_type"],
                "failure_code": incident["failure_code"],
                "attempt": attempt["ordinal"],
                "run_id": run["id"],
                "artifact_ids": [row["id"] for row in artifacts],
                "actions": [(row["kind"], json.loads(row["evidence_json"])) for row in actions],
            }
        if closure and closure["thread_id"]:
            self._project_recovery_closure(closure)
        return True

    def _project_recovery_closure(self, closure: dict[str, Any]) -> None:
        """Project authoritative records into the human thread after commit.

        Thread delivery is intentionally best effort: durable recovery state and
        its hashed action rows remain authoritative if presentation is unavailable.
        """
        deployment = next((value for kind, value in closure["actions"] if kind == "deployment"), None)
        mutation = next(
            (value for kind, value in closure["actions"] if kind in {"source_patch", "configuration_change"}),
            None,
        )
        tests = [value for kind, value in closure["actions"] if kind == "tests"]
        changed = mutation.get("changed_files", []) if mutation else []
        mutation_text = ", ".join(changed) if changed else "validated configuration rollback"
        test_text = ", ".join(f"{item['scope']}=passed" for item in tests) or "not required (transient retry)"
        deployment_text = (
            f"{deployment['before_deployment_id']} -> {deployment['after_deployment_id']}"
            if deployment else "unchanged (transient retry)"
        )
        body = "\n".join([
            "The problem is fixed, and the retried work finished successfully.",
            "The campaign can continue. You do not need to do anything.",
            "",
            "Technical details:",
            f"Failure: {closure['job_type']} / {closure['failure_code']}",
            f"Repair attempt: {closure['attempt']}; change: {mutation_text}",
            f"Tests: {test_text}",
            f"Deployment: {deployment_text}",
            f"Retry: succeeded as run {closure['run_id']}",
            f"Saved results checked: {', '.join(closure['artifact_ids']) or 'none required'}",
            "Final state: recovered; associated campaign block resolved.",
        ])
        try:
            from .lab import LabStore
            LabStore(self.store).add_thread_message(
                closure["thread_id"], body, sender="mission_hub", actor="mission-hub:on-call",
            )
        except Exception:
            return

    def block(self, incident_id: str, *, code: str, detail: str, actor: str) -> None:
        if not code or not detail:
            raise ValueError("recovery blocker requires a code and detail")
        now = utc_now()
        with self.store.transaction() as db:
            incident = db.execute("SELECT state FROM recovery_incidents WHERE id=?", (incident_id,)).fetchone()
            if incident is None:
                raise NotFoundError(incident_id)
            if incident[0] in TERMINAL_STATES:
                raise TransitionError(f"incident {incident_id} is already {incident[0]}")
            db.execute(
                "UPDATE recovery_incidents SET state='blocked',blocker_code=?,blocker_detail=?,updated_at=?,closed_at=? WHERE id=?",
                (code, detail, now, now, incident_id),
            )
            self.store._event(db, "recovery_incident", incident_id, "recovery.blocked", actor, {"blocker_code": code, "detail": detail})

    @staticmethod
    def _incident_row(row: sqlite3.Row) -> dict[str, Any]:
        value = dict(row)
        value["repair_allowed"] = bool(value["repair_allowed"])
        value["verification"] = json.loads(value.pop("verification_json")) if value.get("verification_json") else None
        return value

    @staticmethod
    def _action_row(row: sqlite3.Row) -> dict[str, Any]:
        value = dict(row)
        value["evidence"] = json.loads(value.pop("evidence_json"))
        return value

    def _repair_requirements(self, incident_id: str, db: sqlite3.Connection, *, before_retry: bool) -> set[str]:
        category = db.execute("SELECT category FROM recovery_incidents WHERE id=?", (incident_id,)).fetchone()[0]
        latest = db.execute(
            "SELECT strategy FROM recovery_attempts WHERE incident_id=? ORDER BY ordinal DESC LIMIT 1",
            (incident_id,),
        ).fetchone()
        active_replacement = latest is not None and latest[0] == "principal_authorized_active_deployment_retry"
        if active_replacement:
            required = {"evidence_preserved", "tests", "deployment"}
            if not before_retry:
                required |= {"job_retry", "artifact_validation", "health_check"}
            return required
        configured_retry = latest is not None and latest[0] in {
            "deterministic_retry", "local_resource_restored_retry",
        }
        if category == "transient" or configured_retry:
            return {"evidence_preserved", "job_retry"} if before_retry else {"evidence_preserved", "job_retry", "artifact_validation", "health_check"}
        mutation = "configuration_change" if category == "configuration" else "source_patch"
        required = {"evidence_preserved", mutation, "tests", "deployment"}
        if not before_retry:
            required |= {"job_retry", "artifact_validation", "health_check"}
        return required

    @staticmethod
    def _has_action(db: sqlite3.Connection, attempt_id: str, kind: str) -> bool:
        return db.execute(
            "SELECT 1 FROM recovery_actions WHERE attempt_id=? AND kind=? AND status='succeeded'", (attempt_id, kind),
        ).fetchone() is not None

    @staticmethod
    def _require_action_kinds(db: sqlite3.Connection, attempt_id: str, required: set[str]) -> None:
        present = {row[0] for row in db.execute(
            "SELECT kind FROM recovery_actions WHERE attempt_id=? AND status='succeeded'", (attempt_id,),
        ).fetchall()}
        missing = sorted(required - present)
        if missing:
            raise SafetyError("recovery verification is missing successful action evidence: " + ", ".join(missing))

    @staticmethod
    def _require_test_scopes(db: sqlite3.Connection, attempt_id: str) -> None:
        scopes = {
            json.loads(row[0]).get("scope")
            for row in db.execute(
                "SELECT evidence_json FROM recovery_actions WHERE attempt_id=? AND kind='tests' AND status='succeeded'",
                (attempt_id,),
            ).fetchall()
        }
        missing = {"targeted", "regression"} - scopes
        if missing:
            raise SafetyError("recovery verification is missing test scopes: " + ", ".join(sorted(missing)))

    def _validate_action(self, kind: str, status: str, evidence: dict[str, Any]) -> None:
        if status not in {"succeeded", "failed", "skipped"} or not isinstance(evidence, dict):
            raise ValueError("recovery action status or evidence is invalid")
        if kind == "source_patch" and status == "succeeded":
            files, digest = evidence.get("changed_files"), evidence.get("patch_sha256")
            if not isinstance(files, list) or not files or not all(isinstance(path, str) and path for path in files):
                raise ValueError("source patch evidence requires changed files")
            if not isinstance(digest, str) or len(digest) != 64:
                raise ValueError("source patch evidence requires a SHA-256 patch identifier")
            if len(files) > self.bundle.recovery["max_changed_files"]:
                raise SafetyError("source patch changes too many files")
            allowed = [Path(value) for value in self.bundle.recovery["allowed_source_roots"]]
            protected = [Path(value) for value in self.bundle.recovery["protected_paths"]]
            for value in files:
                path = Path(value)
                if path.is_absolute() or ".." in path.parts or not any(path == root or root in path.parents for root in allowed):
                    raise SafetyError(f"source patch escapes allowed roots: {value}")
                if any(path == root or root in path.parents for root in protected):
                    raise SafetyError(f"source patch touches a protected path: {value}")
            self._verify_file_evidence(evidence, "patch", expected_sha=digest, max_bytes=self.bundle.recovery["max_patch_bytes"])
        elif kind == "configuration_change" and status == "succeeded":
            if not evidence.get("before_sha256") or not evidence.get("after_sha256") or evidence["before_sha256"] == evidence["after_sha256"]:
                raise ValueError("configuration evidence requires distinct before and after hashes")
        elif kind == "tests" and status == "succeeded":
            if evidence.get("scope") not in {"targeted", "regression"} or evidence.get("passed") is not True or evidence.get("exit_code") != 0 or not isinstance(evidence.get("command"), list):
                raise ValueError("successful test evidence requires an argv, zero exit code, and passed=true")
            self._verify_file_evidence(evidence, "transcript", max_bytes=4 * 1024 * 1024)
        elif kind == "deployment" and status == "succeeded":
            if not evidence.get("before_deployment_id") or not evidence.get("after_deployment_id") or evidence["before_deployment_id"] == evidence["after_deployment_id"] or evidence.get("active") is not True or not evidence.get("source_sha256") or not evidence.get("release_id"):
                raise ValueError("deployment evidence requires a distinct active replacement")
        elif kind == "job_retry" and status == "succeeded":
            if not evidence.get("job_id") or not evidence.get("input_sha256"):
                raise ValueError("job retry evidence requires immutable job and input identities")
        elif kind == "artifact_validation" and status == "succeeded":
            if not evidence.get("run_id") or not isinstance(evidence.get("artifact_ids"), list):
                raise ValueError("artifact validation evidence requires run and artifact identities")
        elif kind == "health_check" and status == "succeeded":
            if evidence.get("passed") is not True or not evidence.get("run_id"):
                raise ValueError("health-check evidence requires passed=true and a run identity")
        elif kind == "blocker" and not evidence.get("code"):
            raise ValueError("blocker evidence requires a machine-readable code")

    def _verify_file_evidence(
        self, evidence: dict[str, Any], prefix: str, *, expected_sha: str | None = None, max_bytes: int,
    ) -> None:
        uri, digest, byte_size = (
            evidence.get(f"{prefix}_uri"), evidence.get(f"{prefix}_sha256"), evidence.get(f"{prefix}_bytes"),
        )
        if not isinstance(uri, str) or not isinstance(digest, str) or len(digest) != 64 or not isinstance(byte_size, int):
            raise ValueError(f"{prefix} evidence requires URI, SHA-256, and byte size")
        path = Path(uri).resolve()
        state_root = Path(self.bundle.base["hub"]["state_root"]).resolve()
        if not path.is_file() or not (path == state_root or state_root in path.parents):
            raise SafetyError(f"{prefix} evidence is outside the Mission Hub state root")
        if byte_size < 0 or byte_size > max_bytes or path.stat().st_size != byte_size:
            raise SafetyError(f"{prefix} evidence byte size is invalid")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != digest or (expected_sha is not None and actual != expected_sha):
            raise SafetyError(f"{prefix} evidence hash mismatch")


class RepairDriver(Protocol):
    """Bounded mutation/deployment adapter supplied by the installed role."""

    def repair(self, context: dict[str, Any]) -> dict[str, Any]: ...


class RecoveryCoordinator:
    """Execute planned repairs, then hand immutable work back to the scheduler."""

    def __init__(self, store: MissionHubStore, bundle: ConfigBundle, driver: RepairDriver | None = None):
        self.store, self.bundle, self.driver = store, bundle, driver

    def tick(self, *, actor: str) -> int:
        changed = RecoveryManager(self.store, self.bundle).reconcile(actor=actor)
        if not self.bundle.recovery["enabled"] or self.driver is None:
            return changed
        with self.store._connect() as db:
            attempt_ids = [row[0] for row in db.execute(
                "SELECT id FROM recovery_attempts WHERE state='planned' ORDER BY started_at,id",
            ).fetchall()]
        for attempt_id in attempt_ids:
            self._execute(attempt_id, actor=actor)
            changed += 1
        return changed

    def _execute(self, attempt_id: str, *, actor: str) -> None:
        manager = RecoveryManager(self.store, self.bundle)
        context = self._context(attempt_id)
        manager.record_action(attempt_id, "evidence_preserved", "succeeded", {
            "failed_run_id": context["incident"]["failed_run_id"],
            "failure_code": context["incident"]["failure_code"],
            "failure_sha256": content_hash(context["failure"]),
        }, actor=actor)
        with self.store.transaction() as db:
            db.execute("UPDATE recovery_attempts SET state='applying' WHERE id=?", (attempt_id,))
        try:
            outcome = self.driver.repair(context)
            if not isinstance(outcome, dict) or not isinstance(outcome.get("actions"), list):
                raise ValueError("repair driver returned no structured action evidence")
            for action in outcome["actions"]:
                manager.record_action(
                    attempt_id, action["kind"], action["status"], action["evidence"], actor=actor,
                )
            if outcome.get("succeeded") is not True:
                manager.fail_attempt(
                    attempt_id, code=outcome.get("failure_code", "repair_driver_failed"),
                    summary=outcome.get("summary", "bounded repair driver failed"), actor=actor,
                )
                return
            self._verify_active_deployment(context, outcome)
            active = self.store.active_config()
            effective_bundle = self.bundle
            if active["sha256"] != self.bundle.sha256:
                effective_bundle = bundle_from_snapshot(self.bundle.root, active["payload"])
            self.store.retry_failed_job_after_repair(
                effective_bundle, context["job"]["id"], reason=outcome.get("summary", "verified bounded repair"),
                actor=actor, recovery_attempt_id=attempt_id,
            )
            manager = RecoveryManager(self.store, effective_bundle)
            manager.record_action(attempt_id, "job_retry", "succeeded", {
                "job_id": context["job"]["id"], "input_sha256": context["job"]["input_sha256"],
                "mode": "repaired_retry", "resulting_status": "queued",
            }, actor=actor)
            manager.mark_retrying(attempt_id, actor=actor)
            self.store.request_pipeline_state("running", actor=actor)
        except Exception as exc:
            latest = manager.get(context["incident"]["id"])
            if latest["state"] not in TERMINAL_STATES and latest["attempts"][-1]["state"] != "failed":
                manager.fail_attempt(
                    attempt_id, code="repair_execution_error", summary=f"{type(exc).__name__}: {exc}", actor=actor,
                )

    def _context(self, attempt_id: str) -> dict[str, Any]:
        with self.store._connect() as db:
            attempt = db.execute("SELECT * FROM recovery_attempts WHERE id=?", (attempt_id,)).fetchone()
            if attempt is None:
                raise NotFoundError(attempt_id)
            incident = db.execute("SELECT * FROM recovery_incidents WHERE id=?", (attempt["incident_id"],)).fetchone()
            job = db.execute("SELECT * FROM jobs WHERE id=?", (incident["job_id"],)).fetchone()
            run = db.execute("SELECT * FROM runs WHERE id=?", (incident["failed_run_id"],)).fetchone()
            deployment = db.execute("SELECT * FROM deployments WHERE id=?", (run["deployment_id"],)).fetchone()
        job_value = dict(job)
        job_value["original_requested_machine_id"] = job_value["requested_machine_id"]
        job_value["requested_machine_id"] = machine_id_for_role(
            self.bundle, self.bundle.jobs[job_value["job_type"]]["executor_role"],
        )
        return {
            "attempt": dict(attempt), "incident": dict(incident), "job": job_value, "run": dict(run),
            "failed_deployment": dict(deployment), "failure": json.loads(run["failure_json"] or "{}"),
            "input": json.loads(job["input_json"]), "recovery_policy": dict(self.bundle.recovery),
        }

    def _verify_active_deployment(self, context: dict[str, Any], outcome: dict[str, Any]) -> None:
        deployment_actions = [
            action for action in outcome["actions"]
            if action.get("kind") == "deployment" and action.get("status") == "succeeded"
        ]
        if len(deployment_actions) != 1:
            raise SafetyError("repair driver must provide exactly one successful deployment action")
        evidence = deployment_actions[0]["evidence"]
        active = self.store.active_deployment(context["job"]["requested_machine_id"])
        if (
            active["id"] != evidence["after_deployment_id"]
            or context["failed_deployment"]["id"] != evidence["before_deployment_id"]
            or active["id"] == context["failed_deployment"]["id"]
            or active["source_sha256"] != evidence["source_sha256"]
            or active["release_id"] != evidence["release_id"]
        ):
            raise SafetyError("repair deployment evidence does not match authoritative active deployment state")
