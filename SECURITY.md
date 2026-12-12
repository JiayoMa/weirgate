# 安全说明

## 威胁模型

Weirgate 是**单机个人工具**，不做多租户隔离，也不建议暴露到公网。它带来三个敏感面：

| 资产 | 位置 | 风险 |
|---|---|---|
| 站点登录态（Cookie / Session） | `~/.weirgate/work/chrome_profile/` | 泄露即等于账号被接管 |
| 浏览器调试端口 | `127.0.0.1:9222` | 可完全操控该浏览器、读取所有页面 |
| 网关端口 | `127.0.0.1:8199` | 可消耗你的网页额度、读取对话内容 |

## 默认安全姿态

- 网关与调试端口默认只绑 `127.0.0.1`，不监听外部网卡。
- 网关默认开启令牌鉴权：首次启动生成随机令牌存 `~/.weirgate/work/gateway.token`（0600），客户端 API Key 填该令牌；CORS 默认关闭（`WEIRGATE_CORS=1` 显式开启）。回环绑定挡不住浏览器跨域调用，令牌是主要防线。
- 非回环绑定默认拒绝；确需局域网共享须设 `WEIRGATE_ALLOW_REMOTE=1`。
- `~/.weirgate` 目录权限 0700，令牌/.env/state.json 为 0600。
- 上游锁定到已验证 commit，运行时克隆执行；传给上游的环境变量为白名单，不含你的其他密钥。
- 本仓库不含任何凭据；`.gitignore` 已排除 `chrome_profile/`、`.env`、`*.cookie`。

## 自查清单

1. `ss -ltnp | grep 8199` 与 `ss -ltnp | grep 9222` 应只显示 `127.0.0.1`。
2. 不要给 9222 做端口转发 / 内网穿透。
3. 需要局域网共享时：设 `WEIRGATE_ALLOW_REMOTE=1`，配置防火墙，并通过反向代理加 TLS；令牌不要外传。
4. 定期清理 `work/logs/`、`state.json`、`work/chrome_profile/Default/Cache`，避免对话内容长期驻留。
5. `chrome_profile` 目录按密码对待：不要打包、不要上传网盘、不要提交到仓库。

## 上游安全边界

Weirgate 只调用上游公开 HTTP 接口，不读取上游代码，也不修改其配置以外的内容。
上游自身的安全策略（认证、CORS、日志脱敏）由其维护者负责；升级上游前请阅读其
CHANGELOG 与安全说明。

## 报告问题

发现安全问题请通过仓库的 Security 选项卡私下报告（GitHub Security Advisories），
不要直接开公开 Issue。我们会在确认后 7 天内给出处置计划。
