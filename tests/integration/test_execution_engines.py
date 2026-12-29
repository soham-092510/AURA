"""Integration tests for AURA's real execution backends (files, Excel, browser, Windows, research)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aura_core.agent.safe_files import (
    create_safe_folder,
    create_safe_text_file,
    move_safe_entry,
    read_safe_text_file,
    rename_safe_entry,
)
from aura_core.execution.excel_engine import analyze_clean_and_chart_workbook


def test_file_lifecycle_create_read_rename_move_verify(tmp_path: Path) -> None:
    roots = [tmp_path]
    res_dir = create_safe_folder("workspace_0", "Research", extra_roots=roots)
    assert res_dir["verified"] is True

    w = create_safe_text_file("workspace_0", "Research/draft.md", "# Draft\n\nVerified content.", extra_roots=roots)
    assert w["verified"] is True

    r = read_safe_text_file("workspace_0", "Research/draft.md", extra_roots=roots)
    assert r["ok"] is True
    assert "Verified content." in r["content"]

    rn = rename_safe_entry("workspace_0", "Research/draft.md", "final_report.md", extra_roots=roots)
    assert rn["verified"] is True
    assert not (tmp_path / "Research" / "draft.md").exists()
    assert (tmp_path / "Research" / "final_report.md").exists()

    mv = move_safe_entry("workspace_0", "Research/final_report.md", "workspace_0", "Archive/final_report.md", extra_roots=roots)
    assert mv["verified"] is True
    assert not (tmp_path / "Research" / "final_report.md").exists()
    assert (tmp_path / "Archive" / "final_report.md").exists()

    with pytest.raises(ValueError):
        read_safe_text_file("workspace_0", "../../Windows/System32/config", extra_roots=roots)


def test_excel_clean_stats_chart_and_verify(tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    src = tmp_path / "sales_dirty.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["  Product  ", "Revenue", "Units"])
    ws.append(["  Alpha ", 100, 5])
    ws.append([None, None, None])  # blank row to remove
    ws.append([" Beta", 300, 15])
    ws.append(["", "", ""])  # blank row to remove
    ws.append(["Gamma ", 200, 10])
    wb.save(src)
    wb.close()

    res = analyze_clean_and_chart_workbook(
        "workspace_0",
        "sales_dirty.xlsx",
        "sales_clean.xlsx",
        extra_roots=[tmp_path],
    )
    assert res["ok"] is True
    assert res["verified"] is True
    assert res["removed_blank_rows"] == 2
    assert res["cleaned_row_count"] == 3
    assert res["chart_count"] == 1
    assert "AURA Summary" in res["sheets"]
    rev = next(s for s in res["numeric_stats"] if s["column"] == "Revenue")
    assert rev["sum"] == 600.0
    assert rev["mean"] == 200.0
