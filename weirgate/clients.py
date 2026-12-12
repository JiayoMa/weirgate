"""把接入配置直接生成给客户端，减少“复制粘贴拼错”的成本。"""
from __future__ import annotations

TEMPLATES = ("openai", "curl", "cherry", "claude")


def openai_python(base_url: str, model: str, token: str = "<gateway-token>") -> str:
    return f"""from openai import OpenAI

client = OpenAI(base_url="{base_url}", api_key="{token}")
resp = client.chat.completions.create(
    model="{model}",
    messages=[{{"role": "user", "content": "用一句话解释 PagedAttention"}}],
)
print(resp.choices[0].message.content)
"""


def curl_snippet(base_url: str, domain: str, model: str, token: str = "<gateway-token>") -> str:
    root = base_url.rsplit("/v1", 1)[0]
    return (
        f"curl -sS {root}/url/{domain}/v1/chat/completions \\\n"
        f"  -H 'Content-Type: application/json' \\\n"
        f"  -H 'Authorization: Bearer {token}' \\\n"
        f"  -d '{{\"model\":\"{model}\",\"messages\":[{{\"role\":\"user\",\"content\":\"你好\"}}]}}'"
    )


def cherry(base_url: str, model: str, token: str = "<gateway-token>") -> str:
    return (
        "Cherry Studio / ChatBox / NextChat 设置：\n"
        f"  API 类型   : OpenAI\n"
        f"  Base URL   : {base_url}\n"
        f"  API Key    : {token}\n"
        f"  模型名      : {model}\n"
    )


def claude_code(base_url: str, model: str, token: str = "<gateway-token>") -> str:
    root = base_url.rsplit("/v1", 1)[0]
    return (
        "Claude Code 环境变量（Anthropic 兼容端点）：\n"
        f"  export ANTHROPIC_BASE_URL={root}\n"
        f"  export ANTHROPIC_AUTH_TOKEN={token}\n"
        f"  export ANTHROPIC_MODEL={model}\n"
    )


def render(kind: str, base_url: str, model: str, domain: str, token: str = "<gateway-token>") -> str:
    if kind == "openai":
        return openai_python(base_url, model, token)
    if kind == "curl":
        return curl_snippet(base_url, domain, model, token)
    if kind == "cherry":
        return cherry(base_url, model, token)
    if kind == "claude":
        return claude_code(base_url, model, token)
    raise ValueError(f"未知客户端类型：{kind}")
