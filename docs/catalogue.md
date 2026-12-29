# TCS catalogue and publication

The [evidence register](tcs-evidence.md) records the scope and limitations. Version 1 of `tcs-india-nqt-2026` uses one official [TCS campaign page](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring), reviewed 29 December 2026. The event is historical. The integrated test has two parts. The interview is conditional on shortlisting. The source leaves the Ninja requirement unclear. The planned use of both parts for every preparation goal and the Ninja-first delivery order are PlacePilot decisions.

## Student API

Use the [session contract](accounts.md) with the same origin and CSRF header on writes. All paths use `/api/v1`. A signed-in student with a completed profile can choose a target at `/drives`.

| Method | Contract |
| --- | --- |
| GET `/catalogue` | Returns published drives with company, campaign, cohort, location, version, source and claim locators, timings and goals. Also returns the caller's selection or null and private issue statuses. A withdrawn selection has `available: false`. |
| PUT `/target` | Supply `campaign`, integer `version`, exact `goal` and optional `skill_focus` from the student's profile. Replaces the current selection atomically. |
| POST `/source-issues` | Supply `campaign`, `version`, `claim` and a description of 1–1000 characters. Returns 201 with the private report ID and status. One report per student and claim. |

The session determines ownership. Extra fields are rejected. Unknown or withdrawn versions return 409. Invalid goals, skills and claims return 422. The composite foreign key binds a selection to a listed goal and version. The drive row lock serializes saves with withdrawals. The API offers no student access to publication commands.

## Operator workflow

From `apps/api`, use the virtual environment Python. The commands below apply to the application database. The optional `--test` flag selects the isolated test database.

1. Reopen the official source. Check campaign, cohort, status, date, stages, timing, scope and conflicting statements. Withhold publication if any required evidence is missing. Review the fixed release in [publication.py](../apps/api/app/publication.py) against the register. The command checks the source prefix, review date, claim set, locators and timing totals. Human review establishes the facts.
2. Apply `python -m alembic upgrade head` and run `python -m app.publication publish` once. Publication is transactional. A duplicate version fails and the database permits only one active version per campaign.
3. Run `python -m app.publication issues` privately to review open reports. The output includes descriptions. Keep it out of logs and commits. Resolve reviewed reports with `python -m app.publication resolve --issue <UUID>`.
4. For a material correction or lost evidence, run `python -m app.publication withdraw --reason "Source requires review"`. Withdrawal hides the drive and blocks new selections while preserving linked records. Publish corrections under a new version after review. A different campaign needs a new identifier. Never overwrite published facts or silently transfer a student's choice.

The browser test publishes the same reviewed snapshot temporarily to the empty test database. Its cleanup removes the test account, its dependent records and that snapshot. The application catalogue persists.
