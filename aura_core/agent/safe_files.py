"""Safe, path-validated file operations scoped to authorised user directories.

Verifies every write/create operation directly on disk before reporting success.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def get_safe_roots(extra_roots: list[Path] | None = None) -> dict[str, Path]:
    home = Path.home()
    roots: dict[str, Path] = {
        "documents": (home / "Documents").resolve(),
        "downloads": (home / "Downloads").resolve(),
        "desktop": (home / "Desktop").resolve(),
    }
    if extra_roots:
        for i, p in enumerate(extra_roots):
            roots[f"workspace_{i}"] = p.resolve()
    return roots


def resolve_safe_path(
    root_name: str,
    relative_path: str = "",
    *,
    extra_roots: list[Path] | None = None,
) -> Path:
    roots = get_safe_roots(extra_roots)
    base = roots.get(root_name.lower())
    if base is None:
        raise ValueError(f"Unsupported folder root '{root_name}'. Allowed: {', '.join(roots)}.")
    rel = relative_path.strip().lstrip("/\\")
    if ".." in Path(rel).parts:
        raise ValueError("Parent directory traversal ('..') is not allowed.")
    target = (base / rel).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError("Resolved path escapes authorised directory.") from exc
    return target


def list_safe_folder(
    root_name: str,
    relative_path: str = "",
    *,
    limit: int = 40,
    extra_roots: list[Path] | None = None,
) -> dict[str, Any]:
    target = resolve_safe_path(root_name, relative_path, extra_roots=extra_roots)
    if not target.exists():
        return {"ok": False, "error": f"Folder does not exist: {target}"}
    items: list[dict[str, Any]] = []
    for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:limit]:
        try:
            stat = entry.stat()
            items.append(
                {
                    "name": entry.name,
                    "type": "folder" if entry.is_dir() else "file",
                    "size_bytes": 0 if entry.is_dir() else stat.st_size,
                    "ext": "" if entry.is_dir() else entry.suffix.lower(),
                }
            )
        except OSError:
            continue
    return {"ok": True, "path": str(target), "count": len(items), "items": items}


def create_safe_folder(
    root_name: str,
    folder_name: str,
    *,
    extra_roots: list[Path] | None = None,
) -> dict[str, Any]:
    target = resolve_safe_path(root_name, folder_name, extra_roots=extra_roots)
    target.mkdir(parents=True, exist_ok=True)
    verified = target.exists() and target.is_dir()
    return {
        "ok": verified,
        "verified": verified,
        "path": str(target),
        "action": "create_folder",
    }


def create_safe_text_file(
    root_name: str,
    relative_file_path: str,
    content: str,
    *,
    extra_roots: list[Path] | None = None,
) -> dict[str, Any]:
    target = resolve_safe_path(root_name, relative_file_path, extra_roots=extra_roots)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    target.write_bytes(data)
    verified = target.exists() and target.is_file() and target.stat().st_size == len(data)
    return {
        "ok": verified,
        "verified": verified,
        "path": str(target),
        "size_bytes": target.stat().st_size if target.exists() else 0,
        "action": "create_text_file",
    }


def search_safe_files(
    query: str,
    root_name: str = "documents",
    *,
    limit: int = 15,
    extra_roots: list[Path] | None = None,
) -> dict[str, Any]:
    base = resolve_safe_path(root_name, "", extra_roots=extra_roots)
    if not base.exists():
        return {"ok": False, "error": f"Folder does not exist: {base}"}
    q = query.strip().lower()
    hits: list[dict[str, Any]] = []
    for entry in base.rglob("*"):
        if len(hits) >= limit:
            break
        if q in entry.name.lower():
            hits.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "type": "folder" if entry.is_dir() else "file",
                }
            )
    return {"ok": True, "query": query, "count": len(hits), "matches": hits}
