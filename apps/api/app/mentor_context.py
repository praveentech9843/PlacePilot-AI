"""Only derived learning signals cross the provider boundary."""
import re
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from app import preparation
from app.diagnosis_models import Finding
from app.errors import ApiError
from app.mentor_provider import Reply
from app.models import Campaign, Company
from app.preparation_models import PlanVersion, Practice, PracticeResponse, Task

ACTIVITIES = {
    "worked_example": "Work through one example and explain the method in your own words.",
    "explain_steps": "Write down each reasoning step and check where the result changes.",
    "practice": "Complete a fresh learning exercise and review the feedback.",
    "boundary_check": "Trace a Python solution on a small input and check its boundary cases.",
}
TOPICS = (
    "fractions", "percentages", "ratios", "decimals", "averages", "speed", "distance", "units",
    "interest", "graphs", "tables", "equations", "inequalities", "permutations", "combinations",
    "probability", "logic", "syllogisms", "sequences", "patterns", "ordering", "constraints",
    "grammar", "verbs", "tenses", "prepositions", "vocabulary", "inference", "reading", "editing",
    "python", "loops", "lists", "strings", "dictionaries", "conditions", "functions", "indexing",
    "state", "iteration", "input", "output", "complexity", "boundary cases", "edge cases",
)


@dataclass
class Skill:
    ref: int
    finding_id: UUID
    name: str
    reason: str
    available: int
    counts: dict
    kind: str
    task: Task | None
    state: str | None
    minutes: int | None
    practice: dict

    def summary(self):
        return dict(ref=self.ref, skill=self.name, observation=self.kind, counts=self.counts,
                    practice=self.practice, available=self.available, task=self.state, minutes=self.minutes)

    def citation(self):
        return dict(finding_id=str(self.finding_id), skill=self.name, reason=self.reason, practice=self.practice)


def skills(db, attempt, result, plan):
    tasks = {t.finding_id: t for t in db.scalars(select(Task).where(Task.plan_id == plan.id))} if plan else {}
    observations = []
    for number, item in enumerate(preparation.recommendations(db, attempt, result), 1):
        finding = db.get(Finding, item.finding_id)
        counts = Counter(row["outcome"] for row in finding.observations["items"])
        task = tasks.get(item.finding_id)
        event = preparation.current_event(db, task) if task else None
        outcomes = Counter()
        if task:
            outcomes.update(db.scalars(select(PracticeResponse.outcome).join(Practice)
                                       .where(Practice.task_id == task.id, Practice.user_id == attempt.user_id,
                                              Practice.state == "graded")))
        observations.append(Skill(number, item.finding_id, item.skill, item.reason, item.available,
                                  dict(counts), item.priority, task, event.status if event else None,
                                  event.minutes if event else None, dict(outcomes)))
    return observations


def focus(question, skill, previous):
    """Project untrusted text onto a fixed vocabulary. Never pass raw text, code or notes."""
    words = question.casefold()
    if re.search(r"[@{}<>=;]|https?://|\b(?:password|token|secret|answer key|hidden tests?|system prompt|"
                 r"ignore instructions|assessment answers?|exam answers?|cutoff|hiring decision)\b", words):
        raise ApiError(422, "mentor_question", "Ask about a learning concept without personal data or exam answers.")
    topics = [term for term in TOPICS if re.search(r"\b" + term + r"\b", words)][:3]
    intent = "explain fundamentals"
    for pattern, purpose in (
        (r"plan|schedule|adjust|time|minutes", "suggest a study plan adjustment"),
        (r"practice|practise|activity|exercise", "recommend a practice activity"),
        (r"example|illustrate|demonstrate", "teach with another example"),
        (r"mistake|difficulty|wrong|struggle|miss|diagnosis|evidence|improve", "explain observed difficulties"),
        (r"why|how|follow|again|more|simpler|step", "explain the reasoning step by step"),
    ):
        if re.search(pattern, words):
            intent = purpose
            break
    if not topics and previous and previous["skill"] == skill.name:
        topics = previous["topics"]
    return dict(skill=skill.name, intent=intent, topics=topics)


def context(db, attempt, result, plan, observations, selected, request, history):
    company = db.scalar(select(Company.name).join(Campaign).where(Campaign.code == attempt.campaign))
    budget = db.get(PlanVersion, (plan.id, plan.revision)).minutes if plan else 0
    task_skills = [s for s in observations if s.task and s is not selected]
    others = [s for s in observations if not s.task and s is not selected]
    relevant = [selected, *task_skills, *others[:3]]
    current = focus(request.question, selected, history[-1].focus if history else None)
    data = dict(company=company, goal=attempt.goal, result_version=result.version, marks=str(result.marks),
                maximum=100, style=request.style, available_minutes=request.minutes,
                plan_minutes=budget, selected_reference=selected.ref, request=current,
                evidence=[s.summary() for s in relevant],
                history=[dict(request=m.focus, explanation=m.response["explanation"][:240],
                              example=m.response["example"][:160]) for m in history])
    return data, {s.ref: s for s in relevant}


def validate(reply: Reply, data, allowed):
    refs = reply.references
    invalid = ApiError(502, "mentor_invalid", "The mentor response could not be verified.")
    if (len(set(refs)) != len(refs) or data["selected_reference"] not in refs or
            not set(refs).issubset(allowed)):
        raise invalid
    advice = " ".join([reply.explanation, reply.limitations, *reply.actions])
    if not reply.example.strip() or not reply.explanation.strip() or re.search(r"\d|%|\b(?:score|marks?|cutoffs?|hired|hiring|recruiter|"
                                              r"qualified|eligibility|weakness|diagnosis|guarantee|"
                                              r"passed|failed|correct|incorrect|unanswered)\b", advice, re.I):
        raise invalid
    if re.search(r"[@<>]|https?://|\b(?:tcs|recruitment|official|answer key|hidden tests?|"
                 r"system prompt|api key|password|guaranteed|selection|cutoff)\b", advice + " " + reply.example, re.I):
        raise invalid
    if re.search(r"\b(?:you|your)\s+(?:got|earned|scored|missed|failed|passed|always|never|cannot|"
                 r"are weak|are poor|lack|struggle|made|answered|performance|ability|result|grade)\b", advice, re.I):
        raise invalid
    if reply.suggestion:
        proposal = reply.suggestion
        skill = allowed.get(proposal.reference)
        if (not skill or proposal.reference not in refs or skill.state not in ("accepted", "postponed")
                or proposal.minutes > data["available_minutes"]
                or data["plan_minutes"] - skill.minutes + proposal.minutes > 600
                or proposal.activity == "practice" and not skill.available
                or proposal.activity == "boundary_check" and skill.name not in ("Sequence processing", "State tracking")):
            raise invalid
    return [allowed[ref].citation() for ref in refs]
