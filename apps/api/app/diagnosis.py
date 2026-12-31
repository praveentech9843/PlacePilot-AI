"""Derive observations from a single finalized result and its frozen submission."""
from collections import Counter, defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import evaluation, scoring
from app.assessment_models import Allocation, Attempt, Job, Receipt, Response, Result, Section
from app.blueprint import PER_FORM, TIMING
from app.diagnosis_models import Finding
from app.errors import ApiError
from app.inventory import developer_pilot

RULE = "placepilot-diagnosis-v1-proposed"


def unavailable():
    return ApiError(409, "diagnosis_unavailable", "A complete, verified result is required for diagnosis.")


def current_result(db: Session, attempt: Attempt) -> Result:
    if attempt.state != "evaluated":
        raise unavailable()
    receipt = db.get(Receipt, attempt.id)
    job = db.get(Job, attempt.id)
    result = db.scalar(select(Result).where(Result.attempt_id == attempt.id).order_by(Result.version.desc()))
    if (not receipt or not job or job.state != "done" or not result
            or result.input_revision != receipt.revision or receipt.revision != attempt.revision
            or result.policy != attempt.policy or attempt.policy != scoring.POLICY.version
            or attempt.policy_digest != scoring.policy_digest()):
        raise unavailable()
    return result


def legacy_items(db, rows, answers, skills):
    # Older results saved aggregates. Reuse objective comparison only, without running code.
    objective = evaluation.objective(db, [row for row in rows if row[0].format == "mcq"], answers)
    items = {str(key): {"outcome": outcome} for key, outcome in objective.outcomes.items()}
    for question, family, _ in rows:
        if question.format == "coding":
            evidence = skills[family.section, family.skill]
            if sum(evidence[k] for k in ("correct", "incorrect", "unanswered")) != 1:
                raise unavailable()
            outcome = next(k for k in ("correct", "incorrect", "unanswered") if evidence[k])
            items[str(question.id)] = {"outcome": outcome, "marks": evidence["marks"],
                                       "verdict": "unanswered" if outcome == "unanswered" else "unknown"}
    return items


def verify_totals(items, evidence):
    counts = Counter(item["outcome"] for item in items)
    if set(counts) - {"correct", "incorrect", "unanswered"}:
        raise unavailable()
    if any(counts[key] != evidence[key] for key in ("correct", "incorrect", "unanswered")):
        raise unavailable()
    if (sum(Decimal(str(item["marks"])) for item in items) != Decimal(str(evidence["marks"]))
            or sum(item["maximum"] for item in items) != evidence["maximum"]):
        raise unavailable()


def collect(db: Session, attempt: Attempt, result: Result):
    allocations = db.scalars(select(Allocation).where(Allocation.attempt_id == attempt.id)
                             .order_by(Allocation.ordinal, Allocation.position)).all()
    windows = {s.ordinal: s for s in db.scalars(select(Section).where(Section.attempt_id == attempt.id))}
    if len(windows) != len(TIMING) or any(not s.closed_at or not s.deadline for s in windows.values()):
        raise unavailable()
    rows = evaluation.resolve(db, [a.question_id for a in allocations], PER_FORM)
    families = {q.id: f for q, f, _ in rows}
    history = defaultdict(list)
    for response in db.scalars(select(Response).join(Allocation, Allocation.id == Response.allocation_id)
                               .where(Allocation.attempt_id == attempt.id).order_by(Response.revision)):
        if response.revision >= result.input_revision:
            raise unavailable()
        history[response.allocation_id].append(response)
    answers = {item.question_id: history[item.id][-1].option_position for item in allocations if history[item.id]}
    skills = {(s["section"], s["skill"]): s for s in result.evidence["skills"]}
    items = result.evidence.get("items")
    if items is None:
        items = legacy_items(db, rows, answers, skills)
    if set(items) != {str(a.question_id) for a in allocations}:
        raise unavailable()
    by_section = defaultdict(list)
    by_skill = defaultdict(list)
    for allocation in allocations:
        family = families[allocation.question_id]
        window = windows[allocation.ordinal]
        if window.code != family.section:
            raise unavailable()
        saved = history[allocation.id]
        if any(not window.opened_at <= row.saved_at < window.deadline or row.saved_at > window.closed_at
               for row in saved):
            raise unavailable()
        item = items[str(allocation.question_id)]
        outcome = item["outcome"]
        coding = window.code == "A3g"
        values = [r.code if coding else r.option_position for r in saved]
        has_answer = bool(values and (values[-1] or "").strip()) if coding else bool(values and values[-1] is not None)
        if has_answer != (outcome != "unanswered"):
            raise unavailable()
        maximum = scoring.POLICY.coding_marks if coding else scoring.POLICY.objective_marks
        marks = Decimal(str(item["marks"])) if coding else Decimal(int(outcome == "correct"))
        verdict = item.get("verdict") if coding else None
        if (not 0 <= marks <= maximum or (outcome == "unanswered" and marks != 0)
                or (outcome == "correct") != (marks == maximum)
                or verdict in ("infrastructure_failure", "pending")):
            raise unavailable()
        observation = dict(
            allocation=str(allocation.id), position=allocation.position, outcome=outcome,
            revision=saved[-1].revision if saved else None, marks=str(marks), maximum=maximum,
            changes=sum(a != b for a, b in zip(values, values[1:])), verdict=verdict,
        )
        by_section[window.code].append(observation)
        by_skill[window.code, family.skill].append(observation)
    if set(by_skill) != set(skills) or set(by_section) != set(result.evidence["sections"]):
        raise unavailable()
    for key, values in by_skill.items():
        verify_totals(values, skills[key])
    for code, values in by_section.items():
        verify_totals(values, result.evidence["sections"][code])
    total = result.evidence["totals"]
    verify_totals([i for group in by_section.values() for i in group], total)
    if result.marks != Decimal(str(total["marks"])) or result.percentage != result.marks:
        raise unavailable()
    return by_section, by_skill, windows


def skill_finding(items):
    counts = Counter(item["outcome"] for item in items)
    answered = counts["incorrect"] + counts["correct"]
    if answered >= 3 and counts["incorrect"] >= 2:
        return ("practice", "Multiple incorrect answers in this skill on this drive.",
                "Revisit this skill first and check each reasoning step.")
    if answered >= 3 and counts["correct"] == answered:
        return ("strength", "All answered items in this skill were correct.",
                "Maintain this skill with occasional practice.")
    if answered < 3:
        return ("insufficient", "Too few answered families for a pattern.",
                "Gather more evidence before prioritizing this skill.")
    return ("isolated", "One incorrect answer among the answered families.",
            "Review the isolated error and check the method.")


def generate(db: Session, attempt: Attempt, result: Result):
    try:
        sections, skills, windows = collect(db, attempt, result)
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        raise unavailable() from error
    findings = []

    def add(kind, section, skill, items, interpretation, uncertainty, priority, expired=None):
        findings.append(Finding(
            attempt_id=attempt.id, result_version=result.version, rule=RULE, kind=kind,
            scope=section + "/" + (skill or ""), section=section, skill=skill, evidence_count=len(items),
            observations={"items": items, "expired": expired}, interpretation=interpretation,
            uncertainty=uncertainty, priority=priority,
        ))

    for (section, skill), items in sorted(skills.items()):
        if section == "A3g":
            item = items[0]
            if item["outcome"] == "unanswered":
                interpretation = "No code was submitted for this task."
                priority = "Try a complete Python solution before judging this skill."
            elif item["outcome"] == "correct":
                interpretation = "The solution earned full marks."
                priority = "Maintain this skill by checking edge cases."
            else:
                interpretation = "The solution earned partial credit." if Decimal(item["marks"]) else "The solution earned zero marks."
                priority = "Check the input format, boundary conditions and output."
            add("coding", section, skill, items, interpretation,
                "One task provides limited evidence. Execution details may be unavailable for older results.", priority)
        else:
            kind, interpretation, priority = skill_finding(items)
            uncertainty = "A single drive cannot establish a cause or a persistent difficulty."
            if developer_pilot(db):
                uncertainty += " The pilot skill classification awaits human review."
            add(kind, section, skill, items, interpretation, uncertainty, priority)

    for window in windows.values():
        items = sections[window.code]
        missed = [item for item in items if item["outcome"] == "unanswered"]
        expired = window.closed_at == window.deadline
        if missed or expired:
            add("completion", window.code, None, items,
                "The section reached its deadline." if expired else "The section closed before its deadline.",
                "The closing time alone cannot explain omissions or time spent per item.",
                "Practise pacing with timed checkpoints." if expired and missed else
                "Check for unanswered items before closing." if missed else "Review the section timing.",
                expired)
        changed = [item for item in items if item["changes"]]
        if changed:
            add("changes", window.code, None, changed, "Saved answers changed during this section.",
                "The saved revisions show changes without explaining their cause.",
                "Check the reasoning behind changes during review.")
    return sorted(findings, key=lambda f: (f.section, f.scope, f.kind))


def findings_for(db: Session, attempt: Attempt, result: Result):
    # The owner lookup holds the attempt lock. Older versions remain available for audit only.
    rows = db.scalars(select(Finding).where(Finding.attempt_id == attempt.id,
                                            Finding.result_version == result.version, Finding.rule == RULE)
                      .order_by(Finding.section, Finding.scope, Finding.kind)).all()
    if rows:
        return rows
    rows = generate(db, attempt, result)
    db.add_all(rows)
    db.flush()
    return rows
