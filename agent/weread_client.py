"""微信读书官方开放 Skills API（OpenWeRead 网关）封装。

为什么用官方 API 而非逆向：
  - 微信读书网页版正文是 Canvas 渲染，DOM 无文本节点，纯前端抓正文无解；
  - 用户「划线 + 笔记 + 章节目录」就是「所看章节」的精华版，且官方 API 合法、稳定、不会被封。
  - 这正是插件「基于所看章节整理、非模型凭空生成」的本质。

获取免费 key：https://weread.qq.com/r/weread-skills  （格式 wrk-xxxxxxxx）
无 key 时返回 mock 演示数据，保证本机无 key 也能跑通闭环。
"""
import hashlib
import json
import os
import re
import urllib.error
import urllib.request

GATEWAY = "https://i.weread.qq.com/api/agent/gateway"
SKILL_VERSION = "1.0.4"


def _call(api_name: str, **params):
    """调官方网关。返回 dict；无 key 返回 None；网络/业务错误抛异常。"""
    key = os.environ.get("WEREAD_API_KEY")
    if not key:
        return None
    body = {"api_name": api_name, "skill_version": SKILL_VERSION}
    body.update(params)
    req = urllib.request.Request(
        GATEWAY,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("errcode") not in (None, 0):
        raise RuntimeError(f"{api_name} errcode={data.get('errcode')}: {data.get('errmsg')}")
    return data


# ---------- 微信读书 web reader 章节跳转 URL 编码（与官方 encodeWeReadId 一致） ----------
def _encode_we_read_id(value: str) -> str:
    """复刻官方 encodeWeReadId：md5 + 分块十六进制，产出 /web/reader/{id} 的 id 段。"""
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()
    if value.isdigit():
        chunks = [format(int(value[i : i + 9]), "x") for i in range(0, len(value), 9)]
        kind = "3"
    else:
        chunks = [format(ord(c), "x") for c in value]
        kind = "4"
    encoded = f"{digest[:3]}{kind}2{digest[-2:]}"
    encoded += "g".join(f"{len(c):02x}{c}" for c in chunks)
    if len(encoded) < 20:
        encoded += digest[: 20 - len(encoded)]
    return f"{encoded}{hashlib.md5(encoded.encode('utf-8')).hexdigest()[:3]}"


def _chapter_url(book_id: str, chapter_uid) -> str:
    return (
        "https://weread.qq.com/web/reader/"
        + _encode_we_read_id(str(book_id))
        + "k"
        + _encode_we_read_id(str(chapter_uid))
    )


# ---------- 整理：目录 + 划线 + 想法 -> 本书素材 ----------
def _assemble(book_title, chapters, highlights, thoughts, mock=False, book_id=None):
    ch_map = {c.get("chapterUid"): c.get("title", "") for c in chapters}
    by_ch = {}
    for h in highlights:
        by_ch.setdefault(h.get("chapterUid"), []).append(h.get("markText", ""))
    th_by_ch = {}
    for t in thoughts:
        name = t.get("chapterName") or t.get("chapterUid")
        th_by_ch.setdefault(name, []).append(t.get("content", ""))

    lines = []
    for ch in chapters:
        uid = ch.get("chapterUid")
        title = ch.get("title", "")
        lines.append(f"【{title}】")
        for m in by_ch.get(uid, []):
            lines.append(f"> {m}")
        for th in th_by_ch.get(title, []):
            lines.append(f"想法：{th}")
        lines.append("")
    source_text = "\n".join(lines).strip()

    chapters_out = []
    for c in chapters:
        uid = c.get("chapterUid")
        chapters_out.append({
            "chapterUid": uid,
            "title": c.get("title"),
            "chapter_url": _chapter_url(book_id, uid) if book_id else "",
        })
    return {
        "ok": True,
        "mock": mock,
        "book_id": book_id,
        "book_title": book_title,
        "chapter_count": len(chapters),
        "highlight_count": len(highlights),
        "thought_count": len(thoughts),
        "chapters": chapters_out,
        "highlights": [{"chapterUid": h.get("chapterUid"), "markText": h.get("markText")} for h in highlights],
        "thoughts": [{"chapterName": t.get("chapterName"), "content": t.get("content")} for t in thoughts],
        "source_text": source_text,
    }


def _mock_book(book_id):
    """无 key 时的演示数据：一本书的划线样例（经济学）。"""
    chapters = [
        {"chapterUid": 1, "title": "第一章 稀缺与选择"},
        {"chapterUid": 2, "title": "第二章 成本与收益"},
    ]
    highlights = [
        {"markText": "资源有限而欲望无限，这是经济学的起点。", "chapterUid": 1},
        {"markText": "机会成本是你为选择某一方案而放弃的最佳替代方案的价值。", "chapterUid": 1},
        {"markText": "理性决策要求比较边际收益与边际成本。", "chapterUid": 1},
        {"markText": "市场通过价格信号协调无数个体的分散决策。", "chapterUid": 2},
        {"markText": "存在外部性时，政府干预可能改善效率。", "chapterUid": 2},
    ]
    thoughts = [
        {"content": "机会成本这个概念彻底改变了我看选择的视角。", "chapterName": "第一章 稀缺与选择"},
    ]
    out = _assemble("经济学通识（演示）", chapters, highlights, thoughts, mock=True, book_id=None)
    out["note"] = "未配置 WEREAD_API_KEY，返回演示数据。去 https://weread.qq.com/r/weread-skills 领取免费 key。"
    return out


def resolve_book_id(raw_id: str) -> tuple[str | None, str]:
    """把前端传来的 book_id（可能是 deepLink 的 v 值）解析为官方 API 用的数字 bookId。

    微信读书网页阅读 URL（/web/reader/xxx）里的 xxx 是 deepLink 参数 v，
    官方 API 需要书架里对应的数字 bookId。我们用 /shelf/sync 做映射。
    返回 (numeric_id, note)；解析失败返回 (None, 原因)。
    """
    raw = (raw_id or "").strip()
    if not raw:
        return None, "未提供 bookId"
    # 已经是纯数字，直接可用
    if raw.isdigit():
        return raw, ""
    # 从 URL 或 deepLink 中提取 v 参数
    v = raw
    m = re.search(r"[?&]v=([A-Za-z0-9_-]+)", raw)
    if m:
        v = m.group(1)
    # 调书架做映射
    shelf = _call("/shelf/sync") or {}
    books = shelf.get("books") or []
    for b in books:
        deep = b.get("deepLink") or ""
        if v in deep or deep.endswith(v):
            return str(b.get("bookId")), f"已从书架解析为数字 bookId {b.get('bookId')}"
    # 兜底：如果 raw 就是数字 bookId 但带了前后缀，再尝试一次
    m2 = re.search(r"\b(\d{5,})\b", raw)
    if m2:
        return m2.group(1), ""
    return None, f"书架中未找到与「{v[:20]}…」匹配的书，请确认这本书已在微信读书书架里"


def load_book(book_id: str) -> dict:
    """拉取本书划线 + 章节目录 + 想法，整理成可用素材。

    无 key / 出错 -> 自动回退 mock，前端不崩。
    """
    if not os.environ.get("WEREAD_API_KEY"):
        return _mock_book(book_id)
    try:
        numeric_id, resolve_note = resolve_book_id(book_id)
        if numeric_id is None:
            res = _mock_book(book_id)
            res["note"] = f"解析失败：{resolve_note}。回退演示数据。"
            return res

        bm = _call("/book/bookmarklist", bookId=numeric_id) or {}
        ci = _call("/book/chapterinfo", bookId=numeric_id) or {}
        rv = _call("/review/list/mine", bookid=numeric_id, count=20) or {}

        book = bm.get("book") or {}
        book_title = book.get("title") or (ci.get("book") or {}).get("title") or "本书"
        chapters = ci.get("chapters") or bm.get("chapters") or []
        highlights = bm.get("updated") or []
        thoughts = rv.get("reviews") or []

        out = _assemble(book_title, chapters, highlights, thoughts, mock=False, book_id=numeric_id)
        out["note"] = f"已用微信读书官方 API 载入真实划线。{resolve_note}".strip()
        return out
    except Exception as e:
        res = _mock_book(book_id)
        res["note"] = f"API 调用失败（{e}），回退演示数据。"
        return res
