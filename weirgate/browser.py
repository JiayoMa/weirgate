"""受控浏览器的发现、拉起与检查。

受控浏览器与日常浏览器是两个独立实体：Chrome 136+ 禁止对默认 User Data
目录开启远程调试，所以这里始终使用独立的 profile 目录。
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from . import process
from .config import Settings
from .net import HttpError, request_json

_LINUX_CANDIDATES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "microsoft-edge",
    "brave-browser",
)
_MAC_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
_WINDOWS_CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)


@dataclass
class Target:
    id: str
    title: str
    url: str
    type: str

    @property
    def is_page(self) -> bool:
        return self.type == "page"


def find_chrome(explicit: str = "") -> str | None:
    if explicit:
        resolved = shutil.which(explicit) or (explicit if Path(explicit).exists() else None)
        if resolved:
            return resolved
        return None
    for name in _LINUX_CANDIDATES:
        found = shutil.which(name)
        if found:
            return found
    for path in _MAC_CANDIDATES + _WINDOWS_CANDIDATES:
        if Path(path).exists():
            return path
    return None


def cdp_info(port: int, timeout: float = 3.0) -> dict | None:
    """返回 DevTools 版本信息；未就绪返回 None。"""
    try:
        return request_json(f"http://127.0.0.1:{int(port)}/json/version", timeout=timeout)
    except (HttpError, ValueError):
        return None


def targets(port: int, timeout: float = 4.0) -> list[Target]:
    try:
        raw = request_json(f"http://127.0.0.1:{int(port)}/json", timeout=timeout)
    except (HttpError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    return [
        Target(
            id=str(item.get("id", "")),
            title=str(item.get("title", "")),
            url=str(item.get("url", "")),
            type=str(item.get("type", "")),
        )
        for item in raw
        if isinstance(item, dict)
    ]


def launch_args(settings: Settings, chrome: str) -> list[str]:
    args = [
        chrome,
        f"--remote-debugging-port={settings.browser_port}",
        f"--user-data-dir={settings.profile_dir}",
        "--profile-directory=Default",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-backgrounding-occluded-windows",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-features=CalculateNativeWinOcclusion,AutomaticTabDiscarding,TabFreeze",
    ]
    if settings.proxy:
        args.append(f"--proxy-server={settings.proxy}")
        args.append("--proxy-bypass-list=localhost,127.0.0.1,::1")
    args.append("about:blank")
    return args


def launch(settings: Settings) -> tuple[bool, str]:
    """确保受控浏览器在跑。返回 (是否本次新启动, 说明)。"""
    if cdp_info(settings.browser_port):
        return False, f"受控浏览器已在 {settings.browser_port} 端口运行"
    chrome = find_chrome(settings.chrome_path)
    if not chrome:
        return False, "未找到 Chromium 内核浏览器，请安装 Chrome 或用 BROWSER_PATH 指定"
    settings.ensure_dirs()
    pid = process.spawn(launch_args(settings, chrome), log_path=settings.browser_log)
    from .process import PidFile

    PidFile(settings.browser_pid_file).write(pid)
    if not process.wait_port("127.0.0.1", settings.browser_port, timeout=20.0):
        return False, f"浏览器已拉起（PID {pid}）但调试端口 {settings.browser_port} 未就绪，详见 {settings.browser_log}"
    return True, f"受控浏览器已启动（PID {pid}，端口 {settings.browser_port}）"


def stop(settings: Settings) -> bool:
    from .process import PidFile

    pid_file = PidFile(settings.browser_pid_file)
    pid = pid_file.read()
    if pid is None:
        return False
    stopped = process.terminate(pid)
    pid_file.clear()
    return stopped


def login_hint(url: str) -> str | None:
    """根据标签页地址推断登录态。命中则返回人类可读的原因。"""
    lowered = url.lower()
    markers = (
        ("/sign_in", "停在登录页 /sign_in"),
        ("/signin", "停在登录页 /signin"),
        ("/login", "停在登录页 /login"),
        ("accounts.google.com", "跳转到 Google 账号登录"),
        ("passport.", "跳转到统一登录"),
        ("/auth/", "停在授权页"),
    )
    for marker, reason in markers:
        if marker in lowered:
            return reason
    if lowered.endswith("about:blank") or lowered in {"", "chrome://newtab/"}:
        return "空白页，尚未打开站点"
    return None


def close_target(port: int, target_id: str, timeout: float = 4.0) -> bool:
    """关闭一个标签页。DevTools 该接口返回纯文本，因此不走 JSON 客户端。"""
    import urllib.request

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{int(port)}/json/close/{target_id}"
    try:
        with opener.open(url, timeout=timeout) as resp:
            resp.read()
        return True
    except Exception:
        return False


def find_target(port: int, domain: str) -> Target | None:
    for item in targets(port):
        if item.is_page and domain in item.url:
            return item
    return None


def pages_by_domain(port: int) -> dict[str, Target]:
    """把页面标签按域名归类，便于与站点配置对齐。"""
    mapping: dict[str, Target] = {}
    for target in targets(port):
        if not target.is_page:
            continue
        host = target.url.split("/")[2] if "://" in target.url else ""
        if host:
            mapping[host] = target
    return mapping
