"""Parse NCVBDC district malaria tables (2022-2024) for five states (slice MAL-01).

Columns are found by header text, not by fixed position. 2022 and 2023 have
one block per state, closed by a "<State> Total" row (2023 Table 13 holds two
states). 2024 is one sheet with a State column.

Usage: python -I scripts/observations/parse_ncvbdc_malaria.py [out.csv]
"""
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import observations  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "data/disease-reports"
SOURCES = [  # (year, file, source_id)
    (2022, "Malaria-AnnualReport-2022.xlsx", "ncvbdc_malaria_2022"),
    (2023, "Malaria-AnnualReport-2023.xlsx", "ncvbdc_malaria_2023"),
    (2024, "Malaria-Annual-Report-2024 (1).xlsx", "ncvbdc_malaria_2024"),
]
STATES = ("Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra",
          "Chhattisgarh", "Odisha",  # NEW-OBS (Lane B task B1)
          "Gujarat", "Mizoram", "Tripura")  # NEW-STRETCH (Lane B task B8)
DEFAULT_OUT = ROOT / "data/observations/malaria_ncvbdc_2022_2024.csv"
JH_NOTE = ("Jharkhand reports 0 imported cases in every row; reporting note, "
           "not a verified zero")
LINE_BREAK_NOTE = ("line break in the workbook cell removed "
                   "(user decision 20 Nov 2026, NEW-OBS)")
CUT_NAMES_2025 = {  # 2024 Chhattisgarh names printed cut off; full name from the 2025 PDF, page index 4
    "Khairagarh-Chhuikhadan-": "Khairagarh-Chhuikhadan-Gandai",
    "Manendragarh-Chirmiri-": "Manendragarh-Chirmiri-Bharatpur(M C B)",
    "Mohla-Manpur-Ambagarh": "Mohla-Manpur-Ambagarh Chouki",
}


# NEW-STRETCH (B8): the 2024 Gujarat sheet prints "Gandhinagar" twice. Row 196 continues the district
# population series (1,073k in 2022, 1,107k in 2023); row 197 (531k) continues the corporation series (506k, 514k).
RENAME_ROWS = {("ncvbdc_malaria_2024", "Gujarat", 197): (
    "Gandhinagar", "Gandhinagar MC#",
    "source label 'Gandhinagar' repeated in rows 196 and 197; row 197 relabelled Gandhinagar MC# because its population "
    "continues the 2022-2023 Gandhinagar MC# series (user decision 22 Nov 2026, NEW-STRETCH); source cells unchanged")}


def norm(v):
    return " ".join(str(v).split()).upper() if isinstance(v, str) else ""


def expand_header(head, nxt):
    """Return per-column (label, sub-label) lists for the two header layouts.

    Layout A (2022 Tables 9-10, 2023, 2024): one label per cell; sub-labels
    are in the next row. Layout B (2022 Tables 11-13): one cell holds several
    labels separated by 2+ spaces, and its last line holds the sub-labels.
    """
    width = len(head)
    h, s = [""] * width, [""] * width
    sub_row = not isinstance(nxt[0], (int, float))
    for j, cell in enumerate(head):
        if not isinstance(cell, str):
            continue
        lines = cell.split("\n")
        if len(lines) > 1 and len(lines[-1].split()) < 2:  # e.g. "Total\n(BSE+RDT)"
            lines = [" ".join(lines)]
        labels = [x for x in re.split(r"\s{2,}", lines[0].strip()) if x]
        for k, lab in enumerate(labels):
            h[j + k] = norm(lab)
        if len(lines) > 1:
            for k, tok in enumerate(lines[-1].split()):
                s[j + k] = norm(tok)
    if sub_row:
        for j, cell in enumerate(nxt):
            if isinstance(cell, str) and cell.strip():
                s[j] = norm(cell)
    return h, s


def header_columns(head, nxt):
    """Map field -> column index from the header row and the row after it."""
    h, s = expand_header(head, nxt)

    def find(test):
        hits = [j for j, c in enumerate(h) if test(c)]
        if len(hits) != 1:
            raise ValueError(f"header match count {len(hits)}: {h}")
        return hits[0]

    def total_under(group_col):
        end = next((j for j in range(group_col + 1, len(h)) if h[j]), len(h))
        hits = [j for j in range(group_col, end) if s[j] == "TOTAL"]
        if len(hits) != 1:
            raise ValueError(f"no single 'Total' sub-column under {h[group_col]!r}")
        return hits[0]

    cols = {
        "sn": find(lambda c: c == "SN"),
        "name": find(lambda c: c == "DISTRICT"),
        "population": find(lambda c: c.startswith("POP. IN")),
        "tests_examined": find(lambda c: c.replace(" ", "") == "TOTAL(BSE+RDT)"),
        "indigenous_cases": total_under(find(lambda c: c.startswith("INDIGENOUS CASES"))),
        "imported_cases": total_under(find(lambda c: c.startswith("IMPORTED CASES"))),
        "total_cases": total_under(find(lambda c: c.startswith("TOTAL CASES"))),
    }
    states = [j for j, c in enumerate(h) if c == "STATE"]
    cols["state"] = states[0] if states else None
    return cols


def is_header(row):
    return any(isinstance(c, str) and "DISTRICT" in
               [norm(x) for x in re.split(r"\s{2,}", c.split("\n")[0].strip())]
               for c in row[:4])


def total_label_state(row):
    """Return the state name if this is a '<State> Total' / '<State> T' row."""
    if row[0] not in (None, ""):
        return None
    for c in row[:3]:
        if isinstance(c, str):
            label = c.strip()
            for suffix in (" Total", " T"):
                if label.endswith(suffix):
                    return label[: -len(suffix)].strip()
    return None


def as_count(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, float) and not v.is_integer():
        raise ValueError(f"non-integer count {v}")
    return int(v)


def one_line(name):
    """Join a workbook cell written on several lines (NEW-OBS, user decision 20 Nov 2026).

    After a hyphen the parts join directly; otherwise with one space.
    """
    parts = [p.strip() for p in name.split("\n")]
    out = parts[0]
    for p in parts[1:]:
        out += p if out.endswith("-") else " " + p
    return out


def make_row(year, fname, source_id, sheet, rownum, state, name, sn, unit_type, r, cols):
    vals = {f: as_count(r[cols[f]]) for f in observations.SUM_FIELDS + ("tests_examined",)}
    notes = []
    fix = RENAME_ROWS.get((source_id, state, rownum))
    if fix and name == fix[0]:
        name, unit_type = fix[1], "special_unit"
        notes.append(fix[2])
    if "\n" in name:
        name = one_line(name)
        notes.append(LINE_BREAK_NOTE)
        if name in CUT_NAMES_2025:
            notes.append(f"name cut off in the source (workbook; 2024 PDF page index 3); "
                         f"2025 PDF name: {CUT_NAMES_2025[name]}")
    if "##" in name:
        notes.append("'##' mark: meaning unknown (no legend in PDF)")
    elif "#" in name:
        notes.append("'#' mark: non-civil reporting unit (inferred; no legend in PDF)")
    if state == "Jharkhand":
        notes.append(JH_NOTE)
    return dict(
        state=state, source_unit_id="" if sn is None else str(sn),
        source_unit_name=name, unit_type=unit_type, disease="malaria",
        period_start=f"{year}-01-01", period_end=f"{year}-12-31",
        case_definition="total (indigenous + imported)", cases=vals["total_cases"],
        observation_status="missing" if vals["total_cases"] is None else "reported",
        source_id=source_id, source_page="", boundary_unit_id="",
        mapping_status="not_mapped", population_unit="thousand persons",
        source_file=f"data/disease-reports/{fname}", source_sheet=sheet,
        source_row=rownum, notes="; ".join(notes), **vals)


def parse_file(year, fname, source_id):
    wb = openpyxl.load_workbook(REPORTS / fname, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        cols, block = None, []
        for i, r in enumerate(rows, 1):
            r = list(r) + [None] * 45
            if is_header(r):  # 2024 repeats the header on each page: keep the block
                cols = header_columns(r, list(rows[i]) + [None] * 45)
                continue
            if cols is None:
                continue
            name = r[cols["name"]]
            if isinstance(r[cols["sn"]], (int, float)) and isinstance(name, str):
                block.append((i, r))
                continue
            state = total_label_state(r)
            if state is None:
                continue
            if state in STATES:
                units = [(i2, r2) for i2, r2 in block
                         if cols["state"] is None or str(r2[cols["state"]]).strip() == state]
                for i2, r2 in units:
                    out.append(make_row(year, fname, source_id, ws.title, i2, state,
                                        r2[cols["name"]].strip(), r2[cols["sn"]],
                                        "special_unit" if "#" in r2[cols["name"]] else "district",
                                        r2, cols))
                out.append(make_row(year, fname, source_id, ws.title, i, state,
                                    f"{state} Total (printed)", None, observations.TOTAL_TYPE,
                                    r, cols))
            block = []
    return out


def main(out_path):
    rows = []
    for year, fname, source_id in SOURCES:
        rows += parse_file(year, fname, source_id)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    observations.write(out_path, rows)
    found = sorted({(r["state"], r["period_start"][:4]) for r in rows})
    print(f"wrote {len(rows)} rows, {len(found)} state-years to {out_path}")
    return found


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT)
