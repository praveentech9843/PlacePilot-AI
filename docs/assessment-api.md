# Timed placement drive and student workspace

After selecting a target, use **My drive** or open `/assessment`. The briefing checks availability against the authenticated account. A resume link opens `/assessment/{id}` and restores the current session binding if allowed. The same address shows a receipt, pending state or finalized results after submission.

The browser uses the server deadline and a monotonic countdown. It synchronizes when the tab becomes visible, on reconnection, every minute and at expiry. The current section is the only source of visible questions. The client serializes saves, navigation and completion with the last acknowledged revision. Code saves after 400 milliseconds of inactivity. Navigation and section review flush changes first. Keep the page open while offline. Only acknowledged work survives reload or authentication expiry. A conflict requires reloading accepted work. After signing back in, the student returns to the attempt.

Strict drives request fullscreen where supported. A fullscreen exit or visibility change displays a dismissible warning. Connection loss interrupts navigation. Observation delivery retries in memory while the section is open. These browser signals are incomplete and carry no automatic penalty. CodeMirror highlights Python locally. Only the assigned public prompt supplies instructions, constraints and sample text. Sample execution is unavailable.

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
| GET root | None | Owner’s attempt summaries and current admission blockers. No responses or prompts. |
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
| GET `/{id}/reflection` | None | Owner’s private notes or null |
| PUT `/{id}/reflection` | `skill`, `notes` | Save up to 3,000 characters after finalization. Use a profile skill or the pinned focus. |

The snapshot includes server time, start time, campaign, goal, policy, state, revision, receipt and only the open section. The section supplies its deadline, cursor and ordered items. Use the opaque allocation UUID for `item`. MCQ options are one-based display positions. The server maps them to canonical positions. Coding accepts up to 65,536 UTF-8 bytes without NUL. Each save replaces the answer and flag and moves the cursor. Null or omitted answer clears it. Every accepted save appends a timestamped revision.

Use the latest revision for each mutation that changes work. On HTTP 409 refresh before retrying. A stale revision cannot overwrite a later acknowledgement. HTTP 401 requires authentication, 403 indicates origin or CSRF failure, 404 covers inaccessible attempts and items, 422 indicates invalid input and 503 indicates service unavailability.

Event IDs are client-generated UUIDs for deduplication. The allowed observations are `fullscreen_exit`, `visibility_change` with `hidden` or `visible`, and `connection_interruption`. The server records session conflicts itself. These observations are context only. Flexible learning has separate rules and no endpoint here.

## Grading and recovery

The worker claims jobs using row locks and a 15-minute lease. A restarted worker can reclaim expired jobs. A stale worker cannot finalize a replaced lease. The evaluator resolves pinned versions and the last accepted responses. Only a complete evaluation can write a result. The report includes section, skill and total evidence, marks and percentage. Keys, expected outputs, hidden tests and runner diagnostics remain private.

Failures retry after 30 and 60 seconds. After three unsuccessful runs the job is blocked for operator review. Check the policy, content eligibility, runner and worker before recovery. Pending or unavailable results carry no marks. There is no student retry or correction endpoint in this phase.

## Local pilot checklist

1. Apply migrations and start the API and web server using [local setup](setup.md). Use the application database for genuine content and keep technical verification on the isolated test service.
2. Follow [private review and publication](question-bank.md#private-review) for every version. Verify authorship, authorization, correctness, independent families, skill matching, public samples and case coverage. An independent human must supply review evidence. Publish only approved items. Confirm two complete forms and zero shortage with `python -m app.question_bank inventory --operator audit`.
3. Have an authorized reviewer check the exact scoring rules and case mix. Follow the [policy record instructions](evaluation.md#human-review-and-release-gates). Store the decision and evidence privately. A missing record keeps admission locked.
4. From `apps/api` run `python -m app.runner verify`, then `python -m app.verify_references`. Resolve failures before starting `python -m app.assessment_worker` in a separate terminal. Keep the worker running. Recheck the briefing for the selected campaign and target. A school or public deployment requires a separate security review.
5. Keep [practice progression](evaluation.md#practice-progression-proposal) pending. Its review is separate from scoring approval. Optional reflection is stored in `interview_reflections` and never contributes to marks.
