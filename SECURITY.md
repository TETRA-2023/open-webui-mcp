# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.3.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability:

1. **DO NOT** open a public GitHub issue.
2. Open a private security advisory on this repository ([Security → Report a vulnerability](https://github.com/TETRA-2023/open-webui-mcp/security/advisories/new)) with details and reproduction steps.

We aim to acknowledge within 48 hours and patch critical issues within 7 days. For vulnerabilities in the underlying wrapper logic (anything under `src/openwebui_mcp/`), please also report upstream to https://github.com/stephanschielke/open-webui-mcp-server.

## Security considerations

- **API keys**: Never commit `.env` files or `WEBUI_API_KEY` values. Inject them through your platform's secrets-management mechanism (Docker secrets, Kubernetes secrets, your orchestrator's env-injection, etc).
- **Tool surface**: the server advertises every OpenWebUI admin operation that survives the `RouteMap` filter — measured at 407 against the OpenWebUI deployed on 2026-12-04 (199 POST · 173 GET · 31 DELETE · 2 PUT · 2 PATCH) — including destructive ones, by design. Gate it with deployment-time controls (gateway team-scope + bearer middleware, an mTLS proxy, or equivalent). Do not run this image with `WEBUI_URL` pointing at a multi-tenant or production OWUI without those controls in place.
- **Unparameterised bulk deletes**: operations that take no parameters destroy everything the key can reach in a single call, which is a poor thing to hand a model. `DELETE /api/v1/chats/` is removed by default. The same class is still exposed and is worth dropping explicitly if your deployment does not need it:
  - `DELETE /api/v1/models/delete/all` (`models_delete_all_del`)
  - `DELETE /api/v1/files/all` (`files_all_del`)
  - `DELETE /api/v1/chats/share/all` (`chats_share_all_del`)
  - `DELETE /api/v1/memories/delete/user` (`memories_delete_user_del`)
  - `DELETE /api/v1/auths/api_key` (`auths_api_key_del`)

  Set `OPENWEBUI_DROP_OPERATIONS` to a comma-separated list of `"METHOD /path"` entries to remove them; see README.
- **Transport**: when deploying with `MCP_TRANSPORT=http`, place the server behind an authenticating gateway (bearer / mTLS / equivalent). Do not expose port 7999 directly to untrusted networks.
- **Bearer rotation**: rotate `WEBUI_API_KEY` on a regular cadence (annual rotation is a reasonable default). Record rotations in your secrets-management audit trail. Note that the wrapper validates the key only at startup: after it expires, the container stays healthy and failures surface inside tool results.
- **Spec drift**: tools are generated from the running OpenWebUI's `/openapi.json` at startup, so the advertised surface tracks the deployed version. The bundled snapshot is the fallback only; if OpenWebUI is unreachable at startup the server logs a `WARNING` and may advertise schemas that no longer match live endpoints. Run `scripts/check-spec-drift.sh` before an OWUI bump if you rely on that path (see CONTRIBUTING.md).
