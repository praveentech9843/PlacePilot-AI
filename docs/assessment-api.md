# Phase 5A timed placement drive API

The [historical TCS profile](tcs-evidence.md) supplies the integrated timing. PlacePilot sets the item counts, shuffle rules, navigation and [scoring policy](evaluation.md). Ninja, Digital and Prime share the same structure. The goal is preparation. There is no hiring cutoff or selection prediction.

## Release and operation

Apply `alembic upgrade head` in `apps/api`. Run `python -m app.assessment_worker` separately from Uvicorn. The worker uses the application database and the verified local Docker runner. `--once` performs one sweep and processes at most one job. Use a supervised continuous worker for live drives. Restrict Docker access to the worker. Public deployment requires further isolation review.

The catalogue reports aggregate inventory and the last recorded runner verification. The start request checks the authenticated profile, saved target and skill focus, published campaign, source and timings, reviewed policy digest, published assessment rights, independent families, evaluator and worker readiness. The worker checks the actual runner environment and renews a 45-second signal for the policy digest. A busy or unavailable worker can temporarily pause new admissions. Active drives retain their clocks.

Two complete independent forms are required. Use complete labelled A and B forms or a pool with two eligible families per blueprint bucket. The server randomly chooses one form, samples eligible items, shuffles section and option order and reserves all 62 families transactionally. Exposure timestamps record section opening, including automatic openings during disconnection. Reservations survive abandonment. A subsequent start cannot consume the reserved material or initiate reassessment.

## State and timing

| Section | Code | Items | Minutes |
| --- | --- | ---: | ---: |
| Numerical | A3b | 15 | 25 |
| Verbal | A3c | 15 | 25 |
| Reasoning | A3d | 15 | 25 |
| Advanced quantitative and reasoning | A3f | 15 | 25 |
| Python coding | A3g | 2 | 90 |
| Total | | 62 | 190 |

PostgreSQL supplies the clock. Each section accepts changes from opening up to but excluding its deadline. Completing early opens the next section immediately and forfeits remaining time. Expiry opens the next section at the preceding deadline. A delayed sweep or refresh advances through every elapsed window. The final deadline submits automatically. Closed sections cannot reopen.

An active attempt becomes submitted through final completion, submission or expiry. A receipt and one job freeze the accepted revision in the same transaction. The worker moves submitted to evaluating and then evaluated. A temporary failure returns the attempt to submitted. Explicit abandonment or campaign withdrawal ends an active attempt without grading. A withdrawal interrupts the drive. Browser observations never trigger a penalty.

One active attempt is allowed per student. The same login can recover the current section without resetting time. A different valid login triggers a recorded conflict. After the previous login expires or is revoked, explicit resume transfers the binding and increments the revision. Concurrent tabs using the same cookie must synchronize on the response revision.

## Contracts

All paths below start with `/api/v1/attempts`. Use the [account contract](accounts.md) for the HttpOnly cookie. Mutations require the configured origin and session-bound `X-CSRF-Token`. Responses use `no-store`. The owner comes from the session. FastAPI publishes the typed schemas in `/openapi.json`.

| Method and suffix | Body | Response |
| --- | --- | --- |
| POST root | None | Start or return the existing attempt snapshot |
| GET `/active` | None | Active snapshot or null when none exists |
| GET `/{id}` | None | Current snapshot |
| POST `/{id}/resume` | None | Snapshot after permitted session recovery |
| PUT `/{id}/responses/{item}` | `revision`, `flagged`, optional `option` or `code` | Acknowledged revision and server save time |
| PUT `/{id}/cursor/{item}` | `revision` | Save navigation without changing an answer |
| POST `/{id}/sections/{ordinal}/complete` | `revision` | Next snapshot or final receipt in snapshot |
| POST `/{id}/events` | `event_id`, `kind`, conditional `visibility` | Recorded time and current revision |
| POST `/{id}/submit` | `revision` | Final-section receipt, including on retries |
| POST `/{id}/abandon` | `revision` | Terminal snapshot |
| GET `/{id}/result` | None | Pending, unavailable or evaluated with an evidence report |

The snapshot includes server time, start time, campaign, goal, policy, state, revision, receipt and only the open section. The section supplies its deadline, cursor and ordered items. Use the opaque allocation UUID for `item`. MCQ options are one-based display positions. The server maps them to canonical positions. Coding accepts up to 65,536 UTF-8 bytes without NUL. Each save replaces the answer and flag and moves the cursor. Null or omitted answer clears it. Every accepted save appends a timestamped revision.

Use the latest revision for each mutation that changes work. On HTTP 409 refresh before retrying. A stale revision cannot overwrite a later acknowledgement. HTTP 401 requires authentication, 403 indicates origin or CSRF failure, 404 covers inaccessible attempts and items, 422 indicates invalid input and 503 indicates service unavailability.

Event IDs are client-generated UUIDs for deduplication. The allowed observations are `fullscreen_exit`, `visibility_change` with `hidden` or `visible`, and `connection_interruption`. The server records session conflicts itself. These observations are context only. Flexible learning has separate rules and no endpoint here.

## Grading and recovery

The worker claims jobs using row locks and a 15-minute lease. A restarted worker can reclaim expired jobs. A stale worker cannot finalize a replaced lease. The evaluator resolves pinned versions and the last accepted responses. Only a complete evaluation can write a result. The report includes section, skill and total evidence, marks and percentage. Keys, expected outputs, hidden tests and runner diagnostics remain private.

Failures retry after 30 and 60 seconds. After three unsuccessful runs the job is blocked for operator review. Check the policy, content eligibility, runner and worker before recovery. Pending or unavailable results carry no marks. There is no student retry or correction endpoint in this phase.
