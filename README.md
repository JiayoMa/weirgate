# Weirgate · 堰闸

> 引网页额度，入本地一路。
> （原名 Sluiceway · 引渠，发布前改名 Weirgate · 堰闸。）

把**已经登录的 AI 网页**（Gemini、DeepSeek、Kimi、通义千问、豆包、ChatGPT、Claude、Grok、智谱、AI Studio）
变成一条本地 OpenAI 兼容接口，让任何只认 `base_url` 的客户端复用你已有的网页版额度。

Weirgate 是这条链路的**编排层**：拉得起、停得掉、查得清。它不实现模型调用，也不修改上游源码（仅生成其 .env 配置）。

支持平台：Linux / macOS（Windows 尚未适配）。默认预开 Gemini / DeepSeek / Kimi 三个站点，其余用 `weirgate up --sites 域名,...` 指定。

```bash
git clone <本仓库地址> && cd weirgate
pip install -e .   # 或 pipx install .
weirgate setup      # 获取上游 + 安装依赖（一次性）
weirgate up         # 拉起受控浏览器 + 网关
# 在弹出的受控浏览器里登录 Gemini / DeepSeek / Kimi
weirgate doctor     # 体检
weirgate check      # 逐站点验证
```

成功后客户端只需改一个地址：

```
Base URL : http://127.0.0.1:8199/v1
API Key  : 本机令牌（weirgate up 时打印，存于 ~/.weirgate/work/gateway.token）
Model    : gemini / deepseek / kimi …   （见 weirgate models）
```

## 为什么需要它

你有 Gemini Pro 的网页额度，但本地 IDE、脚本、Agent 只认 `api.openai.com` 那套协议；
官方 API 又要另行计费。逐个站点复刻私有接口不现实 —— 每家的反爬签名、版本号、令牌都在变。

Weirgate 选择「复用真实浏览器会话」：登录态、人机校验、页面渲染全部交给浏览器，
把稳定性问题收敛成**选择器**这一个变量，再用一层 CLI 把启动、体检、归因做成可重复操作。

## 它是什么，不是什么

| 是 | 不是 |
|---|---|
| 本机编排层：进程、端口、日志、登录态体检 | 不是模型推理服务 |
| 失败归因器：把 500 拆成「未登录 / 选择器 / 限流 / 繁忙」 | 不是逆向签名工具 |
| 配置生成器：OpenAI SDK / curl / Cherry Studio / Claude Code | 不是公网网关，不做多租户 |

## 命令

| 命令 | 作用 |
|---|---|
| `weirgate setup` | 克隆上游、建虚拟环境、装依赖、写 `.env` |
| `weirgate up [--sites a,b]` | 拉起受控浏览器与网关，预开站点标签页 |
| `weirgate down [--all]` | 停止网关（`--all` 同时关闭浏览器） |
| `weirgate status` | 网关版本、浏览器连接、标签页池、每通道登录态 |
| `weirgate doctor [--json]` | 8 类环境检查 + 明确的修复动作 |
| `weirgate check [站点…] [--all]` | 真实提问，逐站点归因 |
| `weirgate models [--client openai\|curl\|cherry\|claude]` | 列出通道 / 生成接入配置 |
| `weirgate tabs list\|open\|close <域名>` | 标签页生命周期 |
| `weirgate logs [--lines 80]` | 查看网关日志 |

## 客户端接入

OpenAI SDK：

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8199/v1", api_key="<weirgate up 打印的本机令牌>")
print(client.chat.completions.create(
    model="gemini",
    messages=[{"role": "user", "content": "你好"}],
).choices[0].message.content)
```

稳定绑定到某个站点（多标签时避免自动分配选错）：

```
http://127.0.0.1:8199/url/gemini.google.com/v1/chat/completions
```

Claude Code（Anthropic 兼容端点 `/v1/messages`）：

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8199
export ANTHROPIC_AUTH_TOKEN=<本机令牌>
export ANTHROPIC_MODEL=deepseek
```

其余形式用 `weirgate models --client cherry` 之类的命令直接生成。

## 它如何帮你定位问题

网页转接口最劝退的地方是：所有问题都长成同一个 500。`weirgate check` 做显式归因：

| 归因 | 触发信号 | 建议动作 |
|---|---|---|
| 未登录 | 标签页停在 `/sign_in`、`accounts.google.com` | 在该标签页登录，停在对话页 |
| 选择器失效 | 已登录但仍「找不到输入框」 | 更新站点选择器 / 升级上游 |
| 被限流 | `429`、`Too Many Requests` | 降频、换 IP 或账号 |
| 标签页忙 | 请求排队超时 | 加标签页或降并发 |
| 网关未就绪 | connection refused | `weirgate up` |
| 空回复 | 页面有内容但解析为空 | 检查解析器与流式配置 |

## 支持站点

上游已适配：Gemini、ChatGPT、Claude、DeepSeek、Kimi、通义千问、豆包、智谱、Grok、
Google AI Studio、小米 MiMo、LMArena。实际可用性以 `weirgate check --all` 的实测结果为准 ——
站点改版后需要等上游适配。

## 与同类项目的区别

这个方向已有不少成熟项目，Weirgate 不假装自己是又一个转换引擎：

| 项目 | 它解决什么 | 更适合谁 |
|---|---|---|
| [universal-web-api](https://github.com/lumingya/universal-web-api) | 协议转换与标签页池，是 Weirgate 运行时调用的上游引擎 | 想直接研究或改造转换层的人 |
| [WebAI2API](https://github.com/foxhui/WebAI2API.git) | 自带 Camoufox 浏览器驱动，多窗口、账号隔离，覆盖文本与部分图片/视频生成 | 需要多账号并发或图片/视频通道的人 |
| [webchat-to-api-harness](https://github.com/ronisaguey-ux/webchat-to-api-harness) | Puppeteer 驱动单个网页对话，并把工具调用接回本地执行；其 README 标注暂未维护 | 想让网页模型直接调用本地工具的人 |
| **Weirgate** | 不做转换引擎，专注编排现成引擎：安全默认值、体检、失败归因、客户端配置生成 | 只想把已登录网页额度稳定接进本地客户端、且出问题时知道卡在哪的人 |

一句话：要引擎选上游，要多账号和多媒体选 WebAI2API，要工具执行看 harness；
要「拉得起、停得掉、查得清」的安全编排层，才是 Weirgate。

## 已知限制

- **串行通道**：单请求通常 2–10 秒，适合交互式使用，不适合批量跑数据。
- **需要图形会话**：受控浏览器要真实渲染页面；纯 SSH 环境需 X11 转发或 Xvfb。
- **登录态不共享**：受控浏览器使用独立 profile（Chrome 136+ 的硬性要求），首次需登录一次。
- **依赖上游**：站点选择器由上游维护，改版期间可能短暂不可用。

## 合规与风险

网页版接口不是官方授权 API。这类做法可能违反目标站点的服务条款，账号存在被限流或封禁的
可能。请仅用于个人自用、控制频率、勿对外提供服务或商业化。

许可证边界：本仓库为 MIT；上游 `lumingya/universal-web-api` 为 AGPL-3.0，以独立进程方式
在运行时获取与调用，代码不进入本仓库。详见 [NOTICE](NOTICE)。

## 排障与运维

- [故障排查](docs/troubleshooting.md)：每条都对应真实报错原文
- [架构与设计决策](docs/architecture.md)
- [运维笔记](docs/operations.md)：目录、环境变量、内存控制、systemd

## 致谢

- [lumingya/universal-web-api](https://github.com/lumingya/universal-web-api)：负责协议转换与标签页池
- [DrissionPage](https://github.com/g1879/DrissionPage)：浏览器驱动
- 以及所有把网页转接口这件事趟过一遍的开源作者

## License

MIT，见 [LICENSE](LICENSE)。
