import json

from pao.domain.result import ExecutionResult


def render_result(result: ExecutionResult, *, output_format: str = "text") -> str:
    card = result.result_card
    fields = {
        "result": card.result,
        "reason": card.reason,
        "verification": card.verification,
        "impact": card.impact,
        "next_action": card.next_action,
    }
    if output_format == "json":
        return json.dumps(fields)
    if output_format != "text":
        raise ValueError(f"Unsupported output format: {output_format}")
    return "\n".join(
        (
            f"Result: {card.result}",
            f"Reason: {card.reason}",
            f"Verification: {card.verification}",
            f"Impact: {card.impact}",
            f"Next action: {card.next_action or 'none'}",
        )
    )
