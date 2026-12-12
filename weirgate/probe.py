"""站点探测与失败归因。

「网页转接口」最常见的问题只有四类：没登录、选择器失效、被限流、标签页忙。
把它们混成一个 500 是最劝退的地方，所以这里做显式归因，并给出下一步动作。
"""
from __future__ import annotations

from dataclasses import dataclass

from .browser import login_hint
from .gateway import ChatResult, Gateway, model_for_domain

OK = "ok"
NOT_LOGGED_IN = "not_logged_in"
LOGIN_LIKELY = "login_likely"
SELECTOR = "selector"
CLIPBOARD = "clipboard"
RATE_LIMITED = "rate_limited"
QUEUE = "queue"
TIMEOUT = "timeout"
UPSTREAM = "upstream"
GATEWAY_DOWN = "gateway_down"
EMPTY = "empty"
UNKNOWN = "unknown"

LABELS: dict[str, str] = {
    OK: "可用",
    NOT_LOGGED_IN: "未登录",
    LOGIN_LIKELY: "疑似未登录",
    SELECTOR: "选择器失效",
    CLIPBOARD: "剪贴板不可用",
    RATE_LIMITED: "被限流",
    QUEUE: "标签页忙",
    TIMEOUT: "超时",
    UPSTREAM: "上游拒绝",
    GATEWAY_DOWN: "网关未就绪",
    EMPTY: "空回复",
    UNKNOWN: "未知失败",
}

ADVICE: dict[str, str] = {
    OK: "无需处理",
    NOT_LOGGED_IN: "在受控浏览器窗口登录该站点，并停留在可输入消息的对话页",
    LOGIN_LIKELY: "先确认该标签页是否已登录；已登录仍报此项才是选择器失效",
    SELECTOR: "先确认页面已登录且停在对话页；仍失败则更新站点选择器或升级上游",
    CLIPBOARD: "Linux 需安装 xclip 或 xsel（上游用 pyperclip 粘贴）；或关闭该站点 stealth 粘贴",
    RATE_LIMITED: "降低频率，或换出口 IP / 账号；批量任务请改用官方 API",
    QUEUE: "增加标签页、降低并发，或调大 acquire_timeout",
    TIMEOUT: "长回答属正常；可提高超时或改用流式",
    UPSTREAM: "站点侧拒绝了请求（风控/额度/参数），按错误码排查",
    GATEWAY_DOWN: "先执行 weirgate up 启动网关",
    EMPTY: "页面可能有回复但未被捕获，检查解析器或流式配置",
    UNKNOWN: "查看 logs/gateway.log 与请求历史定位",
}


@dataclass
class ProbeResult:
    domain: str
    kind: str
    detail: str
    seconds: float

    @property
    def ok(self) -> bool:
        return self.kind == OK

    @property
    def label(self) -> str:
        return LABELS.get(self.kind, self.kind)

    @property
    def advice(self) -> str:
        return ADVICE.get(self.kind, "")


def classify(result: ChatResult, url_hint: str | None = None, ever_ok: bool = False) -> str:
    """把一次请求结果归纳成单一失败类型。"""
    if result.ok and result.text.strip():
        return OK
    if result.ok and not result.text.strip():
        return EMPTY

    message = (result.error or "").lower()
    if "clipboard" in message:
        return CLIPBOARD
    if "429" in message or "too many" in message or "rate limit" in message or "quota" in message:
        return RATE_LIMITED
    if "排队" in message or "acquire_timeout" in message or "busy" in message or "无可用标签页" in message:
        return QUEUE
    if "barderror" in message or "upstream rejected" in message:
        return UPSTREAM
    if any(token in message for token in ("input_mismatch", "focus_failed", "not editable", "不可编辑")):
        return NOT_LOGGED_IN if url_hint else (SELECTOR if ever_ok else LOGIN_LIKELY)
    if "找不到输入框" in message or "点击目标未找到" in message or "选择器" in message or "selector" in message:
        if url_hint:
            return NOT_LOGGED_IN
        # 从未成功过时，"选择器失效"多半是登录墙；成功过才是站点改版
        return SELECTOR if ever_ok else LOGIN_LIKELY
    if "超时" in message or "timeout" in message or "timed out" in message:
        return TIMEOUT
    if result.status == 0:
        return GATEWAY_DOWN
    if url_hint:
        return NOT_LOGGED_IN
    return UNKNOWN


def probe(
    gateway: Gateway,
    domain: str,
    prompt: str = "只回复两个字：在线",
    timeout: float = 120.0,
    url_hint: str | None = None,
    models: list[dict] | None = None,
    ever_ok: bool = False,
) -> ProbeResult:
    channel = model_for_domain(models or [], domain)
    result = gateway.chat(domain, prompt, model=channel, timeout=timeout)
    kind = classify(result, url_hint, ever_ok=ever_ok)
    detail = result.text.strip().replace("\n", " ")[:60] if result.ok else result.error.strip()[:160]
    if kind == OK and url_hint:
        detail = f"{detail}｜标签页：{url_hint}" if detail else f"标签页：{url_hint}"
    return ProbeResult(domain=domain, kind=kind, detail=detail, seconds=result.seconds)


def hint_for(domain: str, pages: dict) -> str | None:
    """从受控浏览器的标签页地址推断是否处于登录墙。"""
    target = pages.get(domain)
    if target is None:
        return None
    return login_hint(target.url)
