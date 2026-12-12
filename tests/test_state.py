from pathlib import Path

from weirgate import state
from weirgate.config import Settings


def settings(tmp_path: Path) -> Settings:
    return Settings(
        home=tmp_path,
        gateway_host="127.0.0.1",
        gateway_port=8199,
        browser_port=9222,
        proxy="",
        chrome_path="",
        upstream_url="https://example.invalid/repo.git",
        upstream_ref="main",
    )


def test_unverified_domain_has_no_state(tmp_path):
    s = settings(tmp_path)
    assert state.get(s, "gemini.google.com") is None
    assert state.ever_ok(s, "gemini.google.com") is False


def test_save_and_read_back(tmp_path):
    s = settings(tmp_path)
    state.save(s, "gemini.google.com", "login_likely", "点击目标未找到")
    entry = state.get(s, "gemini.google.com")
    assert entry["kind"] == "login_likely"
    assert entry["ok_ever"] is False
    assert state.age_text(entry)


def test_ok_ever_is_sticky(tmp_path):
    s = settings(tmp_path)
    state.save(s, "www.kimi.com", "ok", "在线")
    state.save(s, "www.kimi.com", "timeout", "超时")
    assert state.get(s, "www.kimi.com")["kind"] == "timeout"
    assert state.ever_ok(s, "www.kimi.com") is True
