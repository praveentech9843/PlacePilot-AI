# Personal AI placement mentor

Open **Mentor** from the dashboard, **Ask your mentor** from diagnosis or **Mentor** from preparation. A finalized drive supplies the evidence. Select a skill, study time and explanation style. The mentor can teach concepts, offer examples and suggest practice. Each factual observation links to its [diagnosis](diagnosis.md). The [study plan](preparation-api.md) works independently.

## Provider and configuration

The [official Python SDK](https://ai.google.dev/gemini-api/docs/libraries) is locked to [google-genai 3.12.0](https://pypi.org/project/google-genai/3.12.0/). The initial adapter uses the Gemini Developer API and [structured outputs](https://ai.google.dev/gemini-api/docs/structured-output). The [model catalogue](https://ai.google.dev/gemini-api/docs/models) lists the supported Flash models. Reviewed on 2 January 2027.

Set the following values in the ignored project-root `.env` or the API process environment. Restart the API after configuration. Never put a key in a Vite variable, browser or tracked file.

| Variable | Purpose |
| --- | --- |
| `PLACEPILOT_GEMINI_API_KEY` | Private key for the approved paid project. Empty disables dispatch. |
| `PLACEPILOT_GEMINI_MODEL` | Defaults to `gemini-3.8-flash`. Alternatives are `gemini-3.6-flash` and `gemini-3.5-flash-lite`. |
| `PLACEPILOT_GEMINI_REVIEWED` | Defaults to false. Set true only after verifying the project, paid quota, age eligibility, region, budget and data processing arrangements. This setting records an operator decision. It cannot verify billing automatically. |

[Google's additional terms](https://ai.google.dev/gemini-api/terms) restrict access to adults and supported regions. Unpaid services may use submitted content to improve products and permit human review. PlacePilot requires paid service for coaching. Google states that paid prompts and responses are excluded from product improvement, but may be logged temporarily for safety, abuse detection and legal obligations. Processing may occur in other countries. Review [retention options](https://ai.google.dev/gemini-api/docs/zdr) before enabling access. The integration makes no zero-retention guarantee.

## Consent and evidence

The student must opt in separately after reading the notice. Consent is specific to its notice and model. A new model or notice requires fresh consent. The API checks the authenticated session, consent revision, ownership, active assessment and result before dispatch and again before committing a response. A withdrawal stops further requests and suppresses in-flight replies. It cannot recall information already transmitted. Saved history is hidden during opt-out and remains private in PostgreSQL. A retention and deletion schedule requires operator approval before deployment.

Only the company, pinned goal, finalized marks, skill summaries, practice outcomes, available exercises, plan status and timing, study preferences and up to three recent coaching exchanges are used. The server maps the question to a learning intent and a limited vocabulary of concepts. Free-form text remains local. This limits the range of follow-ups. The model sees temporary numbered skill references. It receives no student identifiers, contact information, notes, raw submissions, assessment items, solutions, private cases, credentials or database tools.

The adapter uses one bounded request, an 18-second SDK timeout, no automatic retries and at most 1,024 output tokens. The serialized teaching context is capped at 7,600 characters. The API allows five attempts per minute per student and one pending request within 30 seconds. A failed request saves only turn metadata. The browser can retry explicitly.

The server validates the response schema, cited skills, task eligibility and time limits. It displays facts from the saved findings separately from AI explanations, examples and actions. Unsupported references and obvious claims about hiring, grades or ability are rejected. These checks cannot prove that every teaching example is correct. The model cannot execute actions. The student can edit, accept or dismiss a suggestion. Acceptance uses the existing task validator and requires the current plan revision.

## API

All routes start with `/api/v1/mentor` and use the [account contract](accounts.md). Writes require a session-bound CSRF header and exact origin. Migration `0010_mentor` adds consent revisions, conversations pinned to result versions, provider turns, messages and suggestions.

| Method and path | Contract |
| --- | --- |
| GET with optional `attempt_id` and `before` | Returns provider and consent status, current evidence and up to 20 exchanges. Defaults to the latest finalized drive. |
| PUT `/consent` | Send `granted`, `notice`, `model` and the current consent `revision`. Withdrawal is always available. |
| POST `/{attempt_id}/messages` | Send `finding_id`, `result_version`, conversation `revision`, `consent_revision`, a one-line `question` up to 480 characters, 5–600 `minutes` and `style` of step by step, brief or example first. |
| PUT `/{attempt_id}/suggestions/{suggestion_id}` | Send `decision` of accepted or dismissed. Optional `activity` and `minutes` edit an accepted suggestion. |

The isolated Edge check uses `python -m tests.assessment_browser --pilot --mentor` from `apps/api` with the standard test environment, verified runner and built web app. Its provider double never calls Google. For a live check, configure the paid project, then use the signed-in mentor with explicit consent. A valid reply and linked evidence establish actual provider communication. No live check is possible without a key.
