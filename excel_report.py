"""
reports/excel_report.py
-----------------------
Generates a color-coded Excel report from the SQLite tracker.
Green = Downloaded, Yellow = Skipped (no change), Red = Failed
"""

import os
from datetime import date
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

REPORT_DIR = os.path.join(os.path.dirname(__file__))


def _fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color)


def _border() -> Border:
    thin = Side(style="thin", color="D0D0D0")
    return Border(left=thin, right=thin, top=thin, bottom=thin)


def generate(rows: list[dict]) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PDF Download Report"

    # ── Header ────────────────────────────────────────────────────────────────
    headers = ["S.No", "Site", "Title", "URL", "Status", "File Path",
               "Last Checked", "Remarks"]
    col_widths = [6, 20, 45, 55, 14, 40, 20, 35]

    for col, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font      = Font(bold=True, color="FFFFFF", size=11)
        cell.fill      = _fill("1F4E79")
        cell.alignment = Alignment(horizontal="center", vertical="center",
                                   wrap_text=True)
        cell.border    = _border()
        ws.column_dimensions[cell.column_letter].width = w

    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"        # freeze header row

    # ── Status fill map ───────────────────────────────────────────────────────
    fill_map = {
        "downloaded":  _fill("E2EFDA"),   # green
        "updated":     _fill("C6EFCE"),   # darker green
        "skipped":     _fill("FFF2CC"),   # yellow
        "no_change":   _fill("FFF2CC"),
        "failed":      _fill("FFDCE1"),   # red
        "error":       _fill("FFDCE1"),
        "not_found":   _fill("F4CCCC"),   # darker red
    }
    default_fill = _fill("F5F5F5")

    # ── Rows ──────────────────────────────────────────────────────────────────
    counts = {"downloaded": 0, "updated": 0, "skipped": 0,
              "failed": 0, "error": 0, "not_found": 0}

    for i, row in enumerate(rows, 1):
        status = (row.get("status") or "").lower()
        fill   = fill_map.get(status, default_fill)

        values = [
            i,
            row.get("site", ""),
            row.get("title", ""),
            row.get("url", ""),
            row.get("status", ""),
            row.get("file_path", ""),
            row.get("last_checked", ""),
            row.get("remarks", ""),
        ]

        for col, val in enumerate(values, 1):
            cell = ws.cell(row=i + 1, column=col, value=val)
            cell.fill      = fill
            cell.border    = _border()
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if col == 1:
                cell.alignment = Alignment(horizontal="center",
                                           vertical="center")
            if col == 4:  # URL column -- smaller font
                cell.font = Font(size=9, color="1155CC")

        ws.row_dimensions[i + 1].height = 20

        # count statuses
        for key in counts:
            if key in status:
                counts[key] += 1

    # ── Summary ───────────────────────────────────────────────────────────────
    summary_row = len(rows) + 3
    ws.cell(row=summary_row, column=1, value="Summary").font = Font(bold=True,
                                                                     size=11)
    summary_text = (
        f"Total: {len(rows)}  |  "
        f"Downloaded/Updated: {counts['downloaded'] + counts['updated']}  |  "
        f"Skipped (no change): {counts['skipped'] + counts['no_change']}  |  "
        f"Failed: {counts['failed'] + counts['error'] + counts['not_found']}"
    )
    cell = ws.cell(row=summary_row, column=2, value=summary_text)
    cell.font = Font(bold=True)
    ws.merge_cells(
        start_row=summary_row, start_column=2,
        end_row=summary_row,   end_column=8
    )

    # ── Legend ────────────────────────────────────────────────────────────────
    legend_row = summary_row + 2
    ws.cell(row=legend_row, column=1, value="Legend:").font = Font(bold=True)
    legend = [
        ("Downloaded / Updated", "E2EFDA"),
        ("Skipped (no change)",  "FFF2CC"),
        ("Failed / Error",       "FFDCE1"),
    ]
    for j, (label, color) in enumerate(legend):
        c = ws.cell(row=legend_row, column=j + 2, value=label)
        c.fill   = _fill(color)
        c.border = _border()
        c.alignment = Alignment(horizontal="center")

    # ── Save ──────────────────────────────────────────────────────────────────
    fname   = f"report_{date.today()}.xlsx"
    fpath   = os.path.join(REPORT_DIR, fname)
    wb.save(fpath)
    return fpath