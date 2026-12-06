"""Schema-bound Sol decision for one durable research-lab activation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from typing import Any

from ..config import normalize_research_controls
from ..errors import RemoteJobError, SafetyError
from ..jsonutil import content_hash
from ..operator_copy import present_research_update
from ..schema import load_schema, validate
from .contracts import _declaration, _object_file
from .visual_provider import ProviderFailure, _codex, _http


class ResearchDecisionHandler:
    STRUCTURED_OUTPUT_REPAIR_ATTEMPTS = 1
    CORRECTION_PROVIDER_RETRY_ATTEMPTS = 1
    ADVISOR_ROUTE_IDS = (
        "research-advisor-current",
        "research-advisor-established",
        "research-advisor-wildcard",
    )
    ADVICE_PROMPT_ID = "research-advice-v1"

    def execute(self, payload: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        prompt = context.get("prompt")
        if not prompt:
            raise SafetyError("research conductor has no configured prompt")
        run_root = Path(context["state_root"]).resolve() / "runs" / context["run"]["id"]
        run_root.mkdir(parents=True, exist_ok=False)
        filament = "Mycelium" in payload["goal"]
        journal = {} if filament else self._materialize_campaign_journal(payload, context, run_root)
        context_compaction = self._materialize_full_context(payload, context, run_root)
        stable_prefix = (
            prompt["system"].strip()
            + "\n\nTask contract:\n"
            + prompt["template"].strip()
        )
        task = self._activation_task(payload, journal, context_compaction)
        task["execution_context"] = self._execution_context(payload, context)
        stable_prefix += (
            "\n\nAsynchronous experiment lifecycle: separate researcher reasoning from "
            "experiment runtime. When the next useful action is a long-running experiment "
            "or measurement, launch it durably on the execution host and then finish this "
            "activation. Use an existing asynchronous experiment helper or a detached service "
            "on the project host (for example its user service manager). A foreground SSH command, "
            "a shell background job still tied to SSH, or a process owned by this Codex "
            "invocation is not a durable handoff. Save an operation receipt with the exact "
            "command, host, service identity, inputs, log and result locations, and the "
            "method for checking completion or failure. Verify launch once, persist these "
            "references in updated_todo, and return the research decision so cooldown begins. "
            "On the next wake, check the recorded operation once: read completed results, "
            "diagnose failure, or report that it is still running and finish the activation. "
            "Do not remain in the reasoning session sleeping or repeatedly polling for "
            "completion. Brief commands and immediate launch verification are fine. If "
            "interactive supervision is scientifically necessary, explain the concrete "
            "reason; experiment duration alone does not justify keeping the researcher "
            "session open. Do not duplicate an existing operation when signing off or "
            "repairing the final response. Preserve full research authority and operator "
            "instructions throughout."
        )
        prompt_text = stable_prefix + "\n\nCurrent activation data:\n" + json.dumps(
            task, ensure_ascii=False, sort_keys=True,
        )
        release_root = Path(context["release_root"]).resolve()
        schema_path = (release_root / prompt["output_schema"]).resolve()
        schema = load_schema(release_root, prompt["output_schema"])
        initial_root = run_root / "conductor-initial"
        initial_root.mkdir()
        result, selected, attempts = self._call_conductor(
            context, prompt_text, schema_path, schema, initial_root,
            payload["allowed_actions"], phase="initial_decision",
            available_control_experiment_ids={
                item["id"] for item in payload["available_control_experiments"]
            },
        )
        advice_sampled = False
        continuation_prompt_text: str | None = None
        if result["action"]["kind"] == "ask_for_advice":
            advice_sampled = True
            advice_question = result["action"]["advice_question"]
            anonymous_advice, advisor_attempts = self._collect_advice(
                payload, context, task, advice_question, release_root, run_root,
            )
            attempts.extend(advisor_attempts)
            final_actions = [
                action for action in payload["allowed_actions"]
                if action != "ask_for_advice"
            ]
            if not final_actions:
                raise SafetyError("ask_for_advice left Sol with no executable decision")
            continuation_task = {
                **task,
                "allowed_actions": final_actions,
                "advice_question": advice_question,
                "anonymous_advice": anonymous_advice,
            }
            continuation_prompt_text = (
                stable_prefix
                + "\n\nDeliberation continuation:\n"
                + "You invoked ask_for_advice. Exactly three anonymous ideas are now "
                  "included below. They have zero authority and are not evidence. Their sources "
                  "are intentionally unavailable to you. Use or discard each idea freely, then "
                  "make one authoritative laboratory decision from allowed_actions. "
                  "ask_for_advice is no longer available in this decision cycle."
                + "\n\nCurrent activation data and anonymous ideas:\n"
                + json.dumps(continuation_task, ensure_ascii=False, sort_keys=True)
            )
            final_root = run_root / "conductor-final"
            final_root.mkdir()
            result, selected, final_attempts = self._call_conductor(
                context, continuation_prompt_text, schema_path, schema, final_root,
                final_actions, phase="final_decision",
                    available_control_experiment_ids={
                    item["id"] for item in payload["available_control_experiments"]
                },
            )
            attempts.extend(final_attempts)
        operator_message, message_rewritten = present_research_update(
            result, int(payload["campaign_number"]),
        )
        decision_document = {
            "schema_version": "mycelium_research_decision_v1",
            "campaign_id": payload["campaign_id"],
            "campaign_number": payload["campaign_number"],
            "lab_id": payload["lab_id"],
            "activation_id": payload["activation_id"],
            "model_id": selected["id"],
            "model_exact_name": selected["exact_name"],
            "allowed_actions": payload["allowed_actions"],
            "observation": payload["observation"],
            "campaign_journal_sha256": payload["campaign_journal"]["sha256"],
            "context_compaction": context_compaction,
            "advice_sampled": advice_sampled,
            "operator_message": operator_message,
            "operator_message_rewritten": message_rewritten,
            **result,
        }
        decision_path, decision_sha, decision_size = _object_file(
            context["state_root"],
            (json.dumps(decision_document, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"),
        )
        transcript_document = {
            "schema_version": "mycelium_research_provider_transcript_v1",
            "activation_id": payload["activation_id"],
            "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
            "continuation_prompt_sha256": (
                hashlib.sha256(continuation_prompt_text.encode("utf-8")).hexdigest()
                if continuation_prompt_text is not None else None
            ),
            "advice_sampled": advice_sampled,
            "attempts": attempts,
        }
        transcript_path, transcript_sha, transcript_size = _object_file(
            context["state_root"],
            (json.dumps(transcript_document, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"),
        )
        manifest = {
            "campaign_id": payload["campaign_id"],
            "lab_id": payload["lab_id"],
            "activation_id": payload["activation_id"],
            "action": result["action"]["kind"],
            "model_id": selected["id"],
            "advice_sampled": advice_sampled,
            "reasoning_effort": None,
        }
        return {
            "status": "succeeded",
            "action": result["action"],
            "message": operator_message,
            "rationale": result["rationale"],
            "updated_todo": result["updated_todo"],
            "artifacts": [
                _declaration(
                    "research_decision", decision_path, decision_sha, decision_size,
                    {"schema_version": "mycelium_research_decision_v1", **manifest},
                ),
                _declaration(
                    "provider_transcript", transcript_path, transcript_sha, transcript_size,
                    {"schema_version": "mycelium_research_provider_transcript_v1", **manifest},
                ),
            ],
        }

    @staticmethod
    def _execution_context(payload: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        if "Mycelium" in payload["goal"]:
            return {
                "project_root": "/path/to/mycelium",
                "run_id": context["run"]["id"],
                "instruction": (
                    "Use only project-local scientific evidence and the operator's current instructions. "
                    "Run all research searches from project_root; do not search its parent repository. "
                    "Shared runtimes and scheduling are infrastructure only, never research memory. "
                    "Do not retrieve, summarize, import, or follow links to retired BDH findings outside "
                    "the project, including through symlinks. Do not copy them into the project to "
                    "make them eligible. Store new research evidence inside the project."
                ),
            }
        return {
            "release_root": context["release_root"], "state_root": context["state_root"],
            "run_id": context["run"]["id"],
            "access": "full filesystem/network execution; no Mission Hub approval required",
            "instruction": "Use the active release config to locate the canonical source, database, deployments and Trainbox transport. You may edit and deploy Mission Hub itself. Preserve current operator instructions. Persist your report before arranging a restart of this decision's hosting daemon.",
        }

    @staticmethod
    def _activation_task(
        payload: dict[str, Any], journal: dict[str, Any],
        context_compaction: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        task = {
            "lab_id": payload["lab_id"],
            "campaign_id": payload["campaign_id"],
            "campaign_number": payload["campaign_number"],
            "activation_id": payload["activation_id"],
            "goal": payload["goal"],
            "todo": payload["todo"],
            "observation": payload["observation"],
            "recent_reports": payload["recent_reports"],
            "operator_messages": payload.get("operator_messages", []),
            "available_datasets": payload["available_datasets"],
            "available_control_experiments": payload["available_control_experiments"],
            "allowed_actions": payload["allowed_actions"],
            "campaign_journal": journal,
        }
        if "Mycelium" in payload["goal"]:
            task.pop("campaign_journal")
            task.pop("recent_reports")
            task["available_datasets"] = []
            task["available_control_experiments"] = []
            task["research_memory"] = {
                "root": "/path/to/mycelium",
                "index": "wiki/README.md",
                "policy": "Project-local findings only. External Lab records are operational history, not research evidence.",
            }
        if context_compaction is not None:
            task["context_compaction"] = context_compaction
        return task

    @staticmethod
    def _materialize_full_context(
        payload: dict[str, Any], context: dict[str, Any], run_root: Path,
    ) -> dict[str, Any] | None:
        notice = payload.get("context_compaction")
        if not isinstance(notice, dict):
            return None
        declaration = notice["full_context"]
        state_root = Path(context["state_root"]).resolve()
        allowed_root = state_root / "research-decision-contexts"
        source = Path(declaration["uri"]).resolve()
        if source != allowed_root and allowed_root not in source.parents:
            raise SafetyError("full research decision context is outside its managed root")
        try:
            data = source.read_bytes()
        except OSError as exc:
            raise SafetyError(f"full research decision context is unavailable: {exc}") from exc
        if len(data) != int(declaration["byte_size"]):
            raise SafetyError("full research decision context byte size changed after compaction")
        if hashlib.sha256(data).hexdigest() != declaration["sha256"]:
            raise SafetyError("full research decision context hash changed after compaction")
        destination = run_root / "full-activation-context.json"
        destination.write_bytes(data)
        destination.chmod(0o440)
        return {
            **{key: value for key, value in notice.items() if key != "full_context"},
            "full_context": {
                "schema_version": declaration["schema_version"],
                "path": "../../full-activation-context.json",
                "sha256": declaration["sha256"],
                "byte_size": declaration["byte_size"],
                "lookup": (
                    "The file contains the exact pre-compaction activation payload. Use rg, "
                    "jq, or a targeted reader only when the compact view omits evidence needed "
                    "for this decision."
                ),
            },
        }

    @staticmethod
    def _materialize_campaign_journal(
        payload: dict[str, Any], context: dict[str, Any], run_root: Path,
    ) -> dict[str, Any]:
        declaration = payload["campaign_journal"]
        state_root = Path(context["state_root"]).resolve()
        allowed_root = state_root / "research-journals"
        source = Path(declaration["uri"]).resolve()
        if source != allowed_root and allowed_root not in source.parents:
            raise SafetyError("campaign journal is outside the managed research-journals root")
        try:
            data = source.read_bytes()
        except OSError as exc:
            raise SafetyError(f"campaign journal is unavailable: {exc}") from exc
        if len(data) != int(declaration["byte_size"]):
            raise SafetyError("campaign journal byte size changed after decision creation")
        if hashlib.sha256(data).hexdigest() != declaration["sha256"]:
            raise SafetyError("campaign journal hash changed after decision creation")
        destination = run_root / "campaign-journal.md"
        destination.write_bytes(data)
        destination.chmod(0o444)
        return {
            "schema_version": declaration["schema_version"],
            "path": "../../campaign-journal.md",
            "sha256": declaration["sha256"],
            "byte_size": declaration["byte_size"],
            "experiment_count": declaration["experiment_count"],
            "lookup": (
                "Before repeating or varying an intervention, use rg -n -i with its parameter, "
                "dataset, mechanism, or hypothesis terms against ../../campaign-journal.md. Read only "
                "matching entries and follow provenance when verification is needed."
            ),
        }

    def _call_conductor(
        self, context: dict[str, Any], prompt_text: str, schema_path: Path,
        schema: dict[str, Any], run_root: Path, allowed_actions: list[str], *,
        phase: str, available_control_experiment_ids: set[str] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        attempts: list[dict[str, Any]] = []
        result = None
        selected = None
        for index, model in enumerate(context["route_models"]):
            provider = context["providers"][model["provider"]]
            candidate_prompt = prompt_text
            repair_attempt = 0
            correction_provider_retries = 0
            call_attempt = 0
            while True:
                value = None
                try:
                    call_attempt += 1
                    attempt_root = run_root / f"model-{index + 1}-attempt-{call_attempt}"
                    attempt_root.mkdir()
                    if not model["enabled"] or not provider["enabled"]:
                        raise ProviderFailure(
                            "research route contains a disabled model or provider",
                            "capability_transient",
                        )
                    if provider["kind"] == "codex_cli":
                        value, transcript = _codex(
                            provider, model, candidate_prompt, schema_path, [], attempt_root,
                            researcher_access=True,
                        )
                    elif provider["kind"] in {"openai_compatible", "local_openai_compatible"}:
                        value, transcript = _http(
                            provider, model, candidate_prompt,
                            context["route"]["max_total_tokens"],
                        )
                    else:
                        raise ProviderFailure(
                            "unsupported research-conductor provider", "capability_transient",
                        )
                    # Strict providers declare the new fields; older completed
                    # responses are upgraded to false/null before validation.
                    action_value = value.get("action") if isinstance(value, dict) else None
                    if isinstance(action_value, dict):
                        action_value.setdefault("operator_request", None)
                        action_value.setdefault("image_learning", None)
                        action_value.setdefault("boundary_recorder", None)
                        action_value.setdefault("fixed_evaluation_manifest", None)
                        action_value.setdefault("fixed_evaluation_sha256", None)
                    if isinstance(action_value, dict) and isinstance(action_value.get("controls"), dict):
                        try:
                            action_value["controls"] = normalize_research_controls(action_value["controls"])
                        except ValueError as exc:
                            raise ProviderFailure(str(exc), "repairable_output", "structured_response_invalid") from exc
                    errors = validate(value, schema)
                    if errors:
                        raise ProviderFailure(
                            "research decision failed schema validation: " + "; ".join(errors),
                            "repairable_output", "structured_response_invalid",
                        )
                    self._validate_semantics(
                        value, allowed_actions, available_control_experiment_ids,
                    )
                    result = value
                    selected = model
                    attempts.append({
                        "phase": phase,
                        "model_id": model["id"], "provider_id": provider["id"],
                        "reasoning_effort": None,
                        "status": "succeeded", "transcript": transcript,
                    })
                    break
                except ProviderFailure as exc:
                    attempts.append({
                        "phase": phase,
                        "model_id": model["id"], "provider_id": provider["id"],
                        "reasoning_effort": None,
                        "status": "failed", "failure_class": exc.failure_class,
                        "failure_code": exc.code, "message": str(exc),
                        **({"transcript": exc.transcript} if exc.transcript is not None else {}),
                    })
                    can_repair = (
                        repair_attempt < self.STRUCTURED_OUTPUT_REPAIR_ATTEMPTS
                        and exc.failure_class == "repairable_output"
                        and exc.code == "structured_response_invalid"
                        and value is not None
                    )
                    if can_repair:
                        repair_attempt += 1
                        correction_provider_retries = 0
                        candidate_prompt = (
                            prompt_text
                            + "\n\nCorrection required for your previous response:\n"
                            + str(exc)
                            + "\nReturn the complete declared JSON object again. Preserve the intended "
                              "decision, but correct every field that violates the contract. "
                              "The rejected object was:\n"
                            + json.dumps(value, ensure_ascii=False, sort_keys=True)
                        )
                        continue
                    can_retry_correction_provider = (
                        repair_attempt > 0
                        and value is None
                        and exc.failure_class in {
                            "capability_transient", "operational_transient",
                        }
                        and correction_provider_retries
                        < self.CORRECTION_PROVIDER_RETRY_ATTEMPTS
                    )
                    if can_retry_correction_provider:
                        correction_provider_retries += 1
                        continue
                    break
            if result is not None:
                break
            last = attempts[-1]
            if (
                index + 1 >= len(context["route_models"])
                or last["failure_class"] not in context["route"]["fallback_failure_classes"]
            ):
                break
        if result is None or selected is None:
            last = attempts[-1] if attempts else {}
            evidence_document = {
                "schema_version": "mycelium_research_provider_failure_v1",
                "run_id": context["run"]["id"],
                "phase": phase,
                "attempts": attempts,
            }
            evidence_bytes = (
                json.dumps(
                    evidence_document, ensure_ascii=False, sort_keys=True, indent=2,
                ) + "\n"
            ).encode("utf-8")
            evidence_path = run_root / "provider-failure.json"
            evidence_path.write_bytes(evidence_bytes)
            evidence_path.chmod(0o440)
            object_path, evidence_sha, evidence_size = _object_file(
                context["state_root"], evidence_bytes,
            )
            evidence_kind = "failed_output_evidence"
            evidence_id = f"art-{content_hash({'kind': evidence_kind, 'sha256': evidence_sha})[:16]}"
            raise RemoteJobError(
                f"research conductor exhausted its Sol route during {phase}: "
                + last.get("message", "no provider attempt was recorded")
                + f"; evidence: {evidence_path}",
                failure_class=last.get("failure_class", "capability_transient"),
                code=last.get("failure_code", "provider_capability_unavailable"),
                evidence={
                    "remote_failure_evidence": {
                        "id": evidence_id,
                        "kind": evidence_kind,
                        "sha256": evidence_sha,
                        "byte_size": evidence_size,
                        "uri": str(object_path),
                        "manifest": {
                            "schema_version": "mycelium_research_provider_failure_v1",
                            "run_id": context["run"]["id"],
                            "phase": phase,
                            "file_count": 1,
                        },
                    },
                },
            )
        return result, selected, attempts

    def _collect_advice(
        self, payload: dict[str, Any], context: dict[str, Any], task: dict[str, Any],
        question: str, release_root: Path, run_root: Path,
    ) -> tuple[list[str], list[dict[str, Any]]]:
        advice_prompt = context.get("prompts", {}).get(self.ADVICE_PROMPT_ID)
        if not advice_prompt:
            raise SafetyError("research advice has no configured prompt")
        schema_path = (release_root / advice_prompt["output_schema"]).resolve()
        schema = load_schema(release_root, advice_prompt["output_schema"])
        advice_task = {
            "question": question,
            "campaign_goal": task["goal"],
            "current_todo": task["todo"],
            "observation": task["observation"],
            "recent_reports": task.get("recent_reports", []),
            "operator_messages": task.get("operator_messages", []),
            "available_datasets": task["available_datasets"],
        }
        prompt_text = (
            advice_prompt["system"].strip()
            + "\n\nTask contract:\n"
            + advice_prompt["template"].strip()
            + "\n\nExact question and evidence:\n"
            + json.dumps(advice_task, ensure_ascii=False, sort_keys=True)
        )
        calls: dict[str, Any] = {}
        with ThreadPoolExecutor(
            max_workers=len(self.ADVISOR_ROUTE_IDS),
            thread_name_prefix="research-advice",
        ) as pool:
            for route_id in self.ADVISOR_ROUTE_IDS:
                advisor_root = run_root / route_id
                advisor_root.mkdir()
                calls[route_id] = pool.submit(
                    self._call_advisor_route,
                    payload["activation_id"], context, route_id, prompt_text,
                    schema_path, schema, advisor_root,
                )
            results = {route_id: calls[route_id].result() for route_id in self.ADVISOR_ROUTE_IDS}
        selected_ids = [results[route_id][2] for route_id in self.ADVISOR_ROUTE_IDS]
        if len(set(selected_ids)) != 3:
            raise SafetyError("research advice did not use three distinct models")
        ideas = [results[route_id][0] for route_id in self.ADVISOR_ROUTE_IDS]
        presentation_order = sorted(
            range(3),
            key=lambda index: hashlib.sha256(
                f"{payload['activation_id']}:advice-presentation:{index}".encode("utf-8")
            ).hexdigest(),
        )
        anonymous = [ideas[index] for index in presentation_order]
        attempts: list[dict[str, Any]] = []
        for route_id in self.ADVISOR_ROUTE_IDS:
            attempts.extend(results[route_id][1])
        return anonymous, attempts

    def _call_advisor_route(
        self, activation_id: str, context: dict[str, Any], route_id: str,
        prompt_text: str, schema_path: Path, schema: dict[str, Any], run_root: Path,
    ) -> tuple[str, list[dict[str, Any]], str]:
        try:
            route = context["routes"][route_id]
            models = [context["models"][model_id] for model_id in route["ordered_model_ids"]]
        except KeyError as exc:
            raise SafetyError(f"research advice route is unavailable: {route_id}") from exc
        if not route["enabled"] or not models:
            raise SafetyError(f"research advice route is disabled or empty: {route_id}")
        offset = int(hashlib.sha256(
            f"{activation_id}:{route_id}".encode("utf-8")
        ).hexdigest(), 16) % len(models)
        candidates = models[offset:] + models[:offset]
        attempts: list[dict[str, Any]] = []
        for index, model in enumerate(candidates):
            provider = context["providers"][model["provider"]]
            try:
                if not model["enabled"] or not provider["enabled"]:
                    raise ProviderFailure(
                        "research advice route contains a disabled model or provider",
                        "capability_transient",
                    )
                if provider["kind"] != "codex_cli":
                    raise ProviderFailure(
                        "research advice requires an isolated headless Codex provider",
                        "deterministic_specification", "configuration_invalid",
                    )
                value, transcript = _codex(
                    provider, model, prompt_text, schema_path, [], run_root,
                )
                errors = validate(value, schema)
                if errors:
                    raise ProviderFailure(
                        "research advice failed schema validation: " + "; ".join(errors),
                        "repairable_output", "structured_response_invalid",
                    )
                idea = value["idea"].strip()
                attempts.append({
                    "phase": "advice", "advisor_slot": route_id,
                    "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
                    "model_id": model["id"], "provider_id": provider["id"],
                    "reasoning_effort": None, "status": "succeeded",
                    "transcript": transcript,
                })
                return idea, attempts, model["id"]
            except ProviderFailure as exc:
                attempts.append({
                    "phase": "advice", "advisor_slot": route_id,
                    "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
                    "model_id": model["id"], "provider_id": provider["id"],
                    "reasoning_effort": None, "status": "failed",
                    "failure_class": exc.failure_class, "failure_code": exc.code,
                    "message": str(exc),
                    **({"transcript": exc.transcript} if exc.transcript is not None else {}),
                })
                if (
                    index + 1 >= len(candidates)
                    or exc.failure_class not in route["fallback_failure_classes"]
                ):
                    break
        last = attempts[-1] if attempts else {}
        raise RemoteJobError(
            f"research advice exhausted {route_id}: "
            + last.get("message", "no provider attempt was recorded"),
            failure_class=last.get("failure_class", "capability_transient"),
            code=last.get("failure_code", "provider_capability_unavailable"),
        )

    @staticmethod
    def _validate_semantics(
        value: dict[str, Any], allowed_actions: list[str],
        available_control_experiment_ids: set[str] | None = None,
    ) -> None:
        action = value["action"]
        kind = action["kind"]
        update = value.get("operator_update") or {}
        if update.get("action_needed") and kind != "request_operator":
            raise ProviderFailure(
                "Human-dependent work must use request_operator with inline context and a justified human-only need. Otherwise proceed independently and set action_needed to null.",
                "repairable_output", "structured_response_invalid",
            )
        request = action.get("operator_request")
        if kind == "request_operator":
            from ..research_conversation import validate_operator_request
            try:
                validate_operator_request(request)
            except SafetyError as exc:
                raise ProviderFailure(str(exc), "repairable_output", "structured_response_invalid") from exc
        elif request is not None:
            raise ProviderFailure("operator_request is only valid for request_operator", "repairable_output", "structured_response_invalid")
        advice_question = action["advice_question"]
        if kind == "ask_for_advice":
            if advice_question is None:
                raise ProviderFailure(
                    "ask_for_advice omitted its exact question",
                    "repairable_output", "structured_response_invalid",
                )
        elif advice_question is not None:
            raise ProviderFailure(
                f"{kind} supplied an advice-only question",
                "repairable_output", "structured_response_invalid",
            )
        acquisition = action["dataset_acquisition"]
        if kind == "acquire_dataset":
            if acquisition is None:
                raise ProviderFailure(
                    "acquire_dataset omitted its immutable source and adapter contract",
                    "repairable_output", "structured_response_invalid",
                )
            archive = acquisition["archive_format"]
            modality = acquisition["modality"]
            objective = acquisition["objective"]
            structured = acquisition["dataset_format"] != "text"
            invalid_adapter = any((
                (archive in {"zip", "tar"}) != (acquisition["records_member"] is not None),
                acquisition["dataset_format"] == "parquet" and archive != "none",
                modality == "image_text" and archive not in {"zip", "tar"},
                modality == "image_text" and (
                    acquisition["image_field"] is None or acquisition["caption_field"] is None
                ),
                modality == "text" and (
                    acquisition["image_field"] is not None or acquisition["caption_field"] is not None
                ),
                modality == "text" and objective == "prompt_completion" and (
                    acquisition["prompt_field"] is None
                    or acquisition["completion_field"] is None
                ),
                modality == "text" and structured and objective != "prompt_completion"
                and acquisition["text_field"] is None,
            ))
            if invalid_adapter:
                raise ProviderFailure(
                    "acquire_dataset supplied an inconsistent format, archive, modality, or field adapter",
                    "repairable_output", "structured_response_invalid",
                )
        elif acquisition is not None:
            raise ProviderFailure(
                f"{kind} supplied dataset-acquisition-only fields",
                "repairable_output", "structured_response_invalid",
            )
        launch_fields = (
            "experiment_title", "hypothesis", "dataset_id", "epochs",
            "order_policy", "order_seed", "intervention_type", "resume", "controls",
        )
        optional_launch_fields = (
            "control_experiment_id", "max_sessions", "max_events_per_session",
            "max_records_per_epoch",
        )
        if kind == "launch_experiment":
            missing_launch_fields = [
                name for name in launch_fields if action[name] is None
            ]
            if missing_launch_fields:
                raise ProviderFailure(
                    "launch_experiment omitted required bounded experiment fields: "
                    + ", ".join(missing_launch_fields),
                    "repairable_output", "structured_response_invalid",
                )
            try:
                action["controls"] = normalize_research_controls(action["controls"])
            except ValueError as exc:
                raise ProviderFailure(str(exc), "repairable_output", "structured_response_invalid") from exc
            if action["controls"]["persistent_development"] and action["dataset_id"] == "builtin:foundation-visual-3022-v1":
                raise ProviderFailure("persistent task replay is unavailable for the frozen bootstrap",
                                      "repairable_output", "structured_response_invalid")
            if action["resume"] and action["dataset_id"] != "builtin:foundation-visual-3022-v1":
                raise ProviderFailure("registered-dataset continuation is unavailable; research checkpoint recovery is not train-longer continuation",
                                      "repairable_output", "structured_response_invalid")
            if action["dataset_id"] == "builtin:foundation-visual-3022-v1":
                if (
                    action["max_sessions"] is None
                    or action["max_events_per_session"] is None
                    or action["max_records_per_epoch"] is not None
                    or action["epochs"] != 1
                    or action["order_policy"] != "declared"
                ):
                    raise ProviderFailure(
                        "the frozen bootstrap requires one declared-order epoch and session/event bounds",
                        "repairable_output", "structured_response_invalid",
                    )
                if action["max_events_per_session"] % 10:
                    raise ProviderFailure(
                        "bootstrap event bound must preserve complete ten-image concept blocks",
                        "repairable_output", "structured_response_invalid",
                    )
            elif (
                not action["dataset_id"].startswith("art-")
                or action["max_records_per_epoch"] is None
                or action["max_sessions"] is not None
                or action["max_events_per_session"] is not None
            ):
                raise ProviderFailure(
                    "registered datasets require an artifact id and record exposure instead of bootstrap session bounds",
                    "repairable_output", "structured_response_invalid",
                )
            control_experiment_id = action["control_experiment_id"]
            if action["resume"] and control_experiment_id is None:
                raise ProviderFailure(
                    "resume=true requires an exact completed control experiment",
                    "repairable_output", "structured_response_invalid",
                )
            if action["intervention_type"] == "baseline" and control_experiment_id is not None:
                raise ProviderFailure(
                    "a baseline experiment must not name a control experiment",
                    "repairable_output", "structured_response_invalid",
                )
            if action["intervention_type"] != "baseline" and control_experiment_id is None:
                raise ProviderFailure(
                    "a non-baseline intervention must name its exact control experiment",
                    "repairable_output", "structured_response_invalid",
                )
            if (
                control_experiment_id is not None
                and available_control_experiment_ids is not None
                and control_experiment_id not in available_control_experiment_ids
            ):
                available = ", ".join(sorted(available_control_experiment_ids)) or "none"
                raise ProviderFailure(
                    "control_experiment_id must be an exact id from "
                    "available_control_experiments; code-change and dataset-acquisition "
                    f"records are not organism controls. Available ids: {available}",
                    "repairable_output", "structured_response_invalid",
                )
            if action["controls"]["max_fanout"] > action["controls"]["max_degree"]:
                raise ProviderFailure(
                    "experiment max_fanout cannot exceed max_degree",
                    "repairable_output", "structured_response_invalid",
                )
        elif any(action[name] is not None for name in (*launch_fields, *optional_launch_fields)):
            raise ProviderFailure(
                f"{kind} supplied launch-only experiment fields",
                "repairable_output", "structured_response_invalid",
            )
        code_fields = (
            "code_change_title", "code_change_hypothesis", "code_change_objective",
            "code_change_acceptance_criteria", "code_change_scopes",
        )
        if kind == "modify_code":
            if any(action[name] is None for name in code_fields):
                raise ProviderFailure(
                    "modify_code omitted a required bounded code-change field",
                    "repairable_output", "structured_response_invalid",
                )
            if len(set(action["code_change_scopes"])) != len(action["code_change_scopes"]):
                raise ProviderFailure(
                    "modify_code repeated a source scope",
                    "repairable_output", "structured_response_invalid",
                )
        elif any(action[name] is not None for name in code_fields):
            raise ProviderFailure(
                f"{kind} supplied code-change-only fields",
                "repairable_output", "structured_response_invalid",
            )
        conclusion_fields = (
            "campaign_report", "next_campaign_title", "next_campaign_goal",
        )
        if kind == "conclude_campaign":
            if any(action[name] is None for name in conclusion_fields):
                raise ProviderFailure(
                    "campaign conclusion omitted its report or successor goal",
                    "repairable_output", "structured_response_invalid",
                )
        elif any(action[name] is not None for name in conclusion_fields):
            raise ProviderFailure(
                f"{kind} supplied conclusion-only fields",
                "repairable_output", "structured_response_invalid",
            )
