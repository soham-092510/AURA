"""Real Excel (.xlsx) analysis, cleaning, charting, and disk verification via openpyxl (MIT)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aura_core.agent.safe_files import resolve_safe_path


def analyze_clean_and_chart_workbook(
    root_name: str,
    input_relative_path: str,
    output_relative_path: str | None = None,
    *,
    extra_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Load an .xlsx file, remove blank rows, trim strings, compute stats, add bar chart, save & verify."""
    try:
        from openpyxl import load_workbook
        from openpyxl.chart import BarChart, Reference
    except ImportError:
        return {"ok": False, "verified": False, "error": "openpyxl is not installed."}

    src = resolve_safe_path(root_name, input_relative_path, extra_roots=extra_roots)
    if not src.exists() or not src.is_file():
        return {"ok": False, "verified": False, "error": f"Workbook not found: {src}"}
    out_rel = output_relative_path or f"{src.stem}_cleaned.xlsx"
    if output_relative_path is None and "/" in input_relative_path.replace("\\", "/"):
        parent = input_relative_path.replace("\\", "/").rsplit("/", 1)[0]
        out_rel = f"{parent}/{src.stem}_cleaned.xlsx"
    dst = resolve_safe_path(root_name, out_rel, extra_roots=extra_roots)
    dst.parent.mkdir(parents=True, exist_ok=True)

    wb = load_workbook(src)
    ws = wb.active
    raw_rows = list(ws.iter_rows(values_only=True))
    if not raw_rows:
        return {"ok": False, "verified": False, "error": "Workbook active sheet is empty."}

    header = [str(c).strip() if c is not None else f"Column_{i+1}" for i, c in enumerate(raw_rows[0])]
    cleaned_rows: list[list[Any]] = []
    removed_blank = 0
    for row in raw_rows[1:]:
        norm = [c.strip() if isinstance(c, str) else c for c in row]
        if all(c is None or c == "" for c in norm):
            removed_blank += 1
            continue
        cleaned_rows.append(norm)

    # Rewrite active sheet cleanly
    ws.delete_rows(1, ws.max_row)
    ws.append(header)
    for row in cleaned_rows:
        ws.append(row)

    # Compute numeric column statistics
    stats: list[dict[str, Any]] = []
    for col_idx, col_name in enumerate(header):
        nums = [
            float(r[col_idx])
            for r in cleaned_rows
            if col_idx < len(r) and isinstance(r[col_idx], int | float) and not isinstance(r[col_idx], bool)
        ]
        if nums:
            stats.append(
                {
                    "column": col_name,
                    "count": len(nums),
                    "sum": round(sum(nums), 3),
                    "mean": round(sum(nums) / len(nums), 3),
                    "min": round(min(nums), 3),
                    "max": round(max(nums), 3),
                }
            )

    summary_name = "AURA Summary"
    if summary_name in wb.sheetnames:
        del wb[summary_name]
    sws = wb.create_sheet(title=summary_name)
    sws.append(["Column", "Count", "Sum", "Mean", "Min", "Max"])
    for st in stats:
        sws.append([st["column"], st["count"], st["sum"], st["mean"], st["min"], st["max"]])

    chart_added = False
    if stats:
        chart = BarChart()
        chart.title = "Numeric Column Averages (AURA)"
        chart.y_axis.title = "Mean"
        data_ref = Reference(sws, min_col=4, min_row=1, max_row=len(stats) + 1)
        cats_ref = Reference(sws, min_col=1, min_row=2, max_row=len(stats) + 1)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        sws.add_chart(chart, "H2")
        chart_added = True

    wb.save(dst)
    wb.close()

    # Re-open directly from disk to verify real workbook contents!
    verify_wb = load_workbook(dst, read_only=False)
    verify_sheets = list(verify_wb.sheetnames)
    verify_chart_count = len(verify_wb[summary_name]._charts) if summary_name in verify_sheets else 0
    verify_rows = verify_wb[verify_sheets[0]].max_row - 1
    verify_wb.close()

    verified = (
        dst.exists()
        and summary_name in verify_sheets
        and verify_rows == len(cleaned_rows)
        and (verify_chart_count >= 1 if chart_added else True)
    )
    return {
        "ok": True,
        "verified": verified,
        "source_path": str(src),
        "output_path": str(dst),
        "removed_blank_rows": removed_blank,
        "cleaned_row_count": verify_rows,
        "numeric_stats": stats,
        "chart_count": verify_chart_count,
        "sheets": verify_sheets,
    }
