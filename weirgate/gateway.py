"""上游网关（universal-web-api）的 HTTP 客户端。

Weirgate 只通过 HTTP 与上游对话，不 import 上游任何模块 —— 这既是安全边界，
也是许可证边界（上游为 AGPL-3.0，本工具为独立进程编排）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Settings
from .net import HttpError, request_json


@dataclass
class ChatResult:
    ok: bool
    text: str
    status: int
    error: str
    seconds: float


_DOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


def _validate_domain(domain: str) -> None:
    if not _DOMAIN_RE.match(domain or ""):
        raise HttpError(0, f"非法域名：{domain!r}")


class Gateway:
    def __init__(self, settings: Settings, timeout: float = 10.0):
        self.settings = settings
        self.timeout = timeout

    # ---- 基础查询 -------------------------------------------------------
    def _url(self, path: str) -> str:
        return f"{self.settings.base_url}{path}"

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.settings.auth_token()}"}

    def _get(self, path: str, timeout: float | None = None):
        return request_json(self._url(path), timeout=timeout or self.timeout, headers=self._headers())

    def health(self) -> dict:
        data = self._get("/health")
        return data if isinstance(data, dict) else {}

    def provider_status(self) -> dict:
        data = self._get("/v1/provider/status")
        return data if isinstance(data, dict) else {}

    def pool(self) -> dict:
        data = self._get("/api/pool/status")
        return data if isinstance(data, dict) else {}

    def models(self) -> list[dict]:
        payload = self._get("/v1/models")
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, list) else []

    def sites(self) -> list[str]:
        """已配置的站点列表。不同上游版本路径不同，全部失败时返回空列表。"""
        for path in ("/api/sites", "/api/config/sites"):
            try:
                payload = self._get(path)
            except HttpError:
                continue
            if isinstance(payload, list) and all(isinstance(x, str) for x in payload):
                return payload
            if isinstance(payload, dict):
                for key in ("sites", "data", "domains"):
                    value = payload.get(key)
                    if isinstance(value, list):
                        return [v if isinstance(v, str) else str(v.get("domain", "")) for v in value]
        return []

    # ---- 标签页 ---------------------------------------------------------
    def open_tab(self, domain: str) -> dict:
        _validate_domain(domain)
        data = request_json(
            self._url(f"/api/sites/{domain}/shared-tab"),
            method="POST",
            body={},
            timeout=90.0,
            headers=self._headers(),
        )
        return data if isinstance(data, dict) else {}

    # ---- 对话 -----------------------------------------------------------
    def chat(
        self,
        domain: str,
        prompt: str,
        model: str | None = None,
        timeout: float = 120.0,
    ) -> ChatResult:
        import time

        body = {
            "model": model or domain,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        started = time.monotonic()
        try:
            _validate_domain(domain)
            payload = request_json(
                self._url(f"/url/{domain}/v1/chat/completions"),
                method="POST",
                body=body,
                timeout=timeout,
                headers=self._headers(),
            )
        except HttpError as exc:
            return ChatResult(False, "", exc.status, exc.message, time.monotonic() - started)
        choices = payload.get("choices") if isinstance(payload, dict) else None
        if isinstance(choices, list) and choices:
            message = choices[0].get("message") or {}
            content = message.get("content") or ""
            if isinstance(content, list):
                content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
            return ChatResult(True, str(content), 200, "", time.monotonic() - started)
        return ChatResult(False, "", 200, "上游返回了空 choices", time.monotonic() - started)


def model_for_domain(models: list[dict], domain: str) -> str | None:
    """在模型目录里找与站点对应的通道名，供请求体的 model 字段使用。"""
    root = domain.split(".")[0]
    for item in models:
        identifier = str(item.get("id", ""))
        owner = str(item.get("owned_by", ""))
        if identifier == domain or owner == domain:
            return identifier
        if identifier == root:
            return identifier
    return None
