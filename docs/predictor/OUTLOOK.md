# Suitability outlook for the next year

**What it is.** A map of the *expected* mosquito suitability for the next year. It is the mean V2-H score of 2022 to 2025 in each 1 km cell, with a second map of how much the yearly score moves. It is **not a weather forecast** and **not a forecast of cases**. The climate of the next year is not known, so the best guess is the average of the years we have.

Code: `scripts/v2/outlook.py`. Tests: `tests/test_v2_outlook.py`. Outputs: `data/suitability_outlook/`. Record of hashes: `outlook_freeze.json` (written 2026-11-29T23:18:52Z).

## Files

| File | Content |
|---|---|
| `<State>-expected-score.tif` | Mean of the four yearly combined scores. Same grid as `runs/v2h-2026-11-29/<State>-<year>/v2h.tif`. |
| `<State>-score-spread.tif` | Standard deviation of the four yearly scores in each cell. |
| `district_outlook.csv` | Per district: expected score (mean of the four yearly district means), lowest and highest year, rank in the state, flag for less than 90% valid area in any year. |
| `backtest_scores.csv`, `backtest_summary.txt` | The backtest below. |

Seven states: Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh.

## Method (chosen before the backtest numbers were seen; there is no dated record of that)

1. Expected score of a cell = mean of the yearly scores. A cell that is not valid in every year stays empty (`backtest_summary.txt`: 0 such cells in all seven states).
2. Spread = standard deviation of the four yearly scores.
3. District values use the yearly area-weighted district means that the V2 freeze already used.
4. The mean of all four years is chosen because averaging cancels the noise of one year. The backtest cannot test the four-year mean, because no later year exists. It tests a mean of the earlier years (three years for target 2025). It does not select the choice.
5. In the district test of year Y, a district with less than 90% valid area in any year up to Y is left out.

## Backtest (scores only, no case data)

Predict the score of year Y from the years before Y. Two predictors: last year, and the mean of the earlier years. Numbers are the mean over the seven states, copied from `backtest_summary.txt`.

| Target | Predictor | Years used | Cell rho | Cell MAE | District rho | District MAE |
|---|---|---|---|---|---|---|
| 2024 | last year | 1 | 0.9864 | 0.0167 | 0.9438 | 0.0153 |
| 2024 | mean of earlier years | 2 | 0.9879 | 0.0153 | 0.9446 | 0.0145 |
| 2025 | last year | 1 | 0.9804 | 0.0188 | 0.9361 | 0.0167 |
| 2025 | mean of earlier years | 3 | 0.9911 | 0.0122 | 0.9690 | 0.0107 |

For scale, the standard deviation of the district scores inside a state is 0.0487 (target 2025; the score runs from 0 to about 0.7). The 2023 rows are in the summary file; with one earlier year the two predictors are the same.

## How to read it (for the professor)

- The pattern of suitability barely changes from year to year. The rank order of districts in 2025 is predicted from 2022 to 2024 with a rank correlation of 0.9690 (mean of the seven states). The typical error of a district score is 0.0107, about a fifth of the spread between districts.
- The render of Maharashtra and Kerala (`docs/planning/checks/outlook_2026-11-30/outlook_render_maharashtra_kerala.png`) shows a fine stream-like pattern that does not change, and block-shaped differences between 2025 and the mean. The blocks match the climate grid of about 11 km (`HANDOFF_B.md`). So the stable detail probably comes from the fixed habitat layers. This cause is not tested. The largest yearly spread is 0.0763 (Maharashtra); in the render the spread is highest in the Western Ghats.
- A mean of the earlier years beat "same as last year" for 2025 (three years: district MAE 0.0107 against 0.0167) and was close for 2024 (two years). The layer itself uses four years; that exact choice cannot be tested out of sample.
- This says nothing yet about malaria. In the transfer test on Odisha and Chhattisgarh, last year's cases beat the V2-H score as a predictor of cases (`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`). The case forecast stays the persistence forecast in `FORECAST.md`. The suitability outlook is an environment map, not an input to that forecast.

## Limits

- Four years only. An extreme year may not be in the sample.
- No seasonal weather outlook is used. A hot, dry or wet year can move the score more than the spread shown.
- The spread layer describes 2022 to 2025. It is not a probability interval.
- The test uses the same four years that built the layers, so it shows stability of the score, not skill against real mosquitoes.

## What is needed for a real next-year model

1. **Score the case forecast when the 2026 NCVBDC table is published.** The forecast is frozen (`data/predictor/forecast_2026/forecast_freeze.json`). The scoring script is `scripts/predictor/score_forecast.py` (see `FORECAST.md`); it needs the table.
2. **Build the actual 2026 suitability.** Add 2026 to `years` of each state in `scripts/gee/export_raw_layers.js`, run one small test export first, then the seven states. The December data of ERA5-Land and CHIRPS are expected to be complete only around the middle of January 2027 (an assumption about the data lag; check the dataset before exporting). After the exports, run the V2-H build for 2026 and add 2026 as a backtest target.
3. **Decide the year to show.** The data end in 2025, so "next year" is 2026. If the maps are shown after January 2027, the same expected layer also serves for 2027.
4. **Optional:** adjust the expected score with a seasonal climate outlook. This needs a new source and a new decision.

## Reproduce

```
python3 -m scripts.v2.outlook --dry-run
python3 -m scripts.v2.outlook --out-dir <a new folder>      # check: the outputs equal the committed ones
python3 -m scripts.v2.outlook --force                       # replaces the frozen record
```
A plain run into `data/suitability_outlook/` is refused when `outlook_freeze.json` exists.
