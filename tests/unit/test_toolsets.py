"""MCP_TOOLSETS: coarse tool groups (workbench-backlog#160).

``MCP_TOOLSETS`` (or ``--toolsets``) selects named groups of the raw domain tags the tools
already carry, switching ``tools/list`` to an allowlist of just those tools so a client with
a tool budget sees fewer. The ``core`` tags (users + metadata) are unioned into every
selection. Resources and prompts stay listed regardless, and ``MCP_READ_ONLY`` still applies
after the selection and only ever removes tools. Unset or ``all`` lists every tool; an
unknown group name exits 2 with the valid list.

Each case boots a real ``Client(mcp)`` so the env → lifespan → ``_apply_toolsets`` wiring is
exercised, and restores the module-level server's visibility transforms afterwards.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from click.testing import CliRunner
from fastmcp import Client

from mcp_atlassian_extended import main, servers
from mcp_atlassian_extended.config import ConfluenceConfig, JiraConfig
from mcp_atlassian_extended.servers import (
    CORE_TAGS,
    TOOLSET_GROUPS,
    ToolSelectionError,
    UnknownToolsetError,
    mcp,
    parse_toolsets,
    validate_tool_selection,
)

# Non-domain tags every tool carries; the remainder is its one domain tag.
_FRAME_TAGS = {"jira", "confluence", "read", "write"}

# Per group: (tools listed, tools listed under read-only). Measured against the server;
# every count includes the always-on `core` tools (users + metadata).
_EXPECTED = {
    "issues": (11, 4),
    "agile": (8, 7),
    "release": (6, 4),
    "calendars": (7, 7),
}
_CORE = (3, 3)
_ALL_TOOLS = 23
_ALL_TOOLS_RO = 13
_RESOURCES = 15
_PROMPTS = 5


async def _boot(
    monkeypatch,
    toolsets: str | None,
    *,
    read_only: bool = False,
    tools: str | None = None,
    exclude: str | None = None,
) -> tuple[set[str], int, int]:
    """Boot ``mcp`` through a real client with the given MCP_TOOLSETS / MCP_TOOLS /
    MCP_EXCLUDE_TOOLS / MCP_READ_ONLY env and return (tool names, resource count, prompt
    count), restoring visibility afterwards."""
    monkeypatch.setenv("JIRA_URL", "https://jira.example.com")
    monkeypatch.setenv("JIRA_PAT", "t")
    monkeypatch.setenv("CONFLUENCE_URL", "https://confluence.example.com")
    monkeypatch.setenv("CONFLUENCE_PAT", "t")
    monkeypatch.delenv("ATLASSIAN_READ_ONLY", raising=False)
    monkeypatch.delenv("MCP_READ_ONLY", raising=False)
    monkeypatch.delenv("MCP_TOOLSETS", raising=False)
    if toolsets is not None:
        monkeypatch.setenv("MCP_TOOLSETS", toolsets)
    if tools is not None:
        monkeypatch.setenv("MCP_TOOLS", tools)
    if exclude is not None:
        monkeypatch.setenv("MCP_EXCLUDE_TOOLS", exclude)
    if read_only:
        monkeypatch.setenv("MCP_READ_ONLY", "true")
    tx = len(mcp._transforms)
    instructions = mcp.instructions
    try:
        async with Client(mcp) as client:
            tools = {t.name for t in await client.list_tools()}
            res = len(await client.list_resources())
            prm = len(await client.list_prompts())
        return tools, res, prm
    finally:
        del mcp._transforms[tx:]
        mcp.instructions = instructions


# ── the group map ──────────────────────────────────────────────────────


async def test_every_domain_tag_belongs_to_exactly_one_group():
    """Each tool's one domain tag is covered by exactly one group or ``core``, and no group
    names a tag no tool carries — so the map and the decorators cannot drift apart."""
    all_tools = await mcp._list_tools()
    domain_tags = {t for tool in all_tools for t in (set(tool.tags) - _FRAME_TAGS)}
    for tool in all_tools:
        assert len(set(tool.tags) - _FRAME_TAGS) == 1, tool.name
    group_tags = [tag for tags in TOOLSET_GROUPS.values() for tag in tags]
    assert len(group_tags) == len(set(group_tags)), "a tag appears in two groups"
    assert not (set(group_tags) & CORE_TAGS), "core overlaps a selectable group"
    assert set(group_tags) | CORE_TAGS == domain_tags


# ── selection ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("group", sorted(_EXPECTED))
async def test_group_lists_expected_tools(monkeypatch, group):
    tools, res, prm = await _boot(monkeypatch, group)
    assert len(tools) == _EXPECTED[group][0]
    assert (res, prm) == (_RESOURCES, _PROMPTS)


async def test_core_alone_lists_core_tools(monkeypatch):
    tools, _, _ = await _boot(monkeypatch, "core")
    assert len(tools) == _CORE[0]
    assert tools == {"jira_search_users", "jira_list_projects", "jira_list_fields"}


@pytest.mark.parametrize("raw", [None, "", "  ", "all", "issues,all"])
async def test_unset_or_all_lists_everything(monkeypatch, raw):
    tools, res, prm = await _boot(monkeypatch, raw)
    assert len(tools) == _ALL_TOOLS
    assert (res, prm) == (_RESOURCES, _PROMPTS)


async def test_core_is_unioned_into_every_selection(monkeypatch):
    core_tools, _, _ = await _boot(monkeypatch, "core")
    issues_tools, _, _ = await _boot(monkeypatch, "issues")
    assert core_tools < issues_tools


async def test_multiple_groups_union(monkeypatch):
    tools, _, _ = await _boot(monkeypatch, "issues,agile")
    assert len(tools) == _EXPECTED["issues"][0] + 5


# ── read-only still wins after the allowlist ──────────────────────────────


@pytest.mark.parametrize("group", sorted(_EXPECTED))
async def test_group_plus_read_only_drops_writes(monkeypatch, group):
    all_tools = await mcp._list_tools()
    write_names = {t.name for t in all_tools if "write" in t.tags}
    tools, _, _ = await _boot(monkeypatch, group, read_only=True)
    assert len(tools) == _EXPECTED[group][1]
    assert not (tools & write_names)


async def test_all_read_only_count(monkeypatch):
    tools, _, prm = await _boot(monkeypatch, None, read_only=True)
    assert len(tools) == _ALL_TOOLS_RO
    # The read-only lock still runs after the (absent) allowlist and hides write-workflow
    # prompts; the one read prompt stays listed.
    assert prm == 1


# ── parsing / validation ──────────────────────────────────────────────────


@pytest.mark.parametrize("raw", [None, "", "   ", "all", "ALL", " agile , all "])
def test_parse_none_means_no_filter(raw):
    assert parse_toolsets(raw) is None


def test_parse_trims_lowercases_and_unions_core():
    assert parse_toolsets(" Agile ") == set(TOOLSET_GROUPS["agile"]) | set(CORE_TAGS)


def test_parse_core_alone_is_just_core():
    assert parse_toolsets("core") == set(CORE_TAGS)


def test_parse_unknown_raises_with_valid_list():
    with pytest.raises(UnknownToolsetError) as exc:
        parse_toolsets("issues,bogus")
    message = str(exc.value)
    assert "bogus" in message
    for name in [*TOOLSET_GROUPS, "core", "all"]:
        assert name in message


def test_cli_unknown_toolset_exits_2():
    # main() writes MCP_TOOLSETS into os.environ; patch.dict restores it so the bad value
    # does not leak into later tests (CliRunner's env= would not).
    env = {"JIRA_URL": "https://jira.example.com", "JIRA_TOKEN": "t"}
    with patch.dict("os.environ", env, clear=False):
        result = CliRunner().invoke(main, ["--toolsets", "bogus"])
    assert result.exit_code == 2
    assert "bogus" in result.output
    assert "issues" in result.output


# ── MCP_TOOLS / MCP_EXCLUDE_TOOLS: filtering by tool name ─────────────────────
#
# Order: the MCP_TOOLSETS selection, narrowed to MCP_TOOLS when set, minus MCP_EXCLUDE_TOOLS;
# the read-only lock still hides write tools last. A valid name the earlier steps already
# removed has no effect. An unknown name, or a selection that lists no tool, exits 2.
# Read-only is per product (Jira / Confluence), so "no tools" counts only what the lock
# hides for the products that are actually locked.

_GET_BOARD, _BACKLOG, _CREATE_ISSUE = "jira_get_board", "jira_backlog", "jira_create_issue"
_SEARCH_USERS, _LIST_CALENDARS = "jira_search_users", "confluence_list_calendars"


async def test_tools_include_only(monkeypatch):
    tools, res, prm = await _boot(monkeypatch, None, tools=f" {_GET_BOARD} , {_BACKLOG} ,")
    assert tools == {_GET_BOARD, _BACKLOG}
    assert (res, prm) == (_RESOURCES, _PROMPTS)


async def test_exclude_only(monkeypatch):
    tools, res, prm = await _boot(monkeypatch, None, exclude=f"{_GET_BOARD}, {_CREATE_ISSUE}")
    assert len(tools) == _ALL_TOOLS - 2
    assert not tools & {_GET_BOARD, _CREATE_ISSUE}
    assert (res, prm) == (_RESOURCES, _PROMPTS)


async def test_include_and_exclude_exclude_wins(monkeypatch):
    tools, _, _ = await _boot(
        monkeypatch,
        None,
        tools=f"{_GET_BOARD},{_BACKLOG},{_CREATE_ISSUE}",
        exclude=f"{_BACKLOG},{_CREATE_ISSUE}",
    )
    assert tools == {_GET_BOARD}


async def test_tools_narrow_toolsets_to_the_intersection(monkeypatch):
    """_CREATE_ISSUE is valid but outside `agile`, so it has no effect (not an error); the
    always-on `core` tools stay selectable by name."""
    tools, res, prm = await _boot(
        monkeypatch, "agile", tools=f"{_GET_BOARD},{_SEARCH_USERS},{_CREATE_ISSUE}"
    )
    assert tools == {_GET_BOARD, _SEARCH_USERS}
    assert (res, prm) == (_RESOURCES, _PROMPTS)


async def test_exclude_trims_toolsets(monkeypatch):
    tools, _, _ = await _boot(monkeypatch, "issues", exclude=f"{_CREATE_ISSUE},{_GET_BOARD}")
    assert len(tools) == _EXPECTED["issues"][0] - 1
    assert _CREATE_ISSUE not in tools


async def test_tools_with_read_only_still_hides_writes(monkeypatch):
    tools, _, _ = await _boot(
        monkeypatch, None, tools=f"{_GET_BOARD},{_CREATE_ISSUE}", read_only=True
    )
    assert tools == {_GET_BOARD}


async def _boot_with_configs(monkeypatch, *, jira_ro: bool, confluence_ro: bool, tools: str):
    """Boot the real lifespan with per-product read-only flags, MCP_TOOLS set; return names."""
    monkeypatch.setenv("MCP_TOOLS", tools)
    servers.configure(
        JiraConfig(url="https://j.example.com", token="t", read_only=jira_ro),
        ConfluenceConfig(url="https://c.example.com", token="t", read_only=confluence_ro),
    )
    tx = len(mcp._transforms)
    instructions = mcp.instructions
    try:
        async with Client(mcp) as client:
            return {t.name for t in await client.list_tools()}
    finally:
        del mcp._transforms[tx:]
        mcp.instructions = instructions


async def test_jira_read_only_hides_jira_writes_from_the_selection(monkeypatch):
    names = await _boot_with_configs(
        monkeypatch,
        jira_ro=True,
        confluence_ro=False,
        tools=f"{_CREATE_ISSUE},{_GET_BOARD},{_LIST_CALENDARS}",
    )
    assert names == {_GET_BOARD, _LIST_CALENDARS}


async def test_confluence_only_read_only_hides_no_selected_tool(monkeypatch):
    """All write tools are Jira's, so a Confluence-only lock leaves the selection intact."""
    names = await _boot_with_configs(
        monkeypatch,
        jira_ro=False,
        confluence_ro=True,
        tools=f"{_CREATE_ISSUE},{_LIST_CALENDARS}",
    )
    assert names == {_CREATE_ISSUE, _LIST_CALENDARS}


async def test_lifespan_reentered_keeps_write_tools_hidden(monkeypatch):
    """Entering the lifespan twice on the same server object, read-only on, with a write
    tool named in MCP_TOOLS: the second entry re-runs the allowlist, and the lock must be
    re-appended after it so the write tool stays out of the listing."""
    monkeypatch.setenv("MCP_TOOLS", f"{_GET_BOARD},{_CREATE_ISSUE}")
    monkeypatch.setenv("MCP_READ_ONLY", "true")
    monkeypatch.setenv("JIRA_URL", "https://jira.example.com")
    monkeypatch.setenv("JIRA_PAT", "t")
    tx = len(mcp._transforms)
    instructions = mcp.instructions
    try:
        async with Client(mcp) as first:
            assert {t.name for t in await first.list_tools()} == {_GET_BOARD}
        async with Client(mcp) as second:
            assert {t.name for t in await second.list_tools()} == {_GET_BOARD}
        assert mcp.instructions.count("locked read-only") == 1
    finally:
        del mcp._transforms[tx:]
        mcp.instructions = instructions


async def test_blank_name_lists_change_nothing(monkeypatch):
    """Unset, empty and separator-only values: every tool listed, in the same order."""
    names = []
    for tools_env, exclude_env in [(None, None), ("", ""), ("  ", " , ")]:
        monkeypatch.setenv("JIRA_URL", "https://jira.example.com")
        monkeypatch.setenv("JIRA_PAT", "t")
        monkeypatch.setenv("CONFLUENCE_URL", "https://confluence.example.com")
        monkeypatch.setenv("CONFLUENCE_PAT", "t")
        for var, value in (("MCP_TOOLS", tools_env), ("MCP_EXCLUDE_TOOLS", exclude_env)):
            if value is None:
                monkeypatch.delenv(var, raising=False)
            else:
                monkeypatch.setenv(var, value)
        tx = len(mcp._transforms)
        try:
            async with Client(mcp) as client:
                names.append([t.name for t in await client.list_tools()])
        finally:
            del mcp._transforms[tx:]
    assert len(names[0]) == _ALL_TOOLS
    assert names[0] == names[1] == names[2]


@pytest.mark.parametrize(
    ("include", "exclude", "bad"),
    [("jira_nope", None, "jira_nope"), (None, f"{_GET_BOARD}, jira_gone", "jira_gone")],
)
async def test_validate_unknown_name_raises_naming_it(include, exclude, bad):
    with pytest.raises(ToolSelectionError) as exc:
        validate_tool_selection(
            await mcp._list_tools(), None, include, exclude, read_only_products=()
        )
    assert bad in str(exc.value)
    assert _GET_BOARD not in str(exc.value)


async def test_validate_case_sensitive():
    with pytest.raises(ToolSelectionError, match="Jira_Get_Board"):
        validate_tool_selection(
            await mcp._list_tools(), None, "Jira_Get_Board", None, read_only_products=()
        )


async def test_validate_empty_selection_raises():
    tools = await mcp._list_tools()
    every = ",".join(t.name for t in tools)
    for kwargs in (
        {"toolsets": "issues", "include": _GET_BOARD, "exclude": None, "read_only_products": ()},
        {"toolsets": None, "include": None, "exclude": every, "read_only_products": ()},
        {
            "toolsets": None,
            "include": _CREATE_ISSUE,
            "exclude": None,
            "read_only_products": ("jira",),
        },
    ):
        with pytest.raises(ToolSelectionError, match="no tools"):
            validate_tool_selection(tools, **kwargs)


async def test_validate_counts_read_only_per_product():
    """A write tool only vanishes when its own product is locked."""
    tools = await mcp._list_tools()
    validate_tool_selection(tools, None, _CREATE_ISSUE, None, read_only_products=("confluence",))
    with pytest.raises(ToolSelectionError, match="no tools"):
        validate_tool_selection(tools, None, _CREATE_ISSUE, None, read_only_products=("jira",))


async def test_validate_valid_selection_passes():
    validate_tool_selection(
        await mcp._list_tools(),
        "agile",
        f"{_GET_BOARD},{_CREATE_ISSUE}",
        None,
        read_only_products=("jira", "confluence"),
    )


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--tools", f"{_GET_BOARD},bogus_tool"], "bogus_tool"),
        (["--exclude-tools", "other_bogus"], "other_bogus"),
        (["--toolsets", "issues", "--tools", _GET_BOARD], "no tools"),
        (["--read-only", "--tools", _CREATE_ISSUE], "no tools"),
    ],
)
def test_cli_bad_tool_selection_exits_2(argv, expected):
    env = {"JIRA_URL": "https://jira.example.com", "JIRA_TOKEN": "t"}
    with patch.dict("os.environ", env, clear=False):
        result = CliRunner().invoke(main, argv)
    assert result.exit_code == 2
    assert expected in result.output
