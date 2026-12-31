# Evaluation and Python runner

## Practice progression proposal

`placepilot-progression-v1` proposes an interview preparation pathway at 60/100 or above and a diagnosis and focused preparation pathway below 60/100. The rule applies only to finalized PlacePilot practice marks under the compatible 100-mark policy. It has no standing as a TCS shortlist cutoff or hiring prediction.

The proposal is inactive. Activation requires explicit owner approval and a dated independent review identifying the policy version, scoring compatibility, threshold, evidence, reviewer and decision. Keep these records private. This release displays the proposal without assigning students a pathway. Interview reflection and [evidence-based diagnosis](diagnosis.md) are optional for every finalized result. AI mentoring remains unavailable.

## PlacePilot practice policy

The proposed `placepilot-practice-v1` policy is pending human review. TCS supplies the historical timing. PlacePilot defines all marks, weighting and comparison rules. See the [campaign evidence](tcs-evidence.md) and [private bank workflow](question-bank.md).

| Component | Calculation | Maximum |
| --- | --- | ---: |
| Numerical, verbal, reasoning and advanced quantitative and reasoning | 15 questions per section. Correct earns one. Incorrect and unanswered earn zero. | 60 |
| Advanced coding | Two problems. Each earns 20 times the fraction of private cases passed, rounded once per problem to two decimals using decimal half-up. | 40 |
| Total | Sum section marks. Percentage equals total divided by 100 times 100. No negative marking. | 100 |

Only approved private cases count. Samples are for verification. UTF-8 comparison normalizes CRLF to LF and removes trailing newlines. Other whitespace is significant. An invalid byte sequence fails comparison. The first failed case in stored order determines the problem verdict. All completed cases contribute to partial credit. A missing or blank problem is unanswered. A missing key, malformed assignment or invalid response blocks grading. An infrastructure failure returns pending with no final marks or percentage. Never turn service failures into student errors.

The [server evaluator](../apps/api/app/evaluation.py) receives trusted version UUIDs and a mapping of UUIDs to stable one-based option positions, source text or null. It validates the exact blueprint and rejects extra responses, invalid positions, duplicate families, mixed forms and unpublished, withdrawn, learning-only or expired material. It reads the keys from immutable records. Output includes counts, marks and maxima by section and skill. A partially correct coding submission counts as incorrect for the outcome count and retains its earned marks. Objective-only percentages use the objective maximum. Keep the policy version alongside any future result.

## Isolation and verification

The operator uses the virtual environment from `apps/api`. Docker Desktop must run Linux containers with seccomp. Pull the pinned Python 3.12 slim image and verify locally.

```powershell
docker pull python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
.\.venv\Scripts\python.exe -m app.runner verify
.\.venv\Scripts\python.exe -m app.verify_references
docker ps -a --filter label=placepilot.runner=4b
```

The [runner](../apps/api/app/runner.py) creates a fresh container for each case, inspects its configuration before start and removes it in a finally block. It sends only the source and one input over stdin. The expected value remains in the trusted evaluator. No application environment, secrets, database connection, host mounts or Docker socket enter the container. The API offers no execution endpoint. Private output and diagnostics are discarded after comparison.

- Network and IPC disabled, no published ports, non-root UID and GID 65534, all capabilities dropped, no new privileges, seccomp, read-only root and Docker init.
- Half a CPU, one CPU-second soft and two hard, six seconds wall time, 64 MiB RAM with no extra swap, eight processes, 32 descriptors, no core dumps. The combined output limit is 64 KiB. Source and input are limited to 64 KiB and 1 MiB respectively.
- Syntax, runtime, timeout, OOM and wrong output have separate statuses. Excess output counts as a runtime error. Docker errors, failed cleanup and missing verification produce infrastructure failure. If Docker becomes unavailable during cleanup, inspect the labelled containers after recovery and remove only confirmed leftovers.
- The ten fixed probes verify isolation, stdin and stderr separation, disposal, syntax, runtime, excessive output, wall timeout, memory, process and CPU limits. A failed check removes the local proof. The catalogue reports the recorded proof for the current runner and image. Before execution the operator checks the current engine, version, image and runner digest. The proof is local operational evidence.
- Local Docker isolation requires a separate security review before public deployment. A shared kernel, Docker daemon privileges, resource contention, deliberately chosen exit codes and interruption of the host process remain limitations. The bootstrap's syntax status is a diagnostic, not a security boundary.

## Human review and release gates

1. Use the private ID map and inspection command in the [question bank guide](question-bank.md). Review each item independently. Check options, explanations, rights, family independence and the matched forms. For coding, inspect case coverage, boundaries, reference logic and outputs. Record evidence and authorization through the existing operator workflow. Reference verification confers no approval.
2. Review the exact policy, including the case mix and rounding. The authorized operator can record an actual decision in `.private/4b/policy-review.json` with fields `version`, `sha256`, `decision`, `reviewer` and `evidence`. The approval value is `approved`. Use the SHA-256 of `apps/api/app/scoring.py`. An absent, malformed or mismatched record leaves the policy pending. Protect the local file and independently verify the reviewer and evidence. The file is an operator record, not a signed identity.
3. Check the current inventory and both disjoint forms. The catalogue shows eligibility, content review coverage, policy review, evaluator availability and the last local runner verification. Follow the [local pilot checklist](assessment-api.md#local-pilot-checklist) to verify the remaining admission gates.

The reference command reads the database in a read-only transaction. It runs the four private drafts with their samples and hidden cases and prints aggregate verdicts only. No student data or attempts are created.
