# Changelog

All notable changes to Weirgate are recorded here. The format follows
Keep a Changelog; versions follow semantic versioning.

> 中文说明：本文件记录 Weirgate 的版本变更。

## [0.1.0] - 2026-12-12

First public release. Weirgate is an orchestration layer that turns
already-logged-in AI web apps into one local, token-secured
OpenAI-compatible endpoint.

### Added

- `weirgate setup` — fetch the upstream engine (separate process, AGPL-3.0,
  pinned to a verified commit), create its virtual environment, install
  dependencies, and generate its `.env`.
- `weirgate up` — launch the controlled browser (isolated profile) and the
  gateway, pre-open site tabs, and print client connection details.
- `weirgate down` — stop the gateway gracefully (SIGTERM to the process
  group, SIGKILL only after a timeout); `--all` also closes the browser.
- `weirgate status` — gateway version, browser connection, tab pool, and
  per-channel login state.
- `weirgate doctor` — eight environment checks (Python, git, browser, proxy,
  upstream, dependencies, gateway, tabs), each with a concrete fix.
- `weirgate check` — send a real prompt per site and attribute failures to
  actionable classes: not logged in, selector drift, rate limited, tab busy,
  timeout, upstream refusal, gateway down, empty reply.
- `weirgate models --client` — generate client configuration for the OpenAI
  SDK, curl, Cherry Studio, and Claude Code.
- `weirgate tabs list|open|close` — site tab lifecycle management.
- `weirgate logs` — gateway log tailing.

### Security defaults

- Random local token auth, stored `0600`; loopback-only binding with
  non-loopback refused by default; CORS off by default.
- Data directory `0700`; token, `.env`, and state files `0600`.
- Upstream pinned to a verified commit; environment passed to the upstream
  process is whitelisted.

### Design notes

- Zero runtime dependencies — the CLI uses only the Python standard library.
- HTTP clients explicitly ignore environment proxies so `HTTP_PROXY` cannot
  hijack loopback requests.
- Login-state detection combines tab URL fingerprints with failure text, so
  "not logged in" is not misreported as "selector drift".

### Known limitations

- Serial browser channel: 2–10 seconds per request; not for bulk jobs.
- First use requires logging in to each site inside the controlled browser.
- Site redesigns can break channels until the upstream engine adapts.
