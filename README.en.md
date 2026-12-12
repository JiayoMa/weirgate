# Weirgate

> Channel your web-subscription AI into a single local OpenAI-compatible endpoint.
> (Formerly Sluiceway; renamed to Weirgate before first release.)

Weirgate turns **already-logged-in AI web apps** (Gemini, DeepSeek, Kimi, Qwen, Doubao,
ChatGPT, Claude, Grok, Zhipu, AI Studio) into one local OpenAI-style API, so any client that
only understands `base_url` can reuse the quota you already pay for.

It is the **orchestration layer**: it starts things, stops things, and tells you precisely why
something broke. It does not implement model calls and never modifies upstream source code (it only generates its .env).

Platforms: Linux / macOS (Windows not yet supported).

## Quick start

```bash
git clone <repo-url> && cd weirgate
pip install -e .   # or: pipx install .
weirgate setup     # fetch upstream + install its dependencies (once)
weirgate up        # launch controlled browser + gateway
# log in to each site in the controlled Chrome window, stay on the chat page
weirgate doctor    # environment + login-state health
weirgate check     # per-site real request, with failure attribution
```

Then point your client at:

```
Base URL : http://127.0.0.1:8199/v1
API Key  : local token (printed by `weirgate up`, stored in ~/.weirgate/work/gateway.token)
Model    : gemini / deepseek / kimi ...   (see `weirgate models`)
```

## Why

Browser takeover beats re-implementing each site's private HTTP API: logins, bot challenges and
rendering are handled by a real browser, leaving only DOM selectors as the fragile surface.
The cost is a serial channel (~2–10 s per request) and a one-time login per site.

## Failure attribution

Every observable failure is mapped to an actionable class rather than a bare 500:

| Class | Signal | Action |
|---|---|---|
| not logged in | tab parked on `/sign_in`, `accounts.google.com` | log in, stay on chat page |
| selector drift | logged in but "input box not found" | update site selectors / upgrade upstream |
| rate limited | `429`, `Too Many Requests` | slow down, rotate IP or account |
| tab busy | queue timeout | add tabs or lower concurrency |
| gateway down | connection refused | `weirgate up` |
| empty reply | page has content, parser empty | check parser / streaming config |

## How it differs from similar projects

This space already has capable projects; Weirgate does not pretend to be another
conversion engine:

| Project | What it solves | Best for |
|---|---|---|
| [universal-web-api](https://github.com/lumingya/universal-web-api) | Protocol conversion and tab pooling; the upstream engine Weirgate runs | People who want to study or modify the conversion layer itself |
| [WebAI2API](https://github.com/foxhui/WebAI2API.git) | Self-contained Camoufox browser driver, multi-window account isolation, text plus some image/video generation | Multi-account concurrency or image/video channels |
| [webchat-to-api-harness](https://github.com/ronisaguey-ux/webchat-to-api-harness) | Puppeteer drives one web chat and routes tool calls back to local execution; its README says it is not currently maintained | Letting a web model call local tools directly |
| **Weirgate** | Orchestrates an existing engine: secure defaults, health checks, failure attribution, client-config generation | Reusing logged-in web quota from local clients, with a clear answer when something breaks |

In short: pick the upstream for an engine, WebAI2API for multi-account/multimedia,
the harness for tool execution, and Weirgate for a safe orchestration layer that
starts cleanly, stops cleanly, and explains its failures.

## Limits

Serial channel, needs a graphical session, separate browser profile (so a one-time login), and
site selector maintenance is delegated to upstream.

## Compliance

Web endpoints are not official APIs. Usage may violate the target site's terms and can put your
account at risk — personal, low-frequency use only. This repository is MIT; the upstream it runs
(`lumingya/universal-web-api`) is AGPL-3.0 and is fetched at runtime as a separate process, never
vendored. See [NOTICE](NOTICE).

Docs: [architecture](docs/architecture.md) · [troubleshooting](docs/troubleshooting.md) · [operations](docs/operations.md)
