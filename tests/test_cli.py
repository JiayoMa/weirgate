from pathlib import Path

from weirgate.cli import _parse_sites, _split_hostport, build_parser
from weirgate.config import DEFAULT_SITES, Settings


def settings(**kwargs) -> Settings:
    base = dict(
        home=Path("/tmp/weirgate-test"),
        gateway_host="127.0.0.1",
        gateway_port=8199,
        browser_port=9222,
        proxy="",
        chrome_path="",
        upstream_url="https://example.invalid/repo.git",
        upstream_ref="main",
    )
    base.update(kwargs)
    return Settings(**base)


def test_parse_sites_defaults_and_none():
    assert _parse_sites(None, settings()) == list(DEFAULT_SITES)
    assert _parse_sites("none", settings()) == []
    assert _parse_sites(" a.com , b.com ", settings()) == ["a.com", "b.com"]


def test_split_hostport():
    assert _split_hostport("http://127.0.0.1:7897") == ("127.0.0.1", 7897)
    assert _split_hostport("socks5://user:pass@127.0.0.1:1080") == ("127.0.0.1", 1080)
    assert _split_hostport("127.0.0.1:8080") == ("127.0.0.1", 8080)


def test_base_urls():
    s = settings()
    assert s.base_url == "http://127.0.0.1:8199"
    assert s.openai_base_url == "http://127.0.0.1:8199/v1"


def test_every_subcommand_parses():
    parser = build_parser()
    for argv in (
        ["setup"],
        ["up", "--sites", "gemini.google.com"],
        ["down", "--all"],
        ["status"],
        ["doctor", "--json"],
        ["check", "--all"],
        ["check", "gemini.google.com", "--timeout", "30"],
        ["models", "--client", "openai"],
        ["tabs", "list"],
        ["tabs", "open", "chat.qwen.ai"],
        ["logs", "--lines", "10"],
    ):
        args = parser.parse_args(argv)
        assert args.command == argv[0]
        assert callable(args.func)
