# Proposed system architecture

Use a React single-page application and one modular FastAPI backend. A shared PostgreSQL transaction can protect answer saves, submissions and content allocation. Keep grading jobs and provider calls outside the request that records a submission. Add workers only in the phases that need them.

## Component boundaries

```mermaid
flowchart TD
    Student[Student browser] --> Web[React + TypeScript / Vite + Tailwind CSS]
    Web -->|HTTPS JSON| API[Python / FastAPI]
    API --> Domain[Identity, catalog, attempts, learning and review modules]
    Domain --> Store[SQLAlchemy]
    Store --> DB[(PostgreSQL)]
    Migration[Alembic migration process] --> DB
    Worker[Python job worker] -->|Claim jobs and persist results via SQLAlchemy| DB
    Worker -->|Restricted execution requests| Runner[Isolated code runner]
    API -->|Consented, minimized context| Mentor[AI provider adapter]
    Review[Reviewed content revisions] --> Domain
```

The browser presents state and collects input. FastAPI validates requests, resolves ownership, enforces deadlines and exposes versioned contracts. PostgreSQL is authoritative for accepted work and derived records. The worker reuses the backend's domain rules. Only a separate isolated runner may execute student code. Model access is optional and server-side.

## Module ownership and data relationships

| Module | Owns | Invariants |
| --- | --- | --- |
| Identity | Account, session, preferences, consent decisions and data requests | An authenticated principal determines ownership. Keep contact data separate from learning evidence. |
| Catalog | Company, campaign, role goal, skill, source revision, claim and drive version | One campaign can have several published versions. A version binds claims and an ordered stage, section and timing blueprint. A target references a goal within a campaign. |
| Content | Item family, item version, rights, explanation, skill tags, difficulty, rubric and publication review | Phase 4A uses append-only versions and decisions. The catalogue returns only [aggregate availability](question-bank.md). Private keys, grading checks and unseen variants stay server-side. |
| Simulation | Target selection, attempt, section window, allocated item, exposure, response revision and receipt | Each attempt pins an owner, target, drive version, mode, timing, form and rules. Reassessment also references its baseline. A response belongs to one allocated item. |
| Evaluation | Grading job, evaluator revision, item outcome, part measure and result revision | Exactly one current result per attempt. Store the input revision and derivation for each measure. Supersede corrections explicitly. |
| Learning | Finding, evidence link, reflection, mentor request, plan version, task and practice event | A finding links to observed evidence. A recommendation has an origin and requires acceptance before altering a plan. Track practice separately from assessment. |
| Progress and review | History views, comparison, issue, correction and audit event | Rebuild views from current authorized records. Show invalidation reasons and exclude affected comparisons. Reviewers receive only the context needed for an issue. |

Use opaque identifiers, UTC timestamps, foreign keys, uniqueness constraints and explicit lifecycle states. Published content and completed evidence are versioned. Retention and deletion apply to all linked private records, including derived views and queued jobs. Version history must not defeat approved erasure.

## Proposed API surface

Phase 1 implements the two health endpoints. Phase 2A implements the [account and profile contract](accounts.md). Vite proxies relative health and API requests to the loopback API. FastAPI checks the database's current revisions against the heads shipped with the application. The test database has its own credentials, port and volume.

| Resource group | Operations and guarantees |
| --- | --- |
| `GET /health/live`, `GET /health/ready` | Distinguish a running process from a usable database and expected migration revision. Return minimal status. |
| `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`, `/profile` | Server-managed sessions and owner-only access. Recovery and general privacy requests remain future work. Mentor consent has its own contract. |
| `/catalogue`, `/target`, `/source-issues` | Phase 3 provides authenticated browsing, owner-only target selection and private source reports. See the [contract](catalogue.md). |
| `/attempts`, `/attempts/{id}/responses`, `/attempts/{id}/sections` | Preflight, start, fetch open state, save with revision, lock section, abandon or submit. Bind server time, attempt revision and deadline to responses. |
| `/results`, `/findings`, `/reflections`, `/issues` | Retrieve current status and evidence, save personal notes, dispute and follow reviewed corrections. |
| `/mentor`, `/preparation` | Consent-checked guidance, accepted plan changes, task events, self-paced practice and history. |

All domain routes share the `/api/v1` prefix. Publish typed request and response schemas through FastAPI's OpenAPI contract. Use explicit error codes, safe messages, retry guidance and request IDs. Distinguish validation, missing access, stale state, unavailable inventory and provider failure. Paginate histories. Never trust a client-supplied owner, computed score or timestamp.

## Critical operations

Phase 5A implements the [strict drive API](assessment-api.md) and separate grading worker. PostgreSQL serializes admission on the student profile and active writes on the attempt. A partial unique index enforces one active attempt per student. The worker checks the runner and publishes a short-lived readiness signal for the policy digest. FastAPI checks the signal and the recorded verification before admission. The worker handles expired windows and claims grading jobs independently of browser activity.

The attempt pins the target, drive version, policy digest and allocated question versions. The allocation order identifies the form. The worker grades the frozen revision and stores versioned section, skill and item evidence. Phase 5B serializes client changes against the acknowledged revision and restores the server snapshot on refresh. Browser observations have no scoring effect. The owner can save a separate interview reflection after grading. Flexible learning stays separate.

Phase 6A uses the latest finalized result and pinned allocation history to generate [diagnosis findings](diagnosis.md). Under the attempt lock, the API saves one set for each result and rule version. The current result determines which findings can be read or disputed. Superseded evidence and student feedback remain available for audit. Earlier results use the frozen objective response comparison and stored coding aggregates. The API never executes code.

Phase 6B connects [preparation](preparation-api.md) to the current result version and skill finding IDs. The attempt lock serializes plan acceptance, edits and exposure. Each edit appends a plan version and task event. The learning service selects only eligible learning families and subtracts both assessment and practice exposure. A unique student and family pair records the first presentation. Objective grading uses the pinned private key. Python grading uses a leased job on the existing worker, with a result-version check before and after execution. Practice writes stay in the preparation tables. Typed evidence is available without an external AI provider.

Phase 7 adds the [mentor](mentor.md). A separate synchronous coaching request reserves a rate-limited turn, releases its transaction before the provider call and rechecks the authenticated session, consent revision, active drive and evidence before saving. The adapter receives per-request skill references. Students approve changes through the shared preparation validator. Assessment grading remains on the isolated worker.

1. **Start.** Check ownership, published version, required services and timing option. In one transaction serialize starts for the student, reject conflicting active work, allocate an eligible complete form, record reservations and open the first section. Rechecking freshness here closes the gap after preflight. Record exposed families before serving content. A failed allocation rolls back as a unit.
2. **Save and advance.** Resolve elapsed windows against server time before each mutation. Lock the current section and check its revision and deadline. Commit before acknowledgment. Reject stale or late edits with the current state. A background deadline check advances idle attempts using the same transition rules. Repeated operations with the same key and input return the previous outcome.
3. **Submit and evaluate.** Freeze responses and insert a uniquely keyed grading job alongside the receipt in one transaction. A worker claims the job with an expiring lease. Use pinned keys and rubrics. Persist outcomes once per revision. Retry transient failures within a bounded policy, then surface an operational review. Never turn a timeout of the service into an incorrect answer.
4. **Publish and correct.** Commit the result revision and invalidate affected history views together. Generate evidence-linked findings from current results. A correction points to its predecessor, withdraws obsolete findings and marks dependent plans for review. Rebuild comparisons before displaying a change.
5. **Coach.** Check consent and ownership before dispatch and before showing a response. Pass only the selected goal, time preference, finalized evidence summaries and approved resource references. Exclude active questions, keys, contact details, raw code and other students. Treat student text as untrusted input. Validate references and allowed actions, reject unsupported output and offer the non-AI plan. A model has no direct database or grading access.
6. **Reassess.** Exclude all previously exposed families across learning modes and outstanding reservations. Enforce the [comparison rules](student-workflow.md) independently at selection and reporting. A new attempt never mutates its baseline.

## Operational design

- Serve the frontend and API under one origin where practical. Separate local, test and deployed configuration. Keep secrets server-side. Review session protection, request forgery defenses, access checks, rate limits and deletion behavior before collecting account data.
- Run schema changes through reviewed Alembic revisions with an explicit deploy step. Use PostgreSQL for integration tests. Rehearse upgrades and recovery on an isolated database before release. Avoid automatic schema creation on application startup.
- Require a disposable, network-restricted execution environment with time, memory, output and filesystem bounds for submitted code. No application credentials or shared workspace mounts. Review the runner and test isolation before enabling coding. Block full drives if a required evaluator cannot run.
- Record request IDs, save latency, pending job age, evaluator failures, content shortages and correction status. Exclude private payloads, tokens, prompts and source code from logs. Test restoration, job recovery and removal of deleted records after a restore.
- Prefer a PostgreSQL job table for the initial workload. Revisit dedicated queues or additional services only with measured need. Hosting, load assumptions, provider selection and retention periods remain [open decisions](implementation-plan.md).
