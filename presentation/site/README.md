# District-level malaria mapping in India (offline presentation site)

Static, offline interactive web page for inspecting India district-level malaria observations (2022–2025), 2026 persistence forecasts, and V2-H habitat suitability (2022–2025 plus Mean 2022–2025 outlook) in 7 states.

## Start

Run from the repository root:

```bash
cd presentation/site && /usr/bin/python -m http.server 8765
```

Then open <http://localhost:8765/> in a browser.

URL hash parameters are supported (`layer=obs|v2h`, `year=2022..2025|outlook`, `measure=api|total_cases`, `unit=<boundary_objectid>`), for example:

- <http://localhost:8765/#unit=356&year=2024> (Gadchiroli, Maharashtra, reported observations 2024)
- <http://localhost:8765/#unit=329&year=2025&measure=total_cases> (Bangalore, Karnataka, reported total cases 2025)
- <http://localhost:8765/#layer=v2h&year=2025> (V2-H habitat suitability 2025, 7 states)
- <http://localhost:8765/#layer=v2h&year=outlook> (V2-H Mean 2022–2025 suitability outlook)
- <http://localhost:8765/#layer=v2h&unit=468&year=2025> (Koraput, Odisha, reported API + V2-H scores)

## Rebuild prepared data

```bash
/usr/bin/python presentation/site/build_data.py
```

Reads the repository GeoJSON and GeoTIFF sources, writes `presentation/site/data/districts.geojson`, renders 35 transparent `EPSG:4326` RGBA PNGs (7 states × 2022–2025 + outlook) into `presentation/site/data/v2h/` on a single fixed scale (`0` to the pooled 99th percentile `0.4839`), and writes `presentation/site/data/v2h/manifest.json`.

## Data provenance (every field)

| Site field(s) / asset | Source file & field(s) | Notes |
|---|---|---|
| `boundary_objectid`, `district`, `state`, geometry | `maps/interactive/national/india-district-malaria.geojson` | 682 map units across 36 states/UTs; geometry simplified in `build_data.py` (`0.01` deg, 4 decimals) |
| `total_cases_2022..2025`, `indigenous_cases_2022..2025`, `api_2022..2025`, `population_000_2022..2025`, `api_basis_2022..2025`, `flags_2022..2025`, `source_units_2022..2025` | `maps/interactive/national/india-district-malaria.geojson` (matching properties) | NCVBDC 2022–2025 district tables; `api` is total cases per 1,000 population; Census 2011 fallback or D5 group-check rules marked in `api_basis` and `flags` |
| National pooled colour breaks (`api`: `[0.0027, 0.0071, 0.021, 0.088, 57]`; `total_cases`: `[4, 12, 34, 140, 27209]`) and palette | `docs/planning/checks/national_fallback_2026-12-06/build_output.txt` & `scripts/build_qgis_atlas.py` (`OBSERVATION_COLORS`, `observation_renderer`) | Pooled over 2022–2025 across all mapped units; grey = no data / not validated, white = reported 0 |
| `fc_api`, `fc_lower`, `fc_upper`, `fc_api_2025`, `fc_cases`, `fc_cases_lower`, `fc_cases_upper`, `fc_pop_000`, `fc_pop_basis`, `fc_state_lower`, `fc_state_upper`, `fc_flags`, `fc_union_note`, `fc_method`, `fc_model_note`, `fc_outcome_type` | `maps/interactive/forecast-2026/forecast-2026.geojson` (properties only) | 408 units in 16 states; persistence of 2025 indigenous API with pooled empirical 80% range |
| `v2h_2022..2025`, `v2h_outlook`, `v2h_flag`, `v2h_note` | `maps/interactive/malaria-v2h/<State>-district-suitability.geojson`, `maps/interactive/suitability-outlook/<State>-outlook.geojson`, `runs/v2h-2026-11-29/<State>-<year>/districts.csv` | 209 map units across 7 modeled states; districts below 90% valid area coverage (Mumbai) are marked `"not scored"`; union unit `518;504` uses `valid_area_weight` from `districts.csv` |
| `data/v2h/<State>-<year>-V2H.png` & `<State>-outlook.png` + `manifest.json` | `maps/interactive/malaria-v2h/<State>-<year>-V2H.tif` & `data/suitability_outlook/<State>-expected-score.tif` | 1 km cells in `EPSG:4326`, transparent outside state, white-to-dark-green scale `[0, 0.4839]` (99th percentile of 5,214,752 annual cells) |
| Header title, authors, supervisor, and key results strip | `docs/report/PROJECT_REPORT.md`, `docs/planning/checks/national_fallback_2026-12-06/build_output.txt`, `docs/planning/checks/b18_2026-12-09/proxy_output.txt`, `docs/predictor/FORECAST.md` | Copied verbatim from the cited files |
| Offline map library (`vendor/leaflet.js`, `vendor/leaflet.css`, `vendor/images/*`) | Leaflet 1.9.4 | Bundled locally; no external tiles or network requests |
