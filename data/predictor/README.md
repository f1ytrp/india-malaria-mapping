# data/predictor

Files of the predictor track (branch `predictor-plan`; plan in `docs/planning/predictor/`).

| File | Content | Made by |
|---|---|---|
| malaria_older_states.csv | NCVBDC 2022-2025 rows for UP, Bihar, Rajasthan, Punjab, Haryana, Uttarakhand, Himachal Pradesh | scripts/predictor/parse_older_states.py |
| crosswalk_older.csv | unit to polygon rules for those states (same columns as the shared crosswalk) | scripts/predictor/crosswalk_older.py |
| panel_dev.csv | district-year panel with cases, tests, population, API and two lags | scripts/predictor/build_panel.py |
| panel_exclusions.csv | state-years left out and unallocated units | scripts/predictor/build_panel.py |
| env_features.csv | version 1 environment layers per district and year, from committed tables | scripts/predictor/env_features.py |

env_features.csv limits: Jharkhand and Madhya Pradesh have 2022-2025. Bihar, Haryana, Punjab, Rajasthan, Uttarakhand and
Himachal Pradesh have 2023 only (their yearly layers belong to 2023; the four static layers apply to any year). Uttar Pradesh
has no rows. A candidate that uses the yearly layers can only be tested on steps whose last year has a row.
