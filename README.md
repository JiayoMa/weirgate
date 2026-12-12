# Weirgate

**Turn the AI web apps you are already logged into into one local, token-secured
OpenAI-compatible endpoint.**

Weirgate is an orchestration layer. It launches a controlled browser and a local
gateway, keeps them alive, checks their health, and — when something breaks —
tells you exactly which part broke and what to do about it. Any client that
understands `base_url` (OpenAI SDK, Claude Code, Cherry Studio, your own
scripts) can then reuse the web quota you already have, instead of paying for a
separate API plan.

> 中文说明：Weirgate 把已经登录的 AI 网页（Gemini、DeepSeek、Kimi 等）变成一条
> 本地 OpenAI 兼容接口。它的定位是编排层——拉得起、停得掉、查得清；
> 协议转换由上游引擎完成，Weirgate 负责安全默认值、体检、失败归因和客户端配置生成。

## Supported sites

Gemini, ChatGPT, Claude, DeepSeek, Kimi, Qwen （通义千问）, Doubao （豆包）,
Zhipu （智谱）, Grok, Google AI Studio, Xiaomi MiMo, and LMArena — as provided
by the upstream engine. Actual availability depends on each site's current
page structure; run `weirgate check --all` for a live verdict per site.

Gemini, DeepSeek, and Kimi tabs open by default. Pick others with
`weirgate up --sites <domain>,...`.

## Requirements

- Linux or macOS (Windows is not supported yet)
- Python ≥ 3.10
- A graphical session for the controlled browser (X11 forwarding or Xvfb works
  for headless machines)
- Accounts on the sites you want to use — you log in yourself, once, in the
  controlled browser window

## Quick start

```bash
git clone https://github.com/JiayoMa/weirgate.git
cd weirgate
pip install -e .        # or: pipx install .
weirgate setup          # fetch the upstream engine + install its deps (once)
weirgate up             # launch controlled browser + gateway
# log in to each site in the browser window that opens; stay on the chat page
weirgate doctor         # environment and login-state health check
weirgate check          # send a real prompt to each site, with attribution
```

Then point your client at the gateway:

```
Base URL : http://127.0.0.1:8199/v1
API Key  : the local token printed by `weirgate up`
           (stored in ~/.weirgate/work/gateway.token)
Model    : gemini / deepseek / kimi / ...   (see `weirgate models`)
```

OpenAI SDK:

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8199/v1", api_key="<local token>")
reply = client.chat.completions.create(
    model="gemini",
    messages=[{"role": "user", "content": "Hello"}],
)
print(reply.choices[0].message.content)
```

Claude Code (Anthropic-compatible `/v1/messages` endpoint):

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8199
export ANTHROPIC_AUTH_TOKEN=<local token>
export ANTHROPIC_MODEL=deepseek
```

To pin a request to one specific site tab:

```
http://127.0.0.1:8199/url/gemini.google.com/v1/chat/completions
```

Generate ready-to-paste configs for other clients with
`weirgate models --client openai|curl|cherry|claude`.

## Commands

| Command | What it does |
|---|---|
| `weirgate setup` | Clone the upstream engine, create its venv, install deps, write its `.env` |
| `weirgate up [--sites a,b]` | Launch the controlled browser and gateway, pre-open site tabs |
| `weirgate down [--all]` | Stop the gateway (`--all` also closes the browser) |
| `weirgate status` | Gateway version, browser connection, tab pool, per-channel login state |
| `weirgate doctor [--json]` | Eight environment checks, each with a concrete fix |
| `weirgate check [site...] [--all]` | Send a real prompt per site and attribute any failure |
| `weirgate models [--client ...]` | List channels or generate client configuration |
| `weirgate tabs list\|open\|close <domain>` | Manage site tabs |
| `weirgate logs [--lines 80]` | Show gateway logs |

## Failure attribution

Web-to-API bridges fail in ways that all look like the same bare `500`.
`weirgate check` classifies each failure into an actionable category:

| Class | Signal | What to do |
|---|---|---|
| Not logged in | Tab parked on `/sign_in` or `accounts.google.com` | Log in in that tab; stay on the chat page |
| Selector drift | Logged in, but "input box not found" | Update site selectors / upgrade the upstream engine |
| Rate limited | `429`, `Too Many Requests` | Slow down, switch IP or account |
| Tab busy | Request queued past timeout | Add tabs or lower concurrency |
| Gateway down | Connection refused | Run `weirgate up` |
| Empty reply | Page has content, parser returned nothing | Check parser and streaming settings |

> 中文说明：网页转接口最难排查的地方，是所有问题都长成同一个 500。
> `weirgate check` 把失败拆成「未登录 / 选择器失效 / 被限流 / 标签页忙 /
> 网关未就绪 / 空回复」等类别，并给出对应的处理动作。

## Configuration and secure defaults

Weirgate is a single-machine, single-user tool. Its defaults assume the
gateway must never be reachable by anyone but you:

- **Loopback only.** Gateway (`127.0.0.1:8199`) and browser debug port
  (`127.0.0.1:9222`) bind to localhost. Non-loopback binding is refused unless
  you explicitly set `WEIRGATE_ALLOW_REMOTE=1`.
- **Token auth on.** A random token is generated on first start and stored at
  `~/.weirgate/work/gateway.token` (mode `0600`); use it as the client API
  key. CORS is off unless you set `WEIRGATE_CORS=1`.
- **Tight file permissions.** `~/.weirgate` is `0700`; token, `.env`, and
  state files are `0600`. Treat the browser profile directory like a password:
  it holds your site sessions.
- **Pinned upstream.** The upstream engine is cloned at a verified commit, not
  floating `main`, and runs as a separate process. Only a whitelist of
  environment variables is passed to it, so your other secrets never leak into
  the child process.
- **No credentials in this repo.** `.gitignore` excludes browser profiles,
  `.env`, cookies, tokens, and state.

Useful environment variables: `WEIRGATE_HOME` (data directory, default
`~/.weirgate`), `WEIRGATE_PROXY` (proxy for the controlled browser),
`WEIRGATE_TOKEN` (supply your own gateway token), `WEIRGATE_CORS`,
`WEIRGATE_ALLOW_REMOTE`. See [docs/operations.md](docs/operations.md) and
[SECURITY.md](SECURITY.md) for the full picture.

## How it differs from similar projects

This space already has capable projects. Weirgate does not pretend to be
another conversion engine:

| Project | What it solves | Best for |
|---|---|---|
| [universal-web-api](https://github.com/lumingya/universal-web-api) | Protocol conversion and tab pooling — the upstream engine Weirgate runs | Studying or modifying the conversion layer itself |
| [WebAI2API](https://github.com/foxhui/WebAI2API) | Self-contained Camoufox browser driver, multi-window account isolation, text plus some image/video generation | Multi-account concurrency or image/video channels |
| [webchat-to-api-harness](https://github.com/ronisaguey-ux/webchat-to-api-harness) | Puppeteer drives one web chat and routes tool calls back to local execution; its README says it is not currently maintained | Letting a web model call local tools directly |
| **Weirgate** | Orchestrates an existing engine: secure defaults, health checks, failure attribution, client-config generation | Reusing logged-in web quota from local clients, with a clear answer when something breaks |

In short: pick the upstream for an engine, WebAI2API for multi-account or
multimedia, the harness for tool execution — and Weirgate for a safe
orchestration layer that starts cleanly, stops cleanly, and explains its
failures.

## Known limitations

- **Serial channel.** One request typically takes 2–10 seconds. Fine for
  interactive use; not built for bulk data jobs.
- **Graphical session required.** The controlled browser renders real pages;
  pure SSH setups need X11 forwarding or Xvfb.
- **Separate browser profile.** Chrome 136+ requires it, so you log in once
  per site inside the controlled browser; your daily browser session is not
  shared.
- **Upstream dependency.** Site selectors are maintained upstream; a site
  redesign can break a channel until the upstream adapts.

## Compliance and risk

Web endpoints are not official APIs. Using them this way may violate a site's
terms of service, and accounts can be rate-limited or banned. Personal,
low-frequency use only — do not expose the gateway as a public or commercial
service.

## License and acknowledgements

This repository is MIT-licensed; see [LICENSE](LICENSE).

Weirgate does not contain, copy, or modify upstream source code. At setup time
it clones [lumingya/universal-web-api](https://github.com/lumingya/universal-web-api)
(AGPL-3.0) into a local directory and runs it as a separate process,
communicating over localhost HTTP. If you offer that upstream program to others
over a network, AGPL-3.0 §13 obliges you to provide its corresponding source;
Weirgate does not discharge that obligation for you. See [NOTICE](NOTICE) for
the full boundary statement.

Thanks to the universal-web-api project for the conversion engine, to
[DrissionPage](https://github.com/g1879/DrissionPage) for browser driving, and
to everyone who has mapped this terrain before.

## Docs

- [Architecture and design decisions](docs/architecture.md)
- [Troubleshooting](docs/troubleshooting.md) — keyed to real error messages
- [Operations](docs/operations.md) — directories, environment, systemd
- [Contributing](CONTRIBUTING.md)
