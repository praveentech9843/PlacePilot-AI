# PlacePilot AI

PlacePilot AI will help students practice a specific company's placement drive, understand where they struggled, and check whether targeted preparation helped on fresh material.

**Phase 4A Extension** adds two private forms of 62 original PlacePilot practice questions each. All 124 drafts await human review and usage authorization. The TCS drive shows live counts. Assessment entry remains unavailable. The [question bank guide](docs/question-bank.md) covers the approved practice structure and private review workflow.

Follow the [setup guide](docs/setup.md), then open [PlacePilot AI](http://127.0.0.1:5173). Create an account and complete the profile to enter the dashboard. The [service check](http://127.0.0.1:5173/status) remains available independently.

Verification passed with 50 backend tests, 12 frontend tests, lint, TypeScript, the production build and an isolated Edge journey. See the [verification record](docs/progress.md), [catalogue and publication guide](docs/catalogue.md) and [design system](docs/design/README.md).

## Reading guide

| To understand… | Read |
| --- | --- |
| How to install, start and verify the local services | [Local setup](docs/setup.md) |
| How to use student accounts and profiles | [Account API](docs/accounts.md) |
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
