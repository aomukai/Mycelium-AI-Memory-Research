"""Durable scheduling policy for temporary provider outages.

Provider routing gets the first chance to use another configured model only for
the failure classes allowed by that route.  This module applies after the route
stops: it distinguishes a service outage from a configuration or credential
problem and keeps the exact job in a quiet probe loop without spending repair
authority.
"""

from __future__ import annotations

from typing import Any

from .config import ConfigBundle


PROVIDER_OUTAGE_WAIT_SECONDS = 20 * 60
PROVIDER_OUTAGE_FAILURE_CODES = frozenset({
    "provider_capability_unavailable",
    "provider_rate_limited",
    "provider_timeout",
    "resource_temporarily_unavailable",
})

_CONFIGURATION_MARKERS = (
    "credential",
    "configured responder model or provider is disabled",
    "configured route contains a disabled model or provider",
    "unsupported provider",
    "unsupported responder provider",
    "modality",
    "attachment contract",
)

_PROVIDER_MARKERS = (
    "provider",
    "codex",
    "model is at capacity",
    "selected model is at capacity",
    "rate limit",
    "too many requests",
    "http 5",
    "server error",
    "upstream",
    "request failed",
    "failed to connect",
    "connection",
    "stream disconnected",
    "timed out",
    "timeout",
)


def is_provider_backed_job(bundle: ConfigBundle, job_type: str) -> bool:
    definition = bundle.jobs.get(job_type)
    if definition is None:
        return False
    route = bundle.routes.get(definition.get("provider_route", ""))
    return bool(route and route.get("enabled") and route.get("ordered_model_ids"))


def is_provider_outage_failure(
    bundle: ConfigBundle,
    job_type: str,
    failure: dict[str, Any] | None,
) -> bool:
    """Return whether a failed provider-backed call should wait and probe.

    Missing credentials, disabled routes, and unsupported integrations require
    a configuration/operator correction and must still terminate normally.
    Broad ``resource_temporarily_unavailable`` failures need a provider marker
    because the same code is also used for local filesystem and process errors.
    """

    if not failure or not is_provider_backed_job(bundle, job_type):
        return False
    code = str(failure.get("code") or "")
    failure_class = str(failure.get("class") or "")
    if (
        code not in PROVIDER_OUTAGE_FAILURE_CODES
        or failure_class not in {
            "operational_transient", "capability_transient", "rate_limited",
        }
    ):
        return False
    message = str(failure.get("message") or "").lower()
    if any(marker in message for marker in _CONFIGURATION_MARKERS):
        return False
    if code in {"provider_rate_limited", "provider_timeout"}:
        return True
    return any(marker in message for marker in _PROVIDER_MARKERS)
