# Predictor: plan (branch `predictor-plan`)

Written 2026-11-26. Status: **PROPOSAL. Nothing here is approved and nothing is built.**
The owner (Lane A) has to approve step 0 before any code is written. The text of this file is mine; the numbers in section 2 were printed from files in this session.

## 0. Branch rules (so no past work is lost)

- Work only on `predictor-plan` and on branches that start with `pred-` (for example `pred-p1-panel`). `predictor-plan` was made from `origin/main` at `b442e8c`. Its upstream link is removed on purpose, so a plain `git push` cannot go to `main`.
- Nothing is merged into `main` until the owner decides the final design.
- New files only, in these places: `docs/planning/predictor/`, `scripts/predictor/`, `data/predictor/`, `tests/test_predictor_*.py`, `states/predictor/`.
- Do not edit, delete or rename any existing file. Exception: one additive line in a shared file, each one listed in the pull request and approved by Lane A. These stay Lane A's: `SLICES.csv`, `DECISIONS.md`, `STATE_COVERAGE.csv`, `.gitignore`, `HANDOFF.md`, `build_qgis_atlas.py`, all `.qgz`.
- Keep the existing six state models, version 1, V2 and the Odisha/Chhattisgarh work as they are. The predictor does not replace the V2 plan; it runs beside it.
- To go back: `git checkout main` (after `git pull`); nothing on `main` changes.
- Do not run `git push` from this branch without writing the branch name: `git push -u origin predictor-plan`.

## 1. What the predictor is

- **Question:** given the data up to year Y, which districts will have the highest malaria rate in year Y+1?
- **Target:** next year's district API (cases per 1,000 population, NCVBDC population from the same row). Outcome type per state follows `DECISIONS.md` (indigenous; Maharashtra 2024 total).
- **Why this is different from the map:** the suitability map scores the environment. The predictor starts from last year's rate, which already ranks districts well, and asks if anything adds to it.
- **Limits that cannot be fixed:** annual data only (no monthly or seasonal forecast); about 3 year-to-year steps per district (2022→2023, 2023→2024, 2024→2025); no layer for spraying, nets or testing quality (tests examined is a partial stand-in); a gain over last year's rate will probably be small.

## 2. Data that exists now (counts only; printed from `data/observations/malaria_ncvbdc_2022_2024.csv`)

Reporting units per state, 2022 / 2023 / 2024 (district and special units, state totals not counted):

| State | Units | State | Units |
|---|---|---|---|
| Chhattisgarh | 28 / 33 / 33 | Madhya Pradesh | 52 / 52 / 53 |
| Gujarat | 41 / 41 / 41 | Maharashtra | 37 / 37 / 35 |
| Jharkhand | 24 / 24 / 24 | Mizoram | 9 / 9 / 9 |
| Karnataka | 36 / 36 / 36 | Odisha | 30 / 30 / 30 |
| Kerala | 14 / 14 / 14 | Tripura | 8 / 8 / 8 |

- 2025 comes from `malaria_ncvbdc_2025.csv` (same ten states).
- Columns usable as features: `tests_examined`, `population`, `indigenous_cases`, `imported_cases`, `total_cases`.
- The older NCVBDC reports (UP, Bihar, Rajasthan, Punjab, Haryana, Uttarakhand, Himachal) are in `data/disease-reports/` as the same workbooks and the 2025 PDF, but are **not parsed** into the observation table. The six model states in `scripts/state_registry.py` are Himachal Pradesh, Bihar, Haryana, Punjab, Rajasthan and Uttarakhand; Uttar Pradesh is separate.
- Years before 2022 are **not in the repository**. They have to be downloaded by hand (step P8).

## 3. Who may see what (hold-out)

Rule 4 of `TEAM_PLAN.md` stays. The predictor adds one rule.

| Group | States | Use |
|---|---|---|
| Development | Madhya Pradesh, Jharkhand, and the older states after P1 (Uttar Pradesh, Bihar, Rajasthan, Punjab, Haryana, Uttarakhand, Himachal Pradesh) | Build and choose the model. All years may be used. |
| Hold-out | Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh, and (per the P5 prompt) Gujarat, Mizoram, Tripura | No 2024 or 2025 malaria value printed, plotted or correlated before the freeze record exists. Scripts may write rows and report PASS or FAIL. |

- A hold-out state's 2022 and 2023 values may be used as inputs for the 2024 forecast. They are not tuned against.
- Guard in code: the evaluation of a hold-out state stops if `states/predictor/freeze.json` is missing or a hash differs (same pattern as V2 section 9.2).
- Do not mix with V2: the predictor freeze is a separate record. If the owner wants one combined hold-out, say so in the step 0 decision.

## 4. Steps

| Step | Slice | Output | Done when |
|---|---|---|---|
| P0 | Decision note for the owner | `docs/planning/predictor/DECISION_REQUEST.md` | Owner answers the 5 questions in it |
| P1 | District-year panel for development states | `data/predictor/panel_dev.csv`, parser additions in a new file | Row sums equal printed totals for each state-year; crosswalk applied; unit tests pass |
| P2 | Environment features per district-year | `data/predictor/env_features.csv` | Feature values equal an independent recalculation for 25 cells; coverage listed |
| P3 | Metrics and baselines | `scripts/predictor/metrics.py`, `baselines.py`, tests | Persistence, 2-year mean and "last value ranks" reproduce the version 1 baseline numbers for Jharkhand and Madhya Pradesh |
| P4 | Development models and selection | `states/predictor/dev/selection.json` | Selection written before any hold-out value is read |
| P5 | Freeze | `states/predictor/freeze.json` | Plan, code, inputs, district lists, crosswalk each have a SHA-256 |
| P6 | Hold-out, opened once | `states/predictor/holdout/` | One run; results reported as they are |
| P7 | Maps, report, decision | `docs/predictor/REPORT.md`, optional QGIS layers | Every sentence with a number points to an output file |
| P8 | (optional, manual) older years 2018–2021 | `data/disease-reports/` | Source URL, date and checksum recorded |

### 4.1 Candidates (fixed in P4 before any run)

All are for one target: log(API + 0.1) of year Y+1 (the +0.1 is a constant fixed here; no other value is tried).

- **B0** Last year's API (the reference to beat).
- **B1** Mean of the last two years' API (only for steps with two prior years).
- **M1** Ridge regression: log API(Y), log API(Y−1) if present, log tests examined(Y), a state effect.
- **M2** M1 plus environment: version 1 district scores (OLD), and the V2-H score if the V2 exports and build exist at that time.
- **M3** M2 with last year's change (log API(Y) − log API(Y−1)) as a feature.

No other candidate and no tuning after P5. Penalty strength is chosen by leave-one-year-out inside the development states, written before P5.

### 4.2 Development test (P4)

- Folds: leave one year-step out (2022→2023, 2023→2024, 2024→2025); and leave one state out. Both reported.
- Metrics per state-step: Spearman rho of the forecast with the actual API; mean absolute error on the log scale; share of the top-quarter districts found in the forecast top quarter; Spearman rho of forecast change with actual change (the hard test).
- Selection: the candidate with the highest mean rho over the development state-steps. If two are within 0.05, the simpler one wins (B0, B1, M1, M2, M3).

### 4.3 Hold-out test (P6)

- Primary: Maharashtra and Karnataka 2023→2024 and 2024→2025, then Odisha and Chhattisgarh the same steps (eight state-steps). Kerala, Gujarat, Mizoram and Tripura are reported as description (too few units or too few indigenous cases).
- Success: mean (selected − B0) over the primary state-steps above 0, and its 95% interval by paired block bootstrap (1° × 1° blocks, 2,000 resamples, seed fixed in P5) fully above 0.
- If B0 is selected in P4, the predictor makes no claim and the report says so.
- Expected result, stated now so it is not hindsight: a small or unproven gain over B0. A negative or null result is a valid result and is reported in full.

## 5. Risks and limits

- **Few steps:** 3 per state-year pair gives wide intervals. More years (P8) is the strongest fix.
- **Reporting changes:** units split or merge between years (Chhattisgarh 28→33). The crosswalk rules apply to both years of a pair; a unit with no rate in either year is dropped and listed.
- **Indigenous split:** unreliable for Maharashtra 2024, Kerala, Karnataka 2025. Use the outcome rules of `malaria_method_v2.md` section 9.3.
- **Surveillance:** a district can rise because it tests more. Tests examined is in M1–M3; this is a partial control, not a cure.
- **Leakage:** never build a feature from the year being predicted. Unit test: shuffle the target year and check the forecast does not change.
- **What the model cannot say:** it does not explain why. It is not an early-warning system (annual data).

## 6. Time (my estimate, not from the repo)

P0 1 day (waiting for the owner) · P1 1 to 2 sessions · P2 1 session (more if V2 is included) · P3 1 session · P4 1 session · P5 half a session · P6 1 session · P7 1 to 2 sessions · P8 1 to 2 days by hand. In total about 7 to 10 sessions, 1.5 to 3 weeks on the calendar.
