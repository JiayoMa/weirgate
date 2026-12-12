# 故障排查

以下每一条都来自真实运行输出，`weirgate check` 会把它们归因到对应类别。

## 找不到输入框（textarea）

```
找不到输入框（textarea），可能是选择器失效了。
```

**九成是没登录。** 先看受控浏览器里那个标签页停在哪个地址：

- `/sign_in`、`accounts.google.com`、`passport.xxx` → 未登录，登录后停留在对话页即可。
- 已经在对话页还报错 → 站点改版，选择器失效，需要更新站点配置或升级上游。

Weirgate 会结合标签页 URL 自动区分这两种情况（`未登录` vs `选择器失效`）。

## 点击目标未找到: new-chat-button

Gemini 未登录时的典型表现：新建对话按钮属于登录后才渲染的组件。
登录后重新执行 `weirgate check gemini.google.com`。

## clipboard_paste_failed / input_mismatch

上游的「低熵输入」会把文本写入系统剪贴板再粘贴（反自动化检测），Linux 下由 `pyperclip`
调用 `xclip` 或 `xsel`。两者都没装时必然失败：

```bash
sudo apt install xclip      # 或 xsel
```

临时绕过（不推荐长期使用）：把该站点配置里的 `stealth` 关掉，改用直接输入；
部分站点关掉后仍会因页面结构报 `input_mismatch`，说明标签页不在对话页，需先登录。

`weirgate doctor` 会在 Linux 上提前检查这两个工具是否存在。

## HTTP 429 / Too Many Requests

匿名或高频访问触发的限流。表现与对策：

- 确认用的是自己的登录态，而不是匿名通道；
- 降低频率，`check` 的间隔不要小于 3 秒；
- 换出口 IP（代理节点）或换账号；
- 批量任务不要走本方案，请用官方 API。

## 请求排队超时

标签页都被占满。对策：加开标签页（`weirgate tabs open <domain>`）、降低并发、
或调大上游的 `acquire_timeout`。注意内存：单标签页约 300–600 MB。

## 网关连不上（Connection refused）

先 `weirgate status`；若网关未运行，`weirgate up`。
若服务在跑却连不上，检查本机 `HTTP_PROXY` 是否劫持了回环请求 —— Weirgate 内部已禁用，
但如果你的客户端（curl / SDK）仍在用环境代理，需要加 `no_proxy=127.0.0.1,localhost`。

## 浏览器调试端口未就绪

- 端口被日常 Chrome 占用：先用 `--user-data-dir` 方式另起，或关闭占用进程；
- 无图形环境（纯 SSH）：需要 X11 转发、Xvfb 或改用带桌面的会话；
- 日志见 `~/.weirgate/work/logs/browser.log`。

## 回复为空但页面有内容

站点网络流格式变化，解析器未命中。查看 `~/.weirgate/work/logs/gateway.log`，
或在控制面板里测试选择器；必要时升级上游版本。

## 登录态失效

Cookie 过期（通常数天到数十天）。重新在该标签页登录即可，无需重启。
若反复失效，可能是同账号多设备/IP 变动触发风控。
