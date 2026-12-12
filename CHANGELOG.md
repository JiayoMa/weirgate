# 更新日志

本文件记录所有值得注意的变更，格式参考 Keep a Changelog，版本号遵循语义化版本。

## [0.1.0] - 2026-12-11

首个可用版本。定位为「网页额度 → 本地 OpenAI 接口」的编排层。

### 新增

- `weirgate setup`：拉取上游（独立进程，AGPL-3.0，不复制代码）、创建虚拟环境、安装依赖、生成 `.env`。
- `weirgate up`：拉起受控 Chrome（独立 profile + 代理）与网关，按需预开站点标签页，输出客户端接入地址。
- `weirgate down`：先 SIGTERM 整个进程组、超时再 SIGKILL，避免残留 worker。
- `weirgate status`：网关版本、浏览器连接、标签页池与每个通道的登录态。
- `weirgate doctor`：Python / git / 浏览器 / 代理 / 上游 / 依赖 / 网关 / 标签页共 8 类检查，带修复建议。
- `weirgate check`：逐站点真实提问，把结果归因为「未登录 / 选择器失效 / 被限流 / 标签页忙 / 超时 / 上游拒绝 / 网关未就绪 / 空回复」八类，并给出对应动作。
- `weirgate models --client`：生成 OpenAI SDK / curl / Cherry Studio / Claude Code 四种接入配置。
- `weirgate tabs list|open|close`：标签页生命周期管理。
- 进程管理：PID 文件 + 独立 session，支持幂等启动与优雅停止。

### 设计要点

- 零运行时依赖，仅用标准库；HTTP 客户端显式禁用环境代理，避免 `HTTP_PROXY` 劫持回环请求。
- 登录态判定结合「标签页 URL 指纹」与「失败文案」，避免把「没登录」误报成「选择器失效」。
- 上游降级不影响自身：任何上游路径变更都只会让对应子命令报错，不会让 CLI 崩溃。

### 已知限制

- 浏览器接管为串行通道，单请求通常 2–10 秒，不适合批量任务。
- 首次使用需在受控浏览器内手动登录各站点。
- 上游改版可能导致站点选择器失效，需等待上游更新。
