# Malaria map pack: Himachal Pradesh

Made 2026-12-09 by `scripts/area`. Method details: `docs/area_tool.md`.

## Command

```
'C:\PROGRA~1\QGIS34~1.15\bin\python3.exe' -m scripts.area --state 'Himachal Pradesh' --out 'C:\Temp\area6\Himachal_Pradesh'
```

State key `HimachalPradesh`, pixel box [8410, 3376, 8802, 3708], years 2022-2025.


## Files

- `area_districts.csv`: one row per district. Yearly V2-H combined means, valid-area coverage and the 90% flag,
  the outlook (expected, lowest and highest yearly mean, rank in the state), the frozen 2026 forecast and notes.
- `map.png`, `map.pdf`: one sheet. Expected suitability, spread between years, the 2025 score and the
  2026 forecast.
- `outlook/expected-score.tif`, `outlook/score-spread.tif`: the outlook rasters (mean and population standard
  deviation of the yearly combined score; a cell is empty unless it is valid in every year).
- `scores/<year>/`: the V2-H build of each year (`v2h.tif` with bands combined, rural, urban; `districts.csv`;
  `climate_filled_mask.tif`; `checks.json`; `preview.png`).
- `manifest.json`: time, command, git commit, SHA-256 of every input and output file.

## Limits

- The V2-H score is relative environmental suitability for malaria vectors. It is not a number of cases and not a risk of infection.
- The score was compared with reported cases in 6 states: Madhya Pradesh and Jharkhand (to select the method) and Maharashtra, Karnataka, Odisha and Chhattisgarh (hold-out). In all 4 hold-out states last year's case rate ranked districts better than the score, and the score added no clear signal once last year's rate was known. In other states it is untested (docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md; docs/planning/checks/b9_2026-11-30/RUN_NOTES.md).
- This state has not been tested against reported cases.
- The method was chosen after the version 1 hold-out result was seen.
- The outlook is a 2022-2025 climatology (the mean of the yearly scores). It is not a weather forecast.
- The 2026 forecast is last year's (2025) rate plus an empirical 80% range, not a mechanistic model. It exists for 16 states only.

Forecast columns that are empty mean that no value exists. A value is never invented.
