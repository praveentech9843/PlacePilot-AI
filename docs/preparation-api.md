# Phase 6B preparation and practice

Open **View diagnosis** from a finalized result and choose **Open preparation**. **My preparation** on the dashboard opens the latest finalized drive. The [diagnosis rule](diagnosis.md) supplies the evidence. One attempt supports a study choice, with limited evidence for any lasting pattern.

## Access and versioning

All paths below start with `/api/v1/preparation`. The [account contract](accounts.md) applies to every request. The server resolves the owner from the session and locks the attempt. Writes require the exact origin and `X-CSRF-Token`. Foreign attempts, tasks and practice IDs return 404. The default lookup returns 404 when there is no evaluated attempt. An explicit incomplete attempt returns 409. Stale writes require a refresh. Requests accept only the documented fields.

| Method and relative path | Request and result |
| --- | --- |
| GET with optional `?attempt_id={id}` | Returns the current overview. Defaults to the most recently started evaluated attempt. |
| POST `/{attempt_id}` | Send `result_version`, integer `minutes` and `priorities` containing distinct current skill finding IDs. Returns the accepted overview. |
| PUT `/{attempt_id}/tasks/{task_id}` | Send the current plan `revision`, `status`, integer `minutes` and `activity` of 1–600 characters. Returns the updated overview. |
| POST `/{attempt_id}/tasks/{task_id}/practice` | Starts the next eligible exercise or resumes the active session. Send no body. |
| POST `/{attempt_id}/tasks/{task_id}/practice/{session_id}` | Send either a one-based integer `choice` or nonblank Python `code` up to 65,536 UTF-8 bytes. Returns the exercise and its current grading state. |

The typed [API schemas](../apps/api/app/preparation.py) and [browser contract](../apps/web/src/preparationApi.ts) define the evidence boundary. The overview carries the attempt, goal, result version, rule, pilot flag, grading availability, recommendations and saved tasks. The plan revision and budget are null before acceptance. Each task pins the skill finding, reason, objective and completion criteria. Practice history contains only the permitted exercise view.

## Planning rule

`placepilot-preparation-v1` sorts skill observations by repeated errors, coding, isolated errors, insufficient evidence and observed strengths, then by skill name. Each task includes the diagnosis counts, uncertainty, a skill-specific objective and suggested activity. Section timing and answer changes stay in diagnosis. An unanswered skill invites more evidence. The student chooses which skills to practise.

Select 1–22 skills and 5–600 minutes in total, with at least 5 minutes per task. Allocate equal whole minutes and distribute the remainder in recommendation order. An edit appends a plan version and a task event. The current status can be `accepted`, `postponed`, `completed` or `dismissed`. Resume a task to practise. The remaining time sums accepted and postponed tasks. Marking a task complete records the student's own report. Only graded exercises count toward practice performance.

Migration `0009_preparation` links one plan to each attempt and result version. A newer result retires the earlier plan from the active view. Its history and exposure remain stored. The worker checks the current result before starting and before saving a Python outcome. Preparation never changes the assessment evidence, score or diagnosis.

## Learning inventory and grading

The private collection contains two independent exercises per skill, 40 objective and four Python. The [question bank](question-bank.md) tracks provenance and immutable versions. The local developer pilot may serve submitted original learning drafts pending human review. Standard mode requires publication and valid usage rights. Neither mode allocates assessment items for learning. Exposure is recorded when a session opens, including unsubmitted exercises. The pool excludes previous learning and assessment exposures. Withdrawn material is withheld even from saved views.

Practice is untimed and uses no fullscreen monitoring. The server checks choice positions against the pinned version and grades against the private key. A repeated identical submission returns the saved response. A changed response returns 409. Explanations appear only after grading. Keys, reference programs, private cases and expected outputs stay server-side.

Python requires a verified runner and current worker heartbeat. The [restricted worker](evaluation.md) grades against private cases outside the API. The browser polls every five seconds while queued or running. A 15-minute lease fences late results. Infrastructure failures retry with increasing delays and become unavailable after three attempts. Pending and unavailable responses carry no failure mark. No practice result determines eligibility, mastery or progression.
