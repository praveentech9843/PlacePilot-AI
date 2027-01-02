# PlacePilot AI

**Phase 7** adds the [personal AI placement mentor](docs/mentor.md). Open **Mentor** from the dashboard or **Ask your mentor** from diagnosis. After a finalized drive, review the sharing notice, choose a skill and ask for a learning example. Check the evidence and decide whether to apply a proposed change. Gemini needs a private server key, operator review and student consent. The local pilot currently has no key.

The [personalized study plan and self-paced practice](docs/preparation-api.md) work independently. Open **My drive**, choose **View results**, then **View diagnosis** and **Open preparation**. Choose skills and study time before accepting a plan. Return through **My preparation** on the dashboard. Task completion is self-reported. The server records actual practice outcomes separately.

The [local pilot](http://127.0.0.1:5176/preparation) has 40 objective exercises and four Python exercises across 22 skills. These original AI-authored drafts await human review. Standard learning requires publication. The [diagnosis contract](docs/diagnosis.md) explains the evidence limits.

PlacePilot AI will help students practice a specific company's placement drive, understand where they struggled, and check whether targeted preparation helped on fresh material.

The [student assessment experience](docs/assessment-api.md) includes timed sections, server saves, Python editing, review and finalized results. Standard entry remains locked pending independent review of the 124 private drafts and scoring policy.

The owner can use the [isolated local developer pilot](docs/setup.md#local-developer-pilot) with the existing original practice drafts. Run `pwsh -NoProfile -File .\scripts\start-pilot.ps1 -DeveloperPilot` from the project root, then [register locally](http://127.0.0.1:5176/register) or [sign in](http://127.0.0.1:5176/login). Choose a TCS preparation target and open **My drive**. The pilot uses proposed PlacePilot marks and carries no hiring eligibility.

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
