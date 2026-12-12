"""失败归因是产品最核心的判断，必须逐条锁定。"""
from weirgate import probe
from weirgate.gateway import ChatResult


def make(ok=False, text="", status=500, error="", seconds=1.0):
    return ChatResult(ok=ok, text=text, status=status, error=error, seconds=seconds)


def test_ok():
    assert probe.classify(make(ok=True, text="在线", status=200)) == probe.OK


def test_empty_reply():
    assert probe.classify(make(ok=True, text="   ", status=200)) == probe.EMPTY


def test_login_wall_is_preferred_over_selector_when_url_hints():
    result = make(error="找不到输入框（textarea），可能是选择器失效了。")
    assert probe.classify(result, url_hint="停在登录页 /sign_in") == probe.NOT_LOGGED_IN


def test_never_verified_selector_error_is_treated_as_login_wall():
    result = make(error="点击目标未找到: css:[data-test-id=\"new-chat-button\"]")
    assert probe.classify(result, url_hint=None, ever_ok=False) == probe.LOGIN_LIKELY
    # 曾经成功过，才可能是站点改版导致的选择器漂移
    assert probe.classify(result, url_hint=None, ever_ok=True) == probe.SELECTOR


def test_clipboard():
    assert probe.classify(make(error="执行失败: clipboard_paste_failed")) == probe.CLIPBOARD


def test_rate_limited():
    assert probe.classify(make(status=502, error="upstream error: HTTP Error 429: Too Many Requests")) == probe.RATE_LIMITED


def test_gateway_down():
    assert probe.classify(make(status=0, error="无法连接 http://127.0.0.1:8199：Connection refused")) == probe.GATEWAY_DOWN


def test_queue():
    assert probe.classify(make(error="请求排队超时：标签页都在忙")) == probe.QUEUE


def test_upstream_rejected():
    assert probe.classify(make(error="Gemini upstream rejected request: BardErrorInfo [1060]")) == probe.UPSTREAM


def test_every_kind_has_label_and_advice():
    for kind in probe.LABELS:
        assert probe.LABELS[kind]
        assert probe.ADVICE[kind]


def test_input_mismatch_is_a_page_state_problem():
    result = make(error="执行失败: input_mismatch")
    assert probe.classify(result, ever_ok=False) == probe.LOGIN_LIKELY
    assert probe.classify(result, url_hint="停在登录页 /sign_in") == probe.NOT_LOGGED_IN
