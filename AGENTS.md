# PlacePilot AI working agreement

## Scope and authority

- This is a fresh, independent project. Work only inside the selected PlacePilot AI project root. Leave the old placement project untouched. Do not import its code, data, configuration, Git history or secrets.
- Follow the user's current scope. The [roadmap](docs/implementation-plan.md) describes future work and grants no permission to begin it. Never advance phases automatically. Stop at the requested boundary and report the result.
- Phase 4B covers server-side evaluation and local runner verification. Each explicit phase request authorizes only its stated scope.
- Preserve the [assessment contract](docs/assessment-api.md), server-authoritative windows, pinned allocations, exclusive sessions, immutable response revisions and idempotent receipts. Require reviewed inventory, policy approval and a verified grading worker before admission. Keep grading outside FastAPI. Reserve fresh families for later reassessment.
- Phase 5B adds the assessment workspace and finalized results. Keep interview self-reports separate from grading. Treat browser events as observations only. Keep progression pending until explicit approval and recorded review. Never apply the proposed practice threshold as a TCS hiring rule. Phase 6 requires separate authorization.
- Follow the [evaluation policy](docs/evaluation.md). Keep scoring versioned, require human approval before release and leave infrastructure failures pending. Use the verified disposable runner for Python. Keep all private inputs and outputs out of logs and Git. Public deployment requires separate security review.
- The user authorized original PlacePilot practice drafts for the TCS pattern. Keep `.private/`, submission files, answers, coding cases and review materials out of Git. Require independent human review and documented usage authorization before publication. Never assign a human approval automatically.
- Follow the [question bank rules](docs/question-bank.md). Require verified provenance and documented reuse rights before ingestion. Keep private material outside Git and student responses. Never substitute original or AI-generated practice material without explicit user approval. Preserve immutable versions and review history.
- Follow the [publication workflow](docs/catalogue.md). Restrict catalogue edits to reviewed operator releases. Preserve withdrawn versions and student references. Keep assessment entry unavailable until reviewed content and evaluation services exist.
- At every verified phase milestone, inspect the staged files for secrets, personal data, local databases and generated output. Commit the reviewed changes, push to `origin main` and verify that the remote SHA matches local HEAD. Never force-push. Report any blocker and stop at the requested phase.
- Follow the [account API contract](docs/accounts.md). Use revocable server sessions, Argon2id, exact origin checks and session-bound CSRF protection. Keep credentials out of browser storage. Resolve ownership from the authenticated session. Use only the dedicated test database for synthetic fixtures.
- Read the [requirements](docs/product-requirements.md), relevant design documents and applicable acceptance criteria before changing the project. Distinguish user requirements from proposed defaults. Document material changes and unresolved decisions.

## Permanent product requirements

- Preserve the [approved dashboard](docs/design/dashboard.png) as the authoritative visual reference. Follow its sidebar, hero, company and role selection, placement journey, mentor and progress layout. Use warm ivory, deep forest green, champagne gold, premium editorial typography and cinematic imagery. Build responsive components following the [design system](docs/design/README.md).
- Ninja, Digital and Prime are TCS preparation targets. Prioritize Ninja for the first complete simulation. Preserve the sourced integrated NQT structure and distinguish employer rules from platform practice and progression.
- Implement integrity features in Phase 5. Support strict placement drives and flexible learning. Monitor fullscreen and tab visibility in strict mode, with configurable warnings and activity records. Tab switching or network interruptions alone must never trigger an automatic cheating label.
- Enforce server-side timing and scoring, a single active assessment session per student, randomized eligible items and applicable option shuffling. Protect answer keys on the server.

- Build a company-specific placement drive simulator and personal AI mentor. Start with TCS. Preserve the complete student journey from registration and login through company and role choice, simulation, round-wise review, failure diagnosis, personal mentoring, focused practice, fresh reassessment and continuous progress tracking.
- Use genuine primary recruitment sources. Record the publisher, URL, drive, cohort, location, section, check date and claim scope. Follow the [TCS evidence rules](docs/tcs-evidence.md). Recheck before publishing or changing a drive. Flag conflicts and withhold unsupported claims.
- Never fabricate previous-year questions, hiring cutoffs, student records, scores or assessment results. This applies to docs, tests, seeds, demos, screenshots, analytics and model output. Use empty states, anonymous test inputs and results computed by running the actual rules. Never populate a student history for display.
- Distinguish employer facts, PlacePilot practice rules, student self-reports and AI suggestions. Require review and usage rights for content. Never pass an original or sample question off as a past exam item. Never predict selection, impersonate a recruiter or claim affiliation.
- Compute evaluations deterministically on the server from submitted evidence and versioned rules. Preserve the attempt's source, item and rubric versions. Missing evidence stays unknown. A service failure is never a student failure.
- Make every diagnosis traceable to observations. AI may coach with permission. It cannot grade, change records, invent facts or see live assessment content. Provide a non-AI path. Reassessment requires unseen material. Compare only compatible attempts.

## Development constraints

- Use React, TypeScript, Vite and Tailwind CSS in `apps/web`. Use Python, FastAPI, Pydantic, SQLAlchemy 2.x and Alembic in `apps/api`. Use a dedicated PostgreSQL Compose service and isolated test database. Check ports and container ownership before startup. Keep company rules in versioned data, separate from presentation and reusable domain logic.
- Keep credentials out of the repository, client bundles and logs. Minimize personal data. Enforce ownership server-side. Never run student code in the application process or on the development host. Require a reviewed isolated runner before enabling code execution.
- Preserve keyboard access, visible focus, clear status messages, responsiveness and honest empty, pending and error states. Do not hide a missing feature behind simulated success.
- Keep changes focused. Respect existing user edits. Avoid destructive operations, external publishing and unrelated refactors. Do not add infrastructure for speculative phases.
- Verify the requested phase against its exit criteria. For documentation, check links, consistency and source scope. For implementation, add relevant tests and run available checks, including migration checks when applicable. Report changed files, decisions, checks, limitations and open questions. Never claim an unrun check passed.
