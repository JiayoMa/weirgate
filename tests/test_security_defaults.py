"""锁定安全默认值：CORS 关、鉴权开、上游锁定、PID 指纹、域名校验。"""
import os
import stat

from weirgate import upstream
from weirgate.config import DEFAULT_UPSTREAM_REF, Settings
from weirgate.gateway import Gateway, _validate_domain
from weirgate.net import HttpError
from weirgate.process import PidFile


def _settings(tmp_path, monkeypatch):
    monkeypatch.setenv("WEIRGATE_HOME", str(tmp_path))
    monkeypatch.delenv("WEIRGATE_CORS", raising=False)
    monkeypatch.delenv("WEIRGATE_TOKEN", raising=False)
    return Settings.load()


def test_cors_off_and_auth_on_by_default(tmp_path, monkeypatch):
    env = upstream.env_vars(_settings(tmp_path, monkeypatch))
    assert env["CORS_ENABLED"] == "false"
    assert env["AUTH_ENABLED"] == "true"
    assert len(env["AUTH_TOKEN"]) >= 32


def test_token_persisted_0600(tmp_path, monkeypatch):
    s = _settings(tmp_path, monkeypatch)
    token = s.auth_token()
    assert s.auth_token() == token
    assert stat.S_IMODE(os.stat(s.token_file).st_mode) == 0o600


def test_upstream_ref_is_pinned_sha():
    assert len(DEFAULT_UPSTREAM_REF) == 40
    assert all(c in "0123456789abcdef" for c in DEFAULT_UPSTREAM_REF)


def test_env_allowlist_excludes_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "should-not-leak")
    env = upstream.env_vars(_settings(tmp_path, monkeypatch))
    assert "AWS_SECRET_ACCESS_KEY" not in env


def test_pidfile_rejects_reused_pid(tmp_path):
    pf = PidFile(tmp_path / "x.pid")
    pf.path.write_text(f"{os.getpid()}\n999999:bogus-cmdline\n")
    assert pf.read() is None
    pf.write(os.getpid())
    assert pf.read() == os.getpid()


def test_domain_validation():
    _validate_domain("gemini.google.com")
    for bad in ("../api", "a/b", "", "foo_bar.com"):
        try:
            _validate_domain(bad)
        except HttpError:
            continue
        raise AssertionError(bad)


def test_gateway_sends_bearer(tmp_path, monkeypatch):
    s = _settings(tmp_path, monkeypatch)
    assert Gateway(s)._headers()["Authorization"] == f"Bearer {s.auth_token()}"


def test_loopback_detection(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    assert not _settings(tmp_path, monkeypatch).is_loopback
