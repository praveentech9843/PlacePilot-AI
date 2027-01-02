# Application screens

Screen IDs describe user-facing views. Related views may share a route or use an accessible dialog. These are design specifications only. Phase 1 has a technical shell and no student features.

## Navigation

The [approved dashboard image](design/dashboard.png) and [design system](design/README.md) guide the student UI. The Phase 1 status shell is available at `/status`.

Phase 2B provides `/login`, `/register`, `/onboarding`, `/profile`, `/logout` and `/dashboard`. Phase 3 adds protected `/drives` for selection, sources and private reports. The drive guide explains the preparation loop. Phase 7 adds [Mentor](mentor.md) at `/mentor` and `/mentor/{attempt_id}`. Students can review consent, choose a skill, ask a question and approve a task change. The following inventory includes future phases.

In Phase 5, S07 explains strict drive and flexible learning modes. S08–S10 show applicable warnings and recovery actions. S20 provides a way to report an interruption.

Public navigation offers an introduction, sources and account access. After sign-in, the main destinations are Home, My target, Preparation, Progress and Account. Contextual actions open the active drive, a review or the mentor. During a timed drive keep the clock, section, save status, help and exit controls visible. Prevent access to hints and mentor actions for the active assessment.

| ID and view | Required information | Primary action and next view | Alternate state or recovery |
| --- | --- | --- | --- |
| S01 Introduction | Purpose, independent practice notice, historical campaign scope, privacy link | Register at S02 or sign in at S03 | Sign in to inspect the catalogue at S06 |
| S02 Registration | Minimum account fields, validation, data-use notice | Create account, complete any required verification, continue to S04 | Explain corrective steps and offer sign-in or recovery |
| S03 Access and account | Signed-out login and recovery, signed-in preferences, sessions, AI consent, export and deletion | Sign in to S04 or manage own account | Handle expired links and sessions. Confirm deletion and explain consequences |
| S04 Home | Selected target, next action, genuine recent activity and plan state | Continue the highest-priority action from the workflow | First visit leads to S05. Distinguish no activity from unavailable data |
| S05 Company and role | Company, program, cohort, practice goal, optional skill, historical badge | Inspect S06 and save target | Explain missing profiles. Resolve any active attempt before switching |
| S06 Drive details and sources | Stage outline, fact and practice labels, limitations, dates, direct citations and corrections | Return to S05 or continue to S07 for a saved target | Flag unresolved or withdrawn details. Offer S20 for errors |
| S07 Start briefing | Scope, timing options, controls, submission policy, practice rubric, inventory and service checks | Explicitly start at S08 or S09 | Explain unavailable material or service without starting the clock |
| S08 Question workspace | Section, time left, prompt, answer controls, navigator, flags and last save | Save and move within section or review at S10 | Mark unsent changes and resolve stale edits. Restore server state on return |
| S09 Coding workspace | Prompt, allowed environment, editor, keyboard help, visible checks, time and save state | Save code, run permitted examples or review at S10 | Distinguish program errors from runner failures. Never expose hidden checks |
| S10 Section review | Answered, flagged, unanswered and unsaved indicators, remaining time and lock warning | Return to an open item, close section or submit the final section | Warn before irreversible navigation. Deadline uses acknowledged work |
| S11 Receipt and evaluation | Attempt reference, submission reason, section status and pending operations | Open S12 when ready or return home | Show retry or invalidation status. Refresh never creates a new submission |
| S12 Round review | Version, part breakdowns, denominators, omissions, time, allowed explanations and corrections | Inspect S14 or optionally open S13 | Explain unassessed work and link to S20 for disputes |
| S13 Interview reflection | Optional skill prompt, checklist, private notes and self-report label | Save or skip, then return to review or S14 | No available prompt leaves test results accessible |
| S14 Diagnosis | Observed patterns, evidence links, uncertainty, suggested focus and student context | Request S15 or build a plan in S16 | Sparse evidence offers practice or S18. Disputed work links to S20 |
| S15 Personal mentor | Consent, data shared, goal, available time, evidence-linked advice and follow-up | Review proposed tasks in S16 | Decline, revoke or continue without AI. Flag unsupported advice |
| S16 Preparation plan | Skill priorities, editable tasks, resources, rationale, effort and completion rules | Start or resume S17, revise plan or choose S18 | Empty plan allows manual choice. Retired resources need alternatives |
| S17 Focused practice | Practice label, skill, exercise, hints, explanation after response and task status | Save progress and return to S16 or S18 | Resume partial work. Identify repeated practice explicitly |
| S18 Fresh check | Eligible baseline, selected skill or full scope, timing and comparison eligibility | Verify availability, then go to S07 | Explain shortage or incompatible conditions. Offer practice or a separate baseline |
| S19 Progress and history | Target and skill filters, dated attempts, accessible trend table, plan activity and corrections | Open prior S12, S16 or S18 | No history prompts S05 or S07. A single baseline shows no delta |
| S20 Help and review | Recovery guidance, issue type, relevant source or attempt reference, optional description and status | Submit a private report and return to the originating view | Avoid duplicate reports. During a drive offer technical help only |

## Shared interaction rules

- Each private view checks the session and object owner. A denied or unknown link offers a safe return without exposing another account's existence. Refresh restores the canonical state.
- Give every data-dependent view loading, empty, recoverable error and unavailable states. Never show a placeholder score. Tell the student which action, if any, is safe to retry.
- Use descriptive headings, labels, text alongside color and predictable keyboard order. Announce saves, section changes and selected time warnings without announcing every second. Return focus after dialogs. Provide a way to leave the code editor using the keyboard.
- At narrow widths, stack the question and navigation, preserve visible save and time controls, and provide a readable table alternative to charts. Disclose device constraints at S07 before time begins.
- Make the campaign and practice status visible from selection through results. Display the rule or evidence behind a metric near the metric. Clearly identify AI suggestions and student notes.
