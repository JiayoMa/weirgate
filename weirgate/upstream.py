"""上游的安装、环境文件与网关进程管理。

许可证边界：上游以 git clone 形式在运行时获取，本仓库不复制其代码。
上游为 AGPL-3.0，与本工具的 MIT 许可相互独立，通过进程 + HTTP 交互。
"""
from __future__ import annotations

import os
import shutil
import sys
import subprocess
from pathlib import Path

from . import process
from .config import Settings

REQUIRED_MODULES = ("fastapi", "uvicorn", "DrissionPage")


def _run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> int:
    printable = " ".join(cmd)
    print(f"  $ {printable}")
    try:
        return subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, check=False).returncode
    except FileNotFoundError:
        return 127


def is_cloned(settings: Settings) -> bool:
    return (settings.upstream_dir / "main.py").exists()


def clone(settings: Settings, ref: str | None = None) -> tuple[bool, str]:
    if is_cloned(settings):
        return True, f"上游已存在：{settings.upstream_dir}"
    if not shutil.which("git"):
        return False, "未找到 git，无法获取上游"
    settings.work_dir.mkdir(parents=True, exist_ok=True)
    target_ref = ref or settings.upstream_ref
    # 锁定 commit 时不能用 --branch（只接受分支/标签名），先浅克隆再 fetch 指定 SHA。
    code = _run(["git", "clone", "--depth", "1", settings.upstream_url, str(settings.upstream_dir)])
    if code == 0 and target_ref:
        code = _run(["git", "-C", str(settings.upstream_dir), "fetch", "--depth", "1", "origin", target_ref])
        if code == 0:
            code = _run(["git", "-C", str(settings.upstream_dir), "checkout", "--detach", "FETCH_HEAD"])
    if code != 0 or not is_cloned(settings):
        return False, "上游克隆失败，请检查网络或代理（可用 WEIRGATE_UPSTREAM 指定镜像）"
    return True, f"上游已就绪：{settings.upstream_dir}"


def venv_ready(settings: Settings) -> bool:
    if not settings.venv_python.exists():
        return False
    probe = "; ".join(f"import {name}" for name in REQUIRED_MODULES)
    result = subprocess.run(
        [str(settings.venv_python), "-c", probe],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def install(settings: Settings) -> tuple[bool, str]:
    """创建虚拟环境并安装上游依赖（幂等）。"""
    requirements = settings.upstream_dir / "requirements.txt"
    if not requirements.exists():
        return False, f"未找到 {requirements}，上游目录不完整"
    if not settings.venv_python.exists():
        code = _run([sys.executable, "-m", "venv", str(settings.venv_dir)])
        if code != 0:
            return False, "创建虚拟环境失败"
    if venv_ready(settings):
        return True, "依赖已就绪，跳过安装"
    code = _run(
        [str(settings.venv_python), "-m", "pip", "install", "-q", "-r", str(requirements)],
        cwd=settings.upstream_dir,
    )
    if code != 0:
        return False, "依赖安装失败，可尝试设置 PIP_INDEX_URL 指向镜像"
    return (True, "依赖安装完成") if venv_ready(settings) else (False, "依赖安装后校验仍失败")


def env_vars(settings: Settings) -> dict:
    """传给上游进程的环境变量。"""
    # 环境变量白名单：不把用户全部密钥（云厂商/GitHub token 等）交给上游进程。
    keep = ("PATH", "HOME", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR",
            "LANG", "LC_ALL", "TMPDIR", "SYSTEMROOT", "USERPROFILE")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        {
            "APP_HOST": settings.gateway_host,
            "APP_PORT": str(settings.gateway_port),
            "BROWSER_PORT": str(settings.browser_port),
            "BROWSER_PROFILE_DIR": str(settings.profile_dir),
            "BROWSER_PROFILE_NAME": "Default",
            "AUTO_UPDATE_ENABLED": "false",
            "AUTO_OPEN_BROWSER": "false",
            "PROFILE_CLEAN_ENABLED": "false",
            "CORS_ENABLED": "true" if settings.cors_enabled else "false",
            "AUTH_ENABLED": "true",
            "AUTH_TOKEN": settings.auth_token(),
            "DASHBOARD_AUTH_ENABLED": "true",
            "DASHBOARD_AUTH_TOKEN": settings.auth_token(),
        }
    )
    if settings.chrome_path:
        env["BROWSER_PATH"] = settings.chrome_path
    if settings.proxy:
        env.update(
            {
                "PROXY_ENABLED": "true",
                "PROXY_ADDRESS": settings.proxy,
                "PROXY_BYPASS": "localhost,127.0.0.1,::1",
            }
        )
    else:
        env["PROXY_ENABLED"] = "false"
    return env


def write_env_file(settings: Settings) -> Path:
    """把等价配置固化成上游的 .env，方便它自行重启时保持一致。"""
    target = settings.upstream_dir / ".env"
    lines = [
        "# 由 Weirgate 生成，请勿手工维护；改配置请改环境变量后重新 weirgate up",
        f"APP_HOST={settings.gateway_host}",
        f"APP_PORT={settings.gateway_port}",
        f"BROWSER_PORT={settings.browser_port}",
        f"BROWSER_PROFILE_DIR={settings.profile_dir}",
        "BROWSER_PROFILE_NAME=Default",
        "AUTO_UPDATE_ENABLED=false",
        "AUTO_OPEN_BROWSER=false",
        "PROFILE_CLEAN_ENABLED=false",
        f"CORS_ENABLED={'true' if settings.cors_enabled else 'false'}",
        "AUTH_ENABLED=true",
        f"AUTH_TOKEN={settings.auth_token()}",
        "DASHBOARD_AUTH_ENABLED=true",
        f"DASHBOARD_AUTH_TOKEN={settings.auth_token()}",
    ]
    if settings.chrome_path:
        lines.append(f"BROWSER_PATH={settings.chrome_path}")
    if settings.proxy:
        lines += [
            "PROXY_ENABLED=true",
            f"PROXY_ADDRESS={settings.proxy}",
            "PROXY_BYPASS=localhost,127.0.0.1,::1",
        ]
    else:
        lines.append("PROXY_ENABLED=false")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return target


def start_gateway(settings: Settings) -> tuple[int | None, str]:
    pid_file = process.PidFile(settings.gateway_pid_file)
    existing = pid_file.read()
    if existing is not None:
        return existing, f"网关已在运行（PID {existing}）"
    settings.ensure_dirs()
    write_env_file(settings)
    pid = process.spawn(
        [str(settings.venv_python), "main.py"],
        cwd=settings.upstream_dir,
        env=env_vars(settings),
        log_path=settings.gateway_log,
    )
    pid_file.write(pid)
    return pid, f"网关已启动（PID {pid}，日志 {settings.gateway_log}）"


def stop_gateway(settings: Settings) -> bool:
    pid_file = process.PidFile(settings.gateway_pid_file)
    pid = pid_file.read()
    if pid is None:
        return False
    stopped = process.terminate(pid)
    if stopped:
        pid_file.clear()
    return stopped
