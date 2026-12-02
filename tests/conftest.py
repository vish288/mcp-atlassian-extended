"""Shared test fixtures for mcp-atlassian-extended.

Tool tests go through the real FastMCP server: ``mcp._lifespan`` is swapped for
one that yields real Jira/Confluence clients pointed at fake hosts, HTTP is
mocked with respx, and calls go through ``fastmcp.Client``. One respx router
serves both hosts — a path-only pattern matches on any host, so tests register
``router.get("/rest/api/2/...")`` and ``router.get("/rest/calendar-services/...")``
on the same router.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
import respx
from fastmcp import Client, FastMCP

from mcp_atlassian_extended.clients.confluence import ConfluenceExtendedClient
from mcp_atlassian_extended.clients.jira import JiraExtendedClient
from mcp_atlassian_extended.config import ConfluenceConfig, JiraConfig

TEST_JIRA_URL = "https://jira.example.com"
TEST_CONFLUENCE_URL = "https://confluence.example.com"
TEST_TOKEN = "test-token"


@pytest.fixture(autouse=True)
def _reset_injected_configs():
    """Keep ``servers._injected_configs`` from leaking between tests.

    ``configure()`` (called by ``main()``) sets a module global that ``lifespan``
    prefers over the environment. A CLI test that invokes ``main()`` without
    patching ``configure`` leaves it set, so a later test reading the env instead
    builds a client against whatever ``JIRA_URL``/``JIRA_PAT`` the shell exports —
    a real Jira, with a real token, for a developer who has them set. Reset it
    around every test so the global is never ambient.
    """
    import mcp_atlassian_extended.servers as servers

    servers._injected_configs = None
    yield
    servers._injected_configs = None


@pytest.fixture(autouse=True)
def _no_ambient_tool_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    """A developer's exported ``MCP_TOOLS`` / ``MCP_EXCLUDE_TOOLS`` must not narrow the
    tool listing a test asserts on."""
    monkeypatch.delenv("MCP_TOOLS", raising=False)
    monkeypatch.delenv("MCP_EXCLUDE_TOOLS", raising=False)


def _make_mcp(*, read_only: bool = False, download_dir: str = "") -> tuple[FastMCP, Any]:
    """Return the server with its lifespan swapped for one yielding test clients."""
    jira_config = JiraConfig(
        url=TEST_JIRA_URL, token=TEST_TOKEN, read_only=read_only, download_dir=download_dir
    )
    confluence_config = ConfluenceConfig(
        url=TEST_CONFLUENCE_URL, token=TEST_TOKEN, read_only=read_only
    )
    jira_client = JiraExtendedClient(jira_config)
    confluence_client = ConfluenceExtendedClient(confluence_config)

    @asynccontextmanager
    async def mock_lifespan(server: FastMCP) -> AsyncIterator[dict[str, Any]]:
        try:
            yield {
                "jira_client": jira_client,
                "jira_config": jira_config,
                "confluence_client": confluence_client,
                "confluence_config": confluence_config,
            }
        finally:
            await jira_client.close()
            await confluence_client.close()

    from mcp_atlassian_extended.servers import mcp

    original_lifespan = mcp._lifespan
    mcp._lifespan = mock_lifespan
    return mcp, original_lifespan


async def _client(*, read_only: bool, download_dir: str = ""):
    from mcp_atlassian_extended import servers

    mcp, original_lifespan = _make_mcp(read_only=read_only, download_dir=download_dir)
    # The lock is applied once per process in the real lifespan; the mock lifespan
    # does not, so a read-only client must lock here. Snapshot the private transform
    # list and the instructions (the lock's idempotency marker) so the shared
    # module-level ``mcp`` is left clean for the writable ``tool_client``.
    transforms_before = len(mcp._transforms)
    instructions_before = mcp.instructions
    if read_only:
        names = await servers._write_names(mcp, "jira") | await servers._write_names(
            mcp, "confluence"
        )
        servers._lock_read_only(mcp, names=names, sources=["ATLASSIAN_READ_ONLY"])
    try:
        with respx.mock() as router:
            async with Client(mcp) as client:
                yield client, router
    finally:
        mcp._lifespan = original_lifespan
        del mcp._transforms[transforms_before:]
        mcp.instructions = instructions_before


@pytest.fixture
async def tool_client():
    """(Client, respx router) against a writable server."""
    async for pair in _client(read_only=False):
        yield pair


@pytest.fixture
async def readonly_client():
    """(Client, respx router) against a server with ATLASSIAN_READ_ONLY=true."""
    async for pair in _client(read_only=True):
        yield pair


@pytest.fixture
async def download_client(tmp_path):
    """(Client, respx router, download_dir) with ATLASSIAN_DOWNLOAD_DIR set to a tmp dir."""
    dl = tmp_path / "dl"
    async for client, router in _client(read_only=False, download_dir=str(dl)):
        yield client, router, dl
