"""OpenAPI-based MCP provider for Open WebUI.

Wraps OpenWebUI's OpenAPI specification with FastMCP's OpenAPIProvider,
injecting per-request authentication and curating which endpoints become tools.
"""

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap

from openwebui_mcp.auth import get_user_token

SPECS_DIR = Path(__file__).parent / "specs"

SERVER_NAME = "openwebui-mcp-server"

# MCP clients namespace tool names with the server name (most use
# ``mcp__<server-name>__``), and a model provider rejects the *whole* request
# when any function name exceeds 64 printable characters -- not just that tool,
# every message. FastMCP truncates at 56, which leaves room for a 7-character
# prefix and nothing more, so names are shortened here to leave headroom.
FUNCTION_NAME_LIMIT = 64
# Path segments that repeat on every route and carry no information.
DROP_SEGMENTS = ("api", "v1")
HTTP_METHODS = ("get", "post", "put", "patch", "delete")
# A plain ``delete`` verb would collide with the ``delete_`` prefix that every
# DELETE operationId already starts with, so DELETE gets a distinct verb.
METHOD_VERBS = {"get": "get", "post": "post", "put": "put", "patch": "patch", "delete": "del"}

# Operations removed from the spec before tools are generated, as
# "METHOD /path". Default: the one chat-wipe tool. DELETE /api/v1/chats/ takes
# no parameters at all, so a single call deletes every chat the key can reach;
# the per-chat DELETE /api/v1/chats/{id} is left alone. Extend with
# OPENWEBUI_DROP_OPERATIONS="DELETE /api/v1/files/all,DELETE /api/v1/models/delete/all".
DEFAULT_DROP_OPERATIONS = ("DELETE /api/v1/chats/",)


def _load_bundled_spec() -> dict:
    spec_path = SPECS_DIR / "open-webui.openapi.json"
    with open(spec_path) as f:
        return json.load(f)


def _fetch_live_spec(url: str, wait: float) -> dict | None:
    """Fetch the running Open WebUI's spec, retrying while it starts up."""
    deadline = time.monotonic() + wait
    last_error: Exception | None = None
    while True:
        try:
            resp = httpx.get(url, timeout=15.0)
            resp.raise_for_status()
            spec = resp.json()
            if spec.get("paths"):
                return spec
            last_error = ValueError("spec has no paths")
        except (httpx.HTTPError, ValueError) as e:
            last_error = e
        if time.monotonic() >= deadline:
            print(f"WARNING: live OpenAPI spec unavailable at {url}: {last_error}", file=sys.stderr)
            return None
        time.sleep(3)


def _load_openapi_spec() -> dict:
    """Return the spec the tools are generated from.

    TETRA change: by default the spec is fetched from the running Open WebUI
    at startup, so the tools always match the deployed version (Open WebUI
    tracks `:main`, and a bundled snapshot drifted within days). The bundled
    snapshot is only a fallback, e.g. when Open WebUI is unreachable.
    OPENWEBUI_SPEC_SOURCE=bundled restores the upstream behaviour.
    """
    if os.getenv("OPENWEBUI_SPEC_SOURCE", "live").lower() == "live":
        webui_url = os.getenv("WEBUI_URL", "http://localhost:3000").rstrip("/")
        url = os.getenv("OPENWEBUI_SPEC_URL", f"{webui_url}/openapi.json")
        wait = float(os.getenv("OPENWEBUI_SPEC_WAIT_SECONDS", "120"))
        spec = _fetch_live_spec(url, wait)
        if spec is not None:
            paths = len(spec["paths"])
            print(f"OpenAPI spec: live from {url} ({paths} paths)", file=sys.stderr)
            return spec
        print(
            "WARNING: falling back to the BUNDLED OpenAPI snapshot; tools may not match Open WebUI",
            file=sys.stderr,
        )
    spec = _load_bundled_spec()
    print(f"OpenAPI spec: bundled snapshot ({len(spec['paths'])} paths)", file=sys.stderr)
    return spec


def _drop_operations(spec: dict) -> list[str]:
    """Remove the configured "METHOD /path" operations from the spec, in place.

    Drops one HTTP method, not a whole path: a RouteMap matches paths only, so
    excluding ``/api/v1/chats/`` would also remove the GET that lists the
    current user's chats. An entry the spec does not have warns instead of
    failing, so an upstream rename cannot stop the server from starting.
    """
    configured = os.getenv("OPENWEBUI_DROP_OPERATIONS", "").strip()
    entries = DEFAULT_DROP_OPERATIONS + tuple(e.strip() for e in configured.split(",") if e.strip())
    removed: list[str] = []
    for entry in entries:
        method, _, path = entry.partition(" ")
        item = spec.get("paths", {}).get(path)
        if isinstance(item, dict) and method.lower() in item:
            item.pop(method.lower())
            removed.append(entry)
        else:
            print(f"WARNING: OPENWEBUI_DROP_OPERATIONS entry not found: {entry}", file=sys.stderr)
    return removed


def _tool_name_budget() -> int:
    """Longest tool name that still fits a client prefix under the 64 limit.

    Derived from the server name because that is what a client prefixes with:
    ``mcp__openwebui-mcp-server__`` is already 27 characters, so a name of 37
    is the ceiling for the common convention. Override with
    OPENWEBUI_TOOL_NAME_BUDGET when a client uses a shorter prefix.
    """
    configured = os.getenv("OPENWEBUI_TOOL_NAME_BUDGET", "").strip()
    if configured:
        try:
            return max(12, min(int(configured), 50))
        except ValueError:
            print(
                f"WARNING: OPENWEBUI_TOOL_NAME_BUDGET={configured!r} is not a number; using default",
                file=sys.stderr,
            )
    return max(12, min(FUNCTION_NAME_LIMIT - len(SERVER_NAME) - 7, 50))


def _short_tool_name(path: str, method: str) -> str:
    """Derive a short tool name from a route, e.g. ``chats_list_get``.

    Open WebUI's generated operationIds are ``<verb>_<summary>_<path>_<method>``
    and reach 107 characters, which no client prefix survives. Dropping the
    ``api``/``v1`` segments and the summary keeps names short and stable across
    an Open WebUI upgrade -- a path is contract, a summary is prose. Path
    parameters are kept as words (``/chats/{id}`` becomes ``chats_id_get``)
    because the collection and single-item routes on the same path would
    otherwise collapse together and need an unreadable hash to be told apart.
    """
    segments: list[str] = []
    for segment in path.strip("/").split("/"):
        if not segment or segment in DROP_SEGMENTS:
            continue
        if segment.startswith("{") and segment.endswith("}"):
            segment = segment[1:-1]
        if segment and segment not in segments:
            segments.append(segment)
    segments.append(METHOD_VERBS.get(method, method))
    return re.sub(r"[^0-9A-Za-z]+", "_", "_".join(segments)).strip("_").lower()


def _route_digest(path: str, method: str, width: int) -> str:
    """A stable suffix telling apart two routes that shorten to the same name.

    Derived from the route rather than from registration order on purpose:
    FastMCP's own collision counter numbers in spec order, so a route added
    upstream would renumber a tool a client is already calling.
    """
    return hashlib.sha1(f"{method} {path}".encode()).hexdigest()[:width]


def _build_tool_names(spec: dict) -> dict[str, str]:
    """Map every operationId to a short, unique, length-bounded tool name.

    Fed to ``FastMCP.from_openapi(mcp_names=...)``, the supported hook for
    naming generated components.
    """
    budget = _tool_name_budget()

    rows: list[tuple[str, str, str]] = []
    for path, item in spec.get("paths", {}).items():
        for method in HTTP_METHODS:
            operation = item.get(method)
            if operation and operation.get("operationId"):
                rows.append((operation["operationId"], path, method))

    grouped: dict[str, list[tuple[str, str, str]]] = {}
    for operation_id, path, method in rows:
        grouped.setdefault(_short_tool_name(path, method), []).append((operation_id, path, method))

    names: dict[str, str] = {}
    for base, members in grouped.items():
        for operation_id, path, method in members:
            name = base
            if len(members) > 1:
                name = f"{base}_{_route_digest(path, method, 4)}"
            if len(name) > budget:
                name = f"{name[: budget - 7].rstrip('_')}_{_route_digest(path, method, 6)}"
            names[operation_id] = name
    return names


def _build_route_maps() -> list[RouteMap]:
    return [
        RouteMap(pattern=r"^/ollama/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/openai/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/api/v1/analytics/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/api/v1/evaluations/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/api/v1/terminals/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/api/v1/pipelines/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(pattern=r"^/api/(?!v1/).*", mcp_type=MCPType.EXCLUDE),
        RouteMap(mcp_type=MCPType.TOOL, mcp_tags={"openapi", "auto-generated"}),
    ]


class AuthTransport(httpx.AsyncBaseTransport):
    """Custom transport that injects Bearer auth from context per-request."""

    def __init__(self, base_url: str):
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=60.0)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        token = get_user_token()
        if token:
            request.headers["Authorization"] = f"Bearer {token}"
        if request.url.is_relative_url:
            request.url = httpx.URL(f"{self._base_url}{request.url}")
        return await self._client.send(request)

    async def aclose(self) -> None:
        await self._client.aclose()


def create_mcp_server() -> FastMCP:
    spec = _load_openapi_spec()
    removed = _drop_operations(spec)
    if removed:
        print(f"Dropped operations: {', '.join(removed)}", file=sys.stderr)
    route_maps = _build_route_maps()
    tool_names = _build_tool_names(spec)
    longest = max((len(name) for name in tool_names.values()), default=0)
    print(
        f"Tool names: {len(tool_names)} mapped, longest {longest} chars "
        f"(fits a client prefix of up to {FUNCTION_NAME_LIMIT - longest})",
        file=sys.stderr,
    )

    webui_url = os.getenv("WEBUI_URL", "http://localhost:3000")
    transport = AuthTransport(webui_url)
    client = httpx.AsyncClient(transport=transport, base_url=webui_url)

    mcp = FastMCP.from_openapi(
        openapi_spec=spec,
        client=client,
        name=SERVER_NAME,
        route_maps=route_maps,
        mcp_names=tool_names,
        tags={"openwebui"},
    )

    return mcp
