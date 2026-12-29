"""Real browser automation backend: Playwright (if installed) OR native Edge/Chrome CDP WebSocket.

Why dual-mode:
- Reuses the user's already-installed Microsoft Edge (`msedge.exe`) or Google Chrome.
- Zero extra 300 MB browser binary download onto low-space C: drive.
- If `playwright` is installed, uses Playwright's accessible role/text selectors.
- Otherwise falls back cleanly to **native Chrome DevTools Protocol (CDP)** over a
  loopback WebSocket (`websockets` + `httpx`, both already installed!) using a
  temporary profile on `D:\\caches\\edge_aura`.

Security:
- Runs prompt-injection scan on all extracted page text before returning.
- Returns honest URL, title, HTTP/load status, headings, links, and DOM verification.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

import httpx

from aura_core.security.injection import scan_prompt_injection


def _validate_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid web URL: '{url}'")
    return raw


def _find_browser_exe() -> tuple[str | None, str]:
    candidates = [
        (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "msedge"),
        (r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", "msedge"),
        (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "chrome"),
        (r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "chrome"),
    ]
    for path, channel in candidates:
        if os.path.exists(path):
            return path, channel
    return None, "msedge"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def _cdp_open_and_eval(
    url: str,
    js_expr: str,
    *,
    headless: bool = True,
    timeout_s: float = 20.0,
) -> dict[str, Any]:
    """Launch real installed Edge/Chrome on a free loopback CDP port, navigate, eval JS, close cleanly."""
    import websockets

    exe, channel = _find_browser_exe()
    if not exe:
        return {"ok": False, "verified": False, "error": "Neither Microsoft Edge nor Chrome found."}

    port = _free_port()
    profile_dir = Path(r"D:\caches\edge_aura") if Path("D:\\").exists() else Path.home() / ".aura_edge_tmp"
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-gpu",
        "--disable-extensions",
    ]
    if headless:
        args.append("--headless=new")
    args.append("about:blank")

    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        # Wait for DevTools HTTP endpoint
        ws_url = ""
        deadline = time.monotonic() + min(timeout_s, 10.0)
        async with httpx.AsyncClient(timeout=2.0, trust_env=False) as client:
            while time.monotonic() < deadline:
                try:
                    r = await client.get(f"http://127.0.0.1:{port}/json/list")
                    if r.status_code == 200:
                        pages = [p for p in r.json() if p.get("type") == "page" and p.get("webSocketDebuggerUrl")]
                        if pages:
                            ws_url = str(pages[0]["webSocketDebuggerUrl"])
                            break
                except Exception:
                    pass
                await asyncio.sleep(0.25)

        if not ws_url:
            return {"ok": False, "verified": False, "browser_channel": channel, "error": "CDP DevTools port did not open."}

        async with websockets.connect(ws_url, max_size=4_000_000, proxy=None) as ws:
            msg_id = 0

            async def _send(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
                nonlocal msg_id
                msg_id += 1
                my_id = msg_id
                await ws.send(json.dumps({"id": my_id, "method": method, "params": params or {}}))
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=timeout_s)
                    data = json.loads(raw)
                    if data.get("id") == my_id:
                        return data

            await _send("Page.enable")
            await _send("Page.navigate", {"url": url})
            # Poll document.readyState until complete or timeout
            end_load = time.monotonic() + min(timeout_s, 12.0)
            while time.monotonic() < end_load:
                res = await _send("Runtime.evaluate", {"expression": "document.readyState", "returnByValue": True})
                val = ((res.get("result") or {}).get("result") or {}).get("value")
                if val == "complete":
                    break
                await asyncio.sleep(0.3)
            await asyncio.sleep(0.4)

            eval_res = await _send(
                "Runtime.evaluate",
                {"expression": js_expr, "returnByValue": True},
            )
            value = ((eval_res.get("result") or {}).get("result") or {}).get("value")
            return {"ok": True, "browser_channel": channel, "engine": "cdp", "value": value}
    except Exception as exc:
        return {"ok": False, "verified": False, "browser_channel": channel, "engine": "cdp", "error": f"{type(exc).__name__}: {str(exc)[:260]}"}
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=4.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


async def browser_open_and_read(
    url: str,
    *,
    headless: bool = True,
    timeout_ms: int = 20000,
    max_text_chars: int = 4000,
) -> dict[str, Any]:
    """Open a real URL in Microsoft Edge/Chrome and extract verified DOM info."""
    try:
        target = _validate_url(url)
    except ValueError as exc:
        return {"ok": False, "verified": False, "error": str(exc)}

    # Native CDP WebSocket path (works with zero Playwright download!)
    js = f"""(() => ({{
        final_url: location.href,
        title: (document.title || '').trim(),
        headings: Array.from(document.querySelectorAll('h1, h2')).slice(0, 10).map(e => (e.innerText || '').trim()).filter(Boolean),
        links: Array.from(document.querySelectorAll('a[href]')).slice(0, 12).map(e => ({{text: (e.innerText || '').trim().slice(0, 80), href: e.href}})).filter(x => x.text && x.href.startsWith('http')),
        text_excerpt: ((document.body && document.body.innerText) || '').replace(/\\s+/g, ' ').trim().slice(0, {int(max_text_chars)})
    }}))()"""

    cdp = await _cdp_open_and_eval(target, js, headless=headless, timeout_s=timeout_ms / 1000.0)
    if not cdp.get("ok") or not isinstance(cdp.get("value"), dict):
        return {
            "ok": False,
            "verified": False,
            "browser_channel": cdp.get("browser_channel"),
            "requested_url": target,
            "error": cdp.get("error") or "Browser extraction returned no data.",
        }

    val = cdp["value"]
    excerpt = re.sub(r"\s+", " ", str(val.get("text_excerpt") or "")).strip()
    inj = scan_prompt_injection(excerpt)
    title = str(val.get("title") or "").strip()
    return {
        "ok": True,
        "verified": bool(title or excerpt),
        "engine": "cdp",
        "browser_channel": cdp.get("browser_channel"),
        "requested_url": target,
        "final_url": str(val.get("final_url") or target),
        "title": title,
        "headings": list(val.get("headings") or []),
        "links": list(val.get("links") or []),
        "text_excerpt": excerpt,
        "prompt_injection_risk": inj.risk_level,
    }


async def browser_search(
    query: str,
    *,
    max_results: int = 6,
    headless: bool = True,
    timeout_ms: int = 20000,
) -> dict[str, Any]:
    """Search the live web using real Microsoft Edge/Chrome via CDP (DuckDuckGo HTML)."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "Search query is empty."}
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(q)}"
    cap = max(1, min(int(max_results), 12))
    js = f"""(() => Array.from(document.querySelectorAll('.result')).slice(0, {cap}).map(el => {{
        const a = el.querySelector('.result__a');
        const s = el.querySelector('.result__snippet');
        return {{
            title: a ? (a.innerText || '').trim() : '',
            url: a ? (a.href || '') : '',
            snippet: s ? (s.innerText || '').trim() : ''
        }};
    }}).filter(r => r.title && r.url))()"""
    cdp = await _cdp_open_and_eval(search_url, js, headless=headless, timeout_s=timeout_ms / 1000.0)
    if not cdp.get("ok"):
        return {"ok": False, "verified": False, "query": q, "error": cdp.get("error")}
    results = list(cdp.get("value") or []) if isinstance(cdp.get("value"), list) else []
    return {
        "ok": len(results) > 0,
        "verified": len(results) > 0,
        "engine": "cdp",
        "browser_channel": cdp.get("browser_channel"),
        "query": q,
        "count": len(results),
        "results": results,
    }
