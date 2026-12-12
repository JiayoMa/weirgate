import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from weirgate import probe
from weirgate.config import Settings
from weirgate.gateway import Gateway, model_for_domain

REPLIES = {
    "/health": (200, {"service": "healthy", "version": "3.0.3", "browser": {"connected": True}}),
    "/v1/models": (200, {"object": "list", "data": [
        {"id": "gemini", "owned_by": "gemini.google.com"},
        {"id": "deepseek", "owned_by": "chat.deepseek.com"},
    ]}),
    "/api/pool/status": (200, {"total": 1, "idle": 1, "tabs": [
        {"persistent_index": 1, "current_domain": "gemini.google.com", "status": "idle"},
    ]}),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # 安静运行
        return

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        status, payload = REPLIES.get(self.path, (404, {"detail": "not found"}))
        self._send(status, payload)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        if self.path == "/url/gemini.google.com/v1/chat/completions":
            self._send(200, {"choices": [{"message": {"role": "assistant", "content": "在线"}}]})
            return
        if self.path == "/url/chat.deepseek.com/v1/chat/completions":
            self._send(500, {"error": {"message": "找不到输入框（textarea），可能是选择器失效了。"}})
            return
        self._send(404, {"detail": "not found"})


@pytest.fixture()
def gateway(tmp_path: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    settings = Settings(
        home=tmp_path,
        gateway_host="127.0.0.1",
        gateway_port=server.server_address[1],
        browser_port=9222,
        proxy="",
        chrome_path="",
        upstream_url="https://example.invalid/repo.git",
        upstream_ref="main",
    )
    yield Gateway(settings)
    server.shutdown()


def test_health_and_models(gateway):
    assert gateway.health()["version"] == "3.0.3"
    assert [m["id"] for m in gateway.models()] == ["gemini", "deepseek"]


def test_model_for_domain_maps_site(gateway):
    models = gateway.models()
    assert model_for_domain(models, "gemini.google.com") == "gemini"
    assert model_for_domain(models, "chat.deepseek.com") == "deepseek"


def test_probe_success(gateway):
    result = probe.probe(gateway, "gemini.google.com", models=gateway.models())
    assert result.ok
    assert result.kind == probe.OK
    assert "在线" in result.detail


def test_probe_classifies_login_wall(gateway):
    result = probe.probe(
        gateway,
        "chat.deepseek.com",
        models=gateway.models(),
        url_hint="停在登录页 /sign_in",
    )
    assert not result.ok
    assert result.kind == probe.NOT_LOGGED_IN
    assert "登录" in result.advice


def test_pool_lists_tab(gateway):
    assert gateway.pool()["tabs"][0]["current_domain"] == "gemini.google.com"
