"""One row per ``@mcp.tool``: the HTTP request it sends, and the envelope when it fails.

Rows are derived from each tool body and the client method it calls. Two tests
iterate the table: ``test_request_shape`` pins method, host, path, query and JSON
body of the outgoing request; ``test_forced_failure`` answers 404 and pins the
exact key set ``_err`` produces — that executes every tool's ``except`` arm.
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

import httpx
import jsonschema
import pytest
from httpx import Response

JIRA = "jira.example.com"
CONFLUENCE = "confluence.example.com"
SUBCALS = "/rest/calendar-services/1.0/calendar/subcalendars.json"
EVENTS = "/rest/calendar-services/1.0/calendar/events.json"
MULTIPART = object()  # body sentinel: multipart upload, not JSON

# One leave calendar with one leave child: enough for get_time_off_events to
# reach events.json with subCalendarId=child-1. The childless "Sprint Events"
# wrapper has no leave keyword, so get_all_leave_calendars must drop it — the
# subCalendarId=child-1 query pin proves that exclusion. If the keyword filter
# were removed, this wrapper would be kept and (having no children) add its own
# subCalendarId=cal-2 to the request, breaking the single-id pin.
_LEAVE_CALENDARS = {
    "payload": [
        {
            "subCalendar": {"id": "cal-1", "name": "Team Leaves"},
            "childSubCalendars": [{"subCalendar": {"id": "child-1", "name": "Vacation leaves"}}],
        },
        {"subCalendar": {"id": "cal-2", "name": "Sprint Events"}},
    ]
}
_EVENTS_PRELUDE = ((SUBCALS, _LEAVE_CALENDARS),)


class Row(NamedTuple):
    tool: str
    args: dict[str, Any]
    method: str
    path: str
    query: Any = ()  # dict, or list of pairs when a key repeats
    body: Any = None  # None = no body; MULTIPART = file upload; else decoded JSON
    host: str = JIRA
    prelude: tuple[tuple[str, Any], ...] = ()  # GET routes that answer 200 first


ROWS = [
    # ── jira_extended.py ──
    Row(
        "jira_get_attachments",
        {"issue_key": "PROJ-1"},
        "GET",
        "/rest/api/2/issue/PROJ-1",
        {"fields": "attachment"},
    ),
    Row(
        "jira_upload_attachment",
        {"issue_key": "PROJ-1", "file_path": "up.txt"},
        "POST",
        "/rest/api/2/issue/PROJ-1/attachments",
        body=MULTIPART,
    ),
    Row(
        "jira_download_attachment",
        {"content_url": f"https://{JIRA}/secure/attachment/1/f.txt", "save_path": "f.txt"},
        "GET",
        "/secure/attachment/1/f.txt",
        {"redirect": "false"},
    ),
    Row("jira_delete_attachment", {"attachment_id": "9"}, "DELETE", "/rest/api/2/attachment/9"),
    Row(
        "jira_search_users",
        {"query": "ali", "max_results": 5, "start_at": 10},
        "GET",
        "/rest/api/2/user/search",
        {"username": "ali", "maxResults": 5, "startAt": 10},
    ),
    Row("jira_list_projects", {}, "GET", "/rest/api/2/project"),
    Row("jira_list_fields", {"search": "x", "custom_only": True}, "GET", "/rest/api/2/field"),
    Row(
        "jira_backlog",
        {"board_id": 42, "max_results": 7, "start_at": 3},
        "GET",
        "/rest/agile/1.0/board/42/backlog",
        {
            "fields": "summary,status,issuetype,priority,assignee,labels",
            "maxResults": 7,
            "startAt": 3,
        },
    ),
    Row(
        "jira_get_project_versions",
        {"project_key": "PROJ"},
        "GET",
        "/rest/api/2/project/PROJ/versions",
    ),
    Row(
        "jira_create_version",
        {
            "project_key": "PROJ",
            "name": "v1",
            "description": "d",
            "release_date": "2026-01-02",
            "start_date": "2026-01-01",
            "released": True,
            "archived": False,
        },
        "POST",
        "/rest/api/2/version",
        body={
            "project": "PROJ",
            "name": "v1",
            "description": "d",
            "releaseDate": "2026-01-02",
            "startDate": "2026-01-01",
            "released": True,
            "archived": False,
        },
    ),
    Row(
        "jira_update_version",
        {"version_id": "200", "name": "v2", "released": True},
        "PUT",
        "/rest/api/2/version/200",
        body={"name": "v2", "released": True},
    ),
    # ── jira_issues.py ──
    Row(
        "jira_create_issue",
        {
            "project_key": "PROJ",
            "summary": "S",
            "issue_type": "Bug",
            "description": "d",
            "labels": ["a"],
            "priority": "High",
            "custom_fields": {"customfield_1": 5},
        },
        "POST",
        "/rest/api/2/issue",
        body={
            "fields": {
                "project": {"key": "PROJ"},
                "summary": "S",
                "issuetype": {"name": "Bug"},
                "description": "d",
                "labels": ["a"],
                "priority": {"name": "High"},
                "customfield_1": 5,
            }
        },
    ),
    Row(
        "jira_update_issue",
        {"issue_key": "PROJ-1", "fields": {"summary": "s"}, "custom_fields": {"customfield_1": 5}},
        "PUT",
        "/rest/api/2/issue/PROJ-1",
        body={"fields": {"summary": "s", "customfield_1": 5}},
    ),
    # jira_create_issue with issue_type="Epic" covers what jira_create_epic did.
    Row(
        "jira_create_issue",
        {"project_key": "PROJ", "summary": "E", "issue_type": "Epic", "labels": ["a"]},
        "POST",
        "/rest/api/2/issue",
        body={
            "fields": {
                "project": {"key": "PROJ"},
                "summary": "E",
                "issuetype": {"name": "Epic"},
                "labels": ["a"],
            }
        },
    ),
    Row(
        "jira_create_link",
        {
            "link_type": "Blocks",
            "inward_issue": "PROJ-1",
            "outward_issue": "PROJ-2",
            "comment": "c",
        },
        "POST",
        "/rest/api/2/issueLink",
        body={
            "type": {"name": "Blocks"},
            "inwardIssue": {"key": "PROJ-1"},
            "outwardIssue": {"key": "PROJ-2"},
            "comment": {"body": "c"},
        },
    ),
    Row("jira_delete_link", {"link_id": "5"}, "DELETE", "/rest/api/2/issueLink/5"),
    # ── jira_agile.py ──
    Row("jira_get_board", {"board_id": 42}, "GET", "/rest/agile/1.0/board/42"),
    Row("jira_board_config", {"board_id": 42}, "GET", "/rest/agile/1.0/board/42/configuration"),
    Row("jira_get_sprint", {"sprint_id": 7}, "GET", "/rest/agile/1.0/sprint/7"),
    Row(
        "jira_move_to_sprint",
        {"sprint_id": 7, "issue_keys": ["PROJ-1", "PROJ-2"]},
        "POST",
        "/rest/agile/1.0/sprint/7/issue",
        body={"issues": ["PROJ-1", "PROJ-2"]},
    ),
    # ── confluence_extended.py ──
    # filter_type and search both filter the fetched list client-side — same request.
    Row(
        "confluence_list_calendars",
        {"filter_type": "leaves", "search": "team"},
        "GET",
        SUBCALS,
        host=CONFLUENCE,
    ),
    # person filters the fetched events client-side — the wire request is unchanged.
    Row(
        "confluence_get_time_off",
        {
            "start_date": "2024-03-01",
            "end_date": "2024-03-10",
            "calendar_name": "Leaves",
            "person": "Alice Smith",
        },
        "GET",
        EVENTS,
        [("start", "2024-03-01"), ("end", "2024-03-10"), ("subCalendarId", "child-1")],
        host=CONFLUENCE,
        prelude=_EVENTS_PRELUDE,
    ),
    # "vacation" matches only the child calendar, so exactly one events.json request.
    Row(
        "confluence_get_calendar_events",
        {
            "start_date": "2024-03-01",
            "end_date": "2024-03-10",
            "space_key": "ENG",
            "calendar": "vacation",
            "time_zone": "Europe/Zurich",
        },
        "GET",
        EVENTS,
        [
            ("start", "2024-03-01"),
            ("end", "2024-03-10"),
            ("subCalendarId", "child-1"),
            ("userTimeZoneId", "Europe/Zurich"),
        ],
        host=CONFLUENCE,
        prelude=_EVENTS_PRELUDE,
    ),
    Row(
        "confluence_sprint_capacity",
        {"team_members": ["Alice"], "sprint_start": "2024-03-04", "sprint_end": "2024-03-08"},
        "GET",
        EVENTS,
        [("start", "2024-03-04"), ("end", "2024-03-08"), ("subCalendarId", "child-1")],
        host=CONFLUENCE,
        prelude=_EVENTS_PRELUDE,
    ),
]

_IDS = [r.tool for r in ROWS]


def _pairs(query: Any) -> list[tuple[str, str]]:
    items = query.items() if isinstance(query, dict) else query
    return sorted((k, str(v)) for k, v in items)


def _mock(router, row: Row, status: int):
    for path, payload in row.prelude:
        router.get(path).mock(return_value=Response(200, json=payload))
    return router.route(method=row.method, path=row.path).mock(
        return_value=Response(status, json={})
    )


async def _call(client, row: Row) -> Any:
    """Call *row*'s tool without raising on ``isError`` — error paths are results now."""
    return await client.call_tool(row.tool, row.args, raise_on_error=False)


def _body(result: Any) -> Any:
    return json.loads(result.content[0].text)


@pytest.fixture
def _cwd(tmp_path, monkeypatch):
    """Upload reads, download writes — both relative to cwd."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "up.txt").write_text("hello")


@pytest.mark.usefixtures("_cwd")
@pytest.mark.parametrize("row", ROWS, ids=_IDS)
async def test_request_shape(tool_client, row: Row):
    client, router = tool_client
    route = _mock(router, row, 200)

    result = await _call(client, row)
    parsed = _body(result)

    assert result.is_error is False
    assert "error" not in parsed, parsed
    # X2: the success payload is the structuredContent object itself — the
    # pre-X2 ``{"result": "<json string>"}`` wrapper is gone. The equality alone
    # proves it (a wrapper would make structured_content a one-key dict). A
    # non-dict payload (jira_upload_attachment's list) cannot be structuredContent
    # and carries text only.
    if isinstance(parsed, dict):
        assert result.structured_content == parsed
    else:
        assert result.structured_content is None
    req = route.calls.last.request
    # Credentials reach the wire: both clients are configured with TEST_TOKEN as a
    # bearer PAT. Without this, `headers = {}` in the client constructor survives.
    assert req.headers.get("authorization") == "Bearer test-token"
    assert (req.method, req.url.host, req.url.path) == (row.method, row.host, row.path)
    assert sorted(req.url.params.multi_items()) == _pairs(row.query)
    if row.body is MULTIPART:
        assert req.headers["content-type"].startswith("multipart/form-data")
    elif row.body is None:
        assert not req.content
    else:
        assert json.loads(req.content) == row.body


@pytest.mark.usefixtures("_cwd")
@pytest.mark.parametrize("row", ROWS, ids=_IDS)
async def test_forced_failure(tool_client, row: Row, caplog):
    client, router = tool_client
    _mock(router, row, 404)

    with caplog.at_level("ERROR"):
        result = await _call(client, row)
    parsed = _body(result)

    # Expected failure: an isError result whose envelope is the text content,
    # with no structuredContent, not a protocol error and not an ERROR log line.
    assert result.is_error is True
    assert result.structured_content is None
    assert set(parsed) == {"error", "status_code", "body", "hint"}
    assert parsed["status_code"] == 404
    assert caplog.records == []


async def test_network_error_is_a_result(tool_client, caplog):
    """D1: an unreachable upstream (``httpx.HTTPError``) is an expected failure.

    A site outage or DNS/connect error is something the caller can act on, not a
    code bug: the tool returns an ``isError`` result carrying a "cannot reach"
    hint (with the target URL) and no ``structuredContent``, and nothing is logged
    at ERROR. Without ``httpx.HTTPError`` in the expected set the connect error
    falls to the bug arm — a traceback in the log and a bare ``ToolError``.
    """
    client, router = tool_client
    router.get("/rest/api/2/project").mock(side_effect=httpx.ConnectError("connection refused"))

    with caplog.at_level("ERROR"):
        result = await client.call_tool("jira_list_projects", {}, raise_on_error=False)
    parsed = _body(result)

    assert result.is_error is True
    assert result.structured_content is None
    assert "cannot reach" in parsed["hint"].lower()
    assert parsed["hint"].startswith("Cannot reach https://jira.example.com. ")
    assert "JIRA_URL" in parsed["hint"]
    assert "CONFLUENCE_URL" not in parsed["hint"]
    assert caplog.records == []


async def test_confluence_network_error_hint_names_confluence_url(tool_client):
    """The unreachable hint names the env var of the product the call targeted."""
    client, router = tool_client
    router.get(url__regex=r"https://confluence\.example\.com/.*").mock(
        side_effect=httpx.ConnectError("connection refused")
    )

    result = await client.call_tool("confluence_list_calendars", {}, raise_on_error=False)
    parsed = _body(result)

    assert result.is_error is True
    assert "CONFLUENCE_URL" in parsed["hint"]
    assert "JIRA_URL" not in parsed["hint"]


@pytest.mark.usefixtures("_cwd")
@pytest.mark.parametrize("row", ROWS, ids=_IDS)
async def test_error_result_passes_strict_client_validation(tool_client, row: Row):
    """A strict MCP client validates structuredContent against the tool's outputSchema
    even when isError is true (TS SDK callTool), so an error result that carries a
    structuredContent not matching the schema becomes a protocol error. Post-X2 tools
    advertise no outputSchema and error results omit structuredContent, so there is
    nothing to validate — this stays green and guards against a regression that reattaches
    structuredContent (or an incompatible schema) on the error path.
    """
    client, router = tool_client
    schemas = {t.name: t.output_schema for t in await client.list_tools()}
    _mock(router, row, 404)

    result = await _call(client, row)

    assert result.is_error is True
    if result.structured_content is not None and schemas[row.tool] is not None:
        jsonschema.validate(result.structured_content, schemas[row.tool])


@pytest.mark.usefixtures("_cwd")
@pytest.mark.parametrize("row", ROWS, ids=_IDS)
async def test_no_tool_advertises_a_wrapped_schema(tool_client, row: Row):
    """X2 guard (must FAIL before the src change): no tool may advertise the fastmcp
    ``{result: string}`` wrapper. Either no outputSchema at all (shape C) or, if a tool
    later opts into an explicit ``output_schema=``, a plain object schema the success
    row's structuredContent validates against.
    """
    client, router = tool_client
    schema = {t.name: t.output_schema for t in await client.list_tools()}[row.tool]
    assert schema is None or (
        "x-fastmcp-wrap-result" not in schema and schema.get("type") == "object"
    )
    if schema is not None:
        _mock(router, row, 200)
        result = await _call(client, row)
        jsonschema.validate(result.structured_content, schema)


async def test_success_text_is_byte_identical_pretty_json(tool_client):
    """Golden-text pin (X2 acceptance #8): the success text stays byte-for-byte the
    pre-X2 output — ``indent=2, ensure_ascii=False`` — and structuredContent is that
    same object. The non-ASCII name pins ``ensure_ascii=False``.
    """
    client, router = tool_client
    projects = [{"key": "PROJ", "name": "Prôject"}]
    router.get("https://jira.example.com/rest/api/2/project").mock(
        return_value=Response(200, json=projects)
    )
    result = await client.call_tool("jira_list_projects", {}, raise_on_error=False)
    expected = {"items": projects, "count": 1}
    assert result.content[0].text == json.dumps(expected, indent=2, ensure_ascii=False)
    assert result.structured_content == expected


async def test_every_tool_has_a_row(tool_client):
    client, _router = tool_client
    registered_tools = {t.name for t in await client.list_tools()}
    table_tools = {r.tool for r in ROWS}
    assert table_tools == registered_tools


async def test_destructive_tools_require_user_interaction(tool_client):
    """Exactly the destructiveHint tools carry the ``anthropic/requiresUserInteraction``
    meta (G8): Claude Code then forces a permission prompt on every destructive call and
    never on a read/non-destructive write. ``maxResultSizeChars`` on the download reader is
    a different meta key and must not count as requiresUserInteraction.
    """
    client, _router = tool_client
    for t in await client.list_tools():
        destructive = bool(t.annotations and t.annotations.destructive_hint)
        requires = bool((t.meta or {}).get("anthropic/requiresUserInteraction"))
        assert destructive == requires, t.name


async def test_bulk_reader_raises_result_size_cap(tool_client):
    """jira_download_attachment lifts the 50k persist-to-disk cap for a large text file."""
    client, _router = tool_client
    dl = next(t for t in await client.list_tools() if t.name == "jira_download_attachment")
    assert (dl.meta or {}).get("anthropic/maxResultSizeChars") == 200000
