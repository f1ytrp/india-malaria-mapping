"""UP-01: write a copy of UP_Malaria_Consolidated.csv with the 2022 and 2024 columns in their right years.

The audit of 7 November 2026 (docs/audits/2026-11-07-existing-data.md, Uttar Pradesh, item 1) found that the
2022 and 2024 columns of the consolidated table are swapped relative to the NCVBDC annual-report workbooks.
docs/planning/checks/up01_2026-11-30/up01_years.py confirms it for all 75 districts.

This script exchanges Pop, Cases, IR and API between 2022 and 2024. Cell text is copied unchanged (no
rounding). The 2023 columns and the three-year columns (IR_Avg, IR_Weighted, Total_Cases_3yr) do not depend on the
year order and stay as they are; the script recomputes them to prove it. The original file is not changed.

  python scripts/uttar-pradesh/fix_consolidated_years.py
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TABLES = ROOT / 'states' / 'Uttar Pradesh' / 'tables'
SOURCE = TABLES / 'UP_Malaria_Consolidated.csv'
TARGET = TABLES / 'UP_Malaria_Consolidated_years_corrected.csv'
SWAPPED = ('Pop', 'Cases', 'IR', 'API')


def three_year(row):
    years = ('2022', '2023', '2024')
    cases = [float(row[f'Cases_{y}']) for y in years]
    pops = [float(row[f'Pop_{y}']) for y in years]
    irs = [float(row[f'IR_{y}']) for y in years]
    return round(sum(irs) / 3, 4), round(sum(cases) / sum(pops) * 100, 4), sum(cases)


def main():
    if TARGET.exists():
        raise FileExistsError(f'{TARGET} exists; it is written once. Delete it on purpose to rebuild.')
    with open(SOURCE, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    fixed = []
    for row in rows:
        new = dict(row)
        for name in SWAPPED:
            new[f'{name}_2022'], new[f'{name}_2024'] = row[f'{name}_2024'], row[f'{name}_2022']
        before, after = three_year(row), three_year(new)
        if before != after or abs(after[0] - float(row['IR_Avg'])) > 1.5e-4 \
                or abs(after[1] - float(row['IR_Weighted'])) > 5e-5 or after[2] != float(row['Total_Cases_3yr']):
            raise ValueError(f'{row["District"]}: a three-year column depends on the year order')
        fixed.append(new)
    with open(TARGET, 'w', encoding='utf-8', newline='') as handle:      # csv writes CRLF, as the original
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(fixed)
    print(f'{len(fixed)} districts written to {TARGET.relative_to(ROOT)}; 2022 and 2024 exchanged in {", ".join(SWAPPED)}; '
          f'three-year columns unchanged; original not changed')


if __name__ == '__main__':
    main()
