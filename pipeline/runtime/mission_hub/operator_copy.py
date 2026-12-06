"""Plain-language presentation helpers for The Lab and operational threads.

The control plane keeps exact identifiers, states, and provider output in its
durable records.  These helpers deliberately translate only the small amount
of text shown to a person who is checking whether the Lab is healthy.
"""

from __future__ import annotations

import re
from typing import Any


TECHNICAL_DETAILS_HEADING = "Technical details:"


_JOB_NAMES = {
    "operations.respond": "on-call reply",
    "campaign.decide": "campaign planning",
    "research.decide": "research next-step decision",
    "research.code_change": "experiment-tool update",
    "research.dataset_acquire": "dataset download",
    "research.journal_update": "research notes update",
    "model.organism_bootstrap": "Mycelium experiment",
    "model.organism_status": "experiment check",
    "model.train": "Mycelium training",
    "model.evaluate": "checkpoint evaluation",
    "model.chat": "Mycelium reply",
    "visual.generate": "image generation",
    "visual.inspect": "image check",
    "visual.caption": "image captioning",
    "visual.decide": "image review",
    "visual.review": "final image review",
    "corpus.build": "dataset build",
    "corpus.transform": "dataset update",
    "corpus.validate": "dataset check",
}


def plain_job_name(job_type: str | None) -> str:
    """Return a short, sentence-friendly name for a machine job type."""

    value = str(job_type or "work")
    if value in _JOB_NAMES:
        return _JOB_NAMES[value]
    return " ".join(part for part in re.split(r"[._-]+", value) if part) or "work"


_RESEARCH_JARGON = re.compile(
    r"\b(?:activation|artifact|authoritative|bounded|complete[- ]organ|configured maximum|"
    r"control plane|declared order|discriminating|durable|evidence packet|"
    r"falsif(?:y|ication)|handoff|identity[- ]linked|immutable|instrumented|"
    r"knowledge[- ]first|lineage|operator[- ]facing|pre[- ]dispatch|"
    r"producer[- ]consumer|provenance|read[- ]only evaluator|replication|"
    r"runtime boundary|signed[- ]residual|state[- ]contract|telemetry|workflow|"
    r"teacher[- ]forced|expected[- ]history|decodability|decoder[- ]bank|"
    r"unit[- ]norm|positive[- ]norm|"
    r"mechanically verified|[0-9]+[- ](?:element|dimensional)|MF-[0-9]+)\b",
    re.IGNORECASE,
)
_MACHINE_IDENTIFIER = re.compile(
    r"\b(?:job|run|art|dep|cfg|research-activation)-[0-9a-f-]{6,}\b|"
    r"\b[a-z]+(?:\.[a-z_]+|_[a-z][a-z_]+)\b",
    re.IGNORECASE,
)
_VAGUE_RESEARCH_REFERENCE = re.compile(
    r"\b(?:one clear part|the campaign(?:'s|’s) question|what we need|the next step)\b",
    re.IGNORECASE,
)

# Prefer translating Sol's useful sentence over replacing it wholesale.  The
# longer phrases come first so a specific explanation is not broken apart by
# the single-term replacements below it.
_RESEARCH_TRANSLATIONS = (
    (
        re.compile(
            r"concluding the bounded campaign after authoritative evidence review",
            re.IGNORECASE,
        ),
        "finishing the campaign after reviewing the evidence",
    ),
    (
        re.compile(
            r"carrying the read[- ]only evaluator telemetry across the immutable artifact boundary",
            re.IGNORECASE,
        ),
        "making sure the experiment saves the measurement",
    ),
    (
        re.compile(r"where the signed[- ]residual changes", re.IGNORECASE),
        "where a negative value becomes zero",
    ),
    (
        re.compile(r"the trace is still incomplete", re.IGNORECASE),
        "the recording is still incomplete",
    ),
    (
        re.compile(r"short complete[- ]concept run", re.IGNORECASE),
        "short run using a complete example",
    ),
    (
        re.compile(r"producer[- ]consumer handoff", re.IGNORECASE),
        "point where one step passes data to the next",
    ),
    (
        re.compile(r"runtime boundary", re.IGNORECASE),
        "point where one step passes data to the next",
    ),
    (re.compile(r"artifact boundary", re.IGNORECASE), "point where results are saved"),
    (re.compile(r"read[- ]only evaluator", re.IGNORECASE), "measurement check"),
    (re.compile(r"signed[- ]residual", re.IGNORECASE), "negative-value handling"),
    (re.compile(r"complete[- ]concept", re.IGNORECASE), "complete example"),
    (re.compile(r"complete[- ]organ", re.IGNORECASE), "whole system"),
    (re.compile(r"boundary finding", re.IGNORECASE), "result"),
    (re.compile(r"producer[- ]consumer", re.IGNORECASE), "one-step-to-next"),
    (re.compile(r"identity[- ]linked", re.IGNORECASE), "component-by-component"),
    (re.compile(r"configured maximum", re.IGNORECASE), "size limit"),
    (re.compile(r"evidence packet", re.IGNORECASE), "results"),
    (re.compile(r"state[- ]contract", re.IGNORECASE), "status rules"),
    (re.compile(r"pre[- ]dispatch", re.IGNORECASE), "before starting"),
    (re.compile(r"operator[- ]facing", re.IGNORECASE), "shown here"),
    (re.compile(r"knowledge[- ]first", re.IGNORECASE), "research"),
    (re.compile(r"control plane", re.IGNORECASE), "Mission Hub"),
    (re.compile(r"declared order", re.IGNORECASE), "same order"),
    (re.compile(r"falsification", re.IGNORECASE), "disproof"),
    (re.compile(r"falsify", re.IGNORECASE), "disprove"),
    (re.compile(r"replication", re.IGNORECASE), "repeat"),
    (re.compile(r"instrumented", re.IGNORECASE), "monitored"),
    (re.compile(r"authoritative", re.IGNORECASE), "confirmed"),
    (re.compile(r"discriminating", re.IGNORECASE), "useful"),
    (re.compile(r"provenance", re.IGNORECASE), "source"),
    (re.compile(r"telemetry", re.IGNORECASE), "measurements"),
    (re.compile(r"activation", re.IGNORECASE), "check"),
    (re.compile(r"artifact", re.IGNORECASE), "saved result"),
    (re.compile(r"immutable", re.IGNORECASE), "saved"),
    (re.compile(r"bounded", re.IGNORECASE), "small"),
    (re.compile(r"durable", re.IGNORECASE), "saved"),
    (re.compile(r"handoff", re.IGNORECASE), "transfer"),
    (re.compile(r"lineage", re.IGNORECASE), "history"),
    (re.compile(r"trace", re.IGNORECASE), "recorded measurements"),
    (re.compile(r"workflow", re.IGNORECASE), "process"),
)


def _compact_message(message: Any) -> str:
    return " ".join(str(message or "").split())


def _translate_research_update(message: Any) -> str:
    value = _compact_message(message)
    for pattern, replacement in _RESEARCH_TRANSLATIONS:
        value = pattern.sub(replacement, value)
    return _compact_message(value)


def research_update_is_plain(message: Any) -> bool:
    """Check whether a generated research update is suitable for the thread.

    This is intentionally conservative.  A rejected presentation is not a
    rejected scientific decision: callers use a deterministic summary while
    retaining the original model text in the decision record.
    """

    value = _compact_message(message)
    if not value or len(value) > 420 or len(value.split()) > 60:
        return False
    if (
        _RESEARCH_JARGON.search(value)
        or _MACHINE_IDENTIFIER.search(value)
        or _VAGUE_RESEARCH_REFERENCE.search(value)
    ):
        return False
    return True


def present_research_update(decision: dict[str, Any], campaign_number: int) -> tuple[str, bool]:
    """Return the visible update and whether a fallback replaced Sol's prose."""

    if decision.get("action", {}).get("kind") == "request_operator":
        from .research_conversation import render_operator_request
        return render_operator_request(decision["action"].get("operator_request")), False
    update = decision.get("operator_update")
    if isinstance(update, dict):
        fields = ("question", "change", "meaning", "next_step")
        # A style heuristic must not erase the entire explanation. The model
        # has already separated the reader's account from technical provenance.
        # Validate its shape here; improve wording through the writing contract.
        def readable_field(value: Any) -> bool:
            return isinstance(value, str) and bool(value.strip()) and len(value) <= 600

        if all(readable_field(update.get(key)) for key in fields) and (
            update.get("action_needed") is None or readable_field(update.get("action_needed"))
        ):
            sections = [f"{label}: {_compact_message(update[key])}" for key, label in (
                ("question", "The question"), ("change", "What happened"),
                ("meaning", "What this tells us"), ("next_step", "Next"),
            )]
            if update.get("action_needed"):
                sections.append("Your help is needed: " + _compact_message(update["action_needed"]))
            details = "Original update: " + str(decision.get("message") or "")
            details += "\n\nResearch notes: " + str(decision.get("rationale") or "")
            return "\n\n".join(sections) + "\n\n" + TECHNICAL_DETAILS_HEADING + "\n" + details, False

    generated = _compact_message(decision.get("message"))
    if research_update_is_plain(generated):
        return generated, False

    translated = _translate_research_update(generated)
    if translated != generated and research_update_is_plain(translated):
        return translated, True

    action = decision.get("action") or {}
    kind = action.get("kind")
    fallbacks = {
        "wait": (
            "The current experiment is still running. I’m leaving it alone and will "
            "check again at the next update."
        ),
        "inspect_state": (
            "I can’t yet confirm whether the current experiment has finished. I’m "
            "checking its status before starting anything else."
        ),
        "ask_for_advice": (
            "I’m getting a second opinion before choosing the next experiment. I’ll "
            "make the final decision after I compare the suggestions."
        ),
        "acquire_dataset": (
            "I need new source material for the next experiment, so I’m downloading "
            "and checking it now."
        ),
        "launch_experiment": (
            "I’m starting the experiment described in the campaign notes. I’ll post "
            "what it tested and what happened when it finishes."
        ),
        "modify_code": (
            "I’m changing the experiment tools, but the research assistant’s explanation was not clear "
            "enough to show here. The exact reason remains in the campaign notes."
        ),
        "conclude_campaign": (
            f"Campaign {campaign_number} is closing. Its research summary was not clear "
            "enough to display; this does not establish that the question was answered."
        ),
    }
    summary = fallbacks.get(
        kind,
        "The research assistant chose an action, but its explanation was not clear enough to show here. "
        "The exact decision remains in the campaign notes.",
    )
    if generated:
        summary = generated
    return summary + "\n\n" + TECHNICAL_DETAILS_HEADING + "\n" + str(decision.get("message") or "") + "\n\n" + str(decision.get("rationale") or ""), True


def plain_research_failure(
    failure: dict[str, Any] | None, *, paused: bool = False,
) -> str:
    """Describe a failed Sol check without exposing transport vocabulary."""

    failure = failure or {}
    code = str(failure.get("code") or "")
    detail = str(failure.get("message") or "")
    oversized = code == "research_decision_context_too_large" or "envelope" in detail.lower()
    attempts = int(failure.get("compaction_attempts") or 0)
    if oversized and attempts:
        message = (
            f"The research assistant’s update was still too large after the Lab tried {attempts} smaller "
            "versions. This check has failed instead of being left stuck."
        )
    elif oversized:
        message = (
            "The request sent to the research assistant was too large. The Lab stopped this check and "
            "marked it failed instead of leaving it stuck."
        )
    else:
        message = (
            "The research assistant couldn’t choose the next step because the Lab hit an internal error. "
            "This check is marked failed and will be tried again at the next scheduled update."
        )
    if paused:
        message += " No new work will start while the Lab is paused."
    return message
