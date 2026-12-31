# Evidence-based assessment diagnosis

Open **My drive**, choose a finalized result and select **View diagnosis**. The screen shows the submitted evidence for that drive at any score. The historical TCS campaign supplies timing. The [PlacePilot evaluation policy](evaluation.md) defines the marks. Diagnosis has no hiring or progression effect.

## Eligibility and provenance

A diagnosis requires an evaluated attempt, a completed grading job, a receipt, a matching frozen input revision and the latest valid evaluation result. The server checks the pinned policy digest, question versions, independent families, section windows, saved revisions and agreement with stored section, skill and total evidence. Inconsistent evidence returns an unavailable state. The grading worker writes per-item outcomes for new results, including coding marks and verdicts. The original result remains authoritative.

For results predating Phase 6A, the server uses the existing objective comparison against the last accepted answers. Each coding skill has one task in this blueprint. Its saved skill totals establish the outcome and marks. A missing execution verdict stays unknown for answered tasks. Unanswered tasks show the omission. The diagnosis never runs submitted code or changes stored marks.

Standard assessments require published, reviewed material. The authorized local developer pilot uses submitted original practice items with provisional skill labels. The screen identifies this limitation. The rule operates on a single attempt and does not establish a persistent difficulty, cause or personal trait.

## Provisional rule

`placepilot-diagnosis-v1-proposed` awaits human review. The following observations guide practice. The rule has no authority over hiring, progression or assessment admission.

| Evidence | Interpretation and suggested priority |
| --- | --- |
| At least three answered independent objective families in a skill and two or more incorrect | Show the repeated misses for this drive. Review the skills with the most misses first. |
| At least three answered and exactly one incorrect | Show an isolated error and suggest checking the method. |
| At least three answered and all correct | Show an observed strength and suggest maintenance practice. |
| Fewer than three answered | Show insufficient evidence. Unanswered items never count as errors. |
| Section closed at its deadline | Record the deadline. If unanswered items remain, suggest timed checkpoints. |
| Unanswered items before the deadline | Show omissions and suggest checking completeness before closing. |
| Consecutive saved values differ | Count changes, including clears. Flag edits and identical saves add no changes. No item duration or intention is inferred. |
| Coding task | Show earned marks, outcome and available verdict. A partial solution retains its credit. A single task has limited diagnostic value. Infrastructure failures leave grading pending or unavailable. |

The student can expand each observation to see the question position within its section, last saved revision when available, outcome, marks and changes. The private evidence uses allocation references linking to pinned versions. The student receives neither private keys nor hidden cases, code, solutions, unseen questions or other students’ data.

## API and audit

All paths start with `/api/v1/attempts/{attempt_id}/diagnosis`. The [session contract](accounts.md) applies. The server checks ownership under the attempt lock.

- `GET` returns the finalized summary, rule, result version and findings with feedback. The first read persists findings. Repeated reads reuse the same records. An unavailable result returns HTTP 409. Other accounts receive HTTP 404.
- `POST /{finding_id}/feedback` accepts `kind` of `context` or `dispute` and a nonblank `body` of up to 1,000 characters. The request requires the exact origin and session CSRF header. Identical submissions return the existing record. A dispute records the student’s objection and leaves the result intact.

Findings are unique by attempt, result version, rule, kind and scope. The highest result version determines current visibility. Supersession hides older findings immediately and rejects new feedback on them. The original findings and feedback remain linked to the earlier result for audit. The next read generates findings for the latest verified version. There is no correction endpoint in this phase.

Migration `0008_diagnosis` adds two tables. Existing evaluation results stay intact. The worker stores new item evidence inside the existing result evidence field. Use the [setup guide](setup.md) to migrate each database with its own configuration.
