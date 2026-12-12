"""最小 HTTP 客户端。

两个刻意的设计：
1. 显式禁用环境代理 —— 本机 HTTP_PROXY 常指向 7890/7897，若不加区分，
   访问 127.0.0.1 的本地服务也会被代理接管，表现为“连不上自己”。
2. 统一把上游的 {"error": {"message": ...}} 解包成可读异常，
   让 CLI 能按语义分类，而不是把整段 JSON 甩给用户。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def request_json(
    url: str,
    method: str = "GET",
    body: dict | None = None,
    timeout: float = 10.0,
    headers: dict | None = None,
) -> Any:
    data = None
    merged = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        merged["Content-Type"] = "application/json"
    if headers:
        merged.update(headers)

    req = urllib.request.Request(url, data=data, headers=merged, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if not raw:
                return {}
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                raise HttpError(resp.status, f"上游返回非 JSON 响应：{raw[:120]}") from None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        message = raw
        try:
            payload = json.loads(raw)
            if isinstance(payload, dict):
                err = payload.get("error")
                if isinstance(err, dict) and err.get("message"):
                    message = str(err["message"])
                elif isinstance(err, str):
                    message = err
                elif payload.get("detail"):
                    message = str(payload["detail"])
        except (json.JSONDecodeError, ValueError):
            pass
        raise HttpError(exc.code, message) from None
    except urllib.error.URLError as exc:
        raise HttpError(0, f"无法连接 {url}：{exc.reason}") from None
    except TimeoutError:
        raise HttpError(0, f"请求超时：{url}") from None
