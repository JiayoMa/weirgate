"""命令行入口。"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import __product__, __tagline__, __version__
from . import browser, clients, process, probe, state, upstream
from .config import DEFAULT_SITES, Settings
from .gateway import Gateway, model_for_domain
from .net import HttpError

_COLOR = sys.stdout.isatty()


def _style(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def bold(text: str) -> str:
    return _style(text, "1")


def dim(text: str) -> str:
    return _style(text, "2")


def green(text: str) -> str:
    return _style(text, "32")


def yellow(text: str) -> str:
    return _style(text, "33")


def red(text: str) -> str:
    return _style(text, "31")


def title(text: str) -> None:
    print(f"\n{bold(text)}")


def display_width(text: str) -> int:
    """中文按两格算，否则列会歪。"""
    import unicodedata

    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def pad(text: str, width: int) -> str:
    return text + " " * max(1, width - display_width(text))


def item(level: str, name: str, detail: str = "") -> None:
    mark = {"ok": green("[ OK ]"), "warn": yellow("[WARN]"), "fail": red("[FAIL]"), "info": dim("[INFO]")}[level]
    print(f"{mark} {pad(name, 26)} {detail}")


def channel_state(settings: Settings, domain: str, pages: dict) -> tuple[str, str]:
    """通道现状：登录墙 > 上次探测结果 > 未验证。绝不把“没验证过”说成“就绪”。"""
    hint = probe.hint_for(domain, pages)
    if hint:
        return "warn", f"未登录（{hint}）"
    entry = state.get(settings, domain)
    if entry:
        label = probe.LABELS.get(str(entry.get("kind")), str(entry.get("kind")))
        age = state.age_text(entry)
        fresh = state.is_fresh(entry)
        level = "ok" if entry.get("kind") == probe.OK and fresh else "warn"
        suffix = "" if fresh else "，已过期，建议重新 check"
        return level, f"上次：{label}（{age}{suffix}）"
    return "info", "未验证 · 运行 weirgate check"


# --------------------------------------------------------------------------
# 命令实现
# --------------------------------------------------------------------------
def cmd_setup(args: argparse.Namespace, settings: Settings) -> int:
    print(f"{bold(__product__)} {__version__} · {__tagline__}")
    print(f"工作目录：{settings.work_dir}")
    title("1/3 获取上游")
    ok, message = upstream.clone(settings, ref=args.ref)
    item("ok" if ok else "fail", "上游代码", message)
    if not ok:
        return 1
    if args.skip_install:
        item("info", "依赖", "已跳过（--skip-install）")
        title("3/3 生成配置")
        item("ok", "上游 .env", str(upstream.write_env_file(settings)))
        return 0
    title("2/3 安装依赖")
    ok, message = upstream.install(settings)
    item("ok" if ok else "fail", "Python 依赖", message)
    if not ok:
        return 1
    title("3/3 生成配置")
    path = upstream.write_env_file(settings)
    item("ok", "上游 .env", str(path))
    print(f"\n下一步：{bold('weirgate up')}（会拉起受控浏览器与网关）")
    return 0


def cmd_up(args: argparse.Namespace, settings: Settings) -> int:
    if not settings.is_loopback and not settings.allow_remote:
        item("fail", "绑定地址",
             f"APP_HOST={settings.gateway_host} 不是回环地址，网关将暴露到网络。"
             "确需局域网共享请设 WEIRGATE_ALLOW_REMOTE=1（令牌鉴权仍开启）。")
        return 1
    settings.ensure_dirs()
    print(f"{bold(__product__)} {__version__} · 启动")

    if not upstream.is_cloned(settings):
        title("安装上游")
        ok, message = upstream.clone(settings, ref=args.ref)
        item("ok" if ok else "fail", "上游代码", message)
        if not ok:
            return 1
    if not upstream.venv_ready(settings):
        title("安装依赖")
        ok, message = upstream.install(settings)
        item("ok" if ok else "fail", "Python 依赖", message)
        if not ok:
            return 1

    if args.no_browser:
        item("info", "受控浏览器", "已跳过（--no-browser），将复用已有实例")
    else:
        title("受控浏览器")
        started, message = browser.launch(settings)
        item("ok" if (started or browser.cdp_info(settings.browser_port)) else "fail", "受控浏览器", message)
        if not browser.cdp_info(settings.browser_port):
            return 1

    title("本地网关")
    pid, message = upstream.start_gateway(settings)
    item("ok" if pid else "fail", "网关进程", message)
    ready = process.wait_port(settings.gateway_host, settings.gateway_port, timeout=60.0)
    if not ready:
        item("fail", "健康检查", f"端口 {settings.gateway_port} 未就绪，见 {settings.gateway_log}")
        return 1
    gateway = Gateway(settings)
    for _ in range(10):
        try:
            health = gateway.health()
            break
        except HttpError:
            time.sleep(1.0)
    else:
        item("fail", "健康检查", "网关未响应 /health")
        return 1
    item("ok", "服务版本", f"{health.get('version', '?')}（{settings.base_url}）")

    # 准备站点标签页
    domains = _parse_sites(args.sites, settings)
    if domains:
        title("站点标签页")
        open_domains = _open_domains(gateway)
        for domain in domains:
            if domain in open_domains:
                item("ok", domain, "标签页已存在")
                continue
            try:
                gateway.open_tab(domain)
                item("ok", domain, "已打开标签页")
            except HttpError as exc:
                item("fail", domain, exc.message[:80])

    print()
    print(f"客户端 Base URL：{bold(settings.openai_base_url)}")
    print(f"API Key（本机令牌）：{settings.auth_token()}")
    print(f"控制面板：      {settings.base_url}/")
    pages = browser.pages_by_domain(settings.browser_port)
    pending = [d for d in domains if probe.hint_for(d, pages)]
    if pending:
        print()
        print(yellow("需要在受控浏览器里完成登录："))
        for domain in pending:
            print(f"  - {pad(domain, 24)} {probe.hint_for(domain, pages)}")
        print(f"登录后执行：{bold('weirgate check')}")
    unverified = [d for d in domains if d not in pending and not state.ever_ok(settings, d)]
    if unverified:
        print()
        print(dim("尚未验证通过：" + "、".join(unverified)))
        print(dim("首次使用请在受控浏览器登录各站点并停留在对话页，然后运行 ") + bold("weirgate check"))
    return 0


def cmd_down(args: argparse.Namespace, settings: Settings) -> int:
    print(f"{bold(__product__)} · 停止")
    stopped = upstream.stop_gateway(settings)
    item("ok" if stopped else "info", "网关进程", "已停止" if stopped else "未在运行")
    if args.all:
        stopped_browser = browser.stop(settings)
        item("ok" if stopped_browser else "info", "受控浏览器", "已停止" if stopped_browser else "未由本工具启动")
    else:
        item("info", "受控浏览器", "保留运行（--all 可一并关闭）")
    return 0


def cmd_status(args: argparse.Namespace, settings: Settings) -> int:
    gateway = Gateway(settings)
    print(f"{bold(__product__)} {__version__} · 状态")
    try:
        health = gateway.health()
    except HttpError as exc:
        item("fail", "网关", f"{settings.base_url} 不可用：{exc.message[:60]}")
        print(f"\n启动：{bold('weirgate up')}")
        return 1
    item("ok", "网关", f"v{health.get('version', '?')} · {settings.base_url}")

    browser_state = (health.get("browser") or {}) if isinstance(health, dict) else {}
    if browser_state.get("connected"):
        item("ok", "受控浏览器", f"端口 {settings.browser_port} 已连接")
    else:
        item("warn", "受控浏览器", str(browser_state.get("error") or "未连接"))

    try:
        pool = gateway.pool()
        item("ok", "标签页池", f"共 {pool.get('total', 0)} 个，空闲 {pool.get('idle', 0)} 个")
    except HttpError:
        pool = {}

    pages = browser.pages_by_domain(settings.browser_port)
    tabs = pool.get("tabs") or []
    if tabs:
        title("通道")
        for tab in tabs:
            domain = tab.get("current_domain") or "-"
            level, text = channel_state(settings, domain, pages)
            item(level, domain, f"{tab.get('status', '?')} · {text}")
    elif pages:
        title("通道（来自浏览器标签页）")
        for domain in pages:
            level, text = channel_state(settings, domain, pages)
            item(level, domain, text)

    print(f"\n客户端 Base URL：{bold(settings.openai_base_url)}")
    return 0


def cmd_doctor(args: argparse.Namespace, settings: Settings) -> int:
    checks: list[dict] = []

    def record(level: str, name: str, detail: str, fix: str = "") -> None:
        checks.append({"level": level, "name": name, "detail": detail, "fix": fix})
        item(level, name, detail)

    print(f"{bold(__product__)} {__version__} · 体检")
    title("环境")

    record("ok" if sys.version_info >= (3, 10) else "fail", "Python", sys.version.split()[0], "需要 3.10+")
    record("ok" if __import__("shutil").which("git") else "fail", "git", "已安装" if __import__("shutil").which("git") else "未找到")

    chrome = browser.find_chrome(settings.chrome_path)
    record("ok" if chrome else "fail", "浏览器", chrome or "未找到 Chromium 内核浏览器", "安装 Chrome 或设置 BROWSER_PATH")

    if settings.proxy:
        host, port = _split_hostport(settings.proxy)
        reachable = process.port_open(host, port) if port else False
        record("ok" if reachable else "warn", "代理", f"{_redact_proxy(settings.proxy)}（{'可连接' if reachable else '端口不通'}）",
               "检查代理软件是否运行")
    else:
        record("warn", "代理", "未配置", "境内访问 Gemini 需要代理：WEIRGATE_PROXY=http://127.0.0.1:7897")

    if sys.platform.startswith("linux"):
        clipboard_tools = [name for name in ("xclip", "xsel") if __import__("shutil").which(name)]
        record(
            "ok" if clipboard_tools else "warn",
            "剪贴板工具",
            "、".join(clipboard_tools) + " 可用" if clipboard_tools else "缺少 xclip / xsel",
            "sudo apt install xclip（部分站点依赖剪贴板粘贴输入）",
        )

    record("ok" if upstream.is_cloned(settings) else "warn", "上游代码", str(settings.upstream_dir), "执行 weirgate setup")
    record("ok" if upstream.venv_ready(settings) else "warn", "Python 依赖", "已就绪" if upstream.venv_ready(settings) else "缺失",
           "执行 weirgate setup")

    title("运行时")
    gateway = Gateway(settings)
    health: dict = {}
    try:
        health = gateway.health()
        record("ok", "网关", f"v{health.get('version', '?')}")
    except HttpError as exc:
        record("fail", "网关", exc.message[:70], "执行 weirgate up")

    cdp = browser.cdp_info(settings.browser_port)
    record("ok" if cdp else "fail", "受控浏览器", (cdp or {}).get("Browser", "调试端口未就绪"),
           "执行 weirgate up")

    if health:
        browser_state = health.get("browser") or {}
        record("ok" if browser_state.get("connected") else "warn", "浏览器连接",
               "已连接" if browser_state.get("connected") else str(browser_state.get("error") or "未连接"),
               "执行 weirgate up")

    pages = browser.pages_by_domain(settings.browser_port)
    if pages:
        title("登录态")
        for domain in pages:
            level, text = channel_state(settings, domain, pages)
            record(level, domain, text, "在该标签页完成登录，并运行 weirgate check")
    else:
        record("warn", "标签页", "没有可用的站点标签页", "执行 weirgate up --sites gemini.google.com")

    failed = [c for c in checks if c["level"] == "fail"]
    warned = [c for c in checks if c["level"] == "warn"]
    print()
    print(f"结论：{green(str(len(checks) - len(failed) - len(warned)) + ' 项正常')}，"
          f"{yellow(str(len(warned)) + ' 项警告')}，{red(str(len(failed)) + ' 项失败')}")
    fixes = [c["fix"] for c in checks if c["level"] in ("fail", "warn") and c["fix"]]
    if fixes:
        print(bold("建议动作："))
        for fix in dict.fromkeys(fixes):
            print(f"  - {fix}")
    if args.json:
        print(json.dumps(checks, ensure_ascii=False, indent=2))
    return 1 if failed else 0


def cmd_check(args: argparse.Namespace, settings: Settings) -> int:
    gateway = Gateway(settings)
    try:
        gateway.health()
    except HttpError as exc:
        item("fail", "网关", exc.message[:70])
        print(f"\n先启动：{bold('weirgate up')}")
        return 1

    models = []
    try:
        models = gateway.models()
    except HttpError:
        pass

    pages = browser.pages_by_domain(settings.browser_port)
    open_domains = _open_domains(gateway) | set(pages)
    domains = _resolve_domains(args.domains, args.all, gateway, open_domains)

    if not domains:
        item("warn", "站点", "没有可检测的站点，先执行 weirgate up --sites a,b")
        return 1

    print(f"{bold(__product__)} · 逐站点自检（提示词：{args.prompt}）\n")
    results: list[probe.ProbeResult] = []
    for domain in domains:
        if domain not in open_domains:
            if not args.open_missing:
                item("info", domain, "未打开标签页（--open-missing 可自动打开）")
                continue
            try:
                gateway.open_tab(domain)
                time.sleep(2.0)
                open_domains.add(domain)
            except HttpError as exc:
                item("fail", domain, f"打开标签页失败：{exc.message[:60]}")
                continue
        hint = probe.hint_for(domain, pages)
        result = probe.probe(gateway, domain, prompt=args.prompt, timeout=args.timeout,
                             url_hint=hint, models=models, ever_ok=state.ever_ok(settings, domain))
        state.save(settings, domain, result.kind, result.detail)
        results.append(result)
        level = "ok" if result.ok else "fail"
        detail = f"{result.seconds:.1f}s · {result.detail or '—'}"
        item(level, f"{domain} [{result.label}]", detail)

    if not results:
        print("\n没有实际执行任何探测。")
        return 1

    passed = sum(1 for r in results if r.ok)
    print()
    print(f"通过 {green(str(passed))}/{len(results)}")
    failures = [r for r in results if not r.ok]
    if failures:
        print(bold("\n失败归因与建议："))
        for result in failures:
            print(f"  - {result.domain}：{result.label} → {result.advice}")
    return 0 if passed == len(results) else 1


def cmd_models(args: argparse.Namespace, settings: Settings) -> int:
    gateway = Gateway(settings)
    try:
        models = gateway.models()
    except HttpError as exc:
        item("fail", "网关", exc.message[:70])
        return 1
    channels = [m for m in models if m.get("id")]
    print(f"{bold(__product__)} · 可用通道（{len(channels)}）\n")
    for entry in channels:
        print(f"  {str(entry.get('id', '')):<28} {dim(str(entry.get('owned_by', '')))}")

    if not args.client:
        print(f"\n生成接入配置：{bold('weirgate models --client openai')}（openai/curl/cherry/claude）")
        return 0

    domain = args.domain or DEFAULT_SITES[0]
    channel = model_for_domain(models, domain) or domain
    print()
    print(clients.render(args.client, settings.openai_base_url, channel, domain, settings.auth_token()))
    return 0


def cmd_tabs(args: argparse.Namespace, settings: Settings) -> int:
    gateway = Gateway(settings)
    if args.action == "list":
        try:
            pool = gateway.pool()
        except HttpError as exc:
            item("fail", "网关", exc.message[:70])
            return 1
        tabs = pool.get("tabs") or []
        if not tabs:
            item("info", "标签页", "池中暂无可管理标签页")
            return 0
        for tab in tabs:
            print(f"  {tab.get('persistent_index', '?'):>2}  {tab.get('current_domain', '-'):<24} {tab.get('status', '')}")
        return 0

    if args.action == "open":
        if not args.domain:
            item("fail", "参数", "需要指定域名，例如 weirgate tabs open chat.qwen.ai")
            return 1
        try:
            result = gateway.open_tab(args.domain)
        except HttpError as exc:
            item("fail", args.domain, exc.message[:80])
            return 1
        item("ok", args.domain, result.get("message", "已打开标签页"))
        return 0

    if args.action == "close":
        if not args.domain:
            item("fail", "参数", "需要指定域名")
            return 1
        target = browser.find_target(settings.browser_port, args.domain)
        if target is None:
            item("info", args.domain, "没有找到对应标签页")
            return 0
        ok = browser.close_target(settings.browser_port, target.id)
        item("ok" if ok else "fail", args.domain, "已关闭" if ok else "关闭失败")
        return 0 if ok else 1

    return 1


def cmd_logs(args: argparse.Namespace, settings: Settings) -> int:
    if not settings.gateway_log.exists():
        item("info", "日志", f"暂无日志：{settings.gateway_log}")
        return 0
    lines = settings.gateway_log.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[-max(1, args.lines):]:
        print(line)
    return 0


# --------------------------------------------------------------------------
# 辅助
# --------------------------------------------------------------------------
def _redact_proxy(proxy: str) -> str:
    if "@" in proxy:
        scheme, _, rest = proxy.partition("://")
        creds, _, host = rest.rpartition("@")
        user = creds.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}" if scheme else f"{user}:***@{host}"
    return proxy


def _split_hostport(proxy: str) -> tuple[str, int]:
    raw = proxy.split("://", 1)[-1].split("/")[0]
    if "@" in raw:
        raw = raw.split("@", 1)[1]
    if ":" in raw:
        host, port = raw.rsplit(":", 1)
        try:
            return host, int(port)
        except ValueError:
            return host, 0
    return raw, 0


def _open_domains(gateway: Gateway) -> set[str]:
    try:
        pool = gateway.pool()
    except HttpError:
        return set()
    return {str(t.get("current_domain")) for t in (pool.get("tabs") or []) if t.get("current_domain")}


def _parse_sites(raw: str | None, settings: Settings) -> list[str]:
    if raw is None:
        return list(DEFAULT_SITES)
    raw = raw.strip()
    if raw in ("", "none"):
        return []
    return [chunk.strip() for chunk in raw.split(",") if chunk.strip()]


def _resolve_domains(raw: list[str], all_flag: bool, gateway: Gateway, open_domains: set[str]) -> list[str]:
    if raw:
        return list(dict.fromkeys(raw))
    if all_flag:
        try:
            sites = gateway.sites()
        except HttpError:
            sites = []
        candidates = sites or sorted(open_domains)
        return list(dict.fromkeys(candidates))
    return list(dict.fromkeys(list(DEFAULT_SITES) + sorted(open_domains)))


# --------------------------------------------------------------------------
# 参数
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weirgate",
        description=f"{__product__} — {__tagline__}：把已登录的 AI 网页引渡成本地 OpenAI 接口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "常用流程：\n"
            "  weirgate setup            获取上游并安装依赖（一次性）\n"
            "  weirgate up               启动受控浏览器 + 网关 + 站点标签页\n"
            "  weirgate doctor           体检环境与登录态\n"
            "  weirgate check            逐站点验证是否真的能用\n"
            "  weirgate models --client openai   生成接入配置\n"
        ),
    )
    parser.add_argument("--version", action="version", version=f"{__product__} {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_setup = sub.add_parser("setup", help="获取上游并安装依赖")
    p_setup.add_argument("--ref", default=None, help="上游分支或标签")
    p_setup.add_argument("--skip-install", action="store_true", help="只拉代码不装依赖")
    p_setup.set_defaults(func=cmd_setup)

    p_up = sub.add_parser("up", help="启动受控浏览器与网关")
    p_up.add_argument("--sites", default=None, help="逗号分隔的站点域名，none 表示不预开标签页")
    p_up.add_argument("--ref", default=None, help="上游分支或标签")
    p_up.add_argument("--no-browser", action="store_true", help="不拉起浏览器，复用已有实例")
    p_up.set_defaults(func=cmd_up)

    p_down = sub.add_parser("down", help="停止网关")
    p_down.add_argument("--all", action="store_true", help="同时关闭受控浏览器")
    p_down.set_defaults(func=cmd_down)

    p_status = sub.add_parser("status", help="查看运行状态")
    p_status.set_defaults(func=cmd_status)

    p_doctor = sub.add_parser("doctor", help="环境与登录态体检")
    p_doctor.add_argument("--json", action="store_true", help="附加 JSON 输出")
    p_doctor.set_defaults(func=cmd_doctor)

    p_check = sub.add_parser("check", help="逐站点验证可用性")
    p_check.add_argument("domains", nargs="*", help="指定站点域名，留空则用默认清单")
    p_check.add_argument("--all", action="store_true", help="检测全部已配置站点")
    p_check.add_argument("--open-missing", action="store_true", help="为缺失的站点自动开标签页")
    p_check.add_argument("--prompt", default="只回复两个字：在线", help="探测用提示词")
    p_check.add_argument("--timeout", type=float, default=120.0, help="单站点超时秒数")
    p_check.set_defaults(func=cmd_check)

    p_models = sub.add_parser("models", help="列出通道或生成客户端配置")
    p_models.add_argument("--client", choices=list(clients.TEMPLATES), help="生成对应客户端的配置")
    p_models.add_argument("--domain", default=None, help="配合 --client 指定站点")
    p_models.set_defaults(func=cmd_models)

    p_tabs = sub.add_parser("tabs", help="管理站点标签页")
    p_tabs.add_argument("action", choices=["list", "open", "close"])
    p_tabs.add_argument("domain", nargs="?", default=None)
    p_tabs.set_defaults(func=cmd_tabs)

    p_logs = sub.add_parser("logs", help="查看网关日志")
    p_logs.add_argument("--lines", type=int, default=40)
    p_logs.set_defaults(func=cmd_logs)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    settings = Settings.load()
    try:
        return int(args.func(args, settings))
    except KeyboardInterrupt:
        print("\n已中断")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
