# Phase 7 verification record

The [personal mentor](mentor.md) starts from `3bd7ac6c1b37d3e467c52ff4e2aba1743c26fc1c`. The installed Gemini Python SDK is `google-genai 3.12.0`. The default model is `gemini-3.8-flash`. The local API reports a missing key. Live provider verification remains pending. No student data was sent to Google.

- The application, test and pilot databases passed Alembic checks at `0010_mentor`. Read-only fingerprints matched across migration for the pilot account, frozen assessment, 62 saves, 24 findings, original 20/100 result, preparation plan, task history and one practice session. The 124 assessment and 44 learning drafts matched the private batches. The pilot has no mentor consents or messages. Standard release still requires review.
- The API passed 86 tests, including consent withdrawal during a call, ownership, stale evidence, blocked active drives, private context exclusion, invalid references, provider failures, follow-ups and approval of plan changes. The web suite passed 21 tests. ESLint, TypeScript, the production build and the dependency lock check passed.
- Edge passed the standard missing-key journey and the isolated pilot journey with a technical provider double. The pilot test checked the disclosure, consent, evidence navigation, follow-up, acceptance, dismissal, saved history and opt-out. At 390 and 1440 pixels, the tested screens reported zero axe violations and no horizontal overflow. The local `.artifacts/technical-mentor-*` screenshots depict isolated tests.

# Phase 6B verification record

Resumed from `00ea4333d31dfbb8fb6a162d976b309a0b274542` and the existing preparation changes. The [preparation contract](preparation-api.md) describes the evidence, study time, task history, untimed practice and progress views.

- Migration `0009_preparation` passed Alembic checks on the application, test and pilot databases. The pilot retained one account, one finalized assessment, 62 response saves, 24 diagnosis findings and the original 20/100 result. The existing 124 assessment and 44 learning drafts matched the private source batches. The 40 objective and four Python learning exercises cover all 22 skills. The initial import verified 20 isolated coding cases. All drafts await human review. Standard mode reports zero eligible assessment and learning families.
- Both browsers requested sign-in for the owner account. A read-only pilot check returned 22 recommendations with two available exercises each and a verified worker. No plan or practice session was created for the owner.
- Backend regression passed 82 tests. The web suite passed 18 tests. ESLint, TypeScript and the production build passed. The isolated Edge account and catalogue journey passed. The standard and pilot assessment journeys exercised plan acceptance, editing, postponement, resumption, objective feedback, Python grading, completion, reload and dashboard access. The worker compared the saved result and evidence before and after practice. The disposable schemas were removed.
- Axe and overflow checks reported zero issues on the tested screens at 390 and 1440 pixels. Local captures under `.artifacts/technical-*` use anonymous technical markers. Private learning material, credentials, captures and student records stay outside Git.

# Phase 6A verification record

The live workspace started at `50a5440a473450a873ccb61202ab39a3e7677735`, the developer pilot milestone after Phase 5B. The [diagnosis contract](diagnosis.md) covers the provisional evidence rule, ownership and audit history.

- The additive migration `0008_diagnosis` created finding and feedback tables. The existing pilot retained its account, profile, submitted assessment, 62 response saves, original result version and 124 drafts. The signed-in browser opened the diagnosis through the results page. The original result matched the summary and the expanded observation matched the saved revisions. The live account received no test feedback.
- Standard admission remains locked. The pilot uses provisional skill labels. Human review of the drafts, scoring and progression policies and diagnosis rule remains pending.
- Backend regression passed 80 tests with `python -m pytest -q --tb=short`. The first run exposed different ordering on the initial and repeated reads. Sorting the new findings consistently resolved the failure. Coverage includes isolated and repeated misses, insufficient evidence, deadline observations, partial coding credit, infrastructure failure, ownership, disputes and supersession.
- The web suite passed 15 tests. ESLint, TypeScript and the production build passed. The isolated Edge journey used disposable technical markers and the actual worker. It verified the diagnosis screen and dispute persistence after refresh. The desktop and mobile captures are under `.artifacts/technical-diagnosis-*.png`.

# Local developer pilot

The owner authorized a local pilot using original practice drafts with pending human review. The [startup guide](setup.md#local-developer-pilot) covers credentials, ports, service checks and recovery. The starting checkpoint was `109be934d03f0ab4e373d568505b8d717268122a`.

- All three databases passed Alembic checks at `0007_reflection`. The application retained its account, profile, target and 124 submitted drafts. The test service was empty after cleanup. The pilot has a dedicated PostgreSQL user, volume and cookie. It starts with zero accounts, attempts and results.
- The pilot validated 124 original drafts and their answers across two complete forms. It reported 124 eligible families, zero shortage and zero approvals or publications. A read-only selection returned 62 distinct families in one form with 190 minutes of section time. Standard admission remains locked with zero eligible families and scoring review pending.
- The pilot runner passed ten isolation probes and all 25 reference checks. The launcher waits for worker readiness and retries transient Docker failures. After a local service interruption, the existing volumes reopened and the pilot passed its checks again.
- Backend regression passed 71 tests. Web regression passed 14 tests, ESLint, TypeScript and the production build. Edge verified the pilot registration banner at desktop and phone widths. Unauthenticated attempt access returned HTTP 401.
- `python -m tests.assessment_browser --pilot` used disposable technical markers on the isolated test service. It verified answer and code persistence, session recovery, section locking, expiry, submission, worker grading, saved results and history. The test shortened the second section to five seconds. Eight Edge checks at 390 and 1440 px reported zero axe violations and zero horizontal overflow.

# Phase 5B verification record

Starting checkpoint `a771297cb69d3e7460c4f6bc4fb4d4650da80605`. The [assessment guide](assessment-api.md) documents student recovery, admission checks and operator review. [Practice progression v1](evaluation.md#practice-progression-proposal) awaits explicit approval and recorded review.

| Check | Result |
| --- | --- |
| Backend | 69 tests passed with `python -m pytest -q --tb=short`. Coverage includes admission, concurrent writes, ownership, deadlines, duplicate submission, worker retry, hidden answers and separate reflections. |
| Web | 14 tests passed. TypeScript, ESLint and the production build passed. The local API and status proxy returned 200 at 1280 and 360 px. |
| Regression | `python -m tests.browser_flow` passed all 17 inspected states, including the blocked briefing. Edge reported zero axe violations or horizontal overflow. |
| Database | Both databases reached `0007_reflection` with clean Alembic checks. The application retained one account, profile and selection, three sessions and 124 drafts. Both databases had zero attempts, reflections, grading jobs and results. The isolated test service had no residual accounts, questions or temporary schemas. |
| Assessment | `python -m tests.assessment_browser` reached a finalized result through the real API, separate worker and verified Docker runner. It tested MCQ and Python persistence, flags, navigation, a revoked session followed by login, offline recovery, section lock, deadline advancement, submission, pending grading, results, history and saved notes. An earlier login test exposed a redirect race. The return to the active question passed after consolidating the route decision. |
| Browser observations | Edge recorded fullscreen exit and connection interruption. The test dispatched a visibility-change event and verified persistence. Eight assessment captures at 390 and 1440 px had zero axe violations and zero horizontal overflow. |
| Test scope | The isolated schema used technical markers, process-local test policy checks and a five-second second section. Screenshots in `.artifacts/technical-*.png` represent this test only. All scoring came from the evaluator. Public sample execution remains unavailable. |
| Release | The application has 124 private drafts, zero reviewed or published families and a shortage of 124. The scoring policy awaits human approval. Runner verification is recorded. The application grading worker is stopped. Student entry remains locked. |

# Phase 5A verification record

The starting checkpoint was `ce2c0b61be84535f50b8c6e0fd9b5c3e291f008a`. See the [assessment API](assessment-api.md) for the strict drive policy, contracts and worker instructions.

| Check | Result |
| --- | --- |
| Backend | `python -m pytest -q --tb=short` passed 69 tests. Five new integration tests exercised concurrent starts, ownership, origin and CSRF, session recovery, timing, late writes, withdrawal, saved changes, integrity observations, duplicate submissions, scoring and worker recovery. |
| Isolation | Temporary schemas on `placepilot_test` used opaque technical markers and test doubles for policy and runner gates. An initial bulk fixture failed a foreign key check. Inserting sources before versions fixed the fixture. The full suite passed after the correction. |
| Frontend | 12 tests passed. ESLint, TypeScript and the production build passed. `node scripts/check-web.mjs` returned HTTP 200 for liveness, readiness and the web status page at 1280 and 360 pixels. |
| Migrations | Application and test databases upgraded to `0006_drive` and passed Alembic checks. The isolated migration test also downgraded to baseline and restored head. |
| Data | The application retained one account, one profile, one target, three sessions and all 124 submitted drafts. Both databases contained zero attempts, jobs and evaluation results. The test database had no student or question records and no temporary schemas. |
| Release | Live runner verification passed. The evaluator is installed. No worker is running. Policy review is pending. Zero reviewed, published or eligible families leave a shortage of 124. Assessment entry remains disabled. |

The isolated grading test used the actual evaluator with objective responses and unanswered coding tasks. Phase 4B covers runner verification. No student code was executed in the API. The exam interface, progression and visual results remain outside Phase 5A.

# Phase 4B verification record

The checkpoint was `5e6e7647107bd27f2d034d523064cfd1065c46c4`. The [evaluation guide](evaluation.md) describes the proposed policy, runner limitations and operator review.

| Check | Result |
| --- | --- |
| Backend | 64 passed with `python -m pytest -q --tb=short`. Covered objective counts, percentages, private keys, eligibility, invalid assignments, coding verdicts, partial marks, approval gates and pending failures. |
| Runner | `python -m app.runner verify` passed ten probes. The CPU probe initially failed after a runner revision. Verification disabled execution. Adding Docker init and adjusting the CPU deadline restored correct timeout classification. No labelled containers remained. |
| References | `python -m app.verify_references` passed 6/6, 6/6, 7/7 and 6/6 in the final runner. Four samples and 21 private cases passed. |
| Frontend | 12 tests passed. ESLint, TypeScript and production build passed. Edge completed the isolated browser flow with zero axe violations and zero horizontal overflow across 16 states. |
| Database | Both databases passed Alembic checks at `0005_practice`. No new migration was needed. The isolated test database was empty after cleanup. The application retained its account, profile, target and all 124 drafts. |
| Readiness | Evaluator available. Local runner verification recorded. Scoring policy pending. Zero reviewed, published or eligible questions. The shortage is 124 families. Assessment entry disabled. |

## Phase 4A Extension verification record

The checkpoint was `6296a62649b1eb1ab5471eaac4354b3681cc6c8f`. The [private bank guide](question-bank.md) records the original practice authorization and review process.

| Check | Result |
| --- | --- |
| Private content | 124 submitted original drafts, 124 distinct family fingerprints and 124 private answers. Zero human-reviewed, published, rejected, withdrawn or eligible items. The shortage is 124 eligible families. |
| Comparable forms | 62 each. Both forms have the approved section counts and matching provisional skills and difficulty. Database query returned zero mismatched groups. |
| AI checks | Separate answer pass checked 120 objective keys and distinct options. Arithmetic, enumeration and reasoning checks included a corrected recurrence. Verbal keys had a second editorial pass. Four Python solutions parsed. Independent enumeration matched four samples and 21 hidden outputs. No solution execution or human approval. |
| Regression | 50 backend and 12 frontend tests passed. TypeScript, lint and production build passed. |
| Database | Both databases reached `0005_practice`. Alembic schema check and isolated migration cycle passed. The test database was empty after cleanup. The application retained one user, profile and selection and two sessions. |
| Browser | Edge passed the isolated journey with zero axe violations and no horizontal overflow in 16 states. The test database displayed zero drafts and the 124-family shortage. Both live health endpoints returned 200. |

## Phase 4A verification record

The Phase 3 checkpoint was `e075e8df1d1932680fc3afe865f490d3887c1278`. Phase 4A adds six private bank tables, operator review and publication commands, family availability checks and a drive summary. The [source review](question-bank.md) found no authorized question material. All six bank tables are empty. A baseline and matched reassessment lack material in all five sections.

| Check | Result |
| --- | --- |
| `python -m pytest -q --tb=short` | 48 passed. Isolated technical markers tested provenance, rights, duplicate handling, private content, decisions, withdrawal and availability. |
| `npm.cmd --prefix apps/web test` | 12 passed. Lint, TypeScript and production build passed. |
| `python -m tests.browser_flow` | Edge passed desktop and mobile flows. Zero axe violations and zero horizontal overflow across 16 inspected views and states. Local captures include `inventory.png` and `mobile-drive.png`. |
| Alembic and PostgreSQL | Both databases reached `0004_bank`. Schema check and isolated downgrade and upgrade passed. The application retained one user, one profile, two sessions, one selection and the reviewed catalogue. The test database was empty after cleanup. |
| `python -m app.question_bank inventory --operator audit` | Zero imported, reviewed, published, rejected, withdrawn and unavailable stored questions. Zero assessment and learning families. |
| `node scripts/check-web.mjs` | Both health endpoints returned 200. |

## Phase 3 verification record

The verified Phase 2B checkpoint was `6ebd801e63b60e727877ad96338974af9302848c`. Phase 3 adds the [TCS catalogue](catalogue.md), persistent goal selection with optional skill focus, source links and private reports. The dashboard now displays the saved goal and links to the historical drive. Assessments remain unavailable.

| Check | Result |
| --- | --- |
| `python -m pytest -q --tb=short` | 25 passed including provenance, withdrawal, private reports, invalid combinations, ownership, session security and migration recovery |
| Web tests, lint, typecheck and build | 12 passed. ESLint, TypeScript and Vite passed. |
| `python -m tests.browser_flow` | Edge verified registration, profile, Ninja selection, reload, private report, Digital change, sign-in and mobile Prime change. Zero axe violations across 15 views and states. No horizontal overflow at tested widths. Desktop and mobile captures reviewed locally. |
| PostgreSQL and Alembic | Both databases reached `0003_catalogue`. Schema check passed. Application database contains one company, campaign, drive and source, three goals and 12 claims. One existing user, one profile and two sessions were preserved. Zero fixture identifiers, selections or issues. Test database empty after cleanup. |

## Phase 2B verification record

The Phase 2A checkpoint reached GitHub main at [9378122](https://github.com/praveentech9843/PlacePilot-AI/commit/9378122c882dc8ed14f9eca0a2c93425a909784d) before the interface changes.

## Implemented

- Registration and sign-in use the existing session API. The browser manages the HttpOnly cookie. The app retains CSRF information in memory, restores the session on reload and checks it when the tab becomes visible and periodically while active.
- The profile gate routes an authenticated student with a missing profile to onboarding. Students can add or remove skills, save the full profile and sign out from onboarding or the dashboard.
- The [dashboard](design/README.md) includes a drive guide and the placement journey. Selection, assessment, mentor and progress areas communicate their availability. The catalogue belongs to Phase 3.
- The original health page remains available at `/status`. Account recovery and email verification await a mail service.

## Checks performed

Run the commands in the [setup guide](setup.md) to reproduce these checks.

| Check | Observed result |
| --- | --- |
| `python -m pytest -q --tb=short` | 20 passed, including account isolation, migrations and health endpoints |
| `npm.cmd --prefix apps/web test` | 11 passed across account and status tests |
| Web lint, typecheck and build | ESLint, strict TypeScript and the Vite production build passed |
| `python -m tests.browser_flow` | Edge completed the isolated journey against FastAPI and PostgreSQL using the production web bundle |
| Browser checks | Protected routes, registration, missing profile redirect, duplicate skill rejection, save, reload, edit, persistence, logout, invalid login, sign-in, mobile navigation and session loss passed. The API rejected a missing CSRF token. The browser sent the header on both saves and logout. |
| Visual and accessibility review | Desktop, tablet and mobile screenshots inspected. Fixed tablet card placement and the sidebar photo transition. Zero horizontal overflow at tested dashboard widths from 320 to 1487 px. Axe reported zero violations in 12 tested views and states. Mobile checks used touch emulation in Edge. |
| `node scripts/check-web.mjs` | Both health endpoints returned 200. The service page showed ready at 1280 and 360 px. |
| PostgreSQL after cleanup | Both `placepilot` and `placepilot_test` were at `0002_accounts` with zero rows in users, student_profiles and sessions. |

Browser screenshots stay in the ignored local `.artifacts/` directory. The only account used in the browser test was a temporary principal in the isolated test database. The test deletes it in a cleanup block.
