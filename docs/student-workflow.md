# Student workflow

The [screen inventory](screens.md) defines each S-number. The [requirements](product-requirements.md) define measures and evidence. All transitions below are proposed PlacePilot behavior.

## From first visit to another attempt

| Step | Student action | System response and next destination |
| --- | --- | --- |
| 1. Enter | Register or sign in at S01–S03. Complete the required student profile before entering S04. | Restore the student's own state at S04. In Phase 3 the drive area displays the reviewed campaign and saved goal. |
| 2. Select | Choose TCS, a reviewed campaign, a role goal and optional skill focus at S05. Inspect S06. | Save the target and show a source-linked brief. Allow changes before the clock starts. |
| 3. Prepare | At S07, review the timing, controls, recovery policy and practice rules. Choose standard or adjusted timing. Confirm start. | Validate the current version, availability and unique content. Create the attempt and start its first section together. A failed preflight consumes no time. |
| 4. Simulate | At S08–S09, answer, flag, revisit within the section, write code and check the save indicator. Review at S10. | For the initial profile, progress through Foundation then Advanced. Lock each closed section. Advance on confirmation or deadline. No coaching or grades appear mid-drive. |
| 5. Submit | Confirm the final section or reach the last deadline. Follow S11. | Freeze acknowledged work and return a stable receipt. Show evaluation status until a result is available. A retry opens the same receipt. |
| 6. Review | Inspect S12 by stage, part and skill. Optionally practice an interview at S13. | Link results to submitted work and permitted explanations. Label reflection as self-reported. Return to S12 or continue directly to S14. |
| 7. Diagnose | Inspect observations and possible causes at S14, report an issue at S20 or add context. | Suggest a focus with supporting evidence. If evidence is sparse, offer a narrower check or student-selected practice. No forced failure label. |
| 8. Get guidance | Choose personal AI coaching at S15 after reviewing its data use, or go straight to S16. | Show advice linked to finalized findings. Accept or adjust a proposed plan. When consent is absent or a provider fails, use reviewed rule-based suggestions. |
| 9. Practice | Choose time available, reorder tasks in S16 and complete focused work at S17. | Save task progress and feedback separately from the drive. Offer a fresh check when the student is ready. No compulsory task count. |
| 10. Reassess | At S18 select a prior baseline, skill check or full drive and confirm conditions at S07. | Build a fresh form and reuse the simulation and review flow. A shortage blocks the start and preserves the baseline. |
| 11. Track and repeat | Open S19 to inspect change and revisit any finalized review. | Show compatible comparisons, remaining gaps and choices to continue practice, revise the plan or change goals. S04 reflects the latest state on return. |

## Attempt lifecycle

In Phase 5 the student chooses strict placement drive mode or flexible learning. The lifecycle below applies to strict drives. Flexible learning supports self-paced practice. A second session must resolve the existing assessment before taking control. Preserve the registered item and option order on resume. Log fullscreen and visibility changes with configurable warnings. A switch or connection loss alone cannot produce a cheating verdict.

| Current state | Event and guard | Result |
| --- | --- | --- |
| No attempt | Confirm a valid briefing with available inventory | Active, first section open. Repeated starts return the active attempt. |
| Active | Save before the server deadline with the current revision | Active, revised acknowledgment. A stale edit must reload before replacing anything. |
| Active | Close a nonfinal section or pass its deadline | Active, preceding section locked and next section open. |
| Active | Confirm final submission or reach the final deadline | Submitted, immutable snapshot with submission reason and receipt. |
| Active | Confirm withdrawal | Abandoned, retained as incomplete with no grade. Seen content stays excluded from fresh checks. |
| Submitted | Evaluation starts | Evaluating. A transient failure remains pending with retry status. |
| Evaluating | All required evaluators return conclusive outcomes | Finalized. Publish the review once and update history. |
| Active, submitted or evaluating | Verified disruption makes the required evidence unusable | Invalidated with an explanation and a fresh retry path. Exclude from comparisons. |
| Finalized | A reviewed correction affects a published result | Preserve the original revision, flag it and link a replacement or invalidation. Refresh findings and comparisons. |

## Returning and exceptional paths

- **Resume.** S04 prioritizes an active attempt, a pending receipt, an unreviewed result, then the next unfinished task. History remains reachable. Reauthentication restores only the original owner's destination. An active attempt keeps its deadline.
- **Connection loss.** Show the last acknowledged save and any unsent change. Retry while the section is open. The server advances deadlines even with a closed tab. On reconnect, recover current state and explain missed deadlines. Do not silently accept late work. A reported incident can trigger review.
- **Target changes.** Allow one active simulation per student. Resume or explicitly abandon it before switching. Other goals retain separate history. Reopen past results in their original context.
- **Freshness.** Exclude content families previously exposed in assessments, practice, explanations or coaching. Reserve a complete matching form before launch. Never silently substitute familiar questions. Continued practice may repeat clearly labeled material.
- **Comparison.** Require finalized, valid work with matching goal, scope, skill mix, difficulty bands, rubric, timing mode and compatible profile version. Compare the same measure with both denominators shown. A focused check can compare with a matching skill subset only. Label a different design as a new baseline.
- **No improvement or insufficient evidence.** Explain what changed and what is still unknown. Let the student revise the focus, check for disruptions or practice another way. Keep the previous plan and results available.
- **Consent changes.** S03 provides privacy controls. Withdrawal stops further AI use and returns the learner to manual planning. Account deletion follows the published retention policy and invalidates active sessions.
