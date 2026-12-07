# Contributing to open-webui-mcp

This repo vendors [troylar/open-webui-mcp-server](https://github.com/troylar/open-webui-mcp-server) at a pinned SHA and adds container packaging, CI/release, and operational documentation. The server uses hand-written FastMCP tools over a plain httpx client — there is no bundled OpenAPI snapshot and no spec-drift tooling.

## Repository layout

```
src/openwebui_mcp/__init__.py   vendored verbatim from upstream @ pinned SHA
src/openwebui_mcp/main.py       vendored verbatim from upstream (FastMCP tools + AuthMiddleware + entry point)
src/openwebui_mcp/client.py     vendored verbatim from upstream (OpenWebUIClient)
Dockerfile                      container packaging (this repo)
pyproject.toml                  upstream project metadata + semantic-release config
uv.lock                         dependency lock (regenerate after pyproject changes)
LICENSE / NOTICE                upstream MIT license + fork attribution
scripts/ci/mcp-smoke.py         container smoke test (initialize + tools/list)
.github/workflows/              gitleaks + lint + Docker build/smoke + publish + release
```

Vendored files should stay byte-identical to upstream so a future re-vendor is a clean overwrite. Our release identifier is carried by the git tag, not by patching upstream version strings (`project.version` stays `0.0.0`; python-semantic-release derives the version from tags on `main`).

## When to bump the upstream pin

Bump when troylar/open-webui-mcp-server commits substantive changes to `src/openwebui_mcp/` — typically new API coverage (a domain the hand-written tools missed) or FastMCP compatibility fixes. Re-vendor is a clean file overwrite of `main.py` + `client.py` + `__init__.py`; audit the diff, update NOTICE, note it in CHANGELOG, commit and let semantic-release tag.

Because the tools are hand-written, there is no spec to re-snapshot and no drift check to run — the CI container smoke test is the release gate.

## Releasing

- `main` + `sha-<7>` tags publish on every push to `main` (CI `publish` job), gated by the container smoke test.
- `v*.*.*` tags publish `X.Y.Z`, `X.Y`, `X`, `latest`, `stable` via the release workflow.
- The release App pushes tags with `GITHUB_TOKEN`-exempt permissions, so tag pushes trigger the release build (no workflow-cycle suppression).

## Adding a tool

Add it upstream in troylar's repo and re-vendor, rather than patching the vendored file here — otherwise the next re-vendor drops it.

## License

MIT — same as upstream. See `LICENSE` and `NOTICE`.
