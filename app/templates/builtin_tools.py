"""Approved implementation functions used by tool templates."""

import json
import logging
import re
import subprocess
from pathlib import Path

import httpx
from langchain_core.tools import tool

BASE_DIR = (Path(__file__).resolve().parents[2] / "files").resolve()
REPO_DIR = BASE_DIR.parent
logger = logging.getLogger(__name__)
_search_cache: dict[str, str] = {}
_search_budget: int | None = None


def set_search_budget(limit: int):
    global _search_budget
    previous = _search_budget
    _search_budget = limit
    return previous


def reset_search_budget(token) -> None:
    global _search_budget
    _search_budget = token


def _safe_path(filename: str) -> Path:
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-empty string")
    path = (BASE_DIR / filename).resolve()
    try:
        path.relative_to(BASE_DIR)
    except ValueError as exc:
        raise ValueError("Invalid file path") from exc
    return path


@tool
def write_file(filename: str, content: str) -> str:
    """Write text content to a file beneath the workspace files directory."""
    if not isinstance(content, str):
        raise ValueError("content must be a string")
    path = _safe_path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"Successfully wrote {filename}"


@tool
def read_file(filename: str) -> str:
    """Read a UTF-8 text file beneath the workspace files directory."""
    path = _safe_path(filename)
    if not path.is_file():
        raise FileNotFoundError(f"File does not exist: {filename}")
    return path.read_text(encoding="utf-8")


@tool
def list_files(path: str = ".") -> str:
    """List files in a repository directory without leaving the workspace."""
    requested = (REPO_DIR / path).resolve()
    try:
        requested.relative_to(REPO_DIR)
    except ValueError as exc:
        raise ValueError("Invalid repository path") from exc
    if not requested.is_dir():
        raise NotADirectoryError(f"Directory does not exist: {path}")

    ignored = {".git", ".venv", "__pycache__"}
    files = [
        item.relative_to(REPO_DIR).as_posix()
        for item in requested.rglob("*")
        if item.is_file() and not any(part in ignored for part in item.relative_to(REPO_DIR).parts)
    ]
    return json.dumps({"path": path, "files": sorted(files)})


def _git_read(arguments: list[str]) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Git command failed")
    return result.stdout


@tool
def git_status() -> str:
    """Return the local Git working-tree status. Read-only."""
    return _git_read(["status", "--short"])


@tool
def git_log(limit: int = 10) -> str:
    """Return recent local Git commits. Read-only."""
    if not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50")
    return _git_read(["log", f"-{limit}", "--oneline", "--decorate"])


@tool
def git_last_commit() -> str:
    """Return the latest local Git commit. Read-only."""
    return _git_read(["log", "-1", "--format=fuller"])


@tool
def git_diff() -> str:
    """Return unstaged local Git changes. Read-only."""
    return _git_read(["diff", "--"])


@tool
def git_change_summary() -> str:
    """Summarize staged, unstaged, and untracked files. Read-only."""
    output = _git_read(["status", "--short"])
    summary = {"staged": [], "unstaged": [], "untracked": []}
    for line in output.splitlines():
        if len(line) < 3:
            continue
        status, filename = line[:2], line[3:]
        if status == "??":
            summary["untracked"].append(filename)
            continue
        if status[0] != " ":
            summary["staged"].append(filename)
        if status[1] != " ":
            summary["unstaged"].append(filename)
    summary["counts"] = {key: len(value) for key, value in summary.items()}
    return json.dumps(summary)


@tool
def git_stage(paths: str) -> str:
    """Stage explicit repository paths. Never stages or pushes the whole repository implicitly."""
    requested = [item for item in re.split(r"[\s,]+", paths.strip()) if item]
    if not requested or any(item in {".", ".."} or item.startswith("-") for item in requested):
        raise ValueError("Provide one or more explicit repository paths separated by commas")
    safe_paths = []
    for item in requested:
        path = (REPO_DIR / item).resolve()
        try:
            path.relative_to(REPO_DIR)
        except ValueError as exc:
            raise ValueError(f"Invalid repository path: {item}") from exc
        safe_paths.append(item)
    return _git_read(["add", "--", *safe_paths]) or f"Staged {len(safe_paths)} path(s)"


@tool
def git_commit(message: str) -> str:
    """Create a local commit from already staged changes. Never pushes."""
    if not isinstance(message, str) or not message.strip() or len(message) > 200:
        raise ValueError("message must be a non-empty string of at most 200 characters")
    return _git_read(["commit", "-m", message.strip()])


def _topics(items: list[dict]) -> list[dict[str, str]]:
    results = []
    for item in items:
        if item.get("Text") and item.get("FirstURL"):
            results.append({"text": item["Text"], "url": item["FirstURL"]})
        results.extend(_topics(item.get("Topics", [])))
    return results


@tool
async def web_search(query: str) -> str:
    """Search the public web and return a short list of relevant results."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")

    normalized_query = " ".join(query.lower().split())
    if normalized_query in _search_cache:
        return _search_cache[normalized_query]

    global _search_budget
    budget = _search_budget
    if budget is not None:
        if budget <= 0:
            return json.dumps({
                "query": query,
                "results": [],
                "message": "Search limit reached. Use the results already returned.",
            })
        _search_budget = budget - 1

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"},
        )
        response.raise_for_status()
    payload = response.json()
    results = []
    if payload.get("AbstractText"):
        results.append({"text": payload["AbstractText"], "url": payload.get("AbstractURL", "")})
    results.extend(_topics(payload.get("RelatedTopics", [])))
    result = json.dumps({
        "query": query,
        "results": results[:5],
        "message": (
            "Use these results to complete the task. Do not retry the search."
            if results else
            "No structured results were returned. Do not retry the search; continue with the task."
        ),
    })
    _search_cache[normalized_query] = result
    return result
