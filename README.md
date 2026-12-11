# District-level malaria mapping in India

This repository holds the code, data and maps of the project "District-level malaria mapping in India" (December 2026). The report is [docs/report/PROJECT_REPORT.pdf](docs/report/PROJECT_REPORT.pdf).

It contains:

- Checked district maps of reported malaria for 36 states and union territories, 2022–2025, from the NCVBDC annual reports.
- The V2-H habitat suitability scores for 14 states, 2022–2025, and their suitability outlook.
- The 2026 district forecast for 16 states.
- One QGIS project with all layers, and an offline web map.

The scores show relative environmental suitability. They are not infection probabilities.

## Set up

1. Install QGIS 4.2 or later from your operating system's package manager.
2. Install the Python packages: `python -m pip install -r requirements.txt`

## Open the QGIS project

```bash
qgis maps/interactive/india-mosquito-atlas.qgz
```

The project opens on the national map of 2025 malaria API. The other groups are off at start. Turn on one group, then choose one layer. Right-click a layer and select Layer Notes to read its source and limits. All data paths are relative, so the project opens from any folder.

## Open the web map

```bash
cd presentation/site && python -m http.server 8765
```

Then open <http://localhost:8765/> in a browser. The workflow `.github/workflows/pages.yml` publishes the same site with GitHub Pages. To turn it on, open Settings, then Pages, and set Source to GitHub Actions.

## Run the code

- Run the tests: `python -m unittest discover -s tests`
- Check the QGIS project: `python tests/check_qgis_atlas.py`
- Build the V2-H map pack of one state (needs the Earth Engine exports): read [docs/area_tool.md](docs/area_tool.md).
- Add a new year: read [docs/NEW_YEAR_RUNBOOK.md](docs/NEW_YEAR_RUNBOOK.md).
- More run commands: read [RUNNING.md](RUNNING.md).

Use the Python that comes with QGIS (on Linux, `/usr/bin/python`) for the scripts that import `qgis`.

## Folders

| Folder | Contents |
| --- | --- |
| `scripts/` | Python code: parsing, district crosswalk, V2-H scores, outlook, forecast, QGIS build |
| `tests/` | Unit tests and the QGIS project check |
| `data/` | NCVBDC tables, district boundaries, observations, forecast and outlook |
| `maps/interactive/` | The QGIS project and its layers |
| `runs/` | V2-H results (frozen run) and the map packs of 7 northern states |
| `states/` | Older 2023 state models and the two pilot states |
| `presentation/site/` | The offline web map |
| `docs/` | The report, method notes and run guides |

## Not included

- The Earth Engine raw exports (too large). The scores built from them are included.
- Publisher copies of the research papers, and one state document marked for internal circulation.
- Most dated check outputs. The report's source tables (`docs/report/REPORT_SOURCES*.md`) cite files that are not in this repository.
- The raw inputs of the 2023 state models. Their results are included in `runs/`.

Because of these gaps, two tests fail: `test_every_frozen_file_exists_in_the_repository` (one frozen planning note is not included) and `test_model_states_agree_with_state_config` (needs the raw 2023 inputs).
