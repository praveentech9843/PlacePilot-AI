# PlacePilot AI

PlacePilot AI will help students practice a specific company's placement drive, understand where they struggled, and check whether targeted preparation helped on fresh material.

**Phase 5B** adds the [student assessment experience](docs/assessment-api.md). Select a target and open **My drive** for the briefing and personal history. The timed workspace includes server saves, Python editing and review. Finalized results include section and skill evidence with separate optional interview notes. The 100-mark policy and all 124 private drafts await review. Entry is locked. See the [local pilot checklist](docs/assessment-api.md#local-pilot-checklist).

Follow the [setup guide](docs/setup.md), then open [PlacePilot AI](http://127.0.0.1:5173). Create an account and complete the profile to enter the dashboard. The [service check](http://127.0.0.1:5173/status) remains available independently.

See the [verification record](docs/progress.md), [catalogue and publication guide](docs/catalogue.md) and [design system](docs/design/README.md).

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
