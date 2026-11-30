"""Shared helpers for all server modules."""

from __future__ import annotations

import functools
import json
import logging
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

import httpx
from fastmcp import Context
from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult
from mcp.types import TextContent

from ..clients.confluence import ConfluenceExtendedClient
from ..clients.jira import JiraExtendedClient
from ..exceptions import (
    AtlassianApiError,
    AtlassianAuthError,
    AtlassianConnectionError,
    AtlassianError,
    AtlassianRateLimitError,
    AtlassianTimeoutError,
    TeamCalendarsUnavailableError,
    WriteDisabledError,
)

_log = logging.getLogger(__name__)

# Failures a tool is expected to report as structured JSON. Everything else is a bug.
# ``httpx.HTTPError`` covers an unreachable upstream (connect/timeout/transport error):
# a site outage or DNS/VPN problem is something the caller can act on, not a code bug,
# so it is reported as an isError result with a "cannot reach" hint and is not logged
# with a traceback (D1).
_EXPECTED = (AtlassianError, ValueError, FileNotFoundError, httpx.HTTPError)

# ID-shaped inputs that land in a REST path segment are validated at the tool
# boundary so a value like ``../issue/PROJ-1`` is rejected before it reaches the
# client. The client also percent-encodes every segment (defence in depth); this
# layer gives a clear up-front error instead of an opaque 404 from Jira.
# Case-insensitive: Jira accepts lowercase keys (``proj-1``) and normalises them,
# so the boundary must not reject what the API would take. Escaping (not the
# pattern) is what blocks path injection; the pattern is defence in depth.
ISSUE_KEY_PATTERN = r"^[A-Za-z][A-Za-z0-9_]+-\d+$"
PROJECT_KEY_PATTERN = r"^[A-Za-z][A-Za-z0-9_]+$"
NUMERIC_ID_PATTERN = r"^\d+$"


@functools.cache
def _load_file(base_dir: str, filename: str) -> str:
    """Load a file from the given directory with path traversal protection.

    Results are cached — static files do not change at runtime.
    """
    if "/" in filename or "\\" in filename or ".." in filename:
        msg = f"Invalid filename: {filename}"
        raise ValueError(msg)
    base = Path(base_dir)
    path = base / filename
    if not path.resolve().is_relative_to(base.resolve()):
        msg = f"Invalid filename: {filename}"
        raise ValueError(msg)
    return path.read_text(encoding="utf-8")


def _get_jira(ctx: Context) -> JiraExtendedClient:
    client = ctx.lifespan_context["jira_client"]
    if client is None:
        msg = (
            "Jira is not configured. Set JIRA_URL plus either "
            "JIRA_USERNAME + JIRA_API_TOKEN (Cloud) or JIRA_PAT (Data Center)."
        )
        raise ValueError(msg)
    return client


def _get_confluence(ctx: Context) -> ConfluenceExtendedClient:
    client = ctx.lifespan_context["confluence_client"]
    if client is None:
        msg = (
            "Confluence is not configured. Set CONFLUENCE_URL plus either "
            "CONFLUENCE_USERNAME + CONFLUENCE_API_TOKEN (Cloud) or "
            "CONFLUENCE_PAT (Data Center)."
        )
        raise ValueError(msg)
    return client


def _check_write(ctx: Context, service: Literal["jira", "confluence"]) -> None:
    """Block writes when the config for *service* is read-only.

    *service* must name the product the calling tool writes to — Jira tools pass
    ``"jira"``, Confluence tools pass ``"confluence"``. The two configs are
    independent, so consulting the wrong one silently ignores the setting.
    """
    if ctx.lifespan_context[f"{service}_config"].read_only:
        raise WriteDisabledError


def _result(data: Any, *, is_error: bool = False) -> ToolResult:
    """Pretty JSON as text (byte-identical to the pre-X2 output) plus the same
    object as ``structuredContent``.

    Error results carry text only: strict MCP clients (TS SDK 1.x ``callTool``)
    validate ``structuredContent`` against the tool's ``outputSchema`` even when
    ``isError`` is true, so attaching it would turn every expected failure into a
    protocol error. Successful results carry the object — no ``outputSchema`` is
    advertised (shape C), so nothing is validated against it.

    fastmcp only accepts a dict (or None) as ``structuredContent``. Nearly every
    payload here is a dict; the one exception is ``jira_upload_attachment``, whose
    Jira response is a JSON array. A non-dict payload keeps its pretty text and
    carries no ``structuredContent`` — the text is still the full response.
    """
    text = json.dumps(data, indent=2, ensure_ascii=False)
    return ToolResult(
        content=[TextContent(type="text", text=text)],
        structured_content=data if (not is_error and isinstance(data, dict)) else None,
        is_error=is_error,
    )


def _ok(data: Any) -> ToolResult:
    return _result(data)


def _paginated(
    items: list,
    *,
    start_at: int | None = None,
    total: int | None = None,
    max_results: int | None = None,
) -> ToolResult:
    """Wrap a list response, reporting real paging state when the API has one.

    ``count`` is the size of *this* page, never a grand total. Callers hitting a
    genuinely paged endpoint pass ``start_at`` (and ``total``/``max_results``
    when the API returns them), which adds ``has_more`` and ``next_start_at`` so
    a truncated result can actually be continued. Endpoints that return their
    full collection in one response (``/rest/api/2/field``,
    ``/rest/api/2/project``) pass nothing and get a bare count -- which is the
    honest answer for them.
    """
    payload: dict[str, Any] = {"items": items, "count": len(items)}

    if start_at is not None:
        next_start_at = start_at + len(items)
        if total is not None:
            has_more = next_start_at < total
        elif max_results is not None:
            # No total from the API: a full page implies there may be more.
            # Deliberately over-reports by one page when the result count is an
            # exact multiple of max_results -- the follow-up call returns an
            # empty page and stops. Do not "fix" this to `>`: under-reporting
            # would silently drop the tail, which is the bug being fixed here.
            has_more = len(items) == max_results
        else:
            has_more = False
        payload["start_at"] = start_at
        if total is not None:
            payload["total"] = total
        payload["has_more"] = has_more
        payload["next_start_at"] = next_start_at if has_more else None

    return _result(payload)


def _err(error: Exception) -> dict[str, Any]:
    """Build the error envelope with an actionable hint keyed off the exception."""
    detail: dict[str, Any] = {"error": str(error)}

    if isinstance(error, AtlassianAuthError):
        detail["status_code"] = error.status_code
        detail["body"] = error.body
        detail["hint"] = (
            "Check the credentials for the product this tool targets. "
            "Cloud: JIRA_USERNAME + JIRA_API_TOKEN, or CONFLUENCE_USERNAME + "
            "CONFLUENCE_API_TOKEN — a complete Cloud pair takes precedence over a PAT. "
            "Data Center: JIRA_PAT or CONFLUENCE_PAT."
        )
    elif isinstance(error, TeamCalendarsUnavailableError):
        detail["status_code"] = error.status_code
        detail["body"] = error.body
        detail["hint"] = (
            "Every Confluence calendar tool requires the Team Calendars add-on, "
            "which serves /rest/calendar-services/1.0/. Install or enable it on the "
            "Confluence instance, and check CONFLUENCE_URL — Cloud URLs usually need "
            "the /wiki suffix."
        )
    elif isinstance(error, WriteDisabledError):
        detail["hint"] = (
            "This server is deployed read-only; writes cannot be enabled from the client. "
            "Ask the deployer."
        )
    elif isinstance(error, AtlassianRateLimitError):
        detail["status_code"] = error.status_code
        detail["body"] = error.body
        if error.retry_after is not None:
            detail["retry_after"] = error.retry_after
        detail["hint"] = (
            "Rate limited. The client retries a 429 once when Retry-After is <= 5s; "
            "otherwise wait retry_after seconds before retrying."
        )
    elif isinstance(error, AtlassianTimeoutError):
        detail["hint"] = (
            f"Timed out reaching {error.url}. The request may be slow; retry, or raise "
            "JIRA_TIMEOUT / CONFLUENCE_TIMEOUT."
        )
    elif isinstance(error, AtlassianConnectionError):
        url_env = error.url_env or "JIRA_URL / CONFLUENCE_URL"
        detail["hint"] = (
            f"Cannot reach {error.url}. Check {url_env} and network connectivity, then retry."
        )
    elif isinstance(error, AtlassianApiError):
        detail["status_code"] = error.status_code
        detail["body"] = error.body
        if error.status_code == 404:
            detail["hint"] = (
                "Resource not found. Verify the issue key format (PROJ-123) "
                "or resource ID. Use jira_list_projects to check accessible projects."
            )
        elif error.status_code == 400:
            detail["hint"] = "Bad request — check required fields and value formats."
        elif error.status_code == 409:
            detail["hint"] = "Conflict — resource may already exist or be locked."
        elif error.status_code == 422:
            detail["hint"] = "Validation failed — check required fields and formats."
        elif error.status_code == 429:
            detail["hint"] = "Rate limited. Wait before retrying."
    elif isinstance(error, ValueError):
        msg = str(error).lower()
        if "not configured" in msg:
            detail["hint"] = (
                "Client not configured. Set the URL and credentials for that product "
                "(JIRA_URL / CONFLUENCE_URL plus a Cloud username + API token, or a PAT)."
            )
        elif "upload directory" in msg:
            detail["hint"] = (
                "Set ATLASSIAN_UPLOAD_DIR to a directory that contains the file, "
                "or move the file there."
            )
        elif "download directory" in msg:
            detail["hint"] = (
                "Set ATLASSIAN_DOWNLOAD_DIR to change where downloads are written, "
                "or pass a bare file name."
            )
        elif "too large" in msg:
            detail["hint"] = "File exceeds the 100MB size limit."
    elif isinstance(error, FileNotFoundError):
        detail["hint"] = "File not found. Check the file path exists and is accessible."
    elif isinstance(error, httpx.HTTPError):
        # Connect/timeout/transport error — the server was never reached. A
        # RequestError carries the request it failed on; the base HTTPError may
        # not (``.request`` then raises), so fall back to no URL.
        try:
            url = str(error.request.url)
        except (RuntimeError, AttributeError):
            url = ""
        target = f" {url}" if url else ""
        detail["hint"] = (
            f"Cannot reach the Atlassian server{target}. Check JIRA_URL / CONFLUENCE_URL is "
            "correct and the host is reachable (network, VPN, firewall), then retry."
        )

    return detail


def _error_result(detail: dict[str, Any]) -> ToolResult:
    """Return an ``isError`` result carrying the error envelope as text only.

    The error body is the text content; ``is_error`` is true so MCP clients see
    the failure and can self-correct. No ``structured_content``: the TS MCP SDK
    (``callTool``) validates ``structuredContent`` against the tool's
    ``outputSchema`` even when ``isError`` is true, so carrying it would turn
    every expected failure into a protocol error on strict clients.
    """
    return _result(detail, is_error=True)


_Tool = Callable[..., Awaitable[ToolResult]]


def tool_result(
    fn: _Tool | None = None,
    *,
    write: Literal["jira", "confluence"] | None = None,
) -> Any:
    """Apply under ``@mcp.tool``. Expected failures become ``isError`` results; bugs raise.

    *write* names the product the tool writes to; the read-only guard runs
    before the body. ``AtlassianError`` subclasses, ``ValueError`` (validation,
    not-configured, path checks), ``FileNotFoundError`` and ``httpx.HTTPError``
    (unreachable upstream) come back as a
    ``ToolResult`` with ``is_error=True`` carrying the error envelope as text
    (no ``structured_content`` — see ``_error_result``). Anything else is logged
    with a traceback and re-raised as ``ToolError`` — a genuine bug stays
    distinguishable from an expected failure.
    """

    def wrap(f: _Tool) -> _Tool:
        @functools.wraps(f)
        async def inner(ctx: Context, *args: Any, **kwargs: Any) -> ToolResult:
            try:
                if write:
                    _check_write(ctx, write)
                return await f(ctx, *args, **kwargs)
            except _EXPECTED as e:
                return _error_result(_err(e))
            except Exception as e:
                _log.exception("%s failed", f.__name__)
                msg = f"{type(e).__name__}: {e}"
                raise ToolError(msg) from e

        return inner

    return wrap(fn) if fn else wrap


# ════════════════════════════════════════════════════════════════════
# Jira URL parsing
# ════════════════════════════════════════════════════════════════════

# Matches: https://<host>/browse/PROJ-123  (Data Center & Cloud)
_ISSUE_URL_RE = re.compile(r"https?://[^/]+/browse/([A-Z][A-Z0-9_]+-\d+)")
# Matches: https://<host>/jira/software/projects/PROJ/...
_PROJECT_URL_RE = re.compile(r"https?://[^/]+/(?:jira/software/)?projects/([A-Z][A-Z0-9_]+)")
# Matches: .../boards/<board_id>
_BOARD_URL_RE = re.compile(r"/boards/(\d+)")


def _parse(rx: re.Pattern[str], value: str, *, search: bool = False) -> str:
    """Extract matched group from a URL using *rx*, or return *value* unchanged.

    Uses ``search`` if *search* is True, otherwise ``match``.
    """
    if not value.startswith(("http://", "https://")):
        return value
    m = rx.search(value) if search else rx.match(value)
    return m.group(1) if m else value


def _parse_jira_issue_url(value: str) -> str:
    """Extract issue key from a Jira browse URL.

    If *value* is not a URL, returns it unchanged (assumes it's already a key).
    """
    return _parse(_ISSUE_URL_RE, value)


def _parse_jira_project_url(value: str) -> str:
    """Extract project key from a Jira project URL.

    If *value* is not a URL, returns it unchanged.
    """
    return _parse(_PROJECT_URL_RE, value)


def _parse_jira_board_url(value: str) -> str:
    """Extract board ID from a Jira board URL.

    If *value* is not a URL, returns it unchanged.
    """
    return _parse(_BOARD_URL_RE, value, search=True)
