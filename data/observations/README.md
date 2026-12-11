# Observation tables

Built by slices S02 and MAL-01 (12 November 2026).

| File | Content | Rebuild | Check |
| --- | --- | --- | --- |
| `malaria_ncvbdc_2022_2024.csv` | NCVBDC district malaria, 2022–2024, for Jharkhand, Karnataka, Kerala, Madhya Pradesh and Maharashtra. 503 rows: 488 reporting units and 15 printed state totals. | `python -I scripts/observations/parse_ncvbdc_malaria.py` | `python -I scripts/observations/observations.py data/observations/malaria_ncvbdc_2022_2024.csv` and `python -m unittest tests/test_observations.py` |
| `malaria_ncvbdc_2025.csv` | NCVBDC PDF malaria, 2025, for the same five states. The approved Karnataka split is `SOURCE_MISMATCH`. All printed values are retained. | `/usr/bin/python -I scripts/observations/parse_ncvbdc_malaria_2025.py` | `/usr/bin/python -I scripts/observations/observations.py data/observations/malaria_ncvbdc_2025.csv` and `/usr/bin/python -m unittest tests/test_malaria_2025.py` |
| `malaria_ncvbdc_2025_notes.md` | Source hash, column mapping, same-source sums, the approved source exception and exact `pdftotext` lines for every 2025 row. | Written by the 2025 parser above. | Unlisted differences return exit code 1. The exact listed discrepancy stays `SOURCE_MISMATCH`, not `PASS`. |

## Rules

- One row = one reporting unit / disease / period / case definition / source. The key is in `KEY` in `scripts/observations/observations.py`.
- A blank cell means "not reported". It is never 0. `observation_status` is `missing` when `cases` is blank.
- `unit_type`: `district`; `special_unit` (name has `#` or `##`); `state_total` (the printed state total row, kept so that the check can compare against it). Do not add `state_total` rows into a map or a sum.
- Malaria `cases` = total cases (indigenous + imported). `indigenous_cases`, `imported_cases` and `total_cases` are kept separately. The model outcome is indigenous cases (DECISIONS D4).
- `population` is the NCVBDC `POP. IN (000'S)` value, unit `thousand persons`. Karnataka (several years, for example Bagalkote 2023) and Maharashtra 2024 (Pune, Nagpur) have flagged values (DECISIONS D5). The table keeps the printed values unchanged.
- `tests_examined` = `Total (BSE+RDT)` (slides and rapid tests examined). Use it for slide positivity.
- `source_unit_name` keeps the source text exactly. Only leading and trailing spaces are removed.
- `source_page` is blank: the rows come from the NCVBDC Excel files (`source_sheet`, `source_row`), not from PDF pages.
- `boundary_unit_id` and `mapping_status` stay blank in this table. Map units come from the GEO-01 crosswalk: join on the key in `crosswalk/README.md`.

## Footnote marks (`#`, `##`)

Searched with `pdftotext -layout` in the 2022, 2023 and 2024 NCVBDC PDFs. None of them has a legend for the marks.

- `#` appears on municipal corporations (for example Ahmadabad MC#, Nashik MC#, Pune MC#), health districts (Basirhat HD#), project units (A.M.U. Almatti#, U.K.P.N. PURA#) and BBMP#. Inferred meaning: non-civil reporting unit. This is an inference, not a source statement.
- `##` appears only in 2024, on **Mumbai##** and **Delhi##**. Both are whole-city units. Meaning unknown.

## Reporting notes

- Jharkhand reports 0 imported cases in all 72 district rows and the 3 state total rows (2022–2024). The table keeps 0 as printed. Each Jharkhand row has the note "reporting note, not a verified zero".
- The parser reads three header layouts: one label per cell with a sub-header row (2022 Tables 9–10, 2023); merged label cells (2022 Tables 11–13); and one national sheet with a State column and a repeated header on each page (2024). It finds columns by header text.

## 2025 PDF conventions (MAL-2025)

- The population and page rules above describe the 2022–2024 workbooks. The 2025 file keeps population in persons. Set `population_unit` to `persons`. Convert to thousands only in the layer builder when mapping resumes.
- `source_page` is the PDF page index. Each row says "PDF page index; report prints no page numbers". `source_sheet` and `source_row` stay blank. The table line is in `notes`.
- `tests_examined` is Slides tested + RDT tested. Positive Others tested and the printed Total Tested stay in `notes`. The source has no separate mass-screening case column. API uses Total Cases / Total as its numerator.
- The 2025 parser checks the repeated header. It stops on a missing numeric cell or an unclear layout. It never fills a blank with zero.
- The source unit name stays as printed, including the state total label. `boundary_unit_id` and `mapping_status` stay blank until the crosswalk is used.
- The user chose district-only denominators for Pune, Nagpur and Thane in 2025. Both district and Mc# rows carry the exact approved flag. Cases are added. Mc# populations stay out of the API denominator. The raw source population check keeps them. This exception does not apply to earlier years.
- Karnataka's district component sums differ from its printed state components. The user approved the exact joint tuple on 14 November 2026. Checks retain `SOURCE_MISMATCH`. Every affected row and feature carries the note. No case was moved. The printed state row stays unchanged. Exact values and PDF lines are in `malaria_ncvbdc_2025_notes.md` and DECISIONS.md.
- Rebuild the crosswalk with `/usr/bin/python -I scripts/observations/crosswalk.py`. Rebuild the layers with `/usr/bin/python -I scripts/observations/build_malaria_layers.py`. These commands exit 0 for PASS and the exact listed source exception. Any other difference exits 1. `/usr/bin/python scripts/build_qgis_atlas.py` accepts only PASS or that listed exception. Its gate checks the exact values, record coverage and current source components.
- `population_000()` in the layer builder is the single persons-to-thousands conversion. The crosswalk reuses it for population ratios. Its 2025 population ratio uses the district-only denominator exception. The raw source total check still includes every printed population.
- The builder freezes historical imputation and class limits at the original 2022–2024 window. A flagged 2025 denominator uses the four-year D5 check. It still needs prior PDF verification before any imputation. Bengaluru Urban 2025 is unvalidated; its API is null.

The 2025 class limits pool all four years. Historical class limits stay fixed. Compare the recorded values when comparing years.
