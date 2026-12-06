"""Durable researcher-selected cadence for sequential research campaigns."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from typing import Any
import uuid

from .campaign_contract import validate_campaign_contract
from .config import ConfigBundle, machine_id_for_role, normalize_research_controls
from .errors import ConflictError, MissionHubError, NotFoundError, SafetyError
from .jsonutil import canonical_json, content_hash
from .operator_copy import plain_research_failure
from .lab import LabStore
from .research_journal import ResearchCampaignJournal
from .store import MissionHubStore, TERMINAL_JOB_STATES, strategic_available_at, utc_now


from . import workflow_wake

RESEARCH_ACTIONS = [
    "wait", "inspect_state", "research", "request_operator", "ask_for_advice", "acquire_dataset",
    "launch_experiment", "modify_code", "conclude_campaign",
]

HEARTBEAT_SECONDS = 20 * 60
ACTIVE_JOB_STATES = {"draft", "awaiting_approval", "queued", "leased", "running"}
DECISION_ENVELOPE_RESERVE_BYTES = 16 * 1024
DECISION_CONTEXT_COMPACTION_THRESHOLDS = (None, 32 * 1024, 8 * 1024)


class DecisionContextTooLarge(SafetyError):
    """The activation context could not fit after every bounded compaction pass."""

    def __init__(
        self, *, original_bytes: int, final_bytes: int, input_budget_bytes: int,
        max_envelope_bytes: int, attempts: int,
    ):
        super().__init__(
            f"research decision context is {final_bytes} bytes after {attempts} "
            f"compaction attempts; input budget is {input_budget_bytes} bytes "
            f"inside the {max_envelope_bytes}-byte job envelope"
        )
        self.original_bytes = original_bytes
        self.final_bytes = final_bytes
        self.input_budget_bytes = input_budget_bytes
        self.max_envelope_bytes = max_envelope_bytes
        self.attempts = attempts


def _json_size(value: Any) -> int:
    return len(canonical_json(value).encode("utf-8"))


def _compacted_reference(value: Any, path: str, *, reason: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "compacted": True,
        "reason": reason,
        "full_context_path": path,
        "byte_size": _json_size(value),
        "sha256": hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest(),
    }
    if isinstance(value, (dict, list)):
        result["item_count"] = len(value)
    return result


def _deduplicate_observation(
    observation: dict[str, Any], omitted_paths: list[str],
) -> dict[str, Any]:
    """Remove the known progress/latest.progress duplication without losing provenance."""
    compacted = copy.deepcopy(observation)
    detail = compacted.get("detail")
    if not isinstance(detail, dict):
        return compacted
    progress = detail.get("progress")
    latest = detail.get("latest_snapshot")
    latest_progress = latest.get("progress") if isinstance(latest, dict) else None
    if isinstance(progress, dict) and isinstance(latest_progress, dict):
        path = "$.observation.detail.latest_snapshot.progress"
        latest["progress"] = _compacted_reference(
            latest_progress, path,
            reason="duplicated by observation.detail.progress; exact original is preserved",
        )
        omitted_paths.append(path)
    return compacted


def _compact_large_values(
    value: Any, *, path: str, threshold: int, omitted_paths: list[str],
) -> Any:
    """Replace oversized leaves with hashed references to the preserved full context."""
    if isinstance(value, dict):
        return {
            key: _compact_large_values(
                item, path=f"{path}.{key}", threshold=threshold,
                omitted_paths=omitted_paths,
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        if _json_size(value) > threshold:
            omitted_paths.append(path)
            return _compacted_reference(
                value, path,
                reason="high-volume telemetry is available in the preserved full context",
            )
        return [
            _compact_large_values(
                item, path=f"{path}[{index}]", threshold=threshold,
                omitted_paths=omitted_paths,
            )
            for index, item in enumerate(value)
        ]
    if isinstance(value, str) and len(value.encode("utf-8")) > threshold:
        omitted_paths.append(path)
        return _compacted_reference(
            value, path,
            reason="large text is available in the preserved full context",
        )
    return value


def _slug(value: str) -> str:
    result = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return (result[:48].rstrip("-") or "research")


def research_campaign_metadata(goal: str) -> dict[str, Any]:
    """Return the immutable knowledge-first contract shared by lab campaigns."""
    return {
        "schema_version": "mycelium_research_lab_campaign_v1",
        "campaign_contract": {
            "schema_version": "mycelium_campaign_contract_v1",
            "mode": "experimental",
            "development_stage": "autonomous Mycelium laboratory",
            "purpose": goal,
            "success_criteria": [
                "The campaign resolves or materially narrows its declared research question with reproducible evidence.",
                "Every intervention is bound to an exact configuration, source release, dataset identity, and durable result.",
                "Negative, null, regression, and recovery results are retained as knowledge rather than hidden as failed improvement.",
            ],
            "failure_criteria": [
                "The campaign performs work merely to appear active or treats loss as an automatic rank, promotion, or rollback signal.",
                "A wake interrupts, duplicates, or silently replaces an experiment that authoritative state says is still running.",
                "An idle unfinished campaign skips its next decision without either advancing the research or concluding it.",
            ],
            "expected_regressions": [
                "Traditional repeated exposure may regress behavior or fail to produce capabilities.",
                "Mycelium growth, routing, energy, and packing defaults may be badly calibrated before useful regimes are identified.",
                "A well-controlled falsification or null result may be the most valuable outcome of a campaign.",
            ],
            "branches": [],
            "merge_sources": [],
            "target_capabilities": [
                "knowledge of BDH learning dynamics",
                "knowledge of Mycelium growth and routing dynamics",
                "knowledge of multimodal text and visual bootstrap behavior",
            ],
            "bootstrap_milestones": [],
            "hypothesis": goal,
            "observations_sought": [
                "Learning, regression, and recovery across controlled exposure order and duration.",
                "Cell birth, routing, energy, activation, packing, and structural behavior under controlled parameter changes.",
                "Differences between text ingress through frozen LFM, visual ingress through frozen SigLIP2, and shared latent-state learning.",
            ],
        },
        "authority": {
            "conductor": "operator-delegated researcher",
            "mission_hub_diagnostics_are_advisory": True,
            "may_edit_and_deploy_mission_hub": True,
            "direct_execution_access": True,
            "mission_hub_is_control_plane": True,
            "trainbox_is_executor": True,
            "may_launch_bounded_experiments_without_per-experiment_permission": True,
            "may_acquire_research_data": True,
            "may_edit_experimental_model_code": True,
            "improvement_is_not_required": True,
            "loss_is_telemetry_only": True,
        },
        "heartbeat_seconds": HEARTBEAT_SECONDS,
    }


def commission_research_lab(
    store: MissionHubStore,
    bundle: ConfigBundle,
    *,
    campaign_number: int,
    title: str,
    goal: str,
    actor: str,
    supersede_campaign_id: str | None = None,
) -> dict[str, Any]:
    """Atomically commission one ordinary numbered campaign and its Lab thread."""
    if campaign_number <= 0 or not title.strip() or not goal.strip():
        raise ValueError("research campaign number, title, and goal are required")
    active = store.active_config()
    if active["sha256"] != bundle.sha256:
        raise ConflictError("loaded configuration is not the active configuration")
    pacing_seconds = int(LabStore(store, bundle).active_settings(bundle)["orchestration"]["strategic_boundary_cooldown_seconds"])
    metadata = research_campaign_metadata(goal.strip())
    metadata["heartbeat_seconds"] = pacing_seconds
    validate_campaign_contract(
        metadata["campaign_contract"], active["payload"]["resolved"]["campaign_modes"],
    )
    campaign_id = f"campaign-{campaign_number}-{_slug(title)}-v1"
    lab_id = f"research-lab-{campaign_number}"
    thread_id = f"thread-{uuid.uuid5(uuid.NAMESPACE_URL, 'mycelium:research-lab:' + str(campaign_number))}"
    now = utc_now()
    todo = {
        "focus": goal.strip(),
        "current_hypothesis": "Establish a reproducible complete-organ baseline before varying one mechanism at a time.",
        "next_questions": [
            "What does the unmodified complete-organ bootstrap do over a bounded exposure?",
            "Which measurements distinguish learning, regression, recovery, routing change, and cell birth?",
            "Which single Mycelium control should the next campaign isolate?",
        ],
        "constraints": [
            "Knowledge is the objective; improvement is optional.",
            "Loss is telemetry only.",
            "Do not interrupt or duplicate an authoritatively running experiment.",
            "When idle, advance or conclude; never sleep through an unfinished campaign.",
        ],
    }
    if "Mycelium" in goal:
        todo = {
            "focus": goal.strip(),
            "current_hypothesis": "Review the manual pilot evidence and choose one discriminating experiment toward the current Mycelium design.",
            "next_questions": ["What do the pilot evidence and current roadmap establish, and which unresolved dependency should be tested next?"],
            "constraints": ["Use Mycelium evidence only.", "Luna files plans and results; launch only through training.wiki_gate.", "Use model defaults and the saved Campaign pacing."],
        }
    subject = f"Campaign {campaign_number} — {title.strip()}"
    opening = (
        f"I am opening Campaign {campaign_number}.\n\n"
        f"Research goal: {goal.strip()}\n\n"
        "I will resume after the cooldown configured in Settings → Execution limits → Campaign pacing. "
        "A running experiment can continue during that pause; "
        "an idle unfinished campaign will advance or conclude. I am optimizing for knowledge, "
        "not activity or automatic improvement. I will announce each decision here and then execute it."
    )
    with store.transaction() as db:
        existing_lab = db.execute(
            "SELECT id FROM research_labs WHERE state='active'"
        ).fetchone()
        if existing_lab is not None:
            raise ConflictError(f"research lab already active: {existing_lab[0]}")
        if db.execute(
            "SELECT 1 FROM research_labs WHERE campaign_number=?", (campaign_number,),
        ).fetchone() is not None:
            raise ConflictError(f"Campaign {campaign_number} already has a research lab")
        if supersede_campaign_id is not None:
            previous = db.execute(
                "SELECT state FROM campaigns WHERE id=?", (supersede_campaign_id,),
            ).fetchone()
            if previous is None:
                raise NotFoundError(supersede_campaign_id)
            live = db.execute(
                "SELECT COUNT(*) FROM jobs WHERE campaign_id=? AND status IN ('leased','running')",
                (supersede_campaign_id,),
            ).fetchone()[0]
            if live:
                raise SafetyError("cannot supersede a campaign while one of its jobs is running")
            if previous["state"] in {"draft", "paused", "active"}:
                db.execute(
                    "UPDATE campaigns SET state='superseded',updated_at=? WHERE id=?",
                    (now, supersede_campaign_id),
                )
                store._event(
                    db, "campaign", supersede_campaign_id,
                    "campaign.superseded_by_numbered_research_lab", actor,
                    {"successor_campaign_id": campaign_id, "campaign_number": campaign_number},
                )
        if db.execute("SELECT 1 FROM campaigns WHERE id=?", (campaign_id,)).fetchone():
            raise ConflictError(f"campaign already exists: {campaign_id}")
        db.execute(
            """INSERT INTO campaigns
               (id,name,state,config_snapshot_id,objective,metadata_json,created_at,updated_at)
               VALUES(?,?,'active',?,?,?,?,?)""",
            (campaign_id, subject, active["id"], goal.strip(), canonical_json(metadata), now, now),
        )
        db.execute(
            """INSERT INTO message_threads
               (id,subject,state,created_by,created_at,updated_at)
               VALUES(?,?,'open',?,?,?)""",
            (thread_id, subject, actor, now, now),
        )
        db.execute(
            """INSERT INTO thread_messages
               (id,thread_id,sender,body,created_at)
               VALUES(?,?,'sol',?,?)""",
            (f"message-{uuid.uuid4()}", thread_id, opening, now),
        )
        db.execute(
            """INSERT INTO research_labs
               (id,campaign_id,campaign_number,thread_id,state,goal,heartbeat_seconds,
                todo_json,next_activation_at,created_at,updated_at)
               VALUES(?,?,?,?,'active',?,?,?,?,?,?)""",
            (
                lab_id, campaign_id, campaign_number, thread_id, goal.strip(),
                max(60, pacing_seconds), canonical_json(todo), now, now, now,
            ),
        )
        store._event(db, "campaign", campaign_id, "campaign.created", actor, {"state": "active"})
        store._event(db, "research_lab", lab_id, "research_lab.commissioned", actor, {
            "campaign_id": campaign_id, "campaign_number": campaign_number,
            "thread_id": thread_id, "heartbeat_seconds": pacing_seconds,
        })
    return {"id": lab_id, "campaign_id": campaign_id, "thread_id": thread_id}


def retire_research_lab(store: MissionHubStore, lab_id: str, *, reason: str, actor: str) -> dict[str, Any]:
    """Record an operator retirement without claiming scientific completion or rolling over."""
    if len(reason.strip()) < 20:
        raise ValueError("retirement requires a substantive operator reason")
    now = utc_now()
    with store.transaction() as db:
        pipeline = db.execute("SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'").fetchone()
        if pipeline is None or tuple(pipeline) != ("paused", "paused"):
            raise SafetyError("retirement requires the safely paused pipeline")
        lab = db.execute("SELECT * FROM research_labs WHERE id=?", (lab_id,)).fetchone()
        if lab is None:
            raise NotFoundError(lab_id)
        if lab["state"] == "concluded":
            return {"lab_id": lab_id, "state": "concluded", "changed": False}
        if db.execute("SELECT 1 FROM jobs WHERE campaign_id=? AND status IN ('leased','running')", (lab["campaign_id"],)).fetchone():
            raise SafetyError("cannot retire a lab with running jobs")
        pending = db.execute("SELECT id FROM jobs WHERE campaign_id=? AND status IN ('draft','awaiting_approval','queued')", (lab["campaign_id"],)).fetchall()
        for job in pending:
            db.execute("UPDATE jobs SET status='cancelled',updated_at=? WHERE id=?", (now,job["id"]))
            store._event(db,"job",job["id"],"job.cancelled_for_research_retirement",actor,{"reason":reason})
        campaign = db.execute("SELECT metadata_json FROM campaigns WHERE id=?", (lab["campaign_id"],)).fetchone()
        metadata = json.loads(campaign[0])
        metadata["retirement"] = {"reason": reason, "actor": actor, "at": now, "scientific_completion_claimed": False}
        db.execute("UPDATE campaigns SET state='closed',metadata_json=?,updated_at=? WHERE id=?", (canonical_json(metadata),now,lab["campaign_id"]))
        db.execute("UPDATE research_labs SET state='concluded',concluded_at=?,updated_at=? WHERE id=?", (now,now,lab_id))
        db.execute("UPDATE research_activations SET status='failed',finished_at=?,updated_at=?,failure_json=? WHERE lab_id=? AND status NOT IN ('complete','failed')", (now,now,canonical_json({"code":"operator_retirement","message":reason}),lab_id))
        db.execute("INSERT INTO thread_messages(id,thread_id,sender,body,created_at) VALUES(?,?,'sol',?,?)", (f"message-{uuid.uuid4()}",lab["thread_id"],"This campaign is closed at the operator's request. " + reason,now))
        store._event(db,"campaign",lab["campaign_id"],"campaign.retired_by_operator",actor,metadata["retirement"])
        store._event(db,"research_lab",lab_id,"research_lab.retired",actor,{"reason":reason})
    return {"lab_id":lab_id,"campaign_id":lab["campaign_id"],"state":"concluded","changed":True}


class ResearchLabCoordinator:
    """Advance at most one durable state transition per active lab per tick."""

    def __init__(self, store: MissionHubStore, bundle: ConfigBundle):
        self.store = store
        self.bundle = bundle
        self.hub_machine = machine_id_for_role(bundle, "mission_hub")
        self.trainbox_machine = machine_id_for_role(bundle, "trainbox")

    def _decision_input_budget(self) -> tuple[int, int]:
        """Reserve the exact runtime settings plus conservative transport metadata."""
        lab_store = LabStore(self.store, self.bundle)
        runtime_payload = lab_store.active_settings(self.bundle)
        settings_id = lab_store.settings_activity().get("active_settings_id")
        runtime_settings = {
            "id": settings_id,
            "sha256": content_hash(runtime_payload),
            "payload": runtime_payload,
        }
        maximum = int(self.bundle.base["protocol"]["max_envelope_bytes"])
        budget = maximum - _json_size(runtime_settings) - DECISION_ENVELOPE_RESERVE_BYTES
        return max(0, budget), maximum

    def _preserve_decision_context(
        self, lab: dict[str, Any], activation_id: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        data = canonical_json(payload).encode("utf-8")
        digest = hashlib.sha256(data).hexdigest()
        root = (
            Path(self.bundle.machines[self.hub_machine]["state_root"]).resolve()
            / "research-decision-contexts" / lab["campaign_id"]
        )
        root.mkdir(parents=True, exist_ok=True)
        destination = root / f"{activation_id}-{digest}.json"
        if destination.exists():
            existing = destination.read_bytes()
            if existing != data:
                raise SafetyError("preserved research decision context does not match its content hash")
        else:
            descriptor, name = tempfile.mkstemp(prefix=".context-", dir=root)
            temporary = Path(name)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(temporary, 0o440)
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
        return {
            "schema_version": "mycelium_research_decision_context_v1",
            "uri": str(destination),
            "sha256": digest,
            "byte_size": len(data),
        }

    @staticmethod
    def _truncate_recent_reports(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
        result = []
        for report in reports[-4:]:
            item = dict(report)
            body = str(item.get("body", ""))
            if len(body.encode("utf-8")) > 4096:
                item["body"] = body[:4000] + "\n[Compacted; complete report is in full activation context.]"
            result.append(item)
        return result

    def _bounded_decision_payload(
        self, lab: dict[str, Any], activation_id: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        input_budget, maximum = self._decision_input_budget()
        original_bytes = _json_size(payload)
        if original_bytes <= input_budget:
            return payload

        full_context = self._preserve_decision_context(lab, activation_id, payload)
        last_bytes = original_bytes
        for attempt, threshold in enumerate(DECISION_CONTEXT_COMPACTION_THRESHOLDS, start=1):
            omitted_paths: list[str] = []
            candidate = copy.deepcopy(payload)
            candidate["observation"] = _deduplicate_observation(
                candidate["observation"], omitted_paths,
            )
            if threshold is not None:
                candidate["observation"] = _compact_large_values(
                    candidate["observation"], path="$.observation",
                    threshold=threshold, omitted_paths=omitted_paths,
                )
            if attempt == len(DECISION_CONTEXT_COMPACTION_THRESHOLDS):
                candidate["todo"] = _compact_large_values(
                    candidate["todo"], path="$.todo", threshold=threshold or 8192,
                    omitted_paths=omitted_paths,
                )
                candidate["recent_reports"] = self._truncate_recent_reports(
                    candidate["recent_reports"],
                )
                if len(candidate["available_datasets"]) > 32:
                    candidate["available_datasets"] = candidate["available_datasets"][:32]
                    omitted_paths.append("$.available_datasets[32:]")
            notice = {
                "schema_version": "mycelium_research_context_compaction_v1",
                "reason": "The original activation context exceeded the safe job-envelope budget.",
                "instruction": (
                    "Mission Hub shrank duplicated or high-volume context before dispatch. "
                    "Use the compact view first and inspect the preserved full context only for "
                    "evidence needed by this decision. Return the normal concise decision object."
                ),
                "compaction_attempt": attempt,
                "max_compaction_attempts": len(DECISION_CONTEXT_COMPACTION_THRESHOLDS),
                "original_input_bytes": original_bytes,
                "compacted_input_bytes": 0,
                "input_budget_bytes": input_budget,
                "max_envelope_bytes": maximum,
                "omitted_paths": list(dict.fromkeys(omitted_paths))[:64],
                "full_context": full_context,
            }
            candidate["context_compaction"] = notice
            for _ in range(3):
                notice["compacted_input_bytes"] = _json_size(candidate)
            last_bytes = _json_size(candidate)
            if last_bytes <= input_budget:
                return candidate

        raise DecisionContextTooLarge(
            original_bytes=original_bytes,
            final_bytes=last_bytes,
            input_budget_bytes=input_budget,
            max_envelope_bytes=maximum,
            attempts=len(DECISION_CONTEXT_COMPACTION_THRESHOLDS),
        )

    def tick(self, *, actor: str, allow_new_work: bool = True) -> list[dict[str, Any]]:
        self._sync_pacing(actor=actor)
        changes: list[dict[str, Any]] = []
        for lab in self._active_labs():
            try:
                change = self._advance(lab, actor=actor, allow_new_work=allow_new_work)
                if change:
                    changes.append({"lab_id": lab["id"], **change})
            except SafetyError as exc:
                self._record_coordinator_failure(lab, exc, actor=actor)
                changes.append({"lab_id": lab["id"], "status": "failed"})
            except MissionHubError as exc:
                self._record_coordinator_failure(lab, exc, actor=actor)
                changes.append({"lab_id": lab["id"], "status": "failed"})
            except (KeyError, TypeError, ValueError, json.JSONDecodeError, sqlite3.IntegrityError) as exc:
                self._record_coordinator_failure(lab, exc, actor=actor)
                changes.append({"lab_id": lab["id"], "status": "failed"})
        return changes

    def _active_labs(self) -> list[dict[str, Any]]:
        with self.store._connect() as db:
            rows = db.execute(
                "SELECT * FROM research_labs WHERE state='active' ORDER BY campaign_number"
            ).fetchall()
        return [self._lab(row) for row in rows]

    @staticmethod
    def _lab(row: Any) -> dict[str, Any]:
        result = dict(row)
        result["todo"] = json.loads(result.pop("todo_json"))
        return result

    def _advance(
        self, lab: dict[str, Any], *, actor: str, allow_new_work: bool,
    ) -> dict[str, Any] | None:
        activation = self._pending_activation(lab["id"])
        if activation is not None:
            if not allow_new_work:
                return self._settle_terminal_failure(lab, activation, actor=actor)
            return self._advance_activation(lab, activation, actor=actor)
        if not allow_new_work:
            return None
        with self.store._connect() as db:
            waiting = db.execute("SELECT 1 FROM research_operator_requests WHERE lab_id=?", (lab["id"],)).fetchone()
            pending = db.execute("SELECT 1 FROM research_operator_messages WHERE lab_id=? AND delivered_at IS NULL LIMIT 1", (lab["id"],)).fetchone()
        if waiting and not pending:
            return None
        woke = workflow_wake.maybe_wake(self.store, lab, utc_now())
        if not woke:
            with self.store._connect() as db:
                if workflow_wake.pending(db, lab["id"]):
                    return None
        if lab["next_activation_at"] > utc_now():
            return None
        activation = self._begin_activation(lab, actor=actor)
        return self._prepare_observation(lab, activation, actor=actor)

    def _settle_terminal_failure(
        self, lab: dict[str, Any], activation: dict[str, Any], *, actor: str,
    ) -> dict[str, Any] | None:
        """Close a failed decision while paused without authorizing any new work."""
        if activation["status"] != "deciding" or activation["decision_job_id"] is None:
            return None
        decision_job = self._job(activation["decision_job_id"])
        if decision_job["status"] in ACTIVE_JOB_STATES or decision_job["status"] == "succeeded":
            return None
        failure = decision_job.get("failure") or {
            "class": "deterministic_specification",
            "code": "research_decision_failed",
            "message": f"research decision job ended {decision_job['status']}",
        }
        self._fail_activation(
            lab, activation["id"],
            plain_research_failure(failure, paused=True),
            actor=actor, failure=failure,
        )
        return {"status": "failed", "job_status": decision_job["status"]}

    def _pending_activation(self, lab_id: str) -> dict[str, Any] | None:
        with self.store._connect() as db:
            row = db.execute(
                """SELECT activation.* FROM research_activations AS activation
                   LEFT JOIN jobs AS decision_job
                     ON decision_job.id=activation.decision_job_id
                   WHERE activation.lab_id=? AND (
                     activation.status NOT IN ('complete','failed')
                     OR (
                       activation.status='failed'
                       AND activation.decision_json IS NULL
                       AND COALESCE(json_extract(activation.failure_json, '$.code'), '')
                           != 'research_coordinator_error'
                       AND decision_job.status IN (
                         'draft','awaiting_approval','queued','leased','running','succeeded'
                       )
                       AND NOT EXISTS (
                         SELECT 1 FROM research_activations AS later
                         WHERE later.lab_id=activation.lab_id
                           AND later.sequence>activation.sequence
                       )
                     )
                   )
                   ORDER BY activation.sequence LIMIT 1""", (lab_id,),
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["observation"] = json.loads(result.pop("observation_json"))
        decision_json = result.pop("decision_json")
        result["decision"] = json.loads(decision_json) if decision_json is not None else None
        return result

    def _begin_activation(self, lab: dict[str, Any], *, actor: str) -> dict[str, Any]:
        sequence = int(lab["activation_count"]) + 1
        # Keep already-issued legacy IDs stable, including renumbered labs.
        identity = (
            lab["id"].removeprefix("research-lab-")
            if lab["id"].count("-") > 2 else str(lab["campaign_number"])
        )
        activation_id = f"research-activation-{identity}-{sequence}"
        now = utc_now()
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT activation_count,next_activation_at,state FROM research_labs WHERE id=?",
                (lab["id"],),
            ).fetchone()
            if row is None or row["state"] != "active":
                raise SafetyError("research lab is no longer active")
            if int(row["activation_count"]) + 1 != sequence:
                raise ConflictError("another conductor already began this activation")
            workflow_wake.begin(db, lab["id"], activation_id)
            db.execute(
                """INSERT INTO research_activations
                   (id,lab_id,sequence,status,observation_json,created_at,updated_at)
                   VALUES(?,?,?,'observing',?,?,?)""",
                (activation_id, lab["id"], sequence, canonical_json({"state": "preparing"}), now, now),
            )
            db.execute(
                "UPDATE research_labs SET activation_count=?,updated_at=? WHERE id=?",
                (sequence, now, lab["id"]),
            )
            self.store._event(db, "research_activation", activation_id, "research.woke", actor, {
                "sequence": sequence, "heartbeat_seconds": self._pacing_seconds(),
            })
        return {
            "id": activation_id, "lab_id": lab["id"], "sequence": sequence,
            "status": "observing", "observation": {"state": "preparing"},
            "status_job_id": None, "decision_job_id": None, "decision": None,
        }

    def _prepare_observation(
        self, lab: dict[str, Any], activation: dict[str, Any], *, actor: str,
    ) -> dict[str, Any]:
        experiment = self._current_experiment(lab)
        if experiment is None:
            observation = self._observation(lab, None, operating_state="idle")
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        launch = self._job(experiment["launch_job_id"])
        if launch["status"] in ACTIVE_JOB_STATES:
            observation = self._observation(
                lab, experiment, operating_state="running",
                detail={"phase": "launch_job", "job_status": launch["status"]},
            )
            self._set_experiment_state(experiment["id"], "launching")
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        if launch["status"] != "succeeded":
            self._finish_experiment(experiment["id"], "failed", {"launch_job_status": launch["status"]})
            observation = self._observation(
                lab, experiment, operating_state="idle",
                detail={"phase": "launch_job", "job_status": launch["status"], "result": "failed"},
            )
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        launch_run_id = launch.get("run_id")
        if not launch_run_id:
            observation = self._observation(
                lab, experiment, operating_state="indeterminate",
                detail={"reason": "successful launch job has no successful run identity"},
            )
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        self._set_launch_run(experiment["id"], launch_run_id)
        if experiment["specification"].get("kind") in {"code_change", "dataset_acquisition"}:
            result = launch.get("output", {}).get("metrics", {})
            self._finish_experiment(experiment["id"], "succeeded", result)
            observation = self._observation(
                lab, experiment, operating_state="idle",
                detail={
                    "phase": experiment["specification"]["kind"],
                    "result": "succeeded", **result,
                },
            )
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        specification = experiment["specification"]
        status_payload = {
            "launch_run_id": launch_run_id,
            "campaign_id": lab["campaign_id"],
            "experiment_id": specification.get("storage_experiment_id", experiment["id"]),
        }
        # Detached lessons use a different service and the source organism's
        # lesson directory. Keep their explicit route when polling completion.
        if specification.get("lesson_mode") is not None:
            status_payload["lesson_mode"] = specification["lesson_mode"]
            status_payload["source_experiment_id"] = specification["source_experiment_id"]
        job = self.store.create_job(
            self.bundle,
            job_type="model.organism_status",
            input_payload=status_payload,
            idempotency_key=f"{activation['id']}:status",
            created_by=actor,
            campaign_id=lab["campaign_id"],
            requested_machine_id=self.trainbox_machine,
            approved=True,
        )
        now = utc_now()
        with self.store.transaction() as db:
            db.execute(
                "UPDATE research_activations SET status_job_id=?,updated_at=? WHERE id=?",
                (job["id"], now, activation["id"]),
            )
            db.execute(
                "UPDATE research_experiments SET last_status_job_id=?,updated_at=? WHERE id=?",
                (job["id"], now, experiment["id"]),
            )
        return {"status": "observing", "job_id": job["id"]}

    def _advance_activation(
        self, lab: dict[str, Any], activation: dict[str, Any], *, actor: str,
    ) -> dict[str, Any] | None:
        if activation["status"] == "failed":
            decision_job = self._job(activation["decision_job_id"])
            if decision_job["status"] in ACTIVE_JOB_STATES:
                return None
            if decision_job["status"] != "succeeded" or decision_job.get("output") is None:
                return None
            prior_failure = (
                json.loads(activation["failure_json"])
                if activation.get("failure_json") else None
            )
            now = utc_now()
            with self.store.transaction() as db:
                updated = db.execute(
                    """UPDATE research_activations
                       SET status='deciding',failure_json=NULL,finished_at=NULL,updated_at=?
                       WHERE id=? AND status='failed'""",
                    (now, activation["id"]),
                )
                if updated.rowcount != 1:
                    return None
                self.store._event(
                    db, "research_activation", activation["id"],
                    "research.decision_retry_reentered", actor,
                    {
                        "decision_job_id": decision_job["id"],
                        "prior_failure": prior_failure,
                    },
                )
            activation["status"] = "deciding"
        if activation["status"] == "observing":
            if activation["status_job_id"] is None:
                return self._prepare_observation(lab, activation, actor=actor)
            status_job = self._job(activation["status_job_id"])
            if status_job["status"] in ACTIVE_JOB_STATES:
                return None
            experiment = self._current_experiment(lab)
            if status_job["status"] != "succeeded" or status_job.get("output") is None:
                observation = self._observation(
                    lab, experiment, operating_state="indeterminate",
                    detail={"status_job_status": status_job["status"]},
                )
            else:
                metrics = status_job["output"].get("metrics", {})
                organism_status = metrics.get("organism_status", "unknown")
                if organism_status == "training":
                    operating_state = "running"
                    if experiment:
                        self._set_experiment_state(experiment["id"], "running")
                elif organism_status == "complete":
                    operating_state = "idle"
                    if experiment:
                        self._finish_experiment(experiment["id"], "succeeded", metrics)
                elif organism_status == "failed":
                    operating_state = "idle"
                    if experiment:
                        self._finish_experiment(experiment["id"], "failed", metrics)
                else:
                    operating_state = "indeterminate"
                observation = self._observation(
                    lab, experiment, operating_state=operating_state, detail=metrics,
                )
            self._set_observation(activation["id"], observation, status="deciding")
            return self._queue_decision(lab, activation["id"], observation, actor=actor)
        if activation["status"] == "deciding":
            if activation["decision_job_id"] is None:
                return self._queue_decision(lab, activation["id"], activation["observation"], actor=actor)
            decision_job = self._job(activation["decision_job_id"])
            if decision_job["status"] in ACTIVE_JOB_STATES:
                return None
            if decision_job["status"] != "succeeded" or decision_job.get("output") is None:
                failure = decision_job.get("failure") or {
                    "class": "deterministic_specification",
                    "code": "research_decision_failed",
                    "message": f"research decision job ended {decision_job['status']}",
                }
                self._fail_activation(
                    lab, activation["id"],
                    plain_research_failure(failure),
                    actor=actor, failure=failure,
                )
                return {"status": "failed", "job_status": decision_job["status"]}
            decision = decision_job["output"]
            # An earlier oversized decision cannot be retried byte-for-byte.
            # A successful bounded decision on the clean replacement release
            # is the authoritative successor that closes only those narrowly
            # matched envelope incidents and their campaign blocks.
            from .recovery import RecoveryManager
            RecoveryManager(
                self.store, self.bundle,
            ).reconcile_research_decision_successor(
                decision_job["id"], actor=actor,
            )
            now = utc_now()
            with self.store.transaction() as db:
                db.execute(
                    """UPDATE research_activations
                       SET status='applying',decision_json=?,updated_at=? WHERE id=?""",
                    (canonical_json(decision), now, activation["id"]),
                )
            return self._apply_decision(lab, activation["id"], activation["observation"], decision, actor=actor)
        if activation["status"] == "applying":
            if activation["decision"] is None:
                raise SafetyError("research activation lost its durable decision")
            return self._apply_decision(
                lab, activation["id"], activation["observation"], activation["decision"], actor=actor,
            )
        return None

    def _queue_decision(
        self, lab: dict[str, Any], activation_id: str,
        observation: dict[str, Any], *, actor: str,
    ) -> dict[str, Any]:
        filament = "Mycelium" in lab["goal"]
        allowed = ["research", "wait", "inspect_state", "request_operator", "conclude_campaign"] if filament else list(RESEARCH_ACTIONS)
        from .lab_condition import status as lab_operational_status
        operational = lab_operational_status(self.store)
        workflow_context = workflow_wake.context(self.store, activation_id)
        if workflow_context["mode"] == "administrative_continuation":
            allowed = [a for a in allowed if a in {"research", "wait", "inspect_state", "request_operator"}]
        journal = ResearchCampaignJournal(self.store, self.bundle)
        # Luna is an optional zero-authority enrichment lane. The deterministic
        # journal is rendered first-class from Mission Hub rows whether or not
        # Luna is available, and at most one missing terminal entry is queued
        # per activation so documentation never becomes synthetic busywork.
        if not filament:
            journal.queue_one_luna_enrichment(lab["id"], actor=actor)
        journal_snapshot = journal.render(lab["id"])
        with self.store._connect() as db:
            previous = db.execute(
                "SELECT failure_json FROM research_activations WHERE lab_id=? AND failure_json IS NOT NULL ORDER BY sequence DESC LIMIT 1",
                (lab["id"],),
            ).fetchone()
        if previous:
            observation = {**observation, "mission_hub_feedback": json.loads(previous[0])}
        payload = {
            "lab_id": lab["id"],
            "campaign_id": lab["campaign_id"],
            "campaign_number": int(lab["campaign_number"]),
            "activation_id": activation_id,
            "goal": lab["goal"],
            "todo": lab["todo"],
            "observation": {**observation, "workflow_continuation": workflow_context, "operational_condition": operational},
            "recent_reports": self._recent_reports(lab["thread_id"]),
            "operator_messages": self._operator_messages(lab["id"]),
            "available_datasets": [] if filament else self._available_datasets(),
            "available_control_experiments": [] if filament else self._available_control_experiments(),
            "allowed_actions": allowed,
            "campaign_journal": journal_snapshot,
        }
        try:
            payload = self._bounded_decision_payload(lab, activation_id, payload)
        except DecisionContextTooLarge as exc:
            failure = {
                "class": "deterministic_specification",
                "code": "research_decision_context_too_large",
                "message": str(exc),
                "original_input_bytes": exc.original_bytes,
                "final_input_bytes": exc.final_bytes,
                "input_budget_bytes": exc.input_budget_bytes,
                "max_envelope_bytes": exc.max_envelope_bytes,
                "compaction_attempts": exc.attempts,
            }
            self._fail_activation(
                lab, activation_id,
                plain_research_failure(failure, paused=True),
                actor=actor, failure=failure,
            )
            return {"status": "failed", "failure": failure}
        job = self.store.create_job(
            self.bundle,
            job_type="research.decide",
            input_payload=payload,
            idempotency_key=f"{activation_id}:decision",
            created_by=actor,
            campaign_id=lab["campaign_id"],
            requested_machine_id=self.hub_machine,
            approved=True,
        )
        with self.store.transaction() as db:
            db.execute(
                """UPDATE research_activations
                   SET status='deciding',decision_job_id=?,updated_at=? WHERE id=?""",
                (job["id"], utc_now(), activation_id),
            )
        return {"status": "deciding", "job_id": job["id"], "allowed_actions": allowed}

    def _apply_decision(
        self, lab: dict[str, Any], activation_id: str, observation: dict[str, Any],
        decision: dict[str, Any], *, actor: str,
    ) -> dict[str, Any]:
        action = decision["action"]
        kind = action["kind"]
        if kind not in RESEARCH_ACTIONS:
            raise SafetyError(f"unknown research action: {kind}")
        if "Mycelium" in lab["goal"] and kind not in {"research", "wait", "inspect_state", "request_operator", "conclude_campaign"}:
            raise SafetyError("legacy organism helpers are retired for Mycelium")
        if workflow_wake.context(self.store, activation_id)["mode"] == "administrative_continuation" and kind not in {"research", "wait", "inspect_state", "request_operator"}:
            raise SafetyError("workflow continuations cannot begin a new campaign or use legacy helpers")
        todo = decision["updated_todo"]
        if kind == "request_operator":
            from .research_conversation import validate_operator_request, render_operator_request
            request = action.get("operator_request")
            validate_operator_request(request)
            self._complete_activation(lab, activation_id, todo, render_operator_request(request),
                                      actor=actor, operator_request=request)
            return {"status": "waiting_for_operator", "action": kind}
        if kind in {"wait", "inspect_state", "research"}:
            self._complete_activation(
                lab, activation_id, todo, decision["message"], actor=actor,
            )
            return {"status": "complete", "action": kind}
        if kind == "acquire_dataset":
            acquisition = action["dataset_acquisition"]
            experiment_id = activation_id.replace("research-activation-", "experiment-", 1)
            specification = {
                "kind": "dataset_acquisition",
                "title": f"Acquire {acquisition['dataset_name']}",
                "hypothesis": decision["rationale"],
                "acquisition": acquisition,
            }
            job = self.store.create_job(
                self.bundle,
                job_type="research.dataset_acquire",
                input_payload={
                    "dataset_name": acquisition["dataset_name"],
                    "source_url": acquisition["source_url"],
                    "source_page_url": acquisition["source_page_url"],
                    "license": acquisition["license"],
                    "expected_sha256": acquisition["expected_sha256"],
                    "max_download_bytes": acquisition["max_download_bytes"],
                    "dataset_format": acquisition["dataset_format"],
                    "archive_format": acquisition["archive_format"],
                    "records_member": acquisition["records_member"],
                    "modality": acquisition["modality"],
                    "objective": acquisition["objective"],
                    "text_field": acquisition["text_field"],
                    "prompt_field": acquisition["prompt_field"],
                    "completion_field": acquisition["completion_field"],
                    "image_field": acquisition["image_field"],
                    "caption_field": acquisition["caption_field"],
                },
                idempotency_key=f"{activation_id}:dataset-acquisition",
                created_by=actor, campaign_id=lab["campaign_id"],
                requested_machine_id=self.trainbox_machine, approved=True,
            )
            self._record_experiment_and_close_activation(
                lab, activation_id, experiment_id, specification, job["id"], todo,
                decision["message"], actor=actor,
                event_type="research.dataset_acquisition_queued",
                event_payload={"job_id": job["id"], "source_url": acquisition["source_url"]},
            )
            return {
                "status": "complete", "action": kind,
                "experiment_id": experiment_id, "job_id": job["id"],
            }
        if kind == "modify_code":
            experiment_id = activation_id.replace("research-activation-", "experiment-", 1)
            active_deployment = self.store.active_deployment(self.trainbox_machine)
            active_manifest = json.loads(active_deployment["manifest_json"])
            source = active_manifest.get("source") or {}
            git_head = source.get("git_head")
            if not isinstance(git_head, str) or not re.fullmatch(r"[0-9a-f]{40}", git_head):
                raise SafetyError("active Trainbox deployment lacks an exact Git source commit")
            specification = {
                "kind": "code_change",
                "title": action["code_change_title"],
                "hypothesis": action["code_change_hypothesis"],
                "objective": action["code_change_objective"],
                "acceptance_criteria": action["code_change_acceptance_criteria"],
                "scopes": action["code_change_scopes"],
                "base_deployment_id": active_deployment["id"],
                "base_git_head": git_head,
            }
            job = self.store.create_job(
                self.bundle,
                job_type="research.code_change",
                input_payload={
                    "lab_id": lab["id"], "campaign_id": lab["campaign_id"],
                    "campaign_number": int(lab["campaign_number"]),
                    "change_id": experiment_id,
                    "title": action["code_change_title"],
                    "hypothesis": action["code_change_hypothesis"],
                    "objective": action["code_change_objective"],
                    "acceptance_criteria": action["code_change_acceptance_criteria"],
                    "scopes": action["code_change_scopes"],
                    "expected_trainbox_deployment_id": active_deployment["id"],
                    "expected_source_git_head": git_head,
                },
                idempotency_key=f"{activation_id}:code-change",
                created_by=actor, campaign_id=lab["campaign_id"],
                requested_machine_id=self.hub_machine, approved=True,
            )
            now = utc_now()
            with self.store.transaction() as db:
                existing = db.execute(
                    "SELECT id FROM research_experiments WHERE id=?", (experiment_id,),
                ).fetchone()
                if existing is None:
                    sequence = db.execute(
                        "SELECT COUNT(*)+1 FROM research_experiments WHERE lab_id=?", (lab["id"],),
                    ).fetchone()[0]
                    db.execute(
                        """INSERT INTO research_experiments
                           (id,lab_id,sequence,title,hypothesis,state,specification_json,
                            launch_job_id,created_at,updated_at)
                           VALUES(?,?,?,?,?,'launch_queued',?,?,?,?)""",
                        (
                            experiment_id, lab["id"], sequence,
                            action["code_change_title"], action["code_change_hypothesis"],
                            canonical_json(specification), job["id"], now, now,
                        ),
                    )
                db.execute(
                    """UPDATE research_labs
                       SET current_experiment_id=?,todo_json=?,next_activation_at=?,updated_at=?
                       WHERE id=?""",
                    (
                        experiment_id, canonical_json(todo),
                        self._activation_due(now),
                        now, lab["id"],
                    ),
                )
                self._close_activation_row(db, activation_id, now)
                self.store._event(
                    db, "research_experiment", experiment_id,
                    "research.code_change_queued", actor,
                    {"job_id": job["id"], "scopes": action["code_change_scopes"]},
                )
            self._post(lab["thread_id"], decision["message"], actor=actor)
            return {
                "status": "complete", "action": kind,
                "experiment_id": experiment_id, "job_id": job["id"],
            }
        if kind == "launch_experiment":
            experiment_id = activation_id.replace("research-activation-", "experiment-", 1)
            dataset = self._dataset(action["dataset_id"])
            try:
                action["controls"] = normalize_research_controls(action["controls"])
            except ValueError as exc:
                raise SafetyError(str(exc)) from exc
            if action["controls"]["persistent_development"] and (
                dataset["kind"] == "builtin_bootstrap" or dataset.get("modality") != "text"
            ):
                raise SafetyError("persistent task replay requires a registered text dataset; bootstrap/image replay is unavailable")
            if action["resume"] and dataset["kind"] != "builtin_bootstrap":
                raise SafetyError("registered-dataset continuation is unavailable; direct research resume only recovers an interrupted identical epoch plan")
            self._validate_control_experiment(
                lab["id"], action["intervention_type"], action["control_experiment_id"],
            )
            continuation = self._continuation_plan(
                action["resume"], action["control_experiment_id"],
                dataset_id=action["dataset_id"], controls=action["controls"],
                order_policy=action["order_policy"], order_seed=action["order_seed"],
                max_sessions=action["max_sessions"],
                max_events_per_session=action["max_events_per_session"],
                visual_representation=action.get('visual_representation') or 'learned_16',
                image_learning=action.get('image_learning') if action.get('image_learning') is not None else True,
                fixed_evaluation_sha256=action.get('fixed_evaluation_sha256'),
            )
            resume = action["resume"]
            storage_experiment_id = (
                continuation["storage_experiment_id"] if continuation else experiment_id
            )
            specification = {
                "kind": "organism_experiment",
                "title": action["experiment_title"],
                "hypothesis": action["hypothesis"],
                "dataset_id": action["dataset_id"],
                "dataset": dataset,
                "epochs": action["epochs"],
                "max_records_per_epoch": action["max_records_per_epoch"],
                "order_policy": action["order_policy"],
                "order_seed": action["order_seed"],
                "intervention_type": action["intervention_type"],
                "control_experiment_id": action["control_experiment_id"],
                "max_sessions": action["max_sessions"],
                "max_events_per_session": action["max_events_per_session"],
                "controls": action["controls"],
                "visual_representation": action.get("visual_representation") or "learned_16",
                "image_learning": action.get("image_learning") if action.get("image_learning") is not None else True,
                "boundary_recorder": action.get("boundary_recorder") or False,
                "fixed_evaluation_manifest": action.get('fixed_evaluation_manifest'),
                "fixed_evaluation_sha256": action.get('fixed_evaluation_sha256'),
                "resume": resume,
                "storage_experiment_id": storage_experiment_id,
                "continuation": continuation,
            }
            job = self.store.create_job(
                self.bundle,
                job_type="model.organism_bootstrap",
                input_payload={
                    "mode": "launch", "resume": resume,
                    "campaign_id": lab["campaign_id"],
                    # Trainbox keys the persistent output root by this value.
                    # A train-longer stage therefore addresses its predecessor's
                    # root even though Mission Hub records a new causal stage.
                    "experiment_id": storage_experiment_id,
                    "dataset_artifact_id": (
                        None if dataset["kind"] == "builtin_bootstrap" else dataset["id"]
                    ),
                    "epochs": action["epochs"],
                    "max_records_per_epoch": action["max_records_per_epoch"],
                    "order_policy": action["order_policy"],
                    "order_seed": action["order_seed"],
                    "max_sessions": action["max_sessions"],
                    "max_events_per_session": action["max_events_per_session"],
                    "controls": action["controls"],
                "visual_representation": action.get("visual_representation") or "learned_16",
                "image_learning": action.get("image_learning") if action.get("image_learning") is not None else True,
                "boundary_recorder": action.get("boundary_recorder") or False,
                "fixed_evaluation_manifest": action.get('fixed_evaluation_manifest'),
                "fixed_evaluation_sha256": action.get('fixed_evaluation_sha256'),
                    "fixed_evaluation_parent_hash": continuation['expected_parent_snapshot_hash'] if continuation and action.get('fixed_evaluation_sha256') else None,
                    "fixed_evaluation_organism_id": continuation['expected_organism_id'] if continuation and action.get('fixed_evaluation_sha256') else None,
                    "device_indices": [0, 1], "dtype": "bfloat16",
                },
                idempotency_key=f"{activation_id}:launch",
                created_by=actor,
                campaign_id=lab["campaign_id"],
                requested_machine_id=self.trainbox_machine,
                # A continuation remains pending until its persisted input can
                # be checked against the predecessor record.  This prevents a
                # faulty resume request from reaching Trainbox in the narrow
                # gap between job construction and operator inspection.
                approved=not resume,
            )
            now = utc_now()
            with self.store.transaction() as db:
                existing = db.execute(
                    "SELECT id FROM research_experiments WHERE id=?", (experiment_id,),
                ).fetchone()
                if existing is None:
                    sequence = db.execute(
                        "SELECT COUNT(*)+1 FROM research_experiments WHERE lab_id=?", (lab["id"],),
                    ).fetchone()[0]
                    db.execute(
                        """INSERT INTO research_experiments
                           (id,lab_id,sequence,title,hypothesis,state,specification_json,
                            launch_job_id,created_at,updated_at)
                           VALUES(?,?,?,?,?,'launch_queued',?,?,?,?)""",
                        (
                            experiment_id, lab["id"], sequence,
                            action["experiment_title"], action["hypothesis"],
                            canonical_json(specification), job["id"], now, now,
                        ),
                    )
                db.execute(
                    """UPDATE research_labs
                       SET current_experiment_id=?,todo_json=?,next_activation_at=?,updated_at=?
                       WHERE id=?""",
                    (
                        experiment_id, canonical_json(todo),
                        self._activation_due(now),
                        now, lab["id"],
                    ),
                )
                self._close_activation_row(db, activation_id, now)
                self.store._event(db, "research_experiment", experiment_id, "research.experiment_launched", actor, {
                    "job_id": job["id"], "hypothesis": action["hypothesis"],
                })
            self._post(lab["thread_id"], decision["message"], actor=actor)
            return {"status": "complete", "action": kind, "experiment_id": experiment_id, "job_id": job["id"]}
        return self._conclude_and_rollover(lab, activation_id, todo, decision, actor=actor)

    def _record_experiment_and_close_activation(
        self, lab: dict[str, Any], activation_id: str, experiment_id: str,
        specification: dict[str, Any], job_id: str, todo: dict[str, Any],
        message: str, *, actor: str, event_type: str,
        event_payload: dict[str, Any],
    ) -> None:
        now = utc_now()
        with self.store.transaction() as db:
            if db.execute(
                "SELECT id FROM research_experiments WHERE id=?", (experiment_id,),
            ).fetchone() is None:
                sequence = db.execute(
                    "SELECT COUNT(*)+1 FROM research_experiments WHERE lab_id=?", (lab["id"],),
                ).fetchone()[0]
                db.execute(
                    """INSERT INTO research_experiments
                       (id,lab_id,sequence,title,hypothesis,state,specification_json,
                        launch_job_id,created_at,updated_at)
                       VALUES(?,?,?,?,?,'launch_queued',?,?,?,?)""",
                    (
                        experiment_id, lab["id"], sequence, specification["title"],
                        specification["hypothesis"], canonical_json(specification),
                        job_id, now, now,
                    ),
                )
            db.execute(
                """UPDATE research_labs
                   SET current_experiment_id=?,todo_json=?,next_activation_at=?,updated_at=?
                   WHERE id=?""",
                (
                    experiment_id, canonical_json(todo),
                    self._activation_due(now),
                    now, lab["id"],
                ),
            )
            self._close_activation_row(db, activation_id, now)
            self.store._event(
                db, "research_experiment", experiment_id, event_type, actor, event_payload,
            )
        self._post(lab["thread_id"], message, actor=actor)

    def _conclude_and_rollover(
        self, lab: dict[str, Any], activation_id: str, todo: dict[str, Any],
        decision: dict[str, Any], *, actor: str,
    ) -> dict[str, Any]:
        action = decision["action"]
        next_goal = action["next_campaign_goal"]
        next_title = action["next_campaign_title"]
        if next_goal and "Mycelium" in lab["goal"] and "Mycelium" not in next_goal:
            next_goal = "Mycelium: " + next_goal
        if not next_goal or not next_title:
            raise SafetyError("campaign conclusion must define the next campaign's goal and title")
        next_number = int(lab["campaign_number"]) + 1
        # Display numbering may restart for a new research lineage. Preserve old
        # records and derive successor identities from the parent, not the number.
        lineage = uuid.uuid5(uuid.NAMESPACE_URL, "mycelium:research-successor:" + lab["id"]).hex
        next_id = f"campaign-{next_number}-{_slug(next_title)}-{lineage}-v1"
        next_lab_id = f"research-lab-{next_number}-{lineage}"
        next_thread = f"thread-{uuid.uuid5(uuid.NAMESPACE_URL, next_lab_id)}"
        metadata = research_campaign_metadata(next_goal)
        active = self.store.active_config()
        validate_campaign_contract(
            metadata["campaign_contract"], active["payload"]["resolved"]["campaign_modes"],
        )
        now = utc_now()
        with self.store.transaction() as db:
            if db.execute("SELECT 1 FROM campaigns WHERE id=?", (next_id,)).fetchone():
                raise ConflictError(f"next research campaign already exists: {next_id}")
            db.execute(
                "UPDATE campaigns SET state='closed',updated_at=? WHERE id=?",
                (now, lab["campaign_id"]),
            )
            db.execute(
                "UPDATE research_labs SET state='concluded',todo_json=?,updated_at=?,concluded_at=? WHERE id=?",
                (canonical_json(todo), now, now, lab["id"]),
            )
            self._close_activation_row(db, activation_id, now)
            db.execute(
                """INSERT INTO campaigns
                   (id,name,state,config_snapshot_id,objective,metadata_json,created_at,updated_at)
                   VALUES(?,?,'active',?,?,?,?,?)""",
                (next_id, f"Campaign {next_number} — {next_title}", active["id"], next_goal, canonical_json(metadata), now, now),
            )
            db.execute(
                """INSERT INTO message_threads
                   (id,subject,state,created_by,created_at,updated_at)
                   VALUES(?,?,'open',?,?,?)""",
                (next_thread, f"Campaign {next_number} — {next_title}", actor, now, now),
            )
            opening = (
                f"Campaign {lab['campaign_number']} is finished, and Campaign {next_number} "
                "is ready.\n\n"
                f"The question: {next_title}\n\n"
                "I’ll begin after the scheduled break. Updates here will explain what "
                "we tried, what we learned, and what remains uncertain."
            )
            db.execute(
                "INSERT INTO thread_messages(id,thread_id,sender,body,created_at) VALUES(?,?,'sol',?,?)",
                (f"message-{uuid.uuid4()}", next_thread, opening, now),
            )
            db.execute(
                """INSERT INTO research_labs
                   (id,campaign_id,campaign_number,thread_id,state,goal,heartbeat_seconds,
                    todo_json,next_activation_at,created_at,updated_at)
                   VALUES(?,?,?,?,'active',?,?,?,?,?,?)""",
                (
                    next_lab_id, next_id, next_number, next_thread, next_goal,
                    int(lab["heartbeat_seconds"]), canonical_json(todo),
                    self._activation_due(now), now, now,
                ),
            )
            db.execute("UPDATE research_operator_messages SET lab_id=? WHERE lab_id=? AND delivered_at IS NULL", (next_lab_id, lab["id"]))
            if db.execute("SELECT 1 FROM research_operator_messages WHERE lab_id=? AND delivered_at IS NULL", (next_lab_id,)).fetchone():
                db.execute("UPDATE research_labs SET next_activation_at=? WHERE id=?", (now, next_lab_id))
            self.store._event(db, "campaign", lab["campaign_id"], "campaign.research_concluded", actor, {
                "report": action["campaign_report"], "successor_campaign_id": next_id,
            })
            self.store._event(db, "research_lab", next_lab_id, "research_lab.commissioned", actor, {
                "campaign_id": next_id, "campaign_number": next_number,
                "thread_id": next_thread, "heartbeat_seconds": self._pacing_seconds(),
            })
        self._post(lab["thread_id"], decision["message"], actor=actor)
        return {"status": "complete", "action": "conclude_campaign", "next_campaign_id": next_id}

    def _complete_activation(
        self, lab: dict[str, Any], activation_id: str, todo: dict[str, Any],
        message: str, *, actor: str, operator_request: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now()
        with self.store.transaction() as db:
            db.execute(
                """UPDATE research_labs
                   SET todo_json=?,next_activation_at=?,updated_at=? WHERE id=?""",
                (
                    canonical_json(todo),
                    workflow_wake.complete(db, activation_id, self._activation_due(now)),
                    now, lab["id"],
                ),
            )
            self._close_activation_row(db, activation_id, now)
            if operator_request is not None:
                db.execute("INSERT OR REPLACE INTO research_operator_requests(lab_id,activation_id,request_json,created_at) VALUES(?,?,?,?)",
                           (lab["id"], activation_id, canonical_json(operator_request), now))
                # Publish the question in the same commit as its waiting state.
                message_id = f"message-{uuid.uuid5(uuid.NAMESPACE_URL, activation_id + ':operator-request')}"
                inserted = db.execute("INSERT OR IGNORE INTO thread_messages(id,thread_id,sender,body,created_at) VALUES(?,?,'sol',?,?)",
                                      (message_id, lab["thread_id"], message, now))
                if inserted.rowcount:
                    db.execute("UPDATE message_threads SET updated_at=? WHERE id=?", (now, lab["thread_id"]))
                    self.store._event(db, "message_thread", lab["thread_id"], "thread.message_added", actor,
                                      {"message_id": message_id, "sender": "sol", "notify_on_call": False})
        if operator_request is None:
            self._post(lab["thread_id"], message, actor=actor)

    @staticmethod
    def _close_activation_row(db: Any, activation_id: str, now: str) -> None:
        # Acknowledge only the exact input snapshot of a successfully applied decision.
        # Replies received in flight and failed attempts remain pending across restarts.
        row = db.execute("SELECT a.lab_id,j.input_json FROM research_activations a LEFT JOIN jobs j ON j.id=a.decision_job_id WHERE a.id=?", (activation_id,)).fetchone()
        if row is not None:
            payload = json.loads(row["input_json"]) if row["input_json"] else {}
            for message in payload.get("operator_messages", []):
                db.execute("UPDATE research_operator_messages SET delivered_at=?,activation_id=? WHERE message_id=? AND lab_id=? AND delivered_at IS NULL",
                           (now, activation_id, message["id"], row["lab_id"]))
            db.execute("DELETE FROM research_operator_requests WHERE lab_id=?", (row["lab_id"],))
            if db.execute("SELECT 1 FROM research_operator_messages WHERE lab_id=? AND delivered_at IS NULL LIMIT 1", (row["lab_id"],)).fetchone():
                db.execute("UPDATE research_labs SET next_activation_at=? WHERE id=?", (now, row["lab_id"]))
        db.execute(
            "UPDATE research_activations SET status='complete',updated_at=?,finished_at=? WHERE id=?",
            (now, now, activation_id),
        )

    def _fail_activation(
        self, lab: dict[str, Any], activation_id: str, message: str, *, actor: str,
        failure: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now()
        recorded_failure = dict(failure or {})
        recorded_failure.setdefault("message", message)
        recorded_failure["user_message"] = message
        with self.store.transaction() as db:
            db.execute(
                """UPDATE research_activations
                   SET status='failed',failure_json=?,updated_at=?,finished_at=? WHERE id=?""",
                (canonical_json(recorded_failure), now, now, activation_id),
            )
            db.execute(
                "UPDATE research_labs SET next_activation_at=?,updated_at=? WHERE id=?",
                (
                    self._activation_due(now),
                    now, lab["id"],
                ),
            )
        self._post(lab["thread_id"], message, actor=actor, sender="mission_hub")

    def _record_coordinator_failure(self, lab: dict[str, Any], exc: Exception, *, actor: str) -> None:
        activation = self._pending_activation(lab["id"])
        if activation is not None:
            self._fail_activation(
                lab, activation["id"],
                (
                    "Mission Hub could not execute the requested step. The researcher will receive "
                    "the diagnostic and can revise the request, repair the helper, or act directly."
                ),
                actor=actor,
                failure={
                    "class": "deterministic_specification",
                    "code": "research_coordinator_error",
                    "message": f"{type(exc).__name__}: {exc}",
                },
            )

    def _set_observation(self, activation_id: str, value: dict[str, Any], *, status: str) -> None:
        with self.store.transaction() as db:
            db.execute(
                "UPDATE research_activations SET status=?,observation_json=?,updated_at=? WHERE id=?",
                (status, canonical_json(value), utc_now(), activation_id),
            )

    def _pacing_seconds(self) -> int:
        settings = LabStore(self.store, self.bundle).active_settings(self.bundle)
        return int(settings["orchestration"]["strategic_boundary_cooldown_seconds"])

    def _sync_pacing(self, *, actor: str) -> None:
        """Apply saved pacing to existing labs without restarting their quiet period."""
        seconds = self._pacing_seconds()
        with self.store.transaction() as db:
            for row in db.execute("SELECT * FROM research_labs WHERE state='active'").fetchall():
                pacing_key = f"research_workflow_pacing:{row['id']}"
                applied = db.execute("SELECT value FROM metadata WHERE key=?", (pacing_key,)).fetchone()
                if applied is not None and int(applied["value"]) == seconds:
                    continue
                last = db.execute(
                    "SELECT id,finished_at FROM research_activations WHERE lab_id=? "
                    "AND finished_at IS NOT NULL ORDER BY sequence DESC LIMIT 1",
                    (row["id"],),
                ).fetchone()
                due = row["next_activation_at"]
                if last is not None:
                    workflow_wake.ensure(db)
                    cycle = db.execute("SELECT a.cycle,r.finished_at FROM workflow_activations a JOIN research_activations r ON r.id=a.cycle WHERE a.id=?", (last["id"],)).fetchone()
                    due = strategic_available_at(last["finished_at"], seconds)
                    if cycle:
                        db.execute("UPDATE workflow_cycles SET due=? WHERE id=?", (due, cycle["cycle"]))
                elif due > row["created_at"] or db.execute(
                    "SELECT 1 FROM research_labs WHERE concluded_at=? AND id!=?",
                    (row["created_at"], row["id"]),
                ).fetchone() is not None:
                    # A successor campaign inherits the preceding turn's cooldown.
                    due = strategic_available_at(row["created_at"], seconds)
                db.execute(
                    "UPDATE research_labs SET heartbeat_seconds=?,next_activation_at=?,updated_at=? WHERE id=?",
                    (max(60, seconds), due, utc_now(), row["id"]),
                )
                db.execute(
                    "INSERT INTO metadata(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (pacing_key, str(seconds)),
                )
                self.store._event(db, "research_lab", row["id"], "research.pacing_updated", actor, {
                    "heartbeat_seconds": seconds, "next_activation_at": due,
                })

    def _activation_due(self, finished_at: str) -> str:
        """Wait the configured Campaign pacing interval after every research turn."""
        return strategic_available_at(finished_at, self._pacing_seconds())

    def _current_experiment(self, lab: dict[str, Any]) -> dict[str, Any] | None:
        experiment_id = lab.get("current_experiment_id")
        if not experiment_id:
            return None
        with self.store._connect() as db:
            row = db.execute(
                "SELECT * FROM research_experiments WHERE id=?", (experiment_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError(experiment_id)
        result = dict(row)
        result["specification"] = json.loads(result.pop("specification_json"))
        result_json = result.pop("result_json")
        result["result"] = json.loads(result_json) if result_json else None
        return result

    def _available_datasets(self) -> list[dict[str, Any]]:
        result = [{
            "id": "builtin:foundation-visual-3022-v1",
            "name": "foundation-visual-3022-v1",
            "kind": "builtin_bootstrap",
            "modality": "multimodal",
            "format": "frozen 3,022 word / 30,220 image concept blocks",
            "byte_size": None,
            "sha256": "e1d760e264717d05676076429a2e13e46cd05da6d8376169feaad579121ac2fb",
            "constraints": "One declared-order epoch; bound with complete sessions and ten-image concept blocks.",
        }]
        with self.store._connect() as db:
            rows = db.execute(
                """SELECT a.id,a.kind,a.sha256,a.byte_size,a.manifest_json
                   FROM artifacts a
                   WHERE a.kind IN ('research_dataset','corpus') AND a.lifecycle!='deleted'
                     AND EXISTS(
                       SELECT 1 FROM artifact_locations l
                       WHERE l.artifact_id=a.id AND l.machine_id=? AND l.available=1
                     )
                   ORDER BY a.created_at,a.id""",
                (self.trainbox_machine,),
            ).fetchall()
        for row in rows:
            manifest = json.loads(row["manifest_json"])
            if row["kind"] == "corpus":
                if manifest.get("schema_version") != "mycelium_corpus_artifact_v1":
                    continue
                adapter = {"modality": "text", "archive": "none", "format": "jsonl"}
            else:
                adapter = manifest.get("adapter", {})
            result.append({
                "id": row["id"],
                "name": manifest.get("dataset_name", row["id"]),
                "kind": row["kind"],
                "modality": adapter.get("modality", "text"),
                "format": f"{adapter.get('archive', 'none')}:{adapter.get('format', 'unknown')}",
                "byte_size": int(row["byte_size"]),
                "sha256": row["sha256"],
                "constraints": "Immutable registered bytes; bound by records per epoch, epochs, and deterministic order policy.",
            })
        return result

    def _available_control_experiments(self) -> list[dict[str, Any]]:
        """Return only completed organism runs that can legally be controls."""
        with self.store._connect() as db:
            rows = db.execute(
                """SELECT experiment.id,experiment.title,experiment.sequence,
                          experiment.specification_json,lab.campaign_number
                   FROM research_experiments AS experiment
                   JOIN research_labs AS lab ON lab.id=experiment.lab_id
                   WHERE experiment.state='succeeded'
                   ORDER BY lab.campaign_number DESC,experiment.sequence DESC,
                            experiment.id DESC"""
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            specification = json.loads(row["specification_json"])
            if specification.get("kind") != "organism_experiment":
                continue
            result.append({
                "id": row["id"],
                "title": row["title"],
                "campaign_number": int(row["campaign_number"]),
                "intervention_type": specification.get("intervention_type"),
                "dataset_id": specification.get("dataset_id"),
                "order_seed": specification.get("order_seed"),
            })
            if len(result) == 128:
                break
        return result

    def _dataset(self, dataset_id: str) -> dict[str, Any]:
        matches = [item for item in self._available_datasets() if item["id"] == dataset_id]
        if len(matches) != 1:
            raise SafetyError(f"selected research dataset is not available on Trainbox: {dataset_id}")
        return matches[0]

    def _validate_control_experiment(
        self, _lab_id: str, intervention_type: str, control_experiment_id: str | None,
    ) -> None:
        if control_experiment_id is None:
            if intervention_type != "baseline":
                raise SafetyError("a non-baseline experiment requires an exact control lineage")
            return
        with self.store._connect() as db:
            row = db.execute(
                """SELECT state,specification_json FROM research_experiments
                   WHERE id=?""",
                (control_experiment_id,),
            ).fetchone()
        if row is None or row["state"] != "succeeded":
            raise SafetyError("control experiment is not a completed research experiment")
        if json.loads(row["specification_json"]).get("kind") != "organism_experiment":
            raise SafetyError("control lineage must name a completed organism experiment")

    def _continuation_plan(
        self, resume: bool, control_experiment_id: str | None, *,
        dataset_id: str, controls: dict[str, Any], order_policy: str,
        order_seed: int, max_sessions: int | None,
        max_events_per_session: int | None,
        visual_representation: str = 'learned_16', image_learning: bool = True,
        fixed_evaluation_sha256: str | None = None,
    ) -> dict[str, Any] | None:
        """Resolve an explicit resume request to the predecessor storage root."""

        if not resume:
            return None
        if control_experiment_id is None:
            raise SafetyError("resume requires an exact control experiment")
        with self.store._connect() as db:
            row = db.execute(
                """SELECT state,specification_json,result_json
                   FROM research_experiments WHERE id=?""",
                (control_experiment_id,),
            ).fetchone()
        if row is None or row["state"] != "succeeded" or not row["result_json"]:
            raise SafetyError("resume requires a completed predecessor result")
        specification = json.loads(row["specification_json"])
        requested = {
            "dataset_id": dataset_id,
            "controls": normalize_research_controls(controls),
            "order_policy": order_policy,
            "order_seed": order_seed,
            "max_sessions": max_sessions,
            "max_events_per_session": max_events_per_session,
        }
        predecessor = {
            "dataset_id": specification.get("dataset_id"),
            "controls": normalize_research_controls(specification.get("controls") or {}),
            "order_policy": specification.get("order_policy"),
            "order_seed": specification.get("order_seed"),
            "max_sessions": specification.get("max_sessions"),
            "max_events_per_session": specification.get("max_events_per_session"),
        }
        requested.update(visual_representation=visual_representation,
            image_learning=image_learning, fixed_evaluation_sha256=fixed_evaluation_sha256)
        predecessor.update(visual_representation=specification.get('visual_representation') or 'learned_16',
            image_learning=specification.get('image_learning', True),
            fixed_evaluation_sha256=specification.get('fixed_evaluation_sha256'))
        if requested != predecessor:
            raise SafetyError(
                "resume changed frozen dataset, order, bounds, or controls"
            )

        result = json.loads(row["result_json"])
        latest = result.get("latest_snapshot")
        if not isinstance(latest, dict):
            raise SafetyError("resume predecessor lacks a saved snapshot identity")
        boundary = latest.get("boundary")
        progress = latest.get("progress")
        if not isinstance(boundary, dict) or not isinstance(progress, dict):
            raise SafetyError("resume predecessor lacks a complete boundary record")
        organism_id = latest.get("organism_id")
        snapshot_hash = latest.get("snapshot_hash")
        if (
            not isinstance(organism_id, str) or not organism_id
            or not isinstance(snapshot_hash, str) or len(snapshot_hash) != 64
            or progress.get("status") != "complete"
            or progress.get("course_complete") is not True
            or boundary.get("organism_id") != organism_id
            or boundary.get("text_exposures") != progress.get("text_events_consumed")
            or boundary.get("image_exposures") != progress.get("visual_events_consumed")
        ):
            raise SafetyError("resume predecessor boundary is incomplete or inconsistent")
        if fixed_evaluation_sha256:
            from mission_hub.fixed_evaluation_contract import validate_completed
            try: validate_completed(progress)
            except (ValueError, KeyError) as exc: raise SafetyError(str(exc)) from exc
        storage_experiment_id = specification.get(
            "storage_experiment_id", control_experiment_id
        )
        if not isinstance(storage_experiment_id, str) or not re.fullmatch(
            r"experiment-[a-z0-9-]+", storage_experiment_id
        ):
            raise SafetyError("resume predecessor has an invalid storage identity")
        return {
            "control_experiment_id": control_experiment_id,
            "storage_experiment_id": storage_experiment_id,
            "expected_organism_id": organism_id,
            "expected_parent_snapshot_hash": snapshot_hash,
            "expected_text_exposures": int(boundary["text_exposures"]),
            "expected_image_exposures": int(boundary["image_exposures"]),
        }

    def _job(self, job_id: str) -> dict[str, Any]:
        with self.store._connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise NotFoundError(job_id)
            run = db.execute(
                "SELECT * FROM runs WHERE job_id=? ORDER BY attempt DESC LIMIT 1", (job_id,),
            ).fetchone()
        result = dict(row)
        if run is not None:
            result["run_id"] = run["id"] if run["status"] == "succeeded" else None
            result["run_status"] = run["status"]
            result["output"] = json.loads(run["output_json"]) if run["output_json"] else None
            result["failure"] = json.loads(run["failure_json"]) if run["failure_json"] else None
        else:
            result["run_id"] = None
            result["output"] = None
            result["failure"] = None
        return result

    def _set_experiment_state(self, experiment_id: str, state: str) -> None:
        with self.store.transaction() as db:
            db.execute(
                "UPDATE research_experiments SET state=?,updated_at=? WHERE id=?",
                (state, utc_now(), experiment_id),
            )

    def _set_launch_run(self, experiment_id: str, run_id: str) -> None:
        with self.store.transaction() as db:
            db.execute(
                "UPDATE research_experiments SET launch_run_id=?,updated_at=? WHERE id=?",
                (run_id, utc_now(), experiment_id),
            )

    def _finish_experiment(self, experiment_id: str, state: str, result: dict[str, Any]) -> None:
        now = utc_now()
        with self.store.transaction() as db:
            db.execute(
                """UPDATE research_experiments
                   SET state=?,result_json=?,updated_at=?,finished_at=? WHERE id=?""",
                (state, canonical_json(result), now, now, experiment_id),
            )
            row = db.execute("SELECT lab_id FROM research_experiments WHERE id=?", (experiment_id,)).fetchone()
            if row is not None:
                db.execute(
                    "UPDATE research_labs SET current_experiment_id=NULL,updated_at=? WHERE id=?",
                    (now, row["lab_id"]),
                )

    def _observation(
        self, lab: dict[str, Any], experiment: dict[str, Any] | None,
        *, operating_state: str, detail: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "observed_at": utc_now(),
            "operating_state": operating_state,
            "researcher_authority": "operator_delegated",
            "advisories": {
                "running": ["Work is reported active. Consider interference and checkpoint continuity before intervening; the researcher decides."],
                "idle": ["No active work is reported. The researcher chooses the next step or whether to wait."],
                "indeterminate": ["Execution status is unresolved. Missing telemetry is not proof of idle or failed work. Inspect, repair, or proceed using your judgment."],
            }[operating_state],
            "experiment": ({
                "id": experiment["id"], "sequence": experiment["sequence"],
                "title": experiment["title"], "hypothesis": experiment["hypothesis"],
                "state": experiment["state"], "specification": experiment["specification"],
            } if experiment else None),
            "detail": detail or {},
            "heartbeat_seconds": self._pacing_seconds(),
            "pipeline_control": self.store.pipeline_control(),
        }

    def _operator_messages(self, lab_id: str) -> list[dict[str, Any]]:
        with self.store._connect() as db:
            rows = db.execute("""SELECT m.id,m.body,m.created_at,m.thread_id,d.delivered_at
                FROM research_operator_messages d JOIN thread_messages m ON m.id=d.message_id
                WHERE d.lab_id=? ORDER BY (d.delivered_at IS NOT NULL),
                CASE WHEN d.delivered_at IS NULL THEN m.created_at END ASC,
                CASE WHEN d.delivered_at IS NOT NULL THEN m.created_at END DESC,m.id""", (lab_id,)).fetchall()
        selected = []
        used = 0
        for row in rows:
            item = dict(row)
            size = len(item["body"].encode("utf-8"))
            if selected and (len(selected) >= 16 or used + size > 65536):
                break
            selected.append(item)
            used += size
        return selected

    def _recent_reports(self, thread_id: str) -> list[dict[str, str]]:
        with self.store._connect() as db:
            rows = db.execute(
                """SELECT sender,body,created_at FROM thread_messages
                   WHERE thread_id=? AND sender IN ('sol','mission_hub')
                   ORDER BY created_at DESC,id DESC LIMIT 4""", (thread_id,),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def _post(self, thread_id: str, message: str, *, actor: str, sender: str = "sol") -> None:
        LabStore(self.store).add_thread_message(thread_id, message, sender=sender, actor=actor)
