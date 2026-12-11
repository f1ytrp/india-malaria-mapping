# P4 protocol: development models and selection

Written 2026-11-25T22:16:02Z (`date -u`), **before** any P4 model was fitted or any P4 result was read. It fills the gaps of sections 4.1 and 4.2 of `PREDICTOR_PLAN.md`; where they differ, this file is the later and more exact text. Development states only: Madhya Pradesh, Jharkhand, Uttar Pradesh, Bihar, Rajasthan, Punjab, Haryana, Uttarakhand, Himachal Pradesh. No hold-out state is read.

## 1. Rows and steps

- A **state-step** is one state and one target year Y (2023, 2024 or 2025). The forecast uses data of years before Y only. Rajasthan has only the target year 2023.
- Outcome: `y = log(indigenous API of Y + 0.1)`. Units with no API (api_status not ok) are left out and counted.
- A state-step is **scored** only if at least 8 units remain. Others are listed and not scored.

## 2. Candidates

| Name | Forecast of y |
|---|---|
| B0 | `log(API of Y-1 + 0.1)` |
| B1 | mean of `log(API+0.1)` of Y-1 and Y-2 (needs both) |
| M1 | ridge on: `l1` = log(API of Y-1 + 0.1); `lt` = log(tests examined of Y-1 + 1); state dummies |
| M2 | M1 plus `old` = OLD score district mean of year Y-1 (`env_features.csv`) |
| M3 | M2 plus `d` = `l1` minus `l2` (needs API of Y-2) |

Ridge: closed form, features standardised on the training rows, intercept not penalised, all other coefficients penalised with the same penalty. In leave-one-state-out the held state's dummies are all 0.

## 3. Penalty

- Grid fixed here: 0.01, 0.1, 1, 10, 100.
- For each of M1, M2, M3 separately: the penalty with the highest mean Spearman rho over the **common state-steps** (section 4) in the leave-one-year-step-out folds. A tie goes to the larger penalty.
- Written to `states/predictor/dev/penalty.json` **before** `results.csv` and `selection.json` are made. The run step refuses to start without it.

## 4. Folds, units, selection

- **Leave-one-year-step-out:** for target year Y, train on all development rows whose target year is not Y; test on the rows of Y.
- **Leave-one-state-out:** train on all other states' rows (all target years); test on the held state.
- **Common units:** in each state-step a unit is scored only if all of `l1`, `l2`, `lt`, `old` exist for it, so all five candidates are scored on the same units. A **common state-step** is a scored state-step that has at least 8 such units. Selection uses only common state-steps.
- Training uses every row for which the candidate's own features exist (not only the common units).
- Metrics per state-step: Spearman rho of the forecast with actual API; MAE on log(API + 0.1); top-quarter overlap; change rho (forecast change against last year's API). All candidates are reported on the common state-steps and, separately, on every state-step where the candidate has a forecast.
- **Selection:** the candidate with the highest mean rho over the common state-steps in the leave-one-year-step-out folds. If the two best are within 0.05, the simpler wins, in the order B0, B1, M1, M2, M3. Leave-one-state-out is reported and does not change the choice.
- Written to `states/predictor/dev/selection.json` with the time from `date -u`.

## 5. What is not allowed after this point

No candidate, feature, grid value, minimum size or rule is changed after the first result is read. A change is a new protocol version and is recorded with the reason. All candidates, including losers, are reported.
