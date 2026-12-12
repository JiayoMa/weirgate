# 贡献指南

## 先理解定位

Weirgate 是**编排层**，不是浏览器自动化的重新实现。它负责：

- 拉起受控浏览器与上游网关，管理它们的生命周期；
- 体检环境与登录态，把失败归因成人能看懂的四五类；
- 生成各客户端的接入配置。

因此有两类改动**不会**被合并：

1. 把上游代码复制/内联进本仓库（违反许可证边界，见 NOTICE）。
2. 以绕过验证码、破解风控、伪造签名为目标的改动。

## 开发环境

```bash
git clone https://github.com/<your-name>/weirgate.git
cd weirgate
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
python -m pytest
```

无需安装 Chrome 即可跑完单元测试：所有网关交互都有本地 mock。

## 硬性约束

- **零运行时依赖**：CLI 只用标准库。新增第三方依赖会被拒绝，除非有无法回避的理由。
- **兼容 Python 3.10**：不使用 3.11+ 独有语法（`match`、`tomllib`、`ExceptionGroup`）。
- **不动上游磁盘内容**：除 `.env` 外不写上游目录；不修改其源码。
- **默认只监听回环地址**：任何把默认值改成 `0.0.0.0` 的 PR 需要附带安全论证。

## 测试要求

- 新增或修改失败归因规则（`probe.classify`）必须同时补 `tests/test_probe.py` 用例，
  并写清触发该错误的**真实上游报错原文**。
- 新增子命令必须在 `tests/test_cli.py` 的解析用例里加一行。
- 本机可复现的 bug 优先补 mock 测试，而不是依赖真实站点。

## 提交规范

- 一个 PR 只做一件事；标题用祈使句，例如 `add tabs close subcommand`。
- 说明里写清：现象 → 原因 → 影响面 → 验证方式。
- 不要在提交里包含 `chrome_profile/`、`.env`、日志、Cookie 或任何真实账号信息。

## 发布流程（维护者）

1. 更新 `weirgate/__init__.py` 的 `__version__` 与 `CHANGELOG.md`。
2. `python -m pytest` 全绿。
3. 打标签：`git tag -a v0.x.0 -m "v0.x.0" && git push --tags`。
4. 在 GitHub Releases 写清「新增 / 变更 / 修复 / 兼容性说明」。
