# B9 (NEW-MODEL): frozen V1 and V2-H on Odisha and Chhattisgarh — run notes

Lane B, branch `b9-new-model`. Times are from `date -u` or from the written records. Every number below is copied from a saved output in this folder.

## Part 1. Before any case value

**Freeze record.** `docs/planning/checks/v2-freeze-2026-11-29/selection.json`, `written_utc` 2026-11-29T15:59:58Z, selected V2-H. `verify_freeze --allow-missing` first crashed on this machine. After the fix in `scripts/v2/verify_freeze.py` (the verifier is not a frozen file) it printed `150 of 180 files checked (30 not present on this machine); selected V2-H; PASS` (`verify_freeze_output.txt`). See the HANDOFF_B entry of 2026-11-29T22:26Z.

**Inputs.** V1 used this machine's raw exports in `exports/gee-exports/<State>/` (checked in B3). V2-H used `runs/v2h-2026-11-29/<State>-<year>/v2h.tif` from Git. These files are hashed in the freeze record and passed the check above.

**V1 build** (`python -m scripts.v2.transfer_reference --out runs/b9-v1-20261130`; output `v1_build.txt`, records in `v1/`). The wrapper calls the frozen `scripts/v2/reference.py` (`build_state`, `map_sheet`) without any change. That gives the same Jharkhand OLD criteria, functions, weights and checks as the Maharashtra, Karnataka and Kerala maps.

| State | Year | Cells with a score | Districts below 90% | Score min–max | Largest error, 32-cell independent check |
| --- | --- | --- | --- | --- | --- |
| Odisha | 2022 | 165038 / 166872 | Puri | 0.2899–0.8209 | 2.9e-08 |
| Odisha | 2023 | 165040 / 166872 | Puri | 0.2776–0.822 | 2.9e-08 |
| Odisha | 2024 | 165040 / 166872 | Puri | 0.3234–0.8214 | 3.0e-08 |
| Odisha | 2025 | 165038 / 166872 | Puri | 0.3625–0.8411 | 3.0e-08 |
| Chhattisgarh | 2022 | 145717 / 145791 | none | 0.2342–0.7793 | 2.9e-08 |
| Chhattisgarh | 2023 | 145717 / 145791 | none | 0.2461–0.7646 | 2.0e-08 |
| Chhattisgarh | 2024 | 145717 / 145791 | none | 0.295–0.792 | 3.0e-08 |
| Chhattisgarh | 2025 | 145717 / 145791 | none | 0.3693–0.7901 | 2.9e-08 |

I looked at both map sheets (`v1/<State>/<State>-malaria-suitability.png`). Odisha has NoData over Hirakud reservoir and Chilika lake. Puri, next to Chilika, is below 90%.

**Evaluation code** (`scripts/v2/transfer.py`, tests `tests/test_v2_transfer.py`, 12 tests OK in `test_transfer.txt`). The design follows `DECISIONS.md` of 21 November 2026 ("Treat Odisha and Chhattisgarh as separate transfer checks after the freeze, using indigenous API and the previous year's indigenous API where valid") and method file sections 9.3 to 9.5. The full plan is in `transfer/protocol.json` (`plan`). In short:

- District values use the area-weighted common-mask mean of `select.py`. A test shows identical values to the frozen `select.district_values` for Kerala 2022 (14 districts).
- A district with less than 90% common-mask area is left out. A missing outcome or baseline (including an unvalidated population under D5) leaves the district out, and the district is named. It is never set to 0.
- Transfer years are 2024 and 2025. 2023 is context only.
- Statistics are those of section 9.4. The block bootstrap uses 1° squares, 2,000 resamples and seed 20261116. The reading rule is section 9.5, applied per state.
- A synthetic end-to-end dry run (made-up outcomes, no case value read) passed: `dry_run_synthetic.txt`. Its numbers mean nothing.

**First attempt (disclosed).** Protocol 1 was written at 2026-11-29T22:46:25Z (`attempt1/protocol.json`). The first `evaluate` read the Odisha observation layer into memory and then stopped on Chhattisgarh. The error was `ValueError: invalid literal for int() with base 10: '518;504'` (`evaluate_output_attempt1_crash.txt`). No statistic was computed, nothing was printed and no `holdout.json` was written.

- Cause: Raigarh + Baloda Bazar is one union map unit (crosswalk rule `union_polygons`, user decision 22 November 2026).
- Fix: a union map unit is one evaluation unit, with one score over both polygons and the block of the union centroid. This was decided from the layer structure (`boundary_objectid`) and the crosswalk rule, not from values, and it is tested (`UnionUnits`).
- Because `transfer.py` changed, protocol 1 no longer matches its code. A new protocol was written in a new folder.

**Protocol 2** (the one used): written 2026-11-29T22:50:09Z (`transfer/protocol.json`, `protocol_output.txt`). Freeze PASS. Odisha has 30 units in 16 blocks. Chhattisgarh has 26 units (27 polygons) in 13 blocks.

## Part 2. The transfer check (opened once)

`python -m scripts.v2.transfer evaluate --run runs/b9-transfer-20261130b` wrote `holdout.json` at 2026-11-29T22:50:25Z (`evaluate_output.txt`; tables `transfer/holdout_summary.csv`, `transfer/holdout_districts.csv`). Outcome: indigenous API. Baseline: the previous year's indigenous API.

Spearman rho with indigenous API (95% district bootstrap interval):

| State, year | n | V1 | V2-H | Baseline (last year's API) | V2-H partial, after the baseline |
| --- | --- | --- | --- | --- | --- |
| Odisha 2023 (context) | 29 | −0.691 (−0.88 to −0.42) | +0.307 (−0.06 to +0.58) | +0.938 (+0.82 to +0.98) | +0.466 (+0.12 to +0.71) |
| Odisha 2024 | 29 | −0.683 (−0.86 to −0.40) | +0.508 (+0.15 to +0.75) | +0.960 (+0.88 to +0.98) | −0.323 (−0.59 to +0.16) |
| Odisha 2025 | 29 | −0.672 (−0.86 to −0.37) | +0.249 (−0.07 to +0.53) | +0.948 (+0.84 to +0.98) | +0.330 (−0.11 to +0.61) |
| Chhattisgarh 2023 (context) | 21 | +0.173 (−0.26 to +0.58) | +0.844 (+0.55 to +0.96) | +0.974 (+0.90 to +1.00) | +0.454 (−0.04 to +0.80) |
| Chhattisgarh 2024 | 21 | −0.026 (−0.51 to +0.46) | +0.877 (+0.69 to +0.95) | +0.953 (+0.84 to +0.99) | +0.199 (−0.40 to +0.66) |
| Chhattisgarh 2025 | 21 | −0.296 (−0.66 to +0.19) | +0.787 (+0.47 to +0.92) | +0.983 (+0.92 to +1.00) | −0.054 (−0.43 to +0.60) |

Over 2024–2025 (method file 9.4 and 9.5):

| State | Mean rho V1 / V2-H / baseline | V2-H minus V1 (block interval) | Reading | V2-H minus baseline (block interval) | Reading |
| --- | --- | --- | --- | --- | --- |
| Odisha | −0.678 / +0.378 / +0.954 | +1.056 (+0.66 to +1.34) | shown | −0.576 (−0.95 to −0.27) | not shown |
| Chhattisgarh | −0.161 / +0.832 / +0.968 | +0.993 (+0.32 to +1.48) | shown | −0.136 (−0.30 to −0.05) | not shown |

The plain district bootstrap gives the same readings: Odisha +0.65 to +1.37 against V1 and −0.87 to −0.32 against the baseline; Chhattisgarh +0.46 to +1.44 and −0.33 to −0.05. All 2,000 resamples were used in each state.

Total-case API (also reported) gives the same picture. V2-H scored +0.497 and +0.249 in Odisha 2024 and 2025, and +0.870 and +0.777 in Chhattisgarh. V1 scored −0.662, −0.672, −0.018 and −0.239.

**Second route** (`second_route.txt`): indigenous cases per map unit, rebuilt from the observation tables and the crosswalk, equal the layer values in 168 of 168 unit-years. `scipy.stats.spearmanr` reproduces all 18 rho values (largest difference 0.000047, from 4-decimal rounding).

## Part 3. What it means, in plain words

- **V2-H ranks districts much better than V1 in both states.** The gain is clear: in both states the interval is fully above 0. V1 ranks Odisha districts almost in reverse (rho about −0.68 in every year), so part of the gain is V1 being wrong, not V2-H being very good. This fits the V1 weakness noted in the method file, section 3: the elevation function ranks forest plateau lowest.
- **Last year's API is far better than V2-H in both states** (baseline mean +0.954 and +0.968). That was expected (method file 9.5: "Do not expect this").
- **After last year's API is known, V2-H adds no clear information** in the transfer years. All four partial rho intervals include 0. Odisha 2023 (context only) is the one exception.
- These are two transfer checks, each reported alone. They are not the primary V2 test (Maharashtra and Karnataka), and they do not replace it.

## Part 4. Limits

1. **Not blind.** The 2024 and 2025 values of both states were opened in the predictor hold-out run of 25 November 2026, and the 2022–2023 maps were seen in QGIS (freeze record exposure statement). This is a test fixed before it was run, not a blind test.
2. **Chhattisgarh uses 21 of 26 units.** Bastar, Dakshin Bastar Dantewada, Surguja, Durg and Raipur have case counts but no indigenous API: the layer marks their rate "rate unvalidated" (D5 population flag in 3 or 4 years; `transfer/holdout_districts.csv`, column `flags`). Bastar and Dantewada are forest districts in the south, the region that V2-H is built to find, so their absence can change the result in either direction.
3. **Odisha uses 29 of 30.** Puri is below 90% of its area in the common mask (Chilika lake).
4. Few units: intervals are wide, and quarter means move with one district.
5. The first evaluation attempt read the Odisha layer into memory before it stopped (Part 1). Nothing was printed or used.
6. Not done: no atlas or QGIS change (Lane A); no second review (my own review only).
