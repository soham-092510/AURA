"""Verification report history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from aura_core.schemas.reports import ReportSummary, VerificationReport
from services.api.dependencies import AppContainer

router = APIRouter(tags=["reports"])


@router.get("/reports", response_model=list[ReportSummary])
async def list_reports(request: Request, limit: int = 50) -> list[ReportSummary]:
    c: AppContainer = request.app.state.container
    return c.store.list_reports(limit=limit)


@router.get("/reports/{report_id}", response_model=VerificationReport)
async def get_report(report_id: str, request: Request) -> VerificationReport:
    c: AppContainer = request.app.state.container
    report = c.store.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
    return report
