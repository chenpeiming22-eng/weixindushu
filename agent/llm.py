"""LLM 客户端：openai 兼容接口 + 离线 mock 兜底。

设计原则：不强制安装任何 SDK，用标准库 urllib 直连 /chat/completions。
配置 OPENAI_API_KEY 即为真实调用；否则返回带提示的 mock 文本，
保证没有 key 时整条工作流仍能跑通、可演示。
"""
import json
import urllib.request

from config import settings


def chat(system: str, user: str, temperature: float = 0.3) -> str:
    if settings.USE_MOCK:
        return _mock_chat(system, user)
    payload = {
        "model": settings.MODEL,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = urllib.request.Request(
        settings.OPENAI_BASE_URL.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _mock_chat(system: str, user: str) -> str:
    """离线演示：按 system 角色返回与输入相关的启发式结果，使 mock 模式也跑出合理的结构化数据。"""
    if "概念抽取器" in system:
        text = _extract_after(user, "选中文字：")
        concept = text.strip().splitlines()[0][:40] if text.strip() else "未知概念"
        return concept
    if "评审" in system:
        return '{"grounded": true, "relevant": true, "score": 4.5, "issues": ""}'
    if "阅读助手" in system:
        sources = _parse_sources_from_prompt(user)
        if sources:
            parts = [
                f"根据来源 [{i + 1}]（{s['title']}），可进一步理解该内容。"
                for i, s in enumerate(sources)
            ]
            return "（离线演示模式）" + " ".join(parts)
        return "（离线演示模式）未能检索到相关来源。"
    return "[mock] 默认占位回答。"


def _extract_after(text: str, marker: str) -> str:
    idx = text.find(marker)
    if idx == -1:
        return ""
    rest = text[idx + len(marker):]
    end = rest.find("\n\n")
    return rest[:end] if end != -1 else rest


def _parse_sources_from_prompt(user: str) -> list[dict]:
    sources: list[dict] = []
    for line in user.splitlines():
        line = line.strip()
        if line.startswith("[") and "]" in line:
            body = line[line.find("]") + 1:].strip()
            if " — " in body:
                title, url = body.split(" — ", 1)
            else:
                title, url = body, ""
            sources.append({"title": title, "url": url})
    return sources
