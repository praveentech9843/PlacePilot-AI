"""Versioned PlacePilot practice policy. Human approval is required for release."""
import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path

from app.database import API_DIR


@dataclass(frozen=True)
class PracticePolicy:
    version: str = "placepilot-practice-v1"
    objective_count: int = 60
    objective_marks: int = 1
    coding_count: int = 2
    coding_marks: int = 20
    maximum: int = 100
    case_weights: str = "equal"
    rounding: str = "half-up-2-per-problem"
    comparison: str = "utf8-lf-trim-terminal-newlines"

    def partial(self, passed: int, count: int) -> Decimal:
        if count < 1 or not 0 <= passed <= count:
            raise ValueError("Invalid case counts")
        return (Decimal(self.coding_marks) * passed / count).quantize(Decimal("0.01"), ROUND_HALF_UP)


POLICY = PracticePolicy()
APPROVAL = API_DIR.parents[1] / ".private" / "4b" / "policy-review.json"


def policy_digest() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def policy_reviewed() -> bool:
    """Read a private operator-maintained record, bound to the exact policy revision."""
    try:
        record = json.loads(APPROVAL.read_text(encoding="utf8"))
        return (record["version"] == POLICY.version and record["sha256"] == policy_digest()
                and record["decision"] == "approved"
                and all(isinstance(record[k], str) and record[k].strip() for k in ("reviewer", "evidence")))
    except (OSError, ValueError, TypeError, KeyError):
        return False
