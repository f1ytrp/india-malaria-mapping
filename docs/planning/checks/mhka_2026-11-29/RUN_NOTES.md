# MH-MODEL and KA-MODEL: frozen V1 and V2-H on Maharashtra and Karnataka — run notes

Times come from `date -u` or from the written records. Every number below comes directly from saved outputs in this folder.

## Part 1. Protocol (before any case value)

**Freeze record.** [`docs/planning/checks/v2-freeze-2026-11-29/selection.json`](../v2-freeze-2026-11-29/selection.json) (`written_utc` `2026-11-29T22:19:12Z`) selected `V2-H`. Strict `verify_freeze` passed both before and after Stage 1: `180 of 180 files checked (0 not present on this machine); selected V2-H; PASS` [`verify_freeze_output.txt`](verify_freeze_output.txt).

**Code and tests.** [`scripts/v2/holdout_mhka.py`](../../../../scripts/v2/holdout_mhka.py) adapts `scripts/v2/transfer.py` without editing any frozen file. All `8` unit tests in [`tests/test_v2_holdout_mhka.py`](../../../../tests/test_v2_holdout_mhka.py) passed (`Ran 8 tests in 27.341s`, `OK`, [`test_holdout_mhka.txt`](test_holdout_mhka.txt)). A synthetic Stage 2 dry run on fake data passed without reading real case values (`DRY RUN OK`, [`dry_run_synthetic.txt`](dry_run_synthetic.txt)).

**Protocol.** `python3 -m scripts.v2.holdout_mhka protocol --run runs/mhka-holdout-20261129T233612Z` wrote [`holdout/protocol.json`](holdout/protocol.json) at `2026-11-29T23:36:23Z` [`protocol_output.txt`](protocol_output.txt).

- Maharashtra has `35` map units (`36` boundary polygons; `Mumbai + Mumbai Suburban` is union `366;376`) in `26` blocks (`1° x 1°`).
- Karnataka has `30` map units (`30` polygons) in `19` blocks.
- Outcome and baseline rules copy `scripts/predictor/evaluate.py` and `docs/predictor/REPORT.md`: Maharashtra `2024` evaluates `total` API against `2023` `total` API (`indigenous` also reported); Maharashtra `2025` evaluates `indigenous` API against `2024` `total` API (`total` also reported); Maharashtra `2023` (context) and Karnataka `2023` (context), `2024`, `2025` evaluate `indigenous` API against previous year `indigenous` API (`total` also reported).
- Environmental exclusion fixed in Stage 1: `Mumbai + Mumbai Suburban` (`366;376`) covers `444/542` cells (`0.8191`, below `0.90`) in `2023`, `2024`, and `2025`, so Stage 2 leaves it out [`coverage_check.txt`](coverage_check.txt). All `30` Karnataka units meet `0.90` coverage (lowest `Koppal`, `0.9777`).

## Part 2. The hold-out check (opened once)

Lane A ran (on the owner's instruction to finish all tasks; the owner had not read the protocol text) `python3 -m scripts.v2.holdout_mhka evaluate --run runs/mhka-holdout-20261129T233612Z` once. It wrote `holdout.json` at `2026-11-29T23:44:17Z` [`evaluate_output.txt`](evaluate_output.txt); copies are in [`holdout/`](holdout/).

Spearman rho with the primary outcome API (`95%` percentile district bootstrap interval):

| State, year (outcome; baseline) | `n` | `V1` | `V2-H` | Baseline (last year's API) | `V2-H` partial given baseline |
|---|---:|---|---|---|---|
| Maharashtra 2023 (context; ind / ind) | 34 | +0.626 (+0.38 to +0.79) | +0.672 (+0.42 to +0.85) | +0.771 (+0.53 to +0.92) | +0.277 (−0.17 to +0.66) |
| Maharashtra 2024 (total / total) | 34 | +0.647 (+0.38 to +0.82) | +0.660 (+0.39 to +0.83) | +0.900 (+0.78 to +0.96) | +0.099 (−0.36 to +0.52) |
| Maharashtra 2025 (ind / 2024 total) | 34 | +0.559 (+0.26 to +0.75) | +0.580 (+0.31 to +0.78) | +0.798 (+0.59 to +0.92) | +0.121 (−0.29 to +0.50) |
| Karnataka 2023 (context; ind / ind) | 29 | +0.179 (−0.22 to +0.54) | +0.000 (−0.45 to +0.43) | +0.529 (+0.09 to +0.84) | +0.078 (−0.37 to +0.49) |
| Karnataka 2024 (ind / ind) | 29 | +0.063 (−0.37 to +0.46) | −0.064 (−0.51 to +0.41) | +0.663 (+0.24 to +0.91) | −0.115 (−0.50 to +0.29) |
| Karnataka 2025 (ind / ind) | 29 | +0.348 (−0.06 to +0.70) | +0.282 (−0.14 to +0.62) | +0.534 (+0.16 to +0.77) | +0.358 (−0.04 to +0.66) |

Top and bottom quarter mean primary API (`quarter_size = 8` in Maharashtra, `7` in Karnataka) and secondary ("also reported") rho [`evaluate_output.txt`](evaluate_output.txt):

- **Maharashtra 2023 (context):** top/bottom quarter API `V1` `0.684 / 0.002`, `V2-H` `0.689 / 0.001`, `baseline` `0.699 / 0.001`. Total API rho: `V1` `+0.670`, `V2-H` `+0.749`.
- **Maharashtra 2024:** top/bottom quarter API `V1` `0.887 / 0.002`, `V2-H` `0.881 / 0.004`, `baseline` `0.906 / 0.001`. Indigenous API rho (unreliable split): `V1` `+0.352`, `V2-H` `+0.343`.
- **Maharashtra 2025:** top/bottom quarter API `V1` `0.880 / 0.005`, `V2-H` `0.896 / 0.005`, `baseline` `0.898 / 0.002`. Total API rho: `V1` `+0.514`, `V2-H` `+0.679`.
- **Karnataka 2023 (context):** top/bottom quarter API `V1` `0.007 / 0.000`, `V2-H` `0.007 / 0.001`, `baseline` `0.007 / 0.000`. Total API rho: `V1` `+0.535`, `V2-H` `+0.541`.
- **Karnataka 2024:** top/bottom quarter API `V1` `0.010 / 0.000`, `V2-H` `0.010 / 0.001`, `baseline` `0.015 / 0.000`. Total API rho: `V1` `+0.536`, `V2-H` `+0.466`.
- **Karnataka 2025:** top/bottom quarter API `V1` `0.012 / 0.004`, `V2-H` `0.013 / 0.003`, `baseline` `0.013 / 0.002`. Total API rho: `V1` `+0.359`, `V2-H` `+0.325`.

Over `2024–2025` (method file `9.4` and `9.5`, [`evaluate_output.txt`](evaluate_output.txt)):

| State (`units`, `blocks`) | Mean rho `V1 / V2-H / baseline` | `V2-H minus V1` (block CI; district CI) | Reading | `V2-H minus baseline` (block CI; district CI) | Reading |
|---|---|---|---|---|---|
| Maharashtra (`34` units, `25` blocks) | +0.603 / +0.620 / +0.849 | +0.017 (−0.10 to +0.14; −0.13 to +0.16) | not shown | −0.229 (−0.45 to −0.08; −0.45 to −0.06) | not shown |
| Karnataka (`29` units, `19` blocks) | +0.205 / +0.109 / +0.598 | −0.096 (−0.34 to +0.17; −0.36 to +0.14) | not shown | −0.489 (−0.88 to −0.05; −0.86 to −0.13) | not shown |

Resamples used: Maharashtra block `2000` (dropped `0`), district `2000` (dropped `0`); Karnataka block `1998` (dropped `2`), district `2000` (dropped `0`).

**Second route** ([`second_route_check.py`](second_route_check.py), [`second_route.txt`](second_route.txt)):

- Cases and populations recomputed independently from `malaria_ncvbdc_2022_2024.csv`, `malaria_ncvbdc_2025.csv`, `crosswalk.csv`, and `population_check.csv`: `195` unit-years checked (`189` evaluated), `0` differ.
- `scipy.stats.spearmanr` recomputed for all `30` rhos (`18` primary/baseline and `12` also-reported): largest difference from `holdout.json` is `2.22e-16` (`0.000050` from 4-decimal `holdout_summary.csv`).
- Independent partial correlation (`2025 V2-H` given baseline): Maharashtra `0.121359076878` (`diff = 2.22e-16`), Karnataka `0.358172340438` (`diff = 0.00e+00`).
- Independent `2000`-resample paired block bootstrap (`2024–2025`): Maharashtra `2000` used (`dropped = 0`), max CI diff `2.78e-17` (`V2-H - V1`) and `0.00e+00` (`V2-H - baseline`); Karnataka `1998` used (`dropped = 2`), max CI diff `5.55e-17` and `1.11e-16`.

## Part 3. What it means, in plain words

- **`V2-H` is not shown to be better than `V1` in either state.** In Maharashtra, `V2-H` (`+0.620`) and `V1` (`+0.603`) rank districts almost identically (`+0.017`, block interval `−0.10 to +0.14` crosses `0`). In Karnataka, both `V1` (`+0.205`) and `V2-H` (`+0.109`) rank indigenous API poorly, and `V2-H minus V1` is negative (`−0.096`, `−0.34 to +0.17`).
- **Last year's rate beats `V2-H` in both states.** Mean baseline rho is `+0.849` in Maharashtra and `+0.598` in Karnataka. Both `V2-H minus baseline` intervals stay wholly below `0` (`−0.45 to −0.08` and `−0.88 to −0.05`).
- **After last year's rate is known, `V2-H` adds no clear signal.** Every partial rho 95% interval crosses `0`.
- **Comparison with B9 (Odisha and Chhattisgarh, without pooling states):** In B9 ([`b9_2026-11-30/RUN_NOTES.md`](../b9_2026-11-30/RUN_NOTES.md)), `V2-H` beat `V1` clearly in Odisha (`+1.056`, `+0.66 to +1.34`) and Chhattisgarh (`+0.993`, `+0.32 to +1.48`), largely because `V1` ranked Odisha inversely (`−0.683` and `−0.672`). In Maharashtra and Karnataka, `V1` did not invert, and `V2-H` gave no gain over `V1`. Across all four states in both checks, last year's rate beat `V2-H`, and `V2-H` added no clear partial signal beyond last year's rate.

## Part 4. Units left out and limits

**Units left out and why:**

- **Maharashtra (`34` of `35` units):** **`Mumbai + Mumbai Suburban`** (`366;376`) is left out in `2023`, `2024`, and `2025` because only `444/542` cells (`0.8191`) lie in the common mask (`< 0.90`). Leaving it out drops `6448` of `15206` indigenous cases in `2023`, `8710` of `21078` total cases in `2024`, and `9593` of `22265` indigenous cases in `2025` [`unit_details.txt`](unit_details.txt).
- **Karnataka (`29` of `30` units):** **`Bangalore`** (`329`) is left out in all three years under D5 population flags (`review` ratios `0.57` in `2022`, `0.29` / `2806k` in `2023`, and `0.17` / `1672k` in `2025`, [`unit_details.txt`](unit_details.txt)). In `2023` and `2025` it has `no outcome value` (`rate unvalidated`; `119` of `450` mapped indigenous cases in `2025`); in `2024` it has a valid rate (`1` indigenous, `68` total, `10234k` population) and is left out for `no baseline value (previous year)`. Project units (`A.M.U.`/`U.K.P.N.` in `2022–2024`) stay unallocated in the observation layer.

**Limits:**

1. **Not blind.** Both states' `2024` and `2025` values were opened in the predictor hold-out run of `25 Nov 2026`, and `2022–2023` maps were seen in QGIS (`exposure_statement`). This is a pre-registered test with prior exposure disclosed, not a blind test.
2. **Maharashtra `2024` total API and `2025` denominators.** Maharashtra `2024` evaluates `total` API (`21078` cases) because its `2024` indigenous split (`1724` cases) is unreliable, and `2025` uses `2024` `total` API as baseline. `2025` denominators for Pune, Nagpur, and Thane exclude overlapping `Mc#` populations; `Sindhudurg 2024` uses an imputed denominator (`845.5k`, flagged `0.75` in `population_check.csv`).
3. **Karnataka low indigenous counts and `2025` split mismatch.** Evaluated Karnataka districts have only `114` indigenous cases in `2023`, `240` in `2024` (`245` printed state total in `SLICES.csv`), and `331` in `2025` (`450` mapped across `30` rows vs `455` printed state total, `SOURCE_MISMATCH`). Total-case API rho is higher than indigenous API rho (`V2-H` `+0.466` in `2024`, `+0.325` in `2025`).
4. **Imputed `2023` denominators and small sample sizes.** `Bagalkot`, `Bangalore Rural`, and `Belgaum` use imputed `2023` denominators (`review` ratios `0.05`, `5.27`, `1.64` in `population_check.csv`). With `34` and `29` units, intervals remain wide.
5. **Not done:** `SLICES.csv`, `STATE_COVERAGE.csv`, `DECISIONS.md`, and QGIS atlas layers were left untouched for the owner to update.
