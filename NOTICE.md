open-webui-mcp

This repo vendors the server from https://github.com/troylar/open-webui-mcp-server
(MIT License, Copyright (c) 2024 Troy Larson).

Prior history: from 2026-05-09 to 2026-12 this repo vendored
https://github.com/stephanschielke/open-webui-mcp-server (a fork of the
original troylar project), whose tools were generated from a bundled OpenAPI
spec. As of the "switch to troylar" release, the vendored source is the
hand-written troylar server at commit
1284274f89a7401c5e30c6182127fe68ae4fc193, and the spec-based machinery
(openapi_provider.py, bundled spec, drift scripts) has been removed.

Modifications by this fork are limited to packaging: Dockerfile, CI/release
workflows, README, CHANGELOG, and this NOTICE.