"""运行参数与路径布局。所有可调项都通过环境变量暴露，便于 CI 与容器化。"""
from __future__ import annotations

import os
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_UPSTREAM_URL = "https://github.com/lumingya/universal-web-api.git"
# 锁定到已验证的上游 commit（v3.0.3 对应版本），避免浮动 main 的供应链风险；
# 升级上游时改这里并重新跑 weirgate check。
DEFAULT_UPSTREAM_REF = "d79b1d6dc7aa572605455461b3803f6bd987a60c"
DEFAULT_SITES: tuple[str, ...] = (
    "gemini.google.com",
    "chat.deepseek.com",
    "www.kimi.com",
)


def _str(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip()
    return value or default


def _int(name: str, default: int) -> int:
    raw = _str(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """一次运行所需的全部静态配置。"""

    home: Path
    gateway_host: str
    gateway_port: int
    browser_port: int
    proxy: str
    chrome_path: str
    upstream_url: str
    upstream_ref: str
    cors_enabled: bool = False
    allow_remote: bool = False

    @classmethod
    def load(cls) -> "Settings":
        home = Path(_str("WEIRGATE_HOME", str(Path.home() / ".weirgate"))).expanduser()
        proxy = (
            _str("WEIRGATE_PROXY")
            or _str("PROXY_ADDRESS")
            or _str("HTTPS_PROXY")
            or _str("https_proxy")
            or _str("HTTP_PROXY")
            or _str("http_proxy")
        )
        return cls(
            home=home,
            gateway_host=_str("APP_HOST", "127.0.0.1"),
            gateway_port=_int("APP_PORT", 8199),
            browser_port=_int("BROWSER_PORT", 9222),
            proxy=proxy,
            chrome_path=_str("BROWSER_PATH"),
            upstream_url=_str("WEIRGATE_UPSTREAM", DEFAULT_UPSTREAM_URL),
            upstream_ref=_str("WEIRGATE_UPSTREAM_REF", DEFAULT_UPSTREAM_REF),
            cors_enabled=_str("WEIRGATE_CORS").lower() in ("1", "true", "yes"),
            allow_remote=_str("WEIRGATE_ALLOW_REMOTE").lower() in ("1", "true", "yes"),
        )

    # ---- 目录布局 -------------------------------------------------------
    @property
    def work_dir(self) -> Path:
        return self.home / "work"

    @property
    def upstream_dir(self) -> Path:
        return self.work_dir / "universal-web-api"

    @property
    def venv_dir(self) -> Path:
        return self.work_dir / "venv"

    @property
    def venv_python(self) -> Path:
        if sys.platform == "win32":
            return self.venv_dir / "Scripts" / "python.exe"
        return self.venv_dir / "bin" / "python"

    @property
    def profile_dir(self) -> Path:
        return self.work_dir / "chrome_profile"

    @property
    def log_dir(self) -> Path:
        return self.work_dir / "logs"

    @property
    def gateway_log(self) -> Path:
        return self.log_dir / "gateway.log"

    @property
    def browser_log(self) -> Path:
        return self.log_dir / "browser.log"

    @property
    def gateway_pid_file(self) -> Path:
        return self.work_dir / "gateway.pid"

    @property
    def browser_pid_file(self) -> Path:
        return self.work_dir / "browser.pid"

    @property
    def base_url(self) -> str:
        return f"http://{self.gateway_host}:{self.gateway_port}"

    @property
    def openai_base_url(self) -> str:
        return f"{self.base_url}/v1"

    @property
    def token_file(self) -> Path:
        return self.work_dir / "gateway.token"

    @property
    def is_loopback(self) -> bool:
        return self.gateway_host in ("127.0.0.1", "localhost", "::1")

    def auth_token(self) -> str:
        """本机网关令牌：首次生成随机值存 0600 文件，之后复用。

        网关虽只绑回环，任意网页仍可跨域调用本地服务；令牌是唯一防线，
        因此默认开启鉴权，客户端配置里填的就是这个值。
        """
        env_token = _str("WEIRGATE_TOKEN")
        if env_token:
            return env_token
        try:
            existing = self.token_file.read_text(encoding="utf-8").strip()
            if existing:
                return existing
        except OSError:
            pass
        token = secrets.token_urlsafe(32)
        self.ensure_dirs()
        fd = os.open(self.token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(token + "\n")
        return token

    def ensure_dirs(self) -> None:
        # 目录里含浏览器登录态（等同密码），权限收紧到 0700。
        for path in (self.home, self.work_dir, self.log_dir, self.profile_dir):
            path.mkdir(parents=True, exist_ok=True)
            try:
                path.chmod(0o700)
            except OSError:
                pass
