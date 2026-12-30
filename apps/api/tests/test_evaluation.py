from decimal import Decimal
from uuid import uuid4

import pytest

from app import coding, evaluation, runner, scoring
from app.blueprint import PER_FORM
from app.coding import evaluate_cases
from app.inventory import summary
from app.publication import CAMPAIGN, VERSION
from app.question_bank import Submission, ingest, transition
from tests.test_bank import db, payload, release


@pytest.fixture
def assignment(db):
    ids = []
    for section, difficulty, skill in PER_FORM:
        data = {**payload(section), "difficulty": difficulty, "skill": skill}
        if section == "A3g":
            data["cases"] = [{"stdin": "", "expected": "1"}]
        ids.append(release(db, data))
    return ids


def test_objective_score_and_evidence(db, assignment):
    ids = assignment[:60]
    result = evaluation.evaluate_objective(db, ids, {ids[0]: 1, ids[1]: 2, ids[2]: None})
    assert (result.totals.correct, result.totals.incorrect, result.totals.unanswered) == (1, 1, 58)
    assert result.totals.marks == 1
    assert result.total_marks == 1 and result.percentage == Decimal("1.67")
    assert result.sections["A3b"].marks == 1
    assert result.skills["A3b", "Arithmetic"].unanswered == 1
    assert all(section.maximum == 15 for section in result.sections.values())
    assert evaluation.evaluate_objective(db, ids, {}).totals.unanswered == 60
    assert evaluation.evaluate_objective(db, ids, dict.fromkeys(ids, 1)).totals.marks == 60
    assert evaluation.evaluate_objective(db, ids, dict.fromkeys(ids, 2)).totals.marks == 0
    for invalid in (True, 0, 3, "1", 1.0):
        with pytest.raises(ValueError):
            evaluation.evaluate_objective(db, ids, {ids[0]: invalid})
    with pytest.raises(ValueError):
        evaluation.evaluate_objective(db, ids, {uuid4(): 1})
    with pytest.raises(ValueError):
        evaluation.evaluate_objective(db, ids[:-1] + ids[:1], {})
    transition(db, ids[0], "withdrawn", "operator", "withdraw")
    with pytest.raises(ValueError):
        evaluation.evaluate_objective(db, ids, {})


def test_draft_and_learning_keys_excluded(db, assignment):
    ids = assignment[:60]
    for scope in ("learning", "assessment"):
        item = {**payload(scope=scope), "skill": "Arithmetic", "difficulty": "easy"}
        key = release(db, item) if scope == "learning" else ingest(db, Submission(**item), "test")
        with pytest.raises(ValueError):
            evaluation.evaluate_objective(db, [key, *ids[1:]], {})


def test_policy_review_gate(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(scoring, "APPROVAL", tmp_path / "review.json")
    assert not scoring.policy_reviewed()
    record = {"version": scoring.POLICY.version, "sha256": "stale", "decision": "approved",
              "reviewer": "test", "evidence": "test"}
    scoring.APPROVAL.write_text(json.dumps(record))
    assert not scoring.policy_reviewed()
    record["sha256"] = scoring.policy_digest()
    scoring.APPROVAL.write_text(json.dumps(record))
    assert scoring.policy_reviewed()


def test_score_and_pending(db, assignment, monkeypatch):
    answers = dict.fromkeys(assignment[:60], 1)
    answers.update(dict.fromkeys(assignment[60:], "technical marker"))
    monkeypatch.setattr(evaluation, "policy_reviewed", lambda: False)
    assert evaluation.evaluate_form(db, assignment, answers).total_marks is None
    monkeypatch.setattr(evaluation, "policy_reviewed", lambda: True)
    monkeypatch.setattr(runner, "verified", lambda: False)
    assert evaluation.evaluate_form(db, assignment, answers).status == "pending"
    monkeypatch.setattr(runner, "verified", lambda: True)
    monkeypatch.setattr(runner, "run_case", lambda *_: runner.Result("completed", b"1\n"))
    result = evaluation.evaluate_form(db, assignment, answers)
    assert result.status == "complete" and result.total_marks == result.percentage == 100
    assert result.sections["A3g"].marks == 40
    assert evaluation.evaluate_form(db, assignment, {}).total_marks == 0
    assert evaluation.evaluate_form(db, assignment, {}).totals.unanswered == 62
    with pytest.raises(ValueError):
        evaluation.evaluate_form(db, assignment, {assignment[-1]: 1})
    monkeypatch.setattr(runner, "run_case", lambda *_: runner.FAILURE)
    result = evaluation.evaluate_form(db, assignment, answers)
    assert result.status == "pending" and result.total_marks is None and result.percentage is None
    assert result.totals.incorrect == 0


def test_partial_marks_and_invalid_coding(db, assignment, monkeypatch):
    monkeypatch.setattr(evaluation, "policy_reviewed", lambda: True)
    monkeypatch.setattr(runner, "verified", lambda: True)
    monkeypatch.setattr(runner, "run_case", lambda *_: runner.Result("completed", b"1"))
    result = evaluation.evaluate_form(db, assignment, {assignment[-1]: "marker", assignment[0]: 1})
    assert result.total_marks == result.percentage == 21
    assert result.totals.unanswered == 60
    with pytest.raises(ValueError):
        evaluation.evaluate_form(db, assignment, {assignment[-1]: "x" * 65537})


def test_mixed_forms_rejected(db, assignment):
    ids = assignment[:60]
    for index, form in enumerate(("A", "B")):
        section, band, skill = list(PER_FORM)[index]
        ids[index] = release(db, {**payload(section), "skill": skill, "difficulty": band, "form": form})
    with pytest.raises(ValueError, match="Mixed"):
        evaluation.evaluate_objective(db, ids, {})


def test_case_comparison_and_rounding(monkeypatch, caplog):
    cases = [{"stdin": str(i), "expected": "private-marker"} for i in range(3)]
    seen = []
    def run(code, stdin):
        seen.append((code, stdin))
        return runner.Result("completed", b"private-marker\r\n" if stdin == "1" else b"wrong")
    monkeypatch.setattr(runner, "run_case", run)
    result = evaluate_cases("marker", cases)
    assert result.status == "wrong_answer" and result.marks == Decimal("6.67")
    assert seen == [("marker", str(i)) for i in range(3)]
    assert "private-marker" not in caplog.text and "private-marker" not in repr(result)
    assert not coding.compare(b"answer ", "answer")
    assert not coding.compare(b"\xff", "answer")
    assert scoring.POLICY.partial(2, 3) == Decimal("13.33")
    assert evaluate_cases("marker", []).marks is None
    assert evaluate_cases("marker", [{}]).marks is None


@pytest.mark.parametrize("status", ["syntax_error", "runtime_error", "time_limit_exceeded",
                                    "memory_limit_exceeded", "infrastructure_failure"])
def test_case_status(monkeypatch, status):
    monkeypatch.setattr(runner, "run_case", lambda *_: runner.Result(status))
    result = evaluate_cases("marker", [{"stdin": "", "expected": "1"}])
    assert result.status == status
    assert result.marks == (None if status == "infrastructure_failure" else 0)


def test_runner_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "PROOF", tmp_path / "missing")
    assert runner.run_case("marker", "") == runner.FAILURE
    monkeypatch.setattr(runner, "verified", lambda: True)
    monkeypatch.setattr(runner, "create", lambda name: None)
    monkeypatch.setattr(runner, "attach", lambda *_: runner.Result("completed", b"1"))
    monkeypatch.setattr(runner, "docker", lambda *_: (_ for _ in ()).throw(OSError()))
    assert runner.run_case("marker", "") == runner.FAILURE


def test_readiness_gates(db, monkeypatch):
    monkeypatch.setattr("app.inventory.recorded_verification", lambda: False)
    monkeypatch.setattr("app.inventory.policy_reviewed", lambda: False)
    state = summary(db, CAMPAIGN, VERSION)
    assert state.evaluator_available and not state.runner_verified and not state.policy_reviewed
    assert not state.content_reviewed and not state.assessment_enabled and state.pair_shortage == 124
