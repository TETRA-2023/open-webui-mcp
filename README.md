# open-webui-mcp

A vendored fork of [stephanschielke/open-webui-mcp-server](https://github.com/stephanschielke/open-webui-mcp-server) packaged for container deployment, with a SHA-pinned upstream snapshot, a published `ghcr.io` image, and a small drift-detection helper.

Vendored at upstream commit `85d88af6e3dd34183a5a0eefb85d474f3e3c2b54` (2026-04-07). `src/openwebui_mcp/` is byte-identical to upstream except for `openapi_provider.py`, which this fork changed twice (live spec loading, and tool naming) — see [NOTICE](NOTICE) for full attribution and the reason for each.

## What it does

Exposes OpenWebUI's admin REST API as a Model Context Protocol (MCP) server. Tool definitions are generated at startup from the running OpenWebUI's `/openapi.json` via [FastMCP](https://github.com/jlowin/fastmcp), falling back to a bundled snapshot only when OpenWebUI is unreachable. The `RouteMap` filter excludes `/ollama/*`, `/openai/*`, `/api/v1/{analytics,evaluations,terminals,pipelines}/*`, and any non-`/api/v1/` path; roughly 400 operations survive it, depending on the OpenWebUI version you run.

This image is intended to run behind an authenticating MCP gateway (e.g. LiteLLM, an mTLS proxy, or anything that fronts streamable-HTTP MCP). It exposes the full OpenWebUI admin surface — including mutating and destructive operations — by design. Do not expose port 7999 to untrusted networks; always front it with bearer auth or equivalent.

## Tool names

Tools are named after their route, not after OpenWebUI's generated `operationId`:

| Route | Tool name |
|---|---|
| `GET /api/v1/chats/` | `chats_get` |
| `GET /api/v1/chats/list` | `chats_list_get` |
| `GET /api/v1/chats/{id}` | `chats_id_get` |
| `DELETE /api/v1/chats/{id}` | `chats_id_del` |
| `GET /api/v1/configs/banners` | `configs_banners_get` |

Upstream passed OpenWebUI's `operationId` through, which reaches 107 characters (`get_session_user_chat_list_api_v1_chats_list_get`). MCP clients prefix tool names with the server name, and a model provider rejects the *entire* request when any function name exceeds 64 printable characters — so with this server enabled every message failed, not just a tool call. See [NOTICE](NOTICE) for the full reasoning.

`DELETE /api/v1/chats/` is removed before tools are generated. It takes no parameters, so one call deletes every chat the key can reach; per-chat `DELETE /api/v1/chats/{id}` is left in place.

Two environment variables tune this:

- `OPENWEBUI_DROP_OPERATIONS` — comma-separated `"METHOD /path"` entries to remove, in addition to the default chat wipe. Use it for other unparameterised bulk deletes, e.g. `DELETE /api/v1/models/delete/all,DELETE /api/v1/files/all`. An entry the spec does not have logs a warning rather than stopping the server.
- `OPENWEBUI_TOOL_NAME_BUDGET` — longest generated name, for a client whose prefix is shorter than the default assumption. Leave it unset unless you know your client's prefix is short.

> **Upgrading:** both changes rename every tool. Anything that calls this server by tool name (prompt templates, allow-lists, gateway tool filters, client-side caching) needs updating; the old `*_api_v1_*` names no longer exist.

## Deployment

```yaml
services:
  open-webui-mcp:
    image: ghcr.io/tetra-2023/open-webui-mcp:stable
    environment:
      WEBUI_URL: http://open-webui:8080         # base URL of your OpenWebUI
      WEBUI_API_KEY: ${WEBUI_API_KEY}           # admin token sourced from your secrets store
      MCP_TRANSPORT: http
      MCP_HTTP_HOST: 0.0.0.0
      MCP_HTTP_PORT: "7999"
      MCP_HTTP_PATH: /mcp
    depends_on: [open-webui]
```

Pin to a specific tag or digest in production. `:stable` floats with the most recent release tag; `:latest` floats with `main`.

## Local run (debug)

```bash
docker run --rm -p 7999:7999 \
  -e WEBUI_URL=http://host.docker.internal:8080 \
  -e WEBUI_API_KEY=$WEBUI_API_KEY \
  -e MCP_TRANSPORT=http \
  -e MCP_HTTP_HOST=0.0.0.0 \
  ghcr.io/tetra-2023/open-webui-mcp:stable
```

## Spec drift check

The bundled snapshot is now only the fallback, so drift matters mainly when OpenWebUI is unreachable at startup (logged as a `WARNING`). Refresh it before an OpenWebUI upgrade if you care about that path.

```bash
WEBUI_API_KEY=... ./scripts/check-spec-drift.sh https://owui.example.com
```

Reports added / removed / renamed operations between the bundled snapshot and the live OWUI's `/openapi.json`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full bump procedure.

## Tests

```bash
uv run pytest tests/test_tool_names.py        # naming rules, no OpenWebUI needed
uv run pytest tests/test_integration.py -m integration   # needs a running server
```

Neither runs in CI today; CI builds the image and drives it through `scripts/ci/mcp-smoke.py` (initialize + `tools/list`).

## Tags published on ghcr.io

| Tag | When | Source |
|---|---|---|
| `:latest` | every push to `main` | CI `docker` job |
| `:stable` | every `v*.*.*` git tag | Release Image workflow |
| `:<version>` | every `v*.*.*` git tag | Release Image workflow |

## License

MIT — see [LICENSE](LICENSE) (verbatim from upstream) and [NOTICE](NOTICE) (fork attribution + modifications).

## Refs

- Upstream source: https://github.com/stephanschielke/open-webui-mcp-server
- Original fork: https://github.com/troylar/open-webui-mcp-server
- OpenWebUI upstream RFE for a first-party admin MCP: https://github.com/open-webui/open-webui/discussions/16891
