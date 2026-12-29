"""One-chat Head Agent & ChatGPT-style conversation persistence API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from aura_core.agent.head_agent import AgentTurnResult
from aura_core.agent.interrupt_manager import AutonomyLevel
from services.api.dependencies import AppContainer

router = APIRouter(tags=["agent"])


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New chat", max_length=100)


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)


class AgentMessageRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(..., min_length=1, max_length=25000)
    attachment_text: str | None = Field(default=None, max_length=60000)
    attachment_name: str | None = Field(default=None, max_length=200)


class TaskApprovalRequest(BaseModel):
    approved: bool = True


class FreezeRequest(BaseModel):
    command: str = "STOP"
    reason: str = "User issued STOP command"


class SetAutonomyRequest(BaseModel):
    level: AutonomyLevel


class DesktopGroundRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=120)


class DesktopGuardRequest(BaseModel):
    window_title: str = ""
    process_name: str = ""
    screen_text: str = ""
    tool: str = ""
    action_label: str = ""
    hotkey_combo: str = ""


class BrowserOpenRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=500)
    headless: bool = True


class ResearchReportRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    max_papers: int = Field(default=5, ge=1, le=10)
    root: str = "documents"
    folder: str = "AURA Research"


class CheckpointSaveRequest(BaseModel):
    task_id: str | None = None
    original_request: str = Field(..., min_length=1, max_length=4000)
    description: str = ""
    state: str = "INVESTIGATING"
    evidence: dict[str, Any] | None = None
    hypotheses: list[str] | None = None
    completed_action: dict[str, Any] | None = None
    failed_action: dict[str, Any] | None = None
    pending_approval: dict[str, Any] | None = None
    active_app_context: str = ""
    next_planned_action: str = ""
    verification_criteria: str = ""
    resume_instructions: str = ""
    restart_reason: str = ""
    note: str = ""


class CheckpointResumeRequest(BaseModel):
    fresh_evidence: dict[str, Any] | None = None


class StartupToggleRequest(BaseModel):
    enabled: bool


class AntigravityPromptRequest(BaseModel):
    idea: str = Field(..., min_length=3, max_length=4000)


@router.get("/conversations")
async def list_conversations(request: Request, q: str = "", limit: int = 80) -> list[dict[str, Any]]:
    c: AppContainer = request.app.state.container
    return c.store.list_conversations(query=q, limit=limit)


@router.post("/conversations")
async def create_conversation(payload: CreateConversationRequest, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    return c.store.create_conversation(title=payload.title)


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    conv = c.store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = c.store.list_messages(conversation_id)
    # Hydrate latest approval status from agent_tasks so reloads reflect live state
    for m in messages:
        meta = m.get("meta") or {}
        tid = meta.get("task_id")
        if tid and meta.get("approval"):
            task = c.store.get_agent_task(str(tid))
            if task and task.get("approval"):
                meta["approval"] = task["approval"]
                meta["status"] = task.get("status", meta.get("status"))
                meta["verified"] = bool(task.get("verified", meta.get("verified")))
    return {"conversation": conv, "messages": messages}


@router.patch("/conversations/{conversation_id}")
async def rename_conversation(
    conversation_id: str, payload: RenameConversationRequest, request: Request
) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    ok = c.store.rename_conversation(conversation_id, payload.title)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"updated": True, "conversation_id": conversation_id, "title": payload.title}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    ok = c.store.delete_conversation(conversation_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True, "conversation_id": conversation_id}


@router.post("/agent/message", response_model=AgentTurnResult)
async def send_agent_message(payload: AgentMessageRequest, request: Request) -> AgentTurnResult:
    c: AppContainer = request.app.state.container
    conv_id = payload.conversation_id
    if not conv_id or c.store.get_conversation(conv_id) is None:
        created = c.store.create_conversation(title="New chat")
        conv_id = str(created["conversation_id"])
    return await c.head_agent.handle_message(
        conversation_id=conv_id,
        user_text=payload.message,
        attachment_text=payload.attachment_text,
        attachment_name=payload.attachment_name,
    )


@router.post("/agent/tasks/{task_id}/approve", response_model=AgentTurnResult)
async def approve_agent_task(
    task_id: str, payload: TaskApprovalRequest, request: Request
) -> AgentTurnResult:
    c: AppContainer = request.app.state.container
    try:
        return c.head_agent.resolve_approval(task_id, approved=payload.approved)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/agent/tasks/{task_id}/cancel")
async def cancel_agent_task(task_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    c.head_agent.cancel_task(task_id)
    return {"cancelled": True, "task_id": task_id}


@router.get("/agent/device-profile")
async def get_device_profile(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    prof = c.store.get_device_profile()
    return {"stored": prof is not None, "profile": prof}


@router.post("/agent/device-profile/refresh")
async def refresh_device_profile(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    prof = c.head_agent.get_or_refresh_device_profile(force_refresh=True)
    return {"stored": True, "profile": prof.model_dump(mode="json")}


@router.delete("/agent/device-profile")
async def delete_device_profile(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    deleted = c.store.delete_device_profile()
    return {"deleted": deleted}


@router.get("/agent/state")
async def get_agent_state(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    return c.head_agent.interrupt.state().model_dump(mode="json")


@router.post("/desktop/ground")
async def desktop_ground_element(payload: DesktopGroundRequest) -> dict[str, Any]:
    """Ground a spoken/typed element name to exact Windows UIA bounding-box coordinates."""
    from aura_core.device.windows.uia import find_ui_control_by_name

    return find_ui_control_by_name(payload.query)


@router.post("/desktop/guard")
async def desktop_inline_guard(payload: DesktopGuardRequest) -> dict[str, Any]:
    """Tier-1 fast inline safety check for screen text, window title, and desktop actions."""
    from aura_core.security.action_guard import evaluate_inline_guard

    return evaluate_inline_guard(
        window_title=payload.window_title,
        process_name=payload.process_name,
        screen_text=payload.screen_text,
        tool=payload.tool,
        action_label=payload.action_label,
        hotkey_combo=payload.hotkey_combo,
    ).to_dict()


@router.get("/execution/windows")
async def execution_list_windows() -> dict[str, Any]:
    """List currently visible desktop windows via pywinauto UIA."""
    from aura_core.execution.windows_engine import list_open_windows

    return list_open_windows()


@router.post("/execution/browser/open")
async def execution_browser_open(payload: BrowserOpenRequest) -> dict[str, Any]:
    """Open and read a real webpage via Playwright (Microsoft Edge/Chrome)."""
    from aura_core.execution.browser_engine import browser_open_and_read

    return await browser_open_and_read(payload.url, headless=payload.headless)


@router.post("/execution/research")
async def execution_research_report(payload: ResearchReportRequest) -> dict[str, Any]:
    """Run live arXiv/OpenAlex research, write Markdown report, and verify SHA-256 on disk."""
    from aura_core.execution.research_engine import run_research_and_save_report

    return await run_research_and_save_report(
        payload.topic,
        max_papers=payload.max_papers,
        root_name=payload.root,
        folder_name=payload.folder,
    )


@router.post("/execution/power/cancel")
async def execution_power_cancel() -> dict[str, Any]:
    """Cancel any scheduled Windows shutdown/restart timer immediately (`shutdown /a`)."""
    from aura_core.execution.power_engine import execute_power_action

    return execute_power_action("cancel_shutdown")


@router.get("/checkpoints")
async def list_checkpoints(request: Request, resumable: bool = False, limit: int = 40) -> list[dict[str, Any]]:
    c: AppContainer = request.app.state.container
    return c.checkpoints.list_tasks(resumable_only=resumable, limit=limit)


@router.post("/checkpoints")
async def save_checkpoint(payload: CheckpointSaveRequest, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        return c.checkpoints.save_checkpoint(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/checkpoints/startup-status")
async def startup_resume_status() -> dict[str, Any]:
    from aura_core.memory.task_checkpoints import get_startup_resume_status

    return get_startup_resume_status()


@router.post("/checkpoints/startup-toggle")
async def startup_resume_toggle(payload: StartupToggleRequest) -> dict[str, Any]:
    from aura_core.memory.task_checkpoints import set_startup_resume_enabled

    return set_startup_resume_enabled(payload.enabled)


@router.get("/checkpoints/{task_id}/timeline")
async def get_checkpoint_timeline(task_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    task = c.checkpoints.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Checkpoint task not found.")
    return {"task": task, "timeline": c.checkpoints.get_task_timeline(task_id)}


@router.post("/checkpoints/{task_id}/resume")
async def resume_checkpoint(task_id: str, payload: CheckpointResumeRequest, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        return c.checkpoints.resume_after_restart(task_id, fresh_evidence=payload.fresh_evidence)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/prompts/antigravity")
async def build_antigravity_prompt(payload: AntigravityPromptRequest, request: Request) -> dict[str, Any]:
    from pathlib import Path

    from aura_core.agent.prompt_engineer import generate_antigravity_prompt

    c: AppContainer = request.app.state.container
    repo_root = Path(__file__).resolve().parents[3]
    return await generate_antigravity_prompt(
        payload.idea,
        repo_root=repo_root,
        checkpoint_store=c.checkpoints,
        plugin_manager=c.plugin_manager,
    )


@router.get("/prompts/history")
async def get_prompt_history(request: Request, limit: int = 20) -> list[dict[str, Any]]:
    c: AppContainer = request.app.state.container
    return c.checkpoints.list_prompt_history(limit=limit)


@router.post("/agent/freeze")
async def freeze_agent(payload: FreezeRequest, request: Request) -> dict[str, Any]:
    """Priority zero-LLM emergency STOP / FREEZE endpoint."""
    c: AppContainer = request.app.state.container
    return c.head_agent.interrupt.freeze(reason=payload.reason, command=payload.command)


@router.post("/agent/resume")
async def resume_agent(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    return c.head_agent.interrupt.resume().model_dump(mode="json")


@router.post("/agent/autonomy")
async def set_agent_autonomy(payload: SetAutonomyRequest, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    updated = c.head_agent.interrupt.set_autonomy(payload.level)
    return {"autonomy_level": updated.value}
