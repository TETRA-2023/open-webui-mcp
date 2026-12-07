# open-webui-mcp

A container-packaged fork of [troylar/open-webui-mcp-server](https://github.com/troylar/open-webui-mcp-server) — an MCP server with hand-written FastMCP tools for Open WebUI's API.

Vendored at upstream commit `1284274f89a7401c5e30c6182127fe68ae4fc193`. See [NOTICE](NOTICE) for attribution.

## What it does

Exposes Open WebUI's API as MCP tools — users, groups, models, knowledge bases, files, prompts, memories, chats, folders, tools, functions, notes, channels, and admin config. Tools are hand-written (no bundled OpenAPI snapshot), so there is no spec-drift surface. ~100 tools across 12 domains.

The server passes through the caller's Bearer token to Open WebUI, so all operations respect the logged-in user's permissions. Do not expose port 7999 to untrusted networks; always front it with bearer auth or run it on a private network.

## Deployment

```yaml
services:
  open-webui-mcp:
    image: ghcr.io/josolanes/open-webui-mcp:stable
    environment:
      OPENWEBUI_URL: http://open-webui:8080     # base URL of your OpenWebUI
      OPENWEBUI_API_KEY: ${OPENWEBUI_API_KEY}   # default admin token (per-request Bearer overrides it)
      MCP_TRANSPORT: http
      MCP_HTTP_HOST: 0.0.0.0
      MCP_HTTP_PORT: "7999"
      MCP_HTTP_PATH: /mcp
    depends_on: [open-webui]
```

**Breaking change vs. the previous spec-based image:** `WEBUI_URL`/`WEBUI_API_KEY` are now `OPENWEBUI_URL`/`OPENWEBUI_API_KEY`, and the tool surface is the hand-written set (~100 tools) instead of the spec-generated 317.

Pin to a specific tag or digest in production. `:stable` floats with the most recent release tag; `:latest` floats with `main`.

## Local run (debug)

```bash
docker run --rm -p 7999:7999 \
  -e OPENWEBUI_URL=http://host.docker.internal:8080 \
  -e OPENWEBUI_API_KEY=$OPENWEBUI_API_KEY \
  -e MCP_TRANSPORT=http \
  -e MCP_HTTP_HOST=0.0.0.0 \
  ghcr.io/josolanes/open-webui-mcp:stable
```

## Available tools

| Domain | Tools |
|---|---|
| Users | get_current_user, list_users, get_user, update_user_role, delete_user |
| Groups | list/create/get/update/delete, add/remove members |
| Models | list/get/create/update/delete |
| Knowledge bases | list/get/create/update/delete |
| Files | list/search/get, get/update content, delete, delete all |
| Prompts | list/create/get/update/delete |
| Memories | list/add/query/update/delete, delete all, reset |
| Chats | list/get/delete/delete all/archive/share/clone |
| Folders | list/create/get/update/delete |
| Tools & Functions | list/get/create/update, toggle function, delete |
| Notes | list/create/get/update/delete |
| Channels | list/create/get/update/delete, messages (get/post/delete) |
| Config (admin) | get_system_config, export_config, get_banners, get_models_config, get_tool_servers |

## Tags published on ghcr.io

| Tag | When | Source |
|---|---|---|
| `:latest` | every push to `main` | CI `publish` job |
| `:stable` | every `v*.*.*` git tag | Release Image workflow |
| `:<version>` | every `v*.*.*` git tag | Release Image workflow |

## License

MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Refs

- Upstream source: https://github.com/troylar/open-webui-mcp-server
- Prior spec-based vendor: https://github.com/stephanschielke/open-webui-mcp-server
- OpenWebUI upstream RFE for a first-party admin MCP: https://github.com/open-webui/open-webui/discussions/16891
