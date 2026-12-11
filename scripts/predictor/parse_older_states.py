"""P1: parse the NCVBDC malaria tables 2022-2025 for the older development states.

Reuses the two existing parsers by import and changes only their STATES list (and the
2025 row pattern, which is built from STATES when the module loads). The existing files
and the observation table are not touched. Output: data/predictor/malaria_older_states.csv.

The 2022-2025 reports also hold the protected states. This script keeps only the older
states and prints only counts of rows and PASS/FAIL, never a case value.

Usage: python scripts/predictor/parse_older_states.py
"""
import re
import subprocess
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/observations"))
import observations as obs  # noqa: E402
import parse_ncvbdc_malaria as p2224  # noqa: E402
import parse_ncvbdc_malaria_2025 as p2025  # noqa: E402

OLDER = ("Uttar Pradesh", "Bihar", "Rajasthan", "Punjab", "Haryana", "Uttarakhand", "Himachal Pradesh")
OUT = ROOT / "data/predictor/malaria_older_states.csv"


def total_state(row, cols):
    """Printed state total row. Extends the existing rule for three source quirks:
    the 2024 label 'Uttar Pradesh Tota' (cut off), and the 2024 Himachal Pradesh total,
    which carries only the state name in the State column (no SN, no district)."""
    found = p2224.total_label_state(row)
    if found:
        return found
    for c in row[:3]:
        if isinstance(c, str) and c.strip().endswith(" Tota"):
            return c.strip()[:-5].strip()
    if (cols["state"] is not None and row[0] in (None, "") and row[cols["name"]] in (None, "")
            and isinstance(row[cols["state"]], str) and row[cols["state"]].strip() in OLDER):
        return row[cols["state"]].strip()
    return None


def parse_workbook(year, fname, source_id):
    """Same loop as parse_ncvbdc_malaria.parse_file, with two changes: the header and the
    open block carry over to the next sheet (Uttar Pradesh 2022 runs over Tables 25 and 26,
    and Table 26 has no header), and the sheet name is kept for each row."""
    wb = openpyxl.load_workbook(p2224.REPORTS / fname, read_only=True, data_only=True)
    out, cols, block = [], None, []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        for i, r in enumerate(rows, 1):
            r = list(r) + [None] * 45
            if p2224.is_header(r):
                cols = p2224.header_columns(r, list(rows[i]) + [None] * 45)
                continue
            if cols is None:
                continue
            name = r[cols["name"]]
            if isinstance(r[cols["sn"]], (int, float)) and isinstance(name, str):
                block.append((ws.title, i, r))
                continue
            state = total_state(r, cols)
            if state is None:
                continue
            if state in OLDER:
                for sheet, i2, r2 in block:
                    if cols["state"] is None or str(r2[cols["state"]]).strip() == state:
                        out.append(p2224.make_row(year, fname, source_id, sheet, i2, state,
                                                  r2[cols["name"]].strip(), r2[cols["sn"]],
                                                  "special_unit" if "#" in r2[cols["name"]] else "district",
                                                  r2, cols))
                out.append(p2224.make_row(year, fname, source_id, ws.title, i, state,
                                          f"{state} Total (printed)", None, obs.TOTAL_TYPE, r, cols))
            block = []
    return out


def rows_2022_2024():
    rows = []
    for year, fname, source_id in p2224.SOURCES:
        rows += parse_workbook(year, fname, source_id)
    return rows


def pages_2025():
    """Every page that has the checked header; pages of other tables are skipped."""
    p2025.STATES = OLDER
    p2025.ROW = re.compile(r"^\s*(?:(\d+)\s+)?(" + "|".join(OLDER) + r")\s{2,}(.*?)\s{2,}(\d.*)$")
    rows, used = [], []
    npages = int(re.search(r"Pages:\s+(\d+)", subprocess.check_output(
        ["pdfinfo", str(ROOT / p2025.SOURCE)], text=True)).group(1))
    for page in range(1, npages + 1):
        text = p2025.page_text(page)
        head = text.splitlines()[:3]
        if len(head) < 3 or "District" not in head[1]:
            continue  # state summary pages (first and last) have no District column
        if not any(re.match(r"^\s*(?:\d+\s+)?(" + "|".join(OLDER) + r")\s{2,}", l) for l in text.splitlines()):
            continue
        found = p2025.parse_page(text, page)
        rows += found
        used.append(page)
    return rows, used


def summary(rows):
    out = {}
    for r in rows:
        k = (r["state"], r["period_start"][:4])
        d = out.setdefault(k, [0, 0])
        d[1 if r["unit_type"] == obs.TOTAL_TYPE else 0] += 1
    return out


def main():
    rows = rows_2022_2024()
    r25, used = pages_2025()
    rows += r25
    for r in rows:
        r.pop("_line", None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    obs.write(OUT, rows)
    errors, checked = obs.check_state_totals(rows)
    errors += obs.check_duplicate_keys(rows)
    print("2025 pages used:", used)
    print(f"same-source total checks: {checked} state-periods, {'PASS' if not errors else 'FAIL'}")
    for e in errors:
        print("  FAIL", e[:200])
    s = summary(rows)
    for st in OLDER:
        print(st, {y: f"{s.get((st, y), [0, 0])[0]} units, {s.get((st, y), [0, 0])[1]} total" for y in ("2022", "2023", "2024", "2025")})
    return rows


if __name__ == "__main__":
    main()
