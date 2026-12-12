"""进程与端口的基础设施：探活、拉起、优雅终止、PID 文件。"""
from __future__ import annotations

import os
import signal
import sys
import socket
import subprocess
import time
from pathlib import Path
from typing import Sequence


def port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    """TCP 探活：能建立连接即视为端口在监听。"""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def wait_port(host: str, port: int, timeout: float = 20.0, interval: float = 0.4) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if port_open(host, port):
            return True
        time.sleep(interval)
    return False


def spawn(
    cmd: Sequence[str],
    cwd: Path | None = None,
    env: dict | None = None,
    log_path: Path | None = None,
) -> int:
    """以独立会话启动子进程，返回 PID。

    使用新的 session 是为了让服务与其子进程可以被整体终止，
    同时避免父进程退出时被连带杀死。
    """
    log_handle = None
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_handle = open(log_path, "ab", buffering=0)
    try:
        process = subprocess.Popen(
            list(cmd),
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=log_handle or subprocess.DEVNULL,
            stderr=subprocess.STDOUT if log_handle else subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        if log_handle is not None:
            log_handle.close()
    return process.pid


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        # Windows 上 os.kill(pid, 0) 会 TerminateProcess，绝不能用来探活。
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _proc_fingerprint(pid: int) -> str:
    """进程指纹：启动时间 + 命令行。PID 被复用时指纹必然不同。"""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        starttime = stat.rsplit(")", 1)[1].split()[19]
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        return f"{starttime}:{cmdline}"
    except (OSError, IndexError):
        return ""


def terminate(pid: int, timeout: float = 10.0) -> bool:
    """先给整个进程组发 SIGTERM，超时再 SIGKILL。返回是否已结束。"""
    if not pid_alive(pid):
        return True
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return not pid_alive(pid)
    for sender, wait in ((signal.SIGTERM, timeout), (signal.SIGKILL, 3.0)):
        try:
            os.killpg(os.getpgid(pid), sender)
        except (ProcessLookupError, PermissionError):
            try:
                os.kill(pid, sender)
            except OSError:
                return True
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            if not pid_alive(pid):
                return True
            time.sleep(0.2)
    return not pid_alive(pid)


class PidFile:
    """极简 PID 文件，读写失败一律视为“无进程”。"""

    def __init__(self, path: Path):
        self.path = path

    def read(self) -> int | None:
        try:
            raw = self.path.read_text(encoding="utf-8").strip()
            first, _, fingerprint = raw.partition("\n")
            pid = int(first.strip())
        except (OSError, ValueError):
            return None
        if not pid_alive(pid):
            return None
        # 有指纹时必须对得上，防止 PID 复用后误判/误杀无关进程组。
        if fingerprint.strip() and _proc_fingerprint(pid) != fingerprint.strip():
            return None
        return pid

    def write(self, pid: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fingerprint = _proc_fingerprint(pid)
        self.path.write_text(f"{pid}\n{fingerprint}\n", encoding="utf-8")

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass

    def alive(self) -> bool:
        return self.read() is not None
