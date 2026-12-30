# PlacePilot AI

PlacePilot AI will help students practice a specific company's placement drive, understand where they struggled, and check whether targeted preparation helped on fresh material.

**Phase 5A** adds the [timed placement drive backend](docs/assessment-api.md), durable submissions and a separate grading worker using the [Phase 4B evaluator](docs/evaluation.md). The 100-mark PlacePilot policy and all 124 private drafts await human review. Assessment entry remains locked. See the [private review workflow](docs/question-bank.md).

Follow the [setup guide](docs/setup.md), then open [PlacePilot AI](http://127.0.0.1:5173). Create an account and complete the profile to enter the dashboard. The [service check](http://127.0.0.1:5173/status) remains available independently.

Verification passed with 69 backend tests, 12 frontend tests, lint, TypeScript, the production build and Alembic checks on both databases at `0006_drive`. See the [verification record](docs/progress.md), [catalogue and publication guide](docs/catalogue.md) and [design system](docs/design/README.md).

## Reading guide

| To understand… | Read |
| --- | --- |
| How to install, start and verify the local services | [Local setup](docs/setup.md) |
| How to use student accounts and profiles | [Account API](docs/accounts.md) |
| How to operate the timed assessment and grading worker | [Assessment API](docs/assessment-api.md) |
| What the product must do and how to judge success | [Product requirements](docs/product-requirements.md) |
| What TCS actually published and what remains unknown | [TCS evidence register](docs/tcs-evidence.md) |
| How students move through a drive, recover and try again | [Student workflow](docs/student-workflow.md) |
| Which screens, actions and states are needed | [Screen inventory](docs/screens.md) |
| Where data lives and which component makes each decision | [System architecture](docs/architecture.md) |
| What to build next, how to verify it and which decisions remain | [Implementation plan](docs/implementation-plan.md) |
| Which constraints apply to every change | [AGENTS.md](AGENTS.md) |

## Initial scope

The proposed first simulation uses a **closed TCS India hiring campaign** as a historical practice reference. Students choose a preparation goal, complete a simulated drive, review evidence, get coaching, practice and reassess. Nothing in the simulation applies for a job or determines an employer's decision.

The selected directory was empty at initial inspection, including hidden entries. No previous project is a dependency.
