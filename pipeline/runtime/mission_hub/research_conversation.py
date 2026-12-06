"""Human-only questions with enough context to answer in the Lab conversation."""
from .errors import SafetyError

REQUEST_FIELDS = ("question", "why_human", "context", "recommended_default")


def validate_operator_request(request):
    if not isinstance(request, dict) or any(
        not isinstance(request.get(key), str) or not request[key].strip()
        for key in REQUEST_FIELDS
    ):
        raise SafetyError("A human request needs a question, why human input is necessary, inline context and a recommended default.")
    if any(len(request[key]) > 12000 for key in REQUEST_FIELDS):
        raise SafetyError("Human request exceeds the inline context limit.")


def render_operator_request(request):
    validate_operator_request(request)
    return "\n\n".join((
        request["question"],
        "Why I need your input: " + request["why_human"],
        request["context"],
        "My recommendation: " + request["recommended_default"],
        "Reply here when convenient. I’ll wait without sending reminders.",
    ))
