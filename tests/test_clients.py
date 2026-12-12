from weirgate import clients


def test_openai_snippet_has_base_url_and_model():
    text = clients.render("openai", "http://127.0.0.1:8199/v1", "gemini", "gemini.google.com")
    assert 'base_url="http://127.0.0.1:8199/v1"' in text
    assert 'model="gemini"' in text


def test_curl_snippet_strips_v1_for_route():
    text = clients.render("curl", "http://127.0.0.1:8199/v1", "gemini", "gemini.google.com")
    assert "http://127.0.0.1:8199/url/gemini.google.com/v1/chat/completions" in text


def test_cherry_and_claude_include_endpoint():
    for kind in ("cherry", "claude"):
        text = clients.render(kind, "http://127.0.0.1:8199/v1", "deepseek", "chat.deepseek.com")
        assert "127.0.0.1:8199" in text


def test_clipboard_advice_mentions_linux_backend():
    assert "xclip" in probe_advice()


def probe_advice() -> str:
    from weirgate import probe

    return probe.ADVICE[probe.CLIPBOARD]


def test_unknown_client_raises():
    try:
        clients.render("nope", "http://x/v1", "m", "d")
    except ValueError:
        return
    raise AssertionError("应当抛出 ValueError")
