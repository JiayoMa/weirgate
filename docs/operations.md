# 运维笔记

## 目录结构

```
~/.weirgate/
├── work/
│   ├── universal-web-api/     # 上游（git clone，AGPL-3.0，独立进程）
│   ├── venv/                  # 上游依赖的虚拟环境
│   ├── chrome_profile/        # 受控浏览器登录态（等同密码）
│   ├── logs/gateway.log       # 网关日志
│   ├── logs/browser.log       # 浏览器启动日志
│   ├── gateway.pid
│   └── browser.pid
```

迁移或备份时，只需带走 `chrome_profile`，其余可重建（需要重新 `setup`）。

## 常用环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `WEIRGATE_HOME` | `~/.weirgate` | 全部运行数据的根目录 |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8199` | 网关监听地址 |
| `BROWSER_PORT` | `9222` | 受控浏览器调试端口 |
| `WEIRGATE_PROXY` | 继承 `HTTPS_PROXY` | 浏览器与站点访问用的代理 |
| `BROWSER_PATH` | 自动探测 | Chrome/Chromium 可执行文件 |
| `WEIRGATE_UPSTREAM` | 上游 GitHub 地址 | 换镜像或私有 fork 时用 |
| `WEIRGATE_UPSTREAM_REF` | `main` | 固定到某个标签可避免上游改动带来的抖动 |

## 多站点扩容与内存控制

单标签页约 300–600 MB。8 GiB 内存的机器建议 3–4 个标签页，16 GiB 建议不超过 6 个。
扩容方式：

```bash
weirgate tabs open chat.qwen.ai
weirgate tabs open www.doubao.com
weirgate tabs list
```

不需要的通道随手关掉：`weirgate tabs close chat.qwen.ai`。

## 开机自启（systemd 用户级）

```ini
# ~/.config/systemd/user/weirgate.service
[Unit]
Description=Weirgate local web-to-API gateway
After=graphical-session.target network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=%h/.local/bin/weirgate up --no-browser
ExecStop=%h/.local/bin/weirgate down

[Install]
WantedBy=default.target
```

说明：`--no-browser` 用于已有桌面会话自行管理浏览器的场景；若希望由 Weirgate 拉起浏览器，
去掉该参数，并确保服务能看到 `DISPLAY` / `WAYLAND_DISPLAY`。

## 升级策略

- 升级本工具：`pip install -U weirgate`（或 `git pull`）。
- 升级上游：`weirgate down --all` → 删除 `work/universal-web-api` → `weirgate up`。
  上游会自动更新；若固定了 `WEIRGATE_UPSTREAM_REF`，请记得同步调整。
- 升级后先跑 `weirgate doctor` 与 `weirgate check`，再回到日常使用。
