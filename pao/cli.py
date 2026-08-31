import argparse
import json
from pathlib import Path
from typing import Sequence

from pao.domain.result import ExecutionResult
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.workflows.coding import run_verified_coding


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


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m pao.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    code = commands.add_parser("code")
    code.add_argument("--repo", required=True)
    code.add_argument("--goal", required=True)
    code.add_argument("--allowed-path", action="append", required=True)
    code.add_argument("--target-test", required=True)
    code.add_argument("--output", choices=("text", "json"), default="text")
    arguments = parser.parse_args(argv)

    try:
        result = run_verified_coding(
            arguments.goal,
            Path(arguments.repo),
            tuple(arguments.allowed_path),
            arguments.target_test,
        )
    except ValueError as error:
        parser.error(str(error))
    print(render_result(result, output_format=arguments.output))
    if (
        result.execution_status is ExecutionStatus.COMPLETED
        and result.verification_status is VerificationStatus.VERIFIED
    ):
        return 0
    if result.execution_status in {ExecutionStatus.FAILED, ExecutionStatus.ABORTED}:
        return 1
    if result.verification_status is VerificationStatus.VIOLATED:
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
