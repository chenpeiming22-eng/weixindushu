"""多源检索：Tavily 真实检索 + 离线 mock 兜底。

返回结构统一的来源列表：[{"title", "url", "snippet"}]。
mock 模式返回结构真实的占位来源（真实可点击 URL），便于演示「溯源」。
"""
import json
import urllib.parse
import urllib.request

from config import settings


def search(query: str, top_k: int = 3) -> list[dict]:
    if settings.TAVILY_API_KEY:
        return _tavily_search(query, top_k)
    return _mock_search(query, top_k)


def _tavily_search(query: str, top_k: int) -> list[dict]:
    payload = {"query": query, "max_results": top_k, "search_depth": "basic"}
    req = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.TAVILY_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return [
        {
            "title": d.get("title", ""),
            "url": d.get("url", ""),
            "snippet": d.get("content", ""),
        }
        for d in data.get("results", [])
    ]


def _mock_search(query: str, top_k: int) -> list[dict]:
    q = urllib.parse.quote(query)
    return [
        {
            "title": f"关于「{query}」的百科条目",
            "url": f"https://zh.wikipedia.org/wiki/{q}",
            "snippet": f"这是「{query}」的概述性说明（演示来源）。",
        },
        {
            "title": f"「{query}」相关学术文献",
            "url": f"https://scholar.google.com/scholar?q={q}",
            "snippet": f"检索到的与「{query}」相关的研究文献（演示来源）。",
        },
        {
            "title": f"「{query}」深度解读",
            "url": f"https://www.google.com/search?q={urllib.parse.quote(query + ' 深度解读')}",
            "snippet": f"对「{query}」的延伸分析与讨论（演示来源）。",
        },
    ][:top_k]
