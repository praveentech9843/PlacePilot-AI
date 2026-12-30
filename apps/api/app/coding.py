"""Compare one isolated case at a time. Never pass expected outputs to the container."""
from dataclasses import dataclass
from decimal import Decimal

from app import runner
from app.scoring import POLICY


@dataclass(frozen=True)
class CodingResult:
    status: str
    marks: Decimal | None
    passed: int
    total: int


def compare(output: bytes, expected: str) -> bool:
    try:
        actual = output.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return actual.replace("\r\n", "\n").rstrip("\n") == expected.replace("\r\n", "\n").rstrip("\n")


def evaluate_cases(source: str, cases: list[dict]) -> CodingResult:
    """Internal primitive used for approved questions and private reference verification."""
    total = len(cases)
    if not cases or any(not isinstance(c, dict) or not isinstance(c.get("stdin"), str) or not isinstance(c.get("expected"), str)
                        for c in cases):
        return CodingResult("infrastructure_failure", None, 0, total)
    passed = 0
    failures = []
    for case in cases:
        run = runner.run_case(source, case["stdin"])
        if run.status == "infrastructure_failure":
            return CodingResult(run.status, None, 0, total)
        if run.status != "completed":
            failures.append(run.status)
        elif compare(run.output, case["expected"]):
            passed += 1
        else:
            failures.append("wrong_answer")
    return CodingResult(failures[0] if failures else "accepted", POLICY.partial(passed, total), passed, total)
