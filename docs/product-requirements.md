# Product requirements

## Intended outcome

A student preparing for a particular company and role should be able to answer three questions after a drive.

1. Which parts of the simulation went well, and where did I lose opportunities?
2. What evidence supports that finding, and what should I practice next?
3. When I tried new material under comparable conditions, what changed?

The first audience is students preparing for TCS India. The initial profile and its limitations are in the [evidence register](tcs-evidence.md). Other companies should be possible through separate reviewed profiles. Only TCS is in initial scope.

The student owns their work and chooses their preparation target. A content reviewer verifies employer claims, practice material and evaluation rules. A service operator handles availability and corrections. Neither role needs routine access to students' private responses. A dedicated staff portal is outside the initial release.

## Functional requirements for the complete student journey

These requirements describe the intended product. The [plan](implementation-plan.md) controls delivery. Product choices beyond the requested workflow and stack are proposed defaults.

| ID | Capability | Required behavior and observable outcome |
| --- | --- | --- |
| R01 | Account and privacy | Register, sign in, recover access, sign out and return across devices. Show what is stored and why. Allow access to personal data, correction of preferences, AI consent withdrawal and account deletion. Deny access to another student's work. |
| R02 | Target selection | Choose a company, specific hiring program and role or preparation goal. Display cohort, source, date, status, applicable stages and uncertainties before confirmation. Save the goal. Changing it leaves prior work attached to its original target. |
| R03 | Evidence and content | Publish only reviewed, versioned facts and authorized material. Each item needs an origin, content family, skill, difficulty band, answer key or rubric, explanation and review status. Separate assessment inventory from practice. Block incomplete profiles and allow students to report issues. |
| R04 | Drive briefing | Show timing, order, accessibility options, device requirements, navigation, submission, recovery and scoring rules. Explain differences from employer practice. Check inventory and required services before starting. Require explicit confirmation to start time. |
| R05 | Placement simulation | Support timed sections, question navigation within the active section, flagging, answer changes, coding where required, save acknowledgments, reconnection and final submission. Lock closed sections. Withhold keys, coaching and feedback during the drive. |
| R06 | Round-wise evaluation | Show the status of each stage and its constituent sections. Link finalized counts, time observations and rubric outcomes to the student's saved work and the applicable rule. Provide permitted explanations and a review channel. Keep pending, interrupted, unassessed and invalid work distinct. |
| R07 | Failure diagnosis | Identify observed mistakes, omissions and pacing signals by skill. Link each finding to the underlying evidence, label possible explanations as hypotheses and indicate uncertainty. Let students dispute a finding or supply context. Insufficient evidence prompts a fresh check. |
| R08 | Personal AI mentorship | With explicit consent, explain finalized findings in plain language, answer follow-ups and propose actions suited to the goal, time budget and history. Link advice to evidence and reviewed resources. Let the student accept, edit or dismiss suggestions. Always provide a useful non-AI route. |
| R09 | Targeted preparation | Turn selected findings into an editable plan of skill-specific tasks with rationale, estimated effort, completion condition and next action. Save task state and practice feedback. Separate self-reported completion from demonstrated improvement. |
| R10 | Fresh reassessment | Offer a targeted skill check or a comparable full drive. Show scope and comparison limits before starting. Reserve unseen material atomically, link the new attempt to its baseline and never overwrite it. If material runs out, offer practice or a later retry. |
| R11 | Continuous progress | Update the dashboard after each relevant activity. Provide dated history, filters by target and skill, drill-down to evidence, outstanding tasks and a next step. Compare only compatible finalized work. Handle a first visit, a single baseline and a change of target explicitly. |
| R12 | Interview preparation | Offer optional reflection on the selected skill after the integrated test. Use reviewed practice prompts and a transparent checklist. Keep personal notes and self-ratings separate from objective results. Skipping this activity cannot suppress test feedback. |
| R13 | Corrections and recovery | Accept issue reports for sources, content and evaluations. Track review status. Suspend affected new uses, preserve prior evidence, explain corrections and recompute dependent views when a result is superseded. An outage cannot create a result. |

## Evaluation and diagnosis contract

**Phase 5 integrity requirements for R04–R06.** Strict placement drive mode uses server deadlines, locked sections, fullscreen monitoring and tab visibility detection. Explain configurable warnings in the briefing and record activity by attempt. A tab switch or network interruption alone never justifies an automatic cheating label. Flexible learning permits self-paced practice and feedback without strict monitoring. Keep learning activity distinct from drive results.

Enforce one active assessment session per student. Randomize eligible questions within the approved blueprint and shuffle options only where their order carries no meaning. Preserve the assigned order for recovery and grade by stable identifiers on the server. Keep answer keys private.

**Evidence first.** Use submitted responses, server timestamps and verified evaluation outputs. The following are proposed practice measurements. No employer pass threshold is assumed.

| Measure | Definition | Limit |
| --- | --- | --- |
| Coverage | Answered items divided by assigned items for a completed scope | Show omissions separately. Do not treat an interrupted scope as completed. |
| Objective accuracy | Correct answers divided by answered, conclusively graded objective items | Show numerator and denominator. Withhold a final figure while required grading is pending. An empty denominator is unavailable. |
| Coding evidence | Checks satisfied out of applicable checks, using the pinned evaluator and rubric | Report compilation and execution outcomes separately. Infrastructure errors require retry or invalidation. Do not expose hidden tests. |
| Time and pacing | Server-observed elapsed section time, deadline closures and unanswered items | Elapsed time can include interruptions. It cannot establish attention or motivation. |
| Interview reflection | Checklist entries and notes supplied by the student | No automatic score, ranking or hiring verdict. |

Show separate measures by part and skill. Do not combine unlike measures into a single readiness score. A finalized result can include unanswered items. A submitted drive without assessable answers yields no accuracy or diagnosis of skill level.

For diagnosis, group evidence by reviewed skill tags. Show isolated misses as observations. Only flag a recurring difficulty when independent item families meet a documented, reviewed evidence rule. Show the evidence count and rule version. Until that rule exists, withhold recurring labels. Offer pacing practice after a deadline with unfinished work, while allowing the student to flag a disruption. Never infer a personal trait or a reason an employer rejected someone.

## Quality and release requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| Q01 | Truth and traceability | Follow any hiring claim to its scoped source and any reported metric to submitted evidence. Empty histories contain no invented examples. |
| Q02 | Privacy and control | Verify ownership on every private read and write. Minimize collection, separate consent from account creation, redact logs and verify export and deletion against an approved retention policy. |
| Q03 | Reliability | Refresh, duplicate submission, reconnect, worker restart and provider failure must preserve acknowledged work and prevent duplicate results. Restore an isolated backup before release. |
| Q04 | Accessibility | Target WCAG 2.2 AA. Test keyboard-only operation, focus, screen reader announcements, zoom, narrow screens and text equivalents for charts. Offer disclosed adjusted timing and keep comparisons compatible. |
| Q05 | Performance | Proposed pilot budgets at agreed load are a 95th percentile below one second for answer acknowledgment and below two seconds for dashboard API reads. Measure separately from asynchronous grading and AI. Confirm load before treating budgets as release gates. |
| Q06 | Maintainability and operations | Use the specified stack, documented API contracts, reviewed migrations, versioned content, repeatable tests, redacted diagnostics and a recovery procedure. A profile change must not require rewriting the simulation engine. |

## Product measures

Evaluate these only from actual, authorized activity. Define the reporting window and cohort with each report, suppress identifying breakdowns and display no estimate when the denominator is empty.

- **Drive completion** measures finalized full drives divided by started full drives, with interruptions disclosed separately.
- **Preparation follow-through** measures students completing a linked task among students accepting a plan.
- **Reassessment uptake** measures students completing a fresh linked check among those with an eligible baseline and available inventory. Report inventory blocks separately.
- **Learning change** compares same-skill measures within eligible pairs, with sample sizes, scope and direction visible. A change does not establish causality or hiring chances.

## Boundaries

No employer account integration, applications, eligibility certification, selection predictions, recruiting, live exam assistance, proctoring, public leaderboards or fabricated social proof. No imported histories. No claim of exact exam replication. Additional companies, paid plans, institutional dashboards and voice or video interviews need separate scoping.
