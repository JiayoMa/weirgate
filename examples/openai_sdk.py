"""最小示例：OpenAI SDK 直连本地网关。

前置：
    pip install openai
    weirgate up
    weirgate check      # 确认通道可用

运行：
    python examples/openai_sdk.py
"""
from openai import OpenAI

BASE_URL = "http://127.0.0.1:8199/v1"

client = OpenAI(base_url=BASE_URL, api_key="local")

response = client.chat.completions.create(
    model="gemini",  # 也可用 deepseek / kimi 等，见 weirgate models
    messages=[{"role": "user", "content": "用一句话解释什么是上下文窗口"}],
)
print(response.choices[0].message.content)
