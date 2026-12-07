# Changelog

All notable changes to this fork are documented here.

## [Unreleased] — switch to troylar's hand-written server

**BREAKING CHANGE:** replaced the vendored `stephanschielke/open-webui-mcp-server` spec-generated wrapper (317 tools generated from a bundled OpenAPI snapshot) with the simpler hand-written server from [troylar/open-webui-mcp-server](https://github.com/troylar/open-webui-mcp-server) at commit `1284274`.

### Changed
- `src/openwebui_mcp/main.py`, `src/openwebui_mcp/client.py` — vendored from troylar; tools are explicit FastMCP `@mcp.tool()` functions over a plain httpx client with Bearer-token passthrough.
- Env vars renamed: `WEBUI_URL` → `OPENWEBUI_URL`, `WEBUI_API_KEY` → `OPENWEBUI_API_KEY`. The image's `Dockerfile` sets the HTTP transport defaults; deployments must set the new names.
- Tool surface: ~100 hand-written tools instead of the spec-generated 317.
- `Dockerfile` — no spec COPY layers, Python 3.12 base.
- CI publishes to `ghcr.io/josolanes/open-webui-mcp`.

### Removed
- `src/openwebui_mcp/openapi_provider.py`, `src/openwebui_mcp/auth.py`, `src/openwebui_mcp/specs/`, `patches/` — the spec-based machinery.
- `scripts/check-spec-drift.sh`, `scripts/check-body-schema-drift.py`, `.github/workflows/spec-drift-monitor.yml` — nothing to drift against anymore.

### Kept
- Container smoke test (initialize + tools/list against the real image, `--network none`) — unchanged.
- Gitleaks + shellcheck/actionlint lint jobs, release workflow, tag scheme.

## [0.2.2-2] — 2026-05-10

Re-snapshot of `patches/specs/open-webui.openapi.json` from the deployed OpenWebUI's `/openapi.json` after `0.2.2-1` shipped.

## [0.2.2-1] — 2026-05-10

TETRA-side OpenAPI spec patch on top of unchanged upstream pin `85d88af`.

## [0.2.2] — 2026-05-09

Initial fork of `stephanschielke/open-webui-mcp-server`.
