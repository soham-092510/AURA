"""Universal evidence-based solution comparison engine.

Compares multiple candidate solutions honestly (risk, reversibility, time, cost,
trade-offs, and evidence) rather than blindly recommending the first guess.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class SolutionOption(BaseModel):
    option_id: str
    title: str
    risk: str  # LOW | MODERATE | HIGH
    reversible: bool
    effort_time: str
    cost: str
    expected_impact: str
    tradeoff: str
    recommended: bool = False


class SolutionComparison(BaseModel):
    problem_summary: str
    options: list[SolutionOption] = Field(default_factory=list)
    recommendation_note: str


def compare_performance_solutions(*, ram_used_pct: float, low_disk_drive: str | None) -> SolutionComparison:
    opts = [
        SolutionOption(
            option_id="OPT-1",
            title="Close heavy background tabs/apps",
            risk="LOW",
            reversible=True,
            effort_time="~30 sec",
            cost="Free",
            expected_impact="Immediate RAM relief and faster responsiveness" if ram_used_pct >= 85 else "Modest relief",
            tradeoff="Closes inactive tabs/apps you are currently keeping open.",
            recommended=ram_used_pct >= 85,
        ),
        SolutionOption(
            option_id="OPT-2",
            title=f"Move caches/large files off drive {low_disk_drive or 'C:'}",
            risk="LOW",
            reversible=True,
            effort_time="5–15 min",
            cost="Free",
            expected_impact="Reduces OS paging slowdowns and prevents update failures" if low_disk_drive else "Helps long-term headroom",
            tradeoff="Requires choosing a target folder on another drive (e.g., D:).",
            recommended=(ram_used_pct < 85 and bool(low_disk_drive)),
        ),
        SolutionOption(
            option_id="OPT-3",
            title="Disable non-essential startup apps",
            risk="MODERATE",
            reversible=True,
            effort_time="2–5 min",
            cost="Free",
            expected_impact="Faster boot times and lower idle RAM use",
            tradeoff="If another app depends on a helper service, that feature may need manual start.",
            recommended=False,
        ),
    ]
    return SolutionComparison(
        problem_summary="Laptop slowdown / resource pressure",
        options=opts,
        recommendation_note="Starts with the lowest-risk, reversible option supported by your live measurements.",
    )


def compare_camera_solutions(*, is_phantom_45: bool) -> SolutionComparison:
    if is_phantom_45:
        opts = [
            SolutionOption(
                option_id="CAM-1",
                title="Check hardware kill-switch / Fn hotkey & BIOS camera setting",
                risk="LOW",
                reversible=True,
                effort_time="1–3 min",
                cost="Free",
                expected_impact="Directly addresses disconnected USB camera (Code 45) if disabled at firmware/switch level",
                tradeoff="Requires a quick physical check or reboot into BIOS.",
                recommended=True,
            ),
            SolutionOption(
                option_id="CAM-2",
                title="Run OEM hardware diagnostics / inspect internal cable",
                risk="MODERATE",
                reversible=True,
                effort_time="10–30 min",
                cost="Free (or service center fee if cable fault)",
                expected_impact="Confirms whether the internal display-lid USB ribbon cable is loose or faulty",
                tradeoff="Physical disassembly voids warranty if done improperly.",
                recommended=False,
            ),
            SolutionOption(
                option_id="CAM-3",
                title="Reinstall camera driver",
                risk="HIGH",
                reversible=True,
                effort_time="5–15 min",
                cost="Free",
                expected_impact="Low likelihood while Problem Code 45 (Present=false) persists",
                tradeoff="Unnecessary churn while Windows cannot detect the physical hardware.",
                recommended=False,
            ),
        ]
    else:
        opts = [
            SolutionOption(
                option_id="CAM-1",
                title="Verify Windows camera privacy settings & test an independent camera app",
                risk="LOW",
                reversible=True,
                effort_time="1 min",
                cost="Free",
                expected_impact="Isolates permission or Settings-app crashes from camera stream failures",
                tradeoff="None",
                recommended=True,
            ),
            SolutionOption(
                option_id="CAM-2",
                title="Restart Windows Camera Frame Server service",
                risk="MODERATE",
                reversible=True,
                effort_time="1 min",
                cost="Free",
                expected_impact="Clears stuck camera streams",
                tradeoff="Temporarily disconnects active video calls.",
                recommended=False,
            ),
        ]
    return SolutionComparison(
        problem_summary="Camera unavailable / Error 45" if is_phantom_45 else "Camera troubleshooting",
        options=opts,
        recommendation_note="Ranked by observed evidence, risk, and reversibility — never jumps blindly to driver reinstall.",
    )


def compare_generic_solutions(domain_label: str) -> SolutionComparison:
    return SolutionComparison(
        problem_summary=domain_label,
        options=[
            SolutionOption(
                option_id="GEN-1",
                title="Collect read-only logs/evidence first",
                risk="LOW",
                reversible=True,
                effort_time="1–3 min",
                cost="Free",
                expected_impact="Confirms root cause before risking changes",
                tradeoff="Takes one extra step before applying a fix.",
                recommended=True,
            ),
            SolutionOption(
                option_id="GEN-2",
                title="Apply reversible configuration adjustment after reviewing impact",
                risk="MODERATE",
                reversible=True,
                effort_time="2–10 min",
                cost="Free",
                expected_impact="Targets likely root cause once evidence supports it",
                tradeoff="May need rollback if side effects appear.",
                recommended=False,
            ),
        ],
        recommendation_note="Insufficient live access to confirm a specific fix yet; start with safe read-only evidence.",
    )
