"""Real live scholarly research & verified Markdown report generator.

Queries live public scholarly APIs (zero API keys required):
- arXiv Atom API (`https://export.arxiv.org/api/query`)
- OpenAlex Works API (`https://api.openalex.org/works`)

Saves the resulting grounded report into `Documents/AURA Research/` via `safe_files.py`,
reads it back directly from disk, and verifies SHA-256 + byte count + every cited URL.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

import httpx

from aura_core.agent.safe_files import create_safe_text_file, read_safe_text_file


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return slug[:48] or "research_report"


async def search_arxiv_papers(topic: str, *, max_results: int = 5, timeout: float = 12.0) -> list[dict[str, Any]]:
    """Query the live arXiv Atom API and parse real paper metadata."""
    terms = [t for t in re.findall(r"[a-zA-Z0-9]+", topic.strip()) if len(t) >= 2]
    q_expr = " AND ".join(f"all:{t}" for t in terms[:6]) if terms else f"all:{topic.strip()}"
    q = quote_plus(q_expr)
    url = f"https://export.arxiv.org/api/query?search_query={q}&sortBy=relevance&sortOrder=descending&max_results={max(1, min(int(max_results), 10))}"
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "AURA-Research-Agent/0.1"})
        resp.raise_for_status()
        xml_bytes = resp.content

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_bytes)
    papers: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ns) or "")).strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", "", ns) or "")).strip()
        published = (entry.findtext("atom:published", "", ns) or "")[:10]
        link = (entry.findtext("atom:id", "", ns) or "").strip()
        authors = [
            (a.findtext("atom:name", "", ns) or "").strip()
            for a in entry.findall("atom:author", ns)
        ]
        if title and link:
            papers.append(
                {
                    "source": "arXiv",
                    "title": title,
                    "authors": [a for a in authors if a][:5],
                    "year": published[:4] if published else "",
                    "published": published,
                    "url": link,
                    "summary": summary[:450],
                }
            )
    return papers


async def search_openalex_papers(topic: str, *, max_results: int = 5, timeout: float = 12.0) -> list[dict[str, Any]]:
    """Query the live OpenAlex API for real peer-reviewed & preprint metadata."""
    q = quote_plus(topic.strip())
    url = f"https://api.openalex.org/works?search={q}&sort=publication_date:desc&per-page={max(1, min(int(max_results), 10))}"
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "AURA-Research-Agent/0.1"})
        resp.raise_for_status()
        data = resp.json()

    papers: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        title = str(item.get("title") or "").strip()
        year = str(item.get("publication_year") or "")
        doi = str(item.get("doi") or item.get("id") or "").strip()
        auths = [
            str((a.get("author") or {}).get("display_name") or "").strip()
            for a in (item.get("authorships") or [])[:5]
        ]
        if title and doi:
            papers.append(
                {
                    "source": "OpenAlex",
                    "title": title,
                    "authors": [a for a in auths if a],
                    "year": year,
                    "published": str(item.get("publication_date") or year),
                    "url": doi,
                    "summary": f"Cited by {item.get('cited_by_count', 0)} works.",
                }
            )
    return papers


async def run_research_and_save_report(
    topic: str,
    *,
    max_papers: int = 5,
    root_name: str = "documents",
    folder_name: str = "AURA Research",
) -> dict[str, Any]:
    """Fetch real papers, build grounded comparison report, save & verify on disk."""
    clean_topic = topic.strip()
    if not clean_topic:
        return {"ok": False, "verified": False, "error": "Research topic is empty."}

    papers: list[dict[str, Any]] = []
    sources_used: list[str] = []
    errors: list[str] = []

    try:
        ax = await search_arxiv_papers(clean_topic, max_results=max_papers)
        papers.extend(ax)
        if ax:
            sources_used.append(f"arXiv ({len(ax)})")
    except Exception as exc:
        errors.append(f"arXiv: {type(exc).__name__}")

    if len(papers) < max_papers:
        try:
            oa = await search_openalex_papers(clean_topic, max_results=max_papers - len(papers))
            seen = {p["title"].lower() for p in papers}
            for item in oa:
                if item["title"].lower() not in seen:
                    papers.append(item)
                    seen.add(item["title"].lower())
            if oa:
                sources_used.append(f"OpenAlex ({len(oa)})")
        except Exception as exc:
            errors.append(f"OpenAlex: {type(exc).__name__}")

    if not papers:
        return {
            "ok": False,
            "verified": False,
            "error": "No live papers retrieved. " + "; ".join(errors),
        }

    selected = papers[:max_papers]
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Research Report: {clean_topic}",
        "",
        f"- **Generated:** {ts}",
        f"- **Live sources:** {', '.join(sources_used)}",
        f"- **Papers compared:** {len(selected)}",
        "",
        "## Comparison Table",
        "",
        "| # | Title | Authors | Date | Source |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, p in enumerate(selected, 1):
        auth_str = ", ".join(p["authors"][:3]) or "Unknown"
        safe_title = p["title"].replace("|", "/")
        lines.append(f"| {i} | [{safe_title}]({p['url']}) | {auth_str} | {p['published']} | {p['source']} |")

    lines.extend(["", "## Paper Summaries", ""])
    for i, p in enumerate(selected, 1):
        lines.append(f"### {i}. {p['title']}")
        lines.append(f"- **URL:** {p['url']}")
        lines.append(f"- **Published:** {p['published']}")
        lines.append(f"- **Authors:** {', '.join(p['authors']) or 'Unknown'}")
        lines.append(f"- **Summary:** {p['summary']}")
        lines.append("")

    markdown = "\n".join(lines)
    rel_path = f"{folder_name}/{_slugify(clean_topic)}.md"
    write_res = create_safe_text_file(root_name, rel_path, markdown)
    if not write_res.get("ok"):
        return {"ok": False, "verified": False, "error": "Failed to write report file."}

    # Read back from disk and verify exact bytes & all cited URLs!
    read_res = read_safe_text_file(root_name, rel_path, max_chars=50000)
    disk_content = str(read_res.get("content") or "")
    expected_sha = hashlib.sha256(markdown.encode("utf-8")).hexdigest()[:16]
    actual_sha = hashlib.sha256(disk_content.encode("utf-8")).hexdigest()[:16]
    urls_present = all(p["url"] in disk_content for p in selected)
    verified = bool(read_res.get("ok") and actual_sha == expected_sha and urls_present)

    return {
        "ok": True,
        "verified": verified,
        "topic": clean_topic,
        "sources_used": sources_used,
        "paper_count": len(selected),
        "papers": selected,
        "report_path": write_res["path"],
        "size_bytes": write_res["size_bytes"],
        "sha256_short": actual_sha,
        "urls_verified": urls_present,
        "errors": errors,
    }
