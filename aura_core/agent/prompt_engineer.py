"""Codebase-aware Antigravity engineering prompt generator with SQLite history.

Inspects the actual local AURA repository (`aura_core/`, latest git commit, disk constraints)
so generated prompts never repeat generic boilerplate — they cite real files, tests, and limits.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Any

from aura_core.memory.task_checkpoints import PersistentTaskStore
from aura_core.models.plugin_manager import ProviderPluginManager
from aura_core.models.providers.base import NormalizedMessage

logger = logging.getLogger(__name__)


def collect_repo_context(repo_root: Path) -> dict[str, Any]:
    """Collect lean, real facts about the local repository for grounded prompt generation."""
    root = Path(repo_root)
    latest_commit = "unknown"
    try:
        proc = subprocess.run(
            ["git", "log", "-n", "1", "--oneline"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=4.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            latest_commit = proc.stdout.strip()
    except Exception as exc:
        logger.debug("Git commit inspection unavailable (%s)", type(exc).__name__)

    py_modules = sorted(
        str(p.relative_to(root)).replace("\\", "/")
        for p in (root / "aura_core").rglob("*.py")
        if "__pycache__" not in p.parts
    )[:35]

    return {
        "repo_root": str(root),
        "latest_commit": latest_commit,
        "core_module_count": len(py_modules),
        "key_modules": py_modules[:20],
        "constraints": [
            "Keep caches, venvs, browser profiles, and weights on D: (C: has low free space).",
            "Preserve existing ONE-CHAT React UI, Theme Studio, DPAPI keys, and passing tests.",
            "Never fake verification results or bypass safety/approval gates.",
            "Verify with pytest, ruff, and live endpoint checks before claiming done.",
        ],
    }


def _build_deterministic_prompt(idea: str, ctx: dict[str, Any]) -> str:
    mods = ", ".join(f"`{m}`" for m in ctx.get("key_modules", [])[:12])
    cons = "\n".join(f"- {c}" for c in ctx.get("constraints", []))
    return (
        f"# Engineering Task — {idea.strip()}\n\n"
        f"**Repository:** `{ctx.get('repo_root')}` (HEAD: `{ctx.get('latest_commit')}`)\n\n"
        "## 1. Objective\n"
        f"Implement the following upgrade cleanly inside the existing AURA architecture:\n> {idea.strip()}\n\n"
        "## 2. Inspect First (Do Not Duplicate Working Code)\n"
        f"Existing modules ({ctx.get('core_module_count')} core files, sample): {mods}\n\n"
        "## 3. Hard Engineering Constraints\n"
        f"{cons}\n\n"
        "## 4. Implementation & Verification Plan\n"
        "1. Audit affected files and define minimal typed interfaces.\n"
        "2. Implement cleanly with explicit error handling, timeouts, and cancellation.\n"
        "3. Wire into `services/api/routes/` and `aura_core/agent/` without breaking existing routes.\n"
        "4. Add focused automated `pytest` tests + run `ruff check` + one live non-mocked verification.\n"
        "5. Report exact files changed, actual test counts, measured latencies, and honest limitations.\n"
    )


async def generate_antigravity_prompt(
    idea: str,
    *,
    repo_root: Path,
    checkpoint_store: PersistentTaskStore,
    plugin_manager: ProviderPluginManager | None = None,
) -> dict[str, Any]:
    """Expand a natural-language idea into a codebase-grounded Antigravity prompt and save history."""
    clean_idea = idea.strip()
    if not clean_idea:
        return {"ok": False, "error": "Idea text is empty."}

    ctx = collect_repo_context(repo_root)
    prompt_text = ""
    provider_used = "deterministic"

    if plugin_manager is not None:
        candidates = plugin_manager.get_active_chat_candidates()
        if candidates:
            entry, prov, model_name = candidates[0]
            sys_msg = (
                "You are a principal software architect generating a crisp, actionable, repository-grounded "
                "engineering prompt for Google Antigravity. Cite the actual files, HEAD commit, and constraints "
                "provided. Never invent nonexistent modules or claim fake features. Output clean Markdown only."
            )
            user_msg = (
                f"User idea: {clean_idea}\n\n"
                f"Actual repo context:\n- HEAD: {ctx['latest_commit']}\n"
                f"- Modules: {', '.join(ctx['key_modules'])}\n"
                f"- Constraints: {'; '.join(ctx['constraints'])}\n\n"
                "Generate a structured prompt with: Objective, Files to Inspect, Step-by-Step Implementation, "
                "Safety/Privacy Requirements, Automated & Live Acceptance Tests, and Delivery Checklist."
            )
            try:
                resp = await prov.chat(
                    [NormalizedMessage(role="system", content=sys_msg), NormalizedMessage(role="user", content=user_msg)],
                    model_name,
                    temperature=0.25,
                    timeout=18.0,
                )
                if resp.content.strip():
                    prompt_text = resp.content.strip()
                    provider_used = f"{entry.display_name} ({resp.model})"
            except Exception:
                prompt_text = ""

    if not prompt_text:
        prompt_text = _build_deterministic_prompt(clean_idea, ctx)

    saved = checkpoint_store.save_prompt_entry(
        idea=clean_idea,
        generated_prompt=prompt_text,
        repo_context=ctx,
        provider_used=provider_used,
    )
    return {"ok": True, **saved}
