# Phase 4A question verification and publication

Reviewed **29 December 2026** for `tcs-india-nqt-2026`, version 1, India, graduating batches 2024–2026. The [campaign evidence register](tcs-evidence.md) defines the historical scope. The review checked source identity, campaign fit, question provenance and permission to store, display and evaluate material in PlacePilot. Search and source screening took place outside the bank. No question text or keys were copied.

## Source decisions

| Publisher and original reference | Publication date and relevant year | Evidence and reuse decision |
| --- | --- | --- |
| Tata Consultancy Services, [All India NQT Hiring](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring) | Publication date unstated. 2026 event. | Official campaign. The test table and FAQs 4 and 6 establish structure and timing. No sample paper or authorized past items located on this page. Use the reviewed pattern only. |
| Tata Consultancy Services, [Ignite campaign](https://www.tcs.com/careers/india/tcs-bsc-ignite-Hiring) and [linked sample PDF](https://www.tcs.com/content/dam/global-tcs/en/pdfs/who-we-are/careers/tcs-smarthiring-sample-question-paper.pdf) | Publication date unconfirmed. The 2026 Ignite page links the undated sample. | Official sample for B.Sc Ignite and Smart Hiring. The cover and the linking page identify another programme. No permission established for PlacePilot reuse. Excluded. |
| TCS iON, [NQT IT product](https://www.tcsion.com/hub/national-qualifier-test/it-career-readiness-pack/) | Publication date and campaign year unconfirmed. | Search listing advertises practice access. Direct page access failed during review. No attributable items or redistribution grant established for this campaign. Withheld. |
| divyansh1502, [recalled material index](https://github.com/divyansh1502/Aptitude/blob/main/05-company-wise/tcs-nqt/previous-questions.md) | Publication date unconfirmed. Reports research in October 2026 and includes recollections attributed to 2024–2026. | Secondary compilation. Individual candidate origin, exam occurrence and rights chain unverified. Excluded. |
| Freshersnow, [third-party paper](https://files.freshersnow.com/wp-content/uploads/2023/01/TCS-NQT-12th-September-2021-Slot-1-Question-Paper.pdf) | Publication date unconfirmed. Filename claims September 2021. | Search listing only. A date in a filename cannot establish an exam occurrence or permission. No verified connection to this drive. Excluded. |

The [TCS website terms](https://www.tcs.com/who-we-are/legal/legal-disclaimer) limit downloading to personal, non-commercial use and restrict reproduction and distribution. The review found no separate grant for PlacePilot. The terms page provides no confirmed publication date. An official sample establishes sample status only. A verified previous-year item needs independent evidence of actual administration in the claimed year plus reuse rights. Candidate reports require a traceable account, permission from the relevant rights holders and separate review. Unverified materials stay outside the bank. No original or generated practice content was substituted.

## Actual inventory

The application inventory command returned **0 imported, 0 reviewed, 0 published, 0 rejected, 0 withdrawn and 0 unavailable stored versions**. Screening excluded sources before ingestion. The number of inaccessible external questions is unknown. All five sections lack authorized material.

| Part | Section and claim | Assessment families | Learning families |
| --- | --- | ---: | ---: |
| Foundation | Numerical ability · A3b | 0 | 0 |
| Foundation | Verbal ability · A3c | 0 | 0 |
| Foundation | Reasoning ability · A3d | 0 | 0 |
| Advanced | Advanced quantitative and reasoning ability · A3f | 0 | 0 |
| Advanced | Advanced coding · A3g | 0 | 0 |

All difficulty bands, skill and topic groups, origins and review states are empty. The CLI reports the actual nonempty groups. Reviewed counts include rejected decisions. Published counts reflect publication status. Availability additionally requires a live drive and unexpired rights. Unavailable counts stored versions outside the eligible pools. Learning rights never contribute to assessment capacity.

## Controlled operator workflow

Run from `apps/api` with the virtual environment Python. The bank has no student write or item-reading routes. The authenticated catalogue returns aggregate counts only. Keep source documents and submission files outside the repository. The operator account and independent reviewer must be verified by the person controlling database access. Operator labels are audit entries, not identity credentials.

1. Verify the original document and exact question locator. Obtain a written grant covering storage, display, evaluation, answers and the intended use. Confirm the grant's owner, scope and expiry. Record a private evidence reference and the authorization reference. Check actual question provenance and campaign applicability. Stop if any check fails.
2. Inspect the private submission against [the schema](../apps/api/app/question_bank.py). Supply `campaign`, `drive_version`, `locator`, `concept`, `section`, `skill`, `topic`, `difficulty`, `prompt`, `explanation` and `source`. The source contains `origin`, `url`, `publisher`, `published_on` (null if unknown), `year`, `evidence`, `verified_on`, `authorization`, `rights_verified` (true after verification), `scope` and optional `expires_on`. Choose `official_sample`, `verified_previous_year` or `candidate_reported`. Use `assessment` or `learning` and classify difficulty as `easy`, `medium` or `hard`. These classifications belong to PlacePilot.
3. For the first four sections supply distinct `options` and a one-based `correct_option`. For coding supply `reference_solution` and private `cases` with `stdin` and `expected`. Review their correctness manually. No code runs. Assign the same canonical concept to paraphrases, parameter changes and variants. Compare against the existing bank before admitting a new family. Normalized fingerprints catch exact duplicates. Semantic equivalence requires judgment.
4. Submit one private JSON file using `python -m app.question_bank ingest --operator <id> --file <path>`. The transaction returns a UUID. A variant must reference the latest version through `revision_of`. Changes require a new version. The bank rejects duplicate normalized prompts and prevents two published versions of one family.
5. An independent reviewer inspects the source, permission, classification, answer and explanation. Record a decision with `python -m app.question_bank approved --id <uuid> --operator <reviewer> --note <review-reference> --verified`. Use `rejected` with a reason for a failed review. The operator publishes with `published`, the same arguments and explicit confirmation. The checks validate structure and attestations. They cannot independently authenticate a license.
6. Use `withdrawn` with ID, operator and reason to remove a published version from availability. Keep its evidence and decisions. Withdraw an old version before publishing a successor. Run `python -m app.question_bank inventory --operator audit` to inspect totals. The optional `--test` flag targets the isolated database. A withdrawn campaign or expired permission excludes affected versions.

## Proposed baseline and fresh reassessment

Use the same historical integrated blueprint for both forms. The [official pattern](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring) gives Foundation 75 minutes and Advanced 115 minutes. The section split is 25, 25, 25, 25 and 90 minutes in the order above. The [evidence register](tcs-evidence.md) explains the Advanced ambiguity. No official item counts, marking rules or hiring thresholds have been inferred.

For each approved section, difficulty and skill combination, let the per-form requirement be **n**. A baseline and matched reassessment require **2n** distinct, eligible assessment families after excluding all prior exposures and outstanding reservations. The availability function returns the missing families per group. Learning items and other versions of a family cannot fill the gap. A complete form requires positive coverage across all five sections. With zero eligible families, every section is short. A numerical target depends on the approved mix.

Future allocation must recheck eligibility transactionally and exclude exposure across assessment, learning, explanations and coaching. Match the version, timing, scope and rubric for comparison. The current check accepts exclusions as input and creates no reservations or attempts. User approval remains necessary for original practice content, per-form counts, difficulty and skill mix, and practice scoring rules. The review workflow does not authorize assessment entry.
