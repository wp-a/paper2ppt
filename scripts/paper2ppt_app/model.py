"""Minimal OpenAI-compatible chat adapter. Credentials stay in memory."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("模型应返回 JSON 对象")
    return value


class ChatClient:
    def __init__(self, base_url: str | None = None, model: str | None = None, api_key: str | None = None, *, max_calls: int = 24):
        self.base_url = (base_url or os.getenv("PAPER2PPT_BASE_URL", "")).rstrip("/")
        self.model = model or os.getenv("PAPER2PPT_MODEL", "")
        self.api_key = api_key if api_key is not None else os.getenv("PAPER2PPT_API_KEY", "")
        parsed = urlparse(self.base_url)
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("接口地址不能内嵌密钥、用户名或查询参数")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("请填写 HTTPS 接口地址。本地模型可以使用 http://localhost 或 127.0.0.1")
        if not self.model.strip():
            raise ValueError("请填写模型名称")
        self.max_calls = max_calls
        self.calls = 0

    def json(self, system: str, payload: dict, *, images: list[Path] | None = None) -> dict:
        if self.calls >= self.max_calls:
            raise RuntimeError("达到本次模型请求上限。已保存工作文件，可检查后重新运行")
        self.calls += 1
        prompt = json.dumps(payload, ensure_ascii=False)
        content = prompt
        if images:
            content = [{"type": "text", "text": prompt}]
            for path in images[:8]:
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                content.append({"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded}})
        data = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}], "temperature": 0.2, "max_tokens": 12000}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        endpoint = self.base_url if self.base_url.endswith("/chat/completions") else self.base_url + "/chat/completions"
        request = Request(endpoint, data=json.dumps(data).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(request, timeout=240) as response:
                result = json.load(response)
        except HTTPError as error:
            raise RuntimeError(f"模型接口返回 HTTP {error.code}。请检查接口地址、模型名称、权限或是否支持图片。不自动更换服务商") from None
        except (URLError, TimeoutError):
            raise RuntimeError("连接模型接口失败，请检查网络或稍后重试。不自动更换服务商") from None
        try:
            choice = result["choices"][0]
            if choice.get("finish_reason") == "length":
                raise ValueError("模型输出被截断，请减少内容或使用更大输出限制的模型")
            return parse_json(choice["message"]["content"])
        except (KeyError, IndexError, TypeError):
            raise ValueError("接口返回格式与 chat/completions 不兼容") from None
