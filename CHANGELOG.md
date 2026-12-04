# Changelog

All notable changes to this fork are documented here. Entries below describe TETRA-side changes; `src/openwebui_mcp/` is byte-identical to upstream except `openapi_provider.py`, whose changes are recorded in NOTICE. Releases are cut by semantic-release from commit messages, so this file records intent and migration impact rather than mirroring every tag.

## [Unreleased]

### Changed (breaking for callers)
- **Every tool was renamed.** Tools are now named after their route (`chats_list_get`, `chats_id_get`, `configs_banners_get`) instead of Open WebUI's generated `operationId` (`get_session_user_chat_list_api_v1_chats_list_get`, up to 107 characters).

  The old behaviour was not usable: MCP clients prefix tool names with the server name, and the model provider rejects the **entire** request — every message, not just the tool call — when any function name exceeds 64 printable characters. FastMCP truncates at 56, leaving room for a 7-character prefix.

  Anything that names a tool needs updating: prompt templates, gateway allow-lists and tool filters, client-side tool caches, and any wrapper that calls this server by name. The mapping is mechanical — `GET /api/v1/<path>` becomes the path segments with `api`/`v1` dropped, path parameters kept as words, and the verb appended (`delete` renders as `del`).

  Path parameters are deliberately kept: dropping them collapses `GET /chats/` and `GET /chats/{id}` into one name, and the only way apart is then a hash (`chats_get_5987`), which tells a model nothing about which of the two to call. Measured against the deployed Open WebUI, keeping them leaves 0 colliding groups over the 407 routes that survive the filters (18 without), with 26 names shortened for length. Suffixes, where needed, are a hash of the route — never FastMCP's registration-order counter, which would silently renumber a tool a client is already calling when Open WebUI adds a route.

  Tunable with `OPENWEBUI_TOOL_NAME_BUDGET` for a client with a shorter prefix.

- **`DELETE /api/v1/chats/` is no longer exposed.** It takes no parameters, so a single call deletes every chat the key can reach. Per-chat `DELETE /api/v1/chats/{id}` (`chats_id_del`) is unchanged. Dropped at the spec level rather than by an EXCLUDE `RouteMap`, because a `RouteMap` matches paths only and excluding that path would also remove the GET that lists the current user's chats.

### Added
- `OPENWEBUI_DROP_OPERATIONS` — comma-separated `"METHOD /path"` entries removed from the spec before tools are generated, on top of the default chat wipe. An entry the spec does not have logs a warning instead of stopping the server. SECURITY.md lists the remaining unparameterised bulk deletes (`models_delete_all_del`, `files_all_del`, `chats_share_all_del`, `memories_delete_user_del`, `auths_api_key_del`) worth dropping per deployment.
- `tests/test_tool_names.py` — pins the naming rules (prefixed length ≤ 64, uniqueness, the `del` verb, collision and truncation suffixes, order-independence, the chat-wipe drop) without needing a running Open WebUI. Neither test suite runs in CI; consider wiring `pytest` into the `lint` job, since a naming or filtering regression currently reaches production unless the smoke test happens to catch it.

### Updated
- `tests/test_integration.py` — call sites refreshed to the route names (they previously named `*_api_v1_*` operations that had already drifted from the live spec).
- `README.md` — describes route-derived names, the two variables, and the upgrade note. The "317 tools from a bundled snapshot" description had been stale since live spec loading landed.
- `SECURITY.md` — measured tool surface (407 operations: 199 POST · 173 GET · 31 DELETE · 2 PUT · 2 PATCH) replacing the stale 317, the unparameterised-delete list, and a correction to the spec-drift bullet (the bundled snapshot is fallback only).
- `CONTRIBUTING.md` — records `openapi_provider.py` as a file this fork owns, with rules for changing it; excludes it and `tests/test_integration.py` from the re-vendor loop, which would otherwise overwrite them with `curl -o`.
- `NOTICE` — the reasoning and measurements behind both changes.

## [0.2.2-2] — 2026-05-10

Re-snapshot of `patches/specs/open-webui.openapi.json` from the deployed OpenWebUI's `/openapi.json` after `0.2.2-1` shipped. The earlier snapshot lagged live OWUI by a few minutes and missed: 1 removed op (`GET /api/v1/retrieval/`), 4 operationId renames on `/openai/{path}` per-method, and body-schema drift on `/api/v1/evaluations/feedback` (POST + `{id}/POST`) and `/api/v1/users/default/permissions` (GET + POST). All four classes detected by the new drift tooling shipped in `dbd40d7`. Drift report after re-snapshot: clean, 459 shared ops with no body-schema deltas.

### Updated (TETRA-side)
- `patches/specs/open-webui.openapi.json` — re-captured from the deployed OpenWebUI's `/openapi.json` on 2026-05-10. Net diff vs `-1`: -1 op, 4 operationId renames, 4 schema bodies updated.

## [0.2.2-1] — 2026-05-10

TETRA-side OpenAPI spec patch on top of unchanged upstream pin `85d88af`. Upstream's bundled snapshot (committed 2026-04-07) lags the OpenWebUI version we deploy: the deployed OpenWebUI's `/openapi.json` reports 460 operations vs. 422 bundled, with body-schema additions to `/api/v1/auths/admin/config` (new required `ENABLE_AUTOMATIONS`, `ENABLE_CALENDAR`) that block configuration writes through the wrapper. Default policy in CONTRIBUTING.md is to wait for upstream re-snapshot, but upstream has not moved since the initial pin, so this release applies the documented fallback (b): snapshot the spec ourselves.

### Added (TETRA-side)
- `patches/specs/open-webui.openapi.json` — OpenAPI snapshot captured from the deployed OpenWebUI's `/openapi.json` on 2026-05-10. 957 KB, 2-space indent, sort_keys to match upstream formatting.
- `Dockerfile` — `COPY patches/specs/open-webui.openapi.json` overwrites the upstream-bundled spec at image build, after the byte-identical `COPY src/`. Source tree under `src/openwebui_mcp/specs/` remains byte-identical to the upstream pin.

### Tag scheme
This release introduces the `-N` suffix scheme contemplated in CONTRIBUTING.md for downstream-only patches that ship without bumping the upstream SHA pin. `pyproject.toml` `project.version` stays `0.2.2` (byte-identical to upstream); the git tag is `v0.2.2-1`. Image tags published: `:stable`, `:0.2.2-1`.

## [0.2.2] — 2026-05-09

Initial TETRA fork. Image tag matches upstream `pyproject` version verbatim — by design, since this fork does not patch wrapper source. Future releases require a new upstream SHA pin (see CONTRIBUTING.md).

### Vendored
- Imported `src/openwebui_mcp/`, `Dockerfile`, `pyproject.toml`, `uv.lock`, `LICENSE`, and `tests/` from `stephanschielke/open-webui-mcp-server@85d88af6e3dd34183a5a0eefb85d474f3e3c2b54` (HEAD of upstream `main` as of 2026-05-09; upstream `pyproject` version `0.2.2`).

### Added (TETRA-side)
- `NOTICE` — fork attribution + modification log.
- `README.md` — deployment instructions, drift-check usage, image tag policy.
- `CONTRIBUTING.md` — upstream-bump procedure, drift-check workflow.
- `SECURITY.md` — disclosure policy.
- `.github/workflows/ci.yml` — gitleaks scan + Docker build validation on PR + `:latest` publish on push to `main`.
- `.github/workflows/release-image.yml` — tag-driven `:stable` + `:<version>` publish on `v*.*.*`.
- `scripts/check-spec-drift.sh` — diff bundled OpenAPI snapshot against a live OpenWebUI's `/openapi.json`.
- `.gitignore`, `.dockerignore`.

No source-level changes to the wrapper. All of `src/openwebui_mcp/` is byte-identical to the imported commit.
