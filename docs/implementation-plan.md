# Phase-wise implementation plan

**Current boundary — Phase 7 only.** Finish the requested phase, verify its exit criteria, report limitations and stop. A completed checklist never starts another phase.

## Phase 0 — Product definition

Deliver the [requirements](product-requirements.md), [evidence register](tcs-evidence.md), [workflow](student-workflow.md), [screens](screens.md), [architecture](architecture.md), this plan and [project instructions](../AGENTS.md).

Exit criteria

- Initial inspection identifies the selected directory and any prior files. The old project remains untouched.
- A reviewer can trace the whole student journey to screens and a delivery phase, including empty states, interruptions, corrections, AI opt-out and reassessment shortages.
- The TCS reference includes primary links, campaign scope, check date, ambiguities and excluded claims. Proposed learning rules remain separate.
- The architecture accounts for all requested technologies. Only documentation exists. No application, database, test data or integrations have been created.

## Phase 1 — Technical foundation

**Goal.** From this directory, a developer can start a minimal web shell and API, verify an isolated PostgreSQL connection, run an empty migration and repeat the checks from the setup guide.

| Order | Proposed change | Acceptance check |
| --- | --- | --- |
| 1 | Inspect runtimes, containers and ports. Create `apps/web`, `apps/api`, `scripts`, configuration examples, locks and a dedicated PostgreSQL Compose volume with separate test storage. | A fresh install follows documented commands. No secret, generated output or reference to an old project database is tracked. |
| 2 | Set up React, TypeScript in strict mode, Vite and Tailwind CSS. Render a minimal PlacePilot AI title and service status. | The production build, type check and lint pass. The shell renders at desktop and narrow widths and distinguishes loading, available and unavailable states. |
| 3 | Create a Python FastAPI app with typed settings and liveness and readiness routes. Establish SQLAlchemy connectivity to a dedicated PostgreSQL database. | Liveness succeeds with the database offline. Readiness returns HTTP 503 for an unavailable or out-of-date database, HTTP 200 when ready, and no sensitive configuration. |
| 4 | Configure Alembic with an empty baseline revision and an explicit migration command. | On an isolated empty database, upgrade to head, downgrade to base and upgrade again. Verify the expected revision and absence of business tables. |
| 5 | Connect the shell to readiness through local development configuration. Add automated checks for startup, healthy and degraded status, and recovery. | Stopping the test database changes readiness and the displayed status. Restoring it and retrying recovers without a page of fabricated data. Backend tests and frontend checks pass. |
| 6 | Document PowerShell setup, environment variables, migration, startup, verification, shutdown and troubleshooting. | Repeat from a clean environment, record actual commands and results, list unresolved issues and stop. |

**Phase 1 verification** is recorded in the [local setup guide](setup.md). Student routes, account models, company data, assessment and integrity features, scoring, AI, workers and deployment belong to later work.

## Later phases

Each phase builds on the preceding foundation. Features that depend on an unavailable later capability remain unavailable with an honest explanation. The full student journey is ready for a pilot only after the release checks.

### Phase 2 — Student accounts and privacy

Phase 2A implements the [account and profile backend](accounts.md). Verify registration, concurrent uniqueness, login, revocation, expiry, origin and CSRF checks, profile ownership, migration consistency and health regression on the isolated test database.

Phase 2B implements registration, login, protected navigation, session restoration, mandatory profile onboarding, profile editing, logout and the responsive dashboard. The [verification record](progress.md) covers the isolated browser journey and regression suite. The broader privacy and recovery requirements below remain part of the roadmap.

Deliver registration, login, logout, recovery, ownership checks, consent preferences, data requests and an empty home. Decide identity method and retention handling first.

Exit when a controlled account lifecycle can be completed, expired access is rejected, logout revokes access, a second principal cannot read or edit private work, and export and deletion are verified. New accounts see no results. Use controlled test principals without invented student profiles.

### Phase 3 — TCS catalog and target selection

Deliver source review and version publication, campaign details, role goals, target persistence and private issue reporting. Revalidate [TCS claims](tcs-evidence.md) before publishing.

Exit when each displayed fact opens its source, the closed campaign is labeled historical, ambiguous details are qualified and unrelated programs stay separate. A student can save and revisit a goal. A withdrawn required claim prevents new starts. No test can start without reviewed inventory.

### Phase 4 — Content and evaluation preparation

Phase 4A Extension adds [124 private original drafts and the two-form blueprint](question-bank.md). The 62-item structure is approved. Phase 4B implements [evaluation and a local Python runner](evaluation.md). Human review and usage authorization remain pending for every item. Release requires scoring policy review, eligible inventory and a security review before public deployment.

Define the practice blueprint, content rights process, independent item families, explanations, rubrics, timing modes and reviewed evaluator contracts. Prepare authorized content and an isolated coding runner. Define the minimum evidence rule for recurring patterns.

Exit when unreviewed items and duplicate families are rejected, evaluator checks use actual computations against reviewed inputs, and private keys remain server-side. Verify runner isolation and distinguish service failure from program failure. Demonstrate sufficient approved inventory for a baseline and a disjoint matching form before enabling the full exercise.

### Phase 5 — Drive and round-wise evaluation

Phase 5A implements [timed drives, response revisions, observations, receipts and worker grading](assessment-api.md). The first strict drive reserves one form per student. Phase 5B covers the exam workspace, browser monitoring, visual results, progression and interview preparation. Fresh reassessment remains Phase 8.

Prioritize a complete Ninja simulation first. Verify strict drive and flexible learning modes, server timing and scoring, one active session, randomized eligible items, applicable option shuffling and private keys. Verify configurable warnings and activity records for fullscreen and tab visibility. A tab switch or network loss alone must never automatically label a student as cheating.

Deliver the briefing, timed workspaces, server-side saves, section locking, submission receipt, grading, review, optional interview reflection, correction process and basic attempt history.

Exit when a full controlled run produces reproducible measures from submitted responses. Verify refresh, two tabs, late writes, loss of connection, idle deadlines, abandonment, duplicate submission and worker restart. Check that partial grading cannot publish a final metric, self-reports stay separate and a corrected result preserves its audit trail.

### Phase 6 — Diagnosis and focused preparation

Phase 6A implements [evidence-based diagnosis](diagnosis.md), provisional practice priorities and student context and disputes. Verify the current result, evidence references, insufficient evidence and supersession. Phase 6B implements [preparation plans, practice and task progress](preparation-api.md). Verify explicit acceptance, revision conflicts, fresh learning exposure, worker isolation and saved feedback after refresh. Confirm that the original result survives all task changes and that a superseding result requires a fresh plan.

Deliver evidence-based findings, context and dispute handling, non-AI recommendations, editable plans, reviewed practice and saved task progress. Record exposure across assessment and practice.

Exit when every finding points to its evidence, sparse evidence suppresses unsupported conclusions and the student can complete preparation with AI disabled. Completing a task cannot change the original evaluation. Correcting an outcome withdraws stale findings.

### Phase 7 — Personal AI mentor

The [personal mentor](mentor.md) uses a consent-controlled Gemini adapter, follow-up conversation, validated references, plan suggestions and service fallback. Review provider data handling before sending student context. A live provider check requires a configured key.

Exit when opt-out and revoked consent prevent dispatch, cross-account and active assessment data stay excluded, and unsupported advice is rejected. Provider outages leave manual preparation available. Accepted edits change only the plan, never scores or submissions.

### Phase 8 — Fresh reassessment and progress

Deliver atomic freshness checks, linked attempts, comparison eligibility, filtered history, trend tables and the repeat path to coaching or practice.

Exit when a full reassessment shares no exposed families with prior work, concurrent starts cannot reserve duplicates and shortages block the start. Verify matching and incompatible pairs, first-use states, a changed goal, corrected results and a targeted check with no full-drive comparison. Rebuilding progress must reproduce the same history.

### Phase 9 — Pilot readiness

Review evidence again and test the integrated journey with and without AI. Verify accessibility, ownership, consent, backup restoration, deletion, job recovery, performance at agreed load, monitoring and incident handling.

Exit when the quality requirements pass with recorded evidence, material defects are resolved and a rollback procedure has been rehearsed. A pilot launch, deployment or additional company requires separate authorization.

## Coverage

Phases indicate primary delivery and significant follow-up work. Quality requirements apply whenever the relevant feature first appears.

| Requirement | Views | Phases |
| --- | --- | --- |
| R01 | S01, S02, S03, S04 | 2, 7 |
| R02 | S04, S05, S06 | 3 |
| R03 | S06, S07, S20 | 3, 4, 5 |
| R04 | S07 | 5 |
| R05 | S08, S09, S10, S11 | 5 |
| R06 | S11, S12 | 4, 5 |
| R07 | S14, S20 | 6 |
| R08 | S15, S16 | 7 |
| R09 | S16, S17 | 6 |
| R10 | S18, S07, S12 | 8 |
| R11 | S04, S19 | 5, 6, 8 |
| R12 | S13 | 5 |
| R13 | S06, S11, S12, S20 | 3, 5, 6, 8 |
| Q01–Q06 | All applicable views and services | 1–9 |

## Open decisions

| Decide before | Question | Proposed starting point |
| --- | --- | --- |
| Phase 2 | Which mail service, age scope, data retention and deletion windows apply? | Use server-managed sessions. Resolve the remaining policies before collecting real student data. Keep AI consent off by default. |
| Phase 4 | Who reviews content and rights? What rubric, evidence minimum, accommodations, coding languages and execution service are appropriate? | Review the provisional difficulty assignments and skill matches before publication. Keep unsupported employer details unknown. |
| Phase 7 | Which paid quota, region and conversation retention policy are acceptable? | Gemini is the initial provider. Keep dispatch disabled pending operator confirmation and student consent. Preserve a full non-AI preparation path. |
| Phase 9 | What pilot size, deployment environment, service targets and support ownership apply? | Confirm capacity and operational budgets with the pilot owner before release testing. |
