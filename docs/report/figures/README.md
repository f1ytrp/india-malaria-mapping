# Report figures (Lane B task B17)

Made on 8 December 2026 from existing outputs only. Each PNG is 300 dpi and has a script beside it. The run outputs are in `docs/planning/checks/b17_2026-12-08/fig*_output.txt`. Each figure was opened and checked for labels, units, legend and source line.

| File | Caption | Input | Command |
|---|---|---|---|
| `fig1_national_api_2025.png` | Reported malaria by district, India, 2025: API (total cases per 1,000 people), 682 map units, national class limits pooled over 2022–2025. White = reported 0, grey = no validated rate (Bangalore), hatched = J&K polygon with no NCVBDC reporting unit | `maps/interactive/national/india-district-malaria.geojson` | `.venv/Scripts/python.exe docs/report/figures/fig1_national_api_2025.py` |
| `fig2_holdout_rho.png` | Spearman rho (95% interval) of version 1, V2-H and last year's API with the district API in the four test states, 2024 and 2025. **Descriptive, not blind: these states' 2024-2025 values were opened in the predictor hold-out of 25 November 2026** | `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`, `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` (per-year tables) | `.venv/Scripts/python.exe docs/report/figures/fig2_holdout_rho.py` |
| `fig3_forecast_backtest.png` | Persistence forecast backtest, 2025 predicted from 2024: rank skill and share of units inside the 80% range, by state, sorted by rho. Same label as Figure 2 | `data/predictor/forecast_2026/backtest_summary.txt` | `.venv/Scripts/python.exe docs/report/figures/fig3_forecast_backtest.py` |
| `fig4_area_pack_odisha.png` | One area-tool map sheet (Odisha): expected V2-H suitability 2022–2025, spread between years, 2025 score and the 2026 forecast. Same label as Figure 2 | `python -m scripts.area --state Odisha` (manifest copy: `docs/planning/checks/b17_2026-12-08/fig4_pack_manifest.json`) | see the docstring of `fig4_area_pack_odisha.py` (three steps) |
| `fig5_old_vs_new_rho.png` | Old suitability model, V2-H and last year's API: Spearman rho (95% bootstrap interval) with the district API 2023 in the seven states that have an old model (Bihar, Uttar Pradesh, Rajasthan, Haryana, Punjab, Himachal Pradesh, Uttarakhand). Open markers: fewer than 5 districts with cases. **Descriptive, not blind: these states' case data were used in the predictor development.** Added 9 December 2026 (B16) | `docs/planning/checks/b16_six_2026-12-09/summary.txt` (run output: `docs/planning/checks/b16_figure_2026-12-09/fig5_output.txt`) | `.venv/Scripts/python.exe docs/report/figures/fig5_old_vs_new_rho.py` |

## Notes

- **Colours.** Categorical colours follow a fixed order: V2-H blue, version 1 orange, last year's API green. The map uses one blue ramp from light to dark. The palette validator could not be run, because Node.js is not on the Lane B machine; the three colours are the first three slots of a pre-validated reference palette.
- **Figure 4 text.** The sheet is the tool's own `map.pdf`, rasterised at 300 dpi with Poppler `pdftoppm`; the area tool writes `map.png` at 150 dpi. Figure 4 only adds the title strip.
  - The sheet shows a small stray "0°" label near the Odisha coast in each panel. It comes from the area tool's rendering and is not in this figure script.
- **Figure 1 boundaries.** The boundary file is of mixed vintage. New districts are drawn inside their parent district (report section 3.3).
