# Contributing to open-webui-mcp

This is a vendored fork of `stephanschielke/open-webui-mcp-server`, maintained as a hard fork since 2026-10-07 (upstream has been dormant since 2026-04-07). `src/openwebui_mcp/` is byte-identical to the imported upstream commit **except** `openapi_provider.py`, which carries two fork changes: live OpenAPI spec loading, and route-derived tool names with one dropped operation (see NOTICE). Everything else under `src/openwebui_mcp/` must stay byte-identical. Because the spec is loaded from the running Open WebUI, the bundled/patched snapshot and the bump procedure below now only matter for the fallback. Our work in this repo is limited to: vendoring, packaging, CI/release, operational documentation, and the `openapi_provider.py` changes recorded in NOTICE.

## Repository layout

```
src/openwebui_mcp/           vendored verbatim from upstream @ pinned SHA
src/openwebui_mcp/specs/     bundled OpenAPI snapshot (~872 KB) — fallback only
Dockerfile                   vendored from upstream; may carry small TETRA-side patches (e.g., COPY of patches/specs/)
pyproject.toml               vendored verbatim from upstream (do NOT patch project.version)
uv.lock                      vendored verbatim from upstream
LICENSE                      vendored verbatim from upstream (MIT)
NOTICE                       fork attribution + modification log
patches/                     downstream-only assets layered over the byte-identical vendor tree at image build (see "Downstream-only spec patch" below)
.github/workflows/           release pipeline (gitleaks + lint + Docker build/publish + smoke test + manual drift monitor)
scripts/check-spec-drift.sh           drift-detection helper (path/method + delegation to body-schema check)
scripts/check-body-schema-drift.py    deep diff of requestBody / parameters / responses for shared ops
tests/                       upstream integration tests + fork naming tests (neither runs in CI)
```

Vendored files must stay byte-identical to upstream so a future re-vendor is a clean overwrite. Our release identifier is carried by the git tag (which matches upstream's version verbatim), not by patching upstream version strings.

## Changing `openapi_provider.py`

This is the one file we own. Two changes live there today, each recorded in NOTICE with its date and reason. Before adding a third, prefer configuration or a downstream overlay; the reason this file is forked at all is that upstream is dormant, so a fix we need cannot wait for a release.

Anything changed here needs a test that does not require a running Open WebUI. `tests/test_tool_names.py` is the model: a hand-written spec plus assertions on the invariants that actually broke in production. CI does not run pytest, so a naming or filtering regression reaches you at runtime unless the smoke test happens to catch it — `scripts/ci/mcp-smoke.py` only asserts that `tools/list` returns at least one tool.

Run both suites locally:

```bash
uv run pytest tests/test_tool_names.py                  # pure functions, no server
uv run pytest tests/test_integration.py -m integration  # needs MCP_SERVER_URL + a key
```

Tool names are also a **public interface**. Renaming them breaks every caller that names a tool (prompt templates, gateway allow-lists, tool filters), so a rename needs a CHANGELOG entry that says so explicitly, and should be measured against a live Open WebUI before you commit: count the tools, the longest name, the colliding groups, and confirm the prefixed length stays at or under 64 characters.

## When to bump the upstream pin

Bump in two situations:

1. **Upstream commits substantive changes** to `src/openwebui_mcp/` or to the bundled `specs/open-webui.openapi.json` — typically when the upstream maintainer re-snapshots the OpenWebUI OpenAPI spec for a new OWUI release.
2. **The OpenWebUI version your deployment runs is upgraded.** The bundled spec is the fallback, so it should match the running OWUI if you care about startup while Open WebUI is unreachable.

These often go together but not always. Run the drift check (below) to decide.

## Bump procedure

1. **Pre-flight drift check** against the OWUI version we are about to deploy:

   ```bash
   WEBUI_API_KEY=... ./scripts/check-spec-drift.sh https://owui.example.com
   ```

   Reports added / removed / changed operations between the bundled snapshot and the target OWUI's live `/openapi.json`.

2. **Identify the next upstream SHA** that matches the target OWUI:

   ```bash
   gh api repos/stephanschielke/open-webui-mcp-server/branches/main \
     --jq '{sha: .commit.sha, date: .commit.commit.committer.date}'
   ```

   Cross-check whether the upstream maintainer has refreshed `src/openwebui_mcp/specs/open-webui.openapi.json` for the target OWUI. If not, decide whether to (a) wait, (b) snapshot the spec ourselves into a downstream-only patch (small `Dockerfile` mod), or (c) accept the drift and tighten T07 smoke coverage. Default is (a).

3. **Re-vendor at the new SHA** (keep `pyproject.toml`, `uv.lock`, `Dockerfile`, `LICENSE` byte-identical to upstream):

   ```bash
   SHA=<new-sha>
   BASE=https://raw.githubusercontent.com/stephanschielke/open-webui-mcp-server/$SHA
   for f in src/openwebui_mcp/__init__.py src/openwebui_mcp/main.py \
            src/openwebui_mcp/auth.py \
            src/openwebui_mcp/specs/open-webui.openapi.json \
            Dockerfile pyproject.toml uv.lock LICENSE \
            tests/__init__.py ; do
     curl -fsSL "$BASE/$f" -o "$f"
   done
   ```

   `src/openwebui_mcp/openapi_provider.py` and `tests/test_integration.py` are **not** in that list: the first carries our changes, the second names tools upstream's version cannot know about. Re-apply our changes to `openapi_provider.py` by hand and re-audit it in the next step.

4. **Re-audit upstream source.** Read `src/openwebui_mcp/{main,auth,openapi_provider}.py` for any logic changes between SHAs, and re-apply the fork changes in `openapi_provider.py` on top. Inventory the operations that survive the `RouteMap` filter against the new spec — re-classify any added / removed / renamed operations, and re-check the tool-name measurements (count, longest name, collisions). Update `NOTICE` with the new SHA.

5. **Update CHANGELOG** with an entry naming the new SHA and the OWUI version it targets. We do **not** patch `pyproject.toml`'s `project.version` — that field is kept byte-identical to upstream. The git tag matches the upstream version verbatim.

6. **Commit and tag**:

   ```bash
   git commit -am "chore: re-pin upstream to <new-sha> for OWUI <x.y.z>"
   git tag v<upstream-version>      # e.g., v0.2.3
   git push --follow-tags
   ```

   The `Release Image` workflow publishes `:stable` + `:<tag-without-leading-v>` to ghcr.io (e.g., `:0.2.3`).

   *Edge case*: if a fork-side change (CI workflow, drift script, README) needs to ship without an upstream pin bump, force-retag (delete `v<version>` then re-tag) — accepted because it only re-publishes a deterministic build of the same vendored source. Note this in the CHANGELOG entry. If this becomes frequent, introduce a `-N` suffix scheme on the tag.

7. **Smoke** with the new image against a staging OpenWebUI, then bump both the `open-webui` and `open-webui-mcp` image pins in your deployment compose together.

## What we do **not** patch in this repo

- The auth middleware (`auth.py`).
- The OpenWebUI OpenAPI snapshot under `src/openwebui_mcp/specs/` — that file is byte-identical to upstream. When upstream's snapshot lags our deployed OWUI we don't edit it in place; instead we either wait for upstream or apply a downstream-only spec patch (next section).

If you're reaching for a change in `main.py` or `auth.py`, that probably belongs upstream. `openapi_provider.py` is the exception, and the section above is how to change it safely.

## Downstream-only spec patch (`-N` suffix releases)

Default policy when the bundled spec lags live OWUI is to wait for upstream to re-snapshot. When upstream has stalled long enough that waiting is no longer tenable, we apply a TETRA-side spec patch on top of the unchanged upstream pin:

1. Snapshot the live OWUI's `/openapi.json` into `patches/specs/open-webui.openapi.json` using 2-space indent and sorted keys to match upstream's formatting:

   ```bash
   curl -fsSL https://owui.example.com/openapi.json \
     | python3 -c 'import json,sys; d=json.load(sys.stdin); json.dump(d, open("patches/specs/open-webui.openapi.json","w"), indent=2, sort_keys=True)'
   ```

2. Confirm the Dockerfile has a `COPY patches/specs/open-webui.openapi.json ./src/openwebui_mcp/specs/open-webui.openapi.json` line after `COPY src/ ./src/`. The byte-identical vendor tree at `src/openwebui_mcp/specs/` is left alone — the patch lands only in the built image.

3. Tag with the `-N` suffix scheme: keep the upstream `project.version` and append `-1`, `-2`, ... per consecutive downstream-only release. Example: `v0.2.2-1`, `v0.2.2-2`. The release workflow's `v*.*.*` glob accepts these tags; the version-extraction step strips the leading `v` and feeds the remainder to the image tag (`:0.2.2-1`).

4. Document the patch in `CHANGELOG.md` under a `[<version>-<N>]` heading, naming the upstream SHA still in force, the OWUI source for the spec, and the operations / schema deltas the patch resolves.

5. Reset the suffix back to `-1` (or drop it) the next time the upstream SHA pin is bumped — the patch is then either folded into upstream's snapshot or carried forward as `-1` again on the new pin.

## Drift detection

Since 2026-10-07 (#73) the wrapper generates its tools from the running Open WebUI's `/openapi.json` at startup, and TETRA-OPEN-WEBUI restarts it whenever Watchtower updates Open WebUI (`com.centurylinklabs.watchtower.depends-on`). Drift between the bundled snapshot and live Open WebUI therefore only matters for the **fallback** path (Open WebUI unreachable at startup, logged as a `WARNING`).

What remains:

1. **`scripts/check-spec-drift.sh`** — local, on-demand. Compares the effective bundled spec (`patches/specs/` when present, else `src/openwebui_mcp/specs/`) with a live `/openapi.json`. Use it to decide whether to refresh the fallback snapshot.
2. **`spec-drift-monitor.yml`** — manual `workflow_dispatch` only (the daily schedule was removed: it failed 148/148 runs without reporting). Note that GitHub-hosted runners get a Cloudflare 403 on the public Open WebUI URL.
3. The `release-image.yml` pre-release drift gate was **removed**; the release is gated by the container smoke test instead.

Since 2026-12-04 the tool *names* no longer track operationIds, so an upstream rename of an operationId no longer renames a tool — a path or verb change does. That makes the name surface more stable across an OWUI upgrade and less able to signal a rename, so read the drift report's path/method column rather than relying on tool names changing.

## Releasing

- `:latest` publishes automatically on every push to `main` (CI `docker` job).
- `:stable` + `:<version>` publish on `v*.*.*` git tags (Release Image workflow), gated by the container smoke test.
- Space tag-driven releases ≥30 min apart to avoid GitHub Actions release-cadence rate limits.

## License

MIT — same as upstream. See `LICENSE` and `NOTICE`.
