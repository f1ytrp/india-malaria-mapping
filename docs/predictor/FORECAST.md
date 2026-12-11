# 2026 District Malaria Persistence Forecast (`B0`)

Written 2026-11-29. Freeze record: [`data/predictor/forecast_2026/forecast_freeze.json`](../../data/predictor/forecast_2026/forecast_freeze.json) (`written_utc`: `2026-11-29T17:36:01Z`).
Script: [`scripts/predictor/forecast.py`](../../scripts/predictor/forecast.py).

**This is a persistence forecast with an empirical 80% uncertainty range. It is not a mechanistic model.**

## 1. What this forecast is

We forecast 2026 district malaria API and expected indigenous cases from the 2025 NCVBDC panel (`panel_dev.csv` and `panel_holdout.csv`).

The frozen predictor evaluation established that last year's rate (`B0`) was not beaten on the hold-out [`docs/predictor/REPORT.md`, `states/predictor/holdout/summary.json`]:

- `B0` was selected in development (`states/predictor/dev/selection.json`).
- On the 8 primary hold-out state-steps, ridge regression (`M1`) performed worse than `B0` (`M1 minus B0` mean rho `−0.067`, 95% interval `−0.111` to `−0.024`) [`docs/predictor/REPORT.md`, `states/predictor/holdout/summary.json`].
- The two-year mean (`B1`) did not beat `B0` (`B1 minus B0` mean rho `−0.016`, 95% interval `−0.046` to `+0.017`) [`docs/predictor/REPORT.md`, `states/predictor/holdout/summary.json`].

We do not claim this forecast beats last year's rate. It **is** last year's rate (`B0 persistence`) plus an empirical 80% uncertainty range.

## 2. How to read this forecast (for a professor)

- **Point forecast (`forecast_api`):** Equal to the unit's `2025` API. We expect high-burden districts in `2025` to remain high-burden in `2026`, because persistence ranks districts well [`backtest_summary.txt`].
- **Uncertainty range (`lower_api`, `upper_api`):** An `80%` empirical range built from observed year-to-year log changes across earlier Indian district steps. In the `2025` pooled backtest, `0.7917` (`79.2%`) of scored districts fell inside this range [`backtest_summary.txt`].
- **Zero-rate districts:** If a district reported `0` indigenous cases in `2025`, `lower_api` stays `0.0`. `upper_api` rises above `0` (`+0.229305` on `log(API + 0.1)`, giving `upper_api = 0.025773` in [`forecast_2026.csv`](../../data/predictor/forecast_2026/forecast_2026.csv)), because zero-rate districts sometimes report cases the next year.
- **Pooled vs per-state ranges:** The main columns (`lower_api`, `upper_api`, `expected_cases_lower`, `expected_cases_upper`) use the pooled `1257`-step interval so every unit uses one rule. When a state has at least `30` historical steps, `state_lower_api` and `state_upper_api` give that state's own empirical `80%` range. Low-endemic states (such as Kerala or Punjab) are narrower under their own range; volatile states (such as Odisha or Chhattisgarh) are wider [`backtest_summary.txt`].
- **Expected cases (`expected_cases_point`, `_lower`, `_upper`):** Multiply the forecast API by the unit's `2025` NCVBDC population in thousands. We mark `population_basis = "2025 NCVBDC, not projected"`.
- **Flags and exclusions:** Read `flags` before acting on any row. Units without a valid `2025` rate appear in `forecast_2026_excluded.csv` with the reason. We never invent missing rates.

## 3. Exact method

1. **Outcome series:** Follow the predictor rule in `scripts/predictor/evaluate.py` and `docs/planning/predictor/P4_PROTOCOL.md`.
   - `2022` and `2023`: use `indigenous_api` for all states.
   - `2024`: Maharashtra uses `total_api` (its `2024` indigenous split is unreliable); all other states use `indigenous_api`.
   - `2025`: Maharashtra uses `indigenous_api` predicted from `2024 total_api`; all other states use `indigenous_api`.
   - `2026` from `2025`: all states use `indigenous_api` (`outcome_type = "indigenous"`).
   - A step's baseline series is the target year's series (`evaluate.py`, lines 38-44). The Maharashtra `2023 -> 2024` step therefore uses `total_api` at both ends.
2. **Point forecast (`B0 persistence`):** Set `forecast_api = api_2025` for every unit with `api_status == "ok"`, a non-empty API, and `population_000 > 0`.
3. **Empirical `80%` interval:**
   - Collect valid consecutive one-year steps `(t -> t+1)` with target year `< T`:
     `delta = log(API_{t+1} + 0.1) - log(API_t + 0.1)`.
   - Compute the empirical `10th` and `90th` percentiles (`q10_raw`, `q90_raw`) via linear interpolation.
   - Clamp `q_low = min(q10_raw, 0.0)` and `q_high = max(q90_raw, 0.0)` so the interval always contains the `B0` point forecast.
   - Map back to API and floor at `0`:
     `lower_api = max(0.0, exp(log(API_t + 0.1) + q_low) - 0.1)`,
     `upper_api = max(0.0, exp(log(API_t + 0.1) + q_high) - 0.1)`.
   - Compute per-state intervals identically when a state has at least `30` steps.
4. **Expected cases:** Multiply API by `population_000` (which equals `API * population / 1000`).
5. **Exclusions:** Write units with `api_status != "ok"`, missing `2025` rows (such as Rajasthan `2025`), or unallocated `2025` units to `forecast_2026_excluded.csv`.

## 4. Backtest: predicting `2025` from `2024`

All numbers in this section come directly from [`data/predictor/forecast_2026/backtest_summary.txt`](../../data/predictor/forecast_2026/backtest_summary.txt).

The backtest builds its empirical interval strictly from steps before `2025` (`2022->2023` and `2023->2024`):

- Pooled pre-`2025` steps: `849`
- Pooled log-change bounds: `q_low = -0.133240`, `q_high = +0.300962` (`q10_raw = -0.133240`, `q90_raw = +0.300962`)
- Scored units: `408` across `16` states (Rajasthan has no `2024` or `2025` panel rows)
- Pooled Spearman rho (all scored units combined): `+0.8259`
- Mean per-state Spearman rho: `+0.7164`
- Pooled `MAE(log API)`: `0.1215`
- Share inside `80%` interval (pooled interval): `0.7917` (`79.2%`)

Per-state `2025` backtest metrics (from `backtest_summary.txt`; state intervals shown where pre-`2025` steps `>= 30`):

| State | Scored units (`n`) | Spearman rho | MAE (`log API`) | Inside `80%` (pooled) | Pre-`2025` steps | State `q_low` | State `q_high` | Inside `80%` (state) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bihar | 37 | -0.023 | 0.0744 | 0.9730 | 74 | -0.1653 | +0.0740 | 0.7568 |
| Chhattisgarh | 21 | +0.983 | 0.2850 | 0.3333 | 42 | -0.2355 | +0.4372 | 0.4286 |
| Gujarat | 27 | +0.948 | 0.0733 | 0.7778 | 54 | -0.2179 | +0.1663 | 0.9259 |
| Haryana | 21 | +0.689 | 0.0399 | 1.0000 | 42 | -0.0109 | +0.0673 | 0.6667 |
| Himachal Pradesh | 4 | +0.775 | 0.0202 | 1.0000 | - | - | - | - |
| Jharkhand | 24 | +0.950 | 0.2448 | 0.4583 | 48 | -0.3129 | +0.5241 | 0.7083 |
| Karnataka | 29 | +0.534 | 0.0504 | 0.9655 | 58 | -0.0113 | +0.0098 | 0.2414 |
| Kerala | 14 | +0.366 | 0.0076 | 1.0000 | - | - | - | - |
| Madhya Pradesh | 50 | +0.702 | 0.1151 | 0.7800 | 100 | -0.1438 | +0.1913 | 0.7400 |
| Maharashtra | 35 | +0.812 | 0.1137 | 0.8571 | 70 | -0.0167 | +0.2325 | 0.7429 |
| Mizoram | 8 | +0.857 | 0.4240 | 0.3750 | - | - | - | - |
| Odisha | 30 | +0.949 | 0.2935 | 0.3333 | 60 | -0.0011 | +0.8435 | 0.4333 |
| Punjab | 19 | +0.453 | 0.0234 | 1.0000 | 38 | -0.0346 | +0.0154 | 0.6842 |
| Tripura | 5 | +1.000 | 0.5065 | 0.4000 | - | - | - | - |
| Uttar Pradesh | 71 | +0.896 | 0.0725 | 0.9155 | 142 | -0.0978 | +0.1722 | 0.8592 |
| Uttarakhand | 13 | +0.572 | 0.0332 | 1.0000 | - | - | - | - |

Calibration reading: pooled coverage (`0.7917`) sits close to `80%`, because over-coverage in low-endemic states (Bihar `0.9730`, Karnataka `0.9655`, UP `0.9155`, Haryana/Himachal/Kerala/Punjab/Uttarakhand `1.0000`) balances under-coverage in high-burden or shifting states (Chhattisgarh `0.3333`, Odisha `0.3333`, Mizoram `0.3750`, Tripura `0.4000`, Jharkhand `0.4583`). State-specific intervals also miss state-wide shifts such as Karnataka (`0.2414`) and Odisha (`0.4333`) when only two pre-`2025` step years exist.

## 5. `2026` forecast parameters and state totals

All numbers in this section come directly from [`data/predictor/forecast_2026/backtest_summary.txt`](../../data/predictor/forecast_2026/backtest_summary.txt) and [`data/predictor/forecast_2026/forecast_freeze.json`](../../data/predictor/forecast_2026/forecast_freeze.json).

- Forecast units written: `408`
- Excluded/missing map units: `64`; unallocated `2025` reporting units: `8`; total excluded rows: `72`
- Pooled historical steps (`2022->2023`, `2023->2024`, `2024->2025`): `1257`
- Pooled applied log-change bounds: `q_low = -0.184760`, `q_high = +0.229305` (`q10_raw = -0.184760`, `q90_raw = +0.229305`)
- Total `2025` population covered (`population_000`): `914527.9`
- Total `2026` expected indigenous cases (`408` forecast units, pooled interval): point `184679.0`, lower `145985.3`, upper `255845.2`

Per-state `2026` empirical log-change quantiles (reported where steps `>= 30`, from `backtest_summary.txt`):

| State | Steps | `q_low` (`q10_raw`) | `q_high` (`q90_raw`) |
|---|---:|---:|---:|
| Bihar | 111 | -0.105423 | +0.105031 |
| Chhattisgarh | 63 | -0.425844 | +0.392674 |
| Gujarat | 81 | -0.211706 | +0.069447 |
| Haryana | 63 | -0.017270 | +0.068849 |
| Jharkhand | 72 | -0.353189 | +0.524827 |
| Karnataka | 87 | -0.009101 | +0.059833 |
| Kerala | 42 | -0.000047 | +0.010919 |
| Madhya Pradesh | 150 | -0.219217 | +0.117089 |
| Maharashtra | 105 | -0.065852 | +0.168487 |
| Odisha | 90 | -0.231101 | +0.779966 |
| Punjab | 57 | -0.020642 | +0.024587 |
| Rajasthan | 33 | -0.067407 | +0.150623 |
| Uttar Pradesh | 213 | -0.090152 | +0.134101 |
| Uttarakhand | 39 | -0.004540 | +0.050104 |

Per-state `2026` forecast summary (from `backtest_summary.txt`; `population_basis = "2025 NCVBDC, not projected"`):

| State | Forecast units | Excluded map units | Unallocated units | `2025` pop (`000s`) | Cases point | Cases lower | Cases upper |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bihar | 37 | 1 | 0 | 131552.0 | 1024.0 | 138.4 | 4678.4 |
| Chhattisgarh | 21 | 5 | 0 | 24762.0 | 22394.0 | 18265.9 | 28803.7 |
| Gujarat | 27 | 6 | 0 | 59232.0 | 2620.0 | 1411.1 | 4821.8 |
| Haryana | 21 | 0 | 0 | 29310.0 | 218.0 | 21.6 | 1029.6 |
| Himachal Pradesh | 4 | 8 | 0 | 3016.3 | 7.0 | 0.0 | 86.5 |
| Jharkhand | 24 | 0 | 0 | 45271.2 | 42236.0 | 34404.2 | 54288.0 |
| Karnataka | 29 | 1 | 0 | 56263.0 | 331.0 | 22.9 | 1866.4 |
| Kerala | 14 | 0 | 0 | 35459.2 | 27.0 | 0.0 | 947.8 |
| Madhya Pradesh | 50 | 0 | 0 | 88884.0 | 2197.0 | 1027.1 | 5054.0 |
| Maharashtra | 35 | 0 | 0 | 131292.5 | 22265.0 | 17357.9 | 31387.0 |
| Mizoram | 8 | 0 | 0 | 1287.3 | 9263.0 | 7678.6 | 11683.5 |
| Odisha | 30 | 0 | 0 | 46676.3 | 62137.0 | 50867.3 | 79354.3 |
| Punjab | 19 | 3 | 0 | 26081.0 | 119.0 | 4.0 | 821.8 |
| Rajasthan | 0 | 33 | 8 | 0.0 | 0.0 | 0.0 | 0.0 |
| Tripura | 5 | 3 | 0 | 2068.0 | 5618.0 | 4640.6 | 7119.2 |
| Uttar Pradesh | 71 | 4 | 0 | 223256.4 | 14146.0 | 10145.6 | 23545.7 |
| Uttarakhand | 13 | 0 | 0 | 10116.8 | 77.0 | 0.0 | 357.6 |
| **TOTAL** | **408** | **64** | **8** | **914527.9** | **184679.0** | **145985.3** | **255845.2** |

## 6. Limits

- **Persistence only:** The point forecast repeats `2025` rates. It cannot anticipate outbreaks, multi-year cycles, or trend reversals. It is not a mechanistic model.
- **Annual data only:** The panels hold yearly totals. The forecast provides no monthly or seasonal early warning.
- **No spraying or testing covariates:** Vector control, bed nets, drug changes, and surveillance testing effort do not enter the forecast.
- **Imported cases:** Diagnosis location does not always match infection location. Kerala reports almost all cases as imported (`27` indigenous vs `1117` imported in `2025`, [`STATE_COVERAGE.csv`](../planning/STATE_COVERAGE.csv)). Jharkhand reports `0` imported cases in every row [`DECISIONS.md`](../planning/DECISIONS.md).
- **Population not projected:** Expected cases use `2025` NCVBDC denominators (`"2025 NCVBDC, not projected"`). Maharashtra `2025` Pune, Nagpur, and Thane exclude `Mc#` populations to avoid double-counting [`DECISIONS.md`](../planning/DECISIONS.md).
- **Units excluded:** `64` map units have no valid `2025` rate (`33` Rajasthan polygons missing `2025` panel rows, plus unvalidated units in Himachal Pradesh `8`, Gujarat `6`, Chhattisgarh `5`, Uttar Pradesh `4`, Punjab `3`, Tripura `3`, Bihar `1`, Karnataka `1`), and `8` new Rajasthan districts remain unallocated [`backtest_summary.txt`, `forecast_2026_excluded.csv`]. Karnataka `2025` indigenous counts carry the documented split mismatch (`450` district sum vs `455` printed state total) [`DECISIONS.md`](../planning/DECISIONS.md).

## 7. Reproduce and freeze record

Run read-only first, then write outputs:

```bash
python3 scripts/predictor/forecast.py --help
python3 scripts/predictor/forecast.py --dry-run
python3 scripts/predictor/forecast.py --out-dir /tmp/forecast_check
python3 -m unittest tests.test_predictor_forecast
```

The committed `forecast_freeze.json` is a frozen record. A plain run into `data/predictor/forecast_2026/` is refused. To check the numbers, write to another folder (second command) and compare the CSV files. Only `--force` replaces the frozen record, and that changes `written_utc` and the script hash.

`data/predictor/forecast_2026/forecast_freeze.json` stores SHA-256 hashes (CRLF normalized to LF) of `scripts/predictor/forecast.py`, both input panels, all three output CSVs, and `backtest_summary.txt`, along with `written_utc` (`2026-11-29T17:36:01Z`). When the `2026` NCVBDC report is published later, researchers can score these frozen predictions prospectively without changing the forecast.

## Scoring the forecast when the 2026 table is published

`scripts/predictor/score_forecast.py` compares the frozen forecast with the real 2026 table. It is a forward test: the forecast was written before the table existed (freeze time in `forecast_freeze.json`).

1. Build the 2026 table in the same way as the earlier years (checked units, D5 rules). Write a CSV with the columns `state`, `boundary_objectid`, `indigenous_api`, optionally `cases` (indigenous cases) and `year`. Union units keep the id text of `forecast_2026.csv` (for example `504;518`).
2. Run `python3 scripts/predictor/score_forecast.py --actual <csv> --year 2026`. The output goes to `data/predictor/forecast_2026/score_2026/` (`score_2026.csv`, `score_2026_summary.txt`). A non-empty folder is refused unless `--force` is given.
3. The script checks every frozen file first and stops if one changed. It does not check when the table was published. State in the report that the table appeared after the freeze time.

The forecast point is last year's API, so the rho and the error also describe "same as last year". Tests: `tests/test_predictor_score_forecast.py`. A rehearsal on the real frozen files with a made-up table (the 2025 values as the "2026" actuals) gave rho 1.0000, error 0.0000 and coverage 1.0000 in the pooled row, which only proves that the machinery runs.
