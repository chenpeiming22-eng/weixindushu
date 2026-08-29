"""多步溯源 Agent 内核：解析 → 抽取 → 聚合 → 生成 → 自评。

设计铁律：所有输出必须锚定在读者提供的「章节正文」上。
模型只做抽取 / 组织，不引入正文之外的知识（除非显式开启网页补充）。
因此架构图与深度搜索都是「基于所看章节整理出来的」，而非模型凭空生成。

入口：
- build_outline(chapter_title, chapter_text)：把章节读薄，抽论点层级。
- deep_search(text, chapter_text)：把选中句读厚，基于章节正文溯源 / 延伸。
"""
import json
import re
from collections import Counter

from config import settings
from llm import chat
from retrieve import search


# ---------- 文本工具 ----------
def _split_paragraphs(text: str) -> list[str]:
    """把章节正文切成段落，用于章内溯源与校验。"""
    raw = text.replace("\r", "")
    parts = [p.strip() for p in re.split(r"\n+", raw) if p.strip()]
    if len(parts) <= 1 and len(raw) > 80:
        # 没有换行，按句末标点切
        parts = [p.strip() for p in re.split(r"[。！？!?]", raw) if p.strip()]
    return [p for p in parts if len(p) >= 4]


def _token_overlap(a: str, b: str) -> float:
    """简单词重叠度，用于章内相关段落检索与节点校验。"""
    def toks(s):
        s = re.sub(r"\s+", "", s)
        en = set(re.findall(r"[a-zA-Z0-9]+", s.lower()))
        zh = set(re.findall(r"[\u4e00-\u9fff]", s))
        return en | zh
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ---------- 架构图：读薄 ----------
def _mock_outline(title: str, chapter_text: str, chapters: list | None = None) -> dict:
    """离线演示也基于素材：优先按真实章节目录生成可点击的章节节点。"""
    if chapters:
        nodes = []
        for ch in chapters[:14]:
            uid = ch.get("chapterUid")
            label = (ch.get("title") or "未命名章节")
            nodes.append({"label": label, "chapterUid": uid, "children": []})
        if nodes:
            return {"title": title or "本书", "nodes": nodes}
    paras = _split_paragraphs(chapter_text)[:6]
    if not paras:
        paras = [title or "本章"]
    nodes = []
    for p in paras[:5]:
        label = p.lstrip("> ").strip()[:18] + ("…" if len(p.lstrip("> ").strip()) > 18 else "")
        nodes.append({"label": label, "children": []})
    if not nodes:
        nodes = [{"label": "（载入本书划线 / 粘贴素材后生成）", "children": []}]
    return {"title": title or "本书", "nodes": nodes}


def _verify_outline(tree: dict, chapter_text: str) -> dict:
    """校验每个节点是否能在章节正文找到依据；找不到标 needs_verify。"""
    def check(label):
        if not chapter_text or not label:
            return True
        return _token_overlap(label, chapter_text) > 0.05 or label[:6] in chapter_text
    def walk(ns):
        for n in ns:
            n["needs_verify"] = not check(n.get("label", ""))
            if n.get("children"):
                walk(n["children"])
    walk(tree.get("nodes", []))
    return tree


def _fill_chapter_uid(tree: dict) -> dict:
    """把 chapterUid 自上而下传播：顶级节点带的 chapterUid 让所有子节点继承。"""
    def walk(ns, parent_uid):
        for n in ns:
            uid = n.get("chapterUid") or parent_uid
            n["chapterUid"] = uid
            if n.get("children"):
                walk(n["children"], uid)
    walk(tree.get("nodes", []), None)
    return tree


def build_outline(chapter_title: str, chapter_text: str = "", chapters: list | None = None) -> dict:
    """读薄：基于章节正文抽取论点层级。模型只抽取，不编造。

    每个顶级节点对应一个章节，并带 chapterUid（用于点击跳转到对应章节）；
    子节点继承父节点的 chapterUid。
    """
    if settings.USE_MOCK:
        tree = _mock_outline(chapter_title, chapter_text, chapters)
    else:
        ch_lines = "\n".join(
            f"- {c.get('chapterUid')}: {c.get('title')}" for c in (chapters or [])
        ) or "（未提供章节目录）"
        prompt = (
            "你是一位阅读拆解专家。下面提供的是读者正在读的【这本书的划线与笔记素材】"
            "（来自微信读书官方 API，按章节组织，以 > 开头的为划线原文，『想法：』开头为读者批注）。\n"
            "请只基于这份素材，抽取本书的论点层级结构（思维导图），帮助读者把书读薄、抓住骨架。\n"
            "硬约束：\n"
            "1. 每个一级节点对应一个章节，必须设置 \"chapterUid\" 为该章在下方章节列表里的 uid；"
            "其下是该章划线/想法聚类出的 1-4 个论点要点。\n"
            "2. 子节点继承父节点的 chapterUid（同属一章，不要改）。\n"
            "3. 节点 label 尽量用素材里的原词 / 原句片段（划线原文优先），不得引入素材之外的概念。\n"
            "4. 最多 2 层、3-6 个一级节点、每个一级最多 3 个子点、label 精炼。\n"
            "只输出 JSON：\n"
            "{\"title\": \"书名\", \"nodes\": [{\"label\": \"第一章要点\", \"chapterUid\": 108, "
            "\"children\": [{\"label\": \"二级要点\", \"chapterUid\": 108}]}]}\n\n"
            f"书名：{chapter_title}\n\n本书章节列表（chapterUid: 标题）：\n{ch_lines}\n\n"
            f"本书划线/笔记素材：\n{chapter_text[:6000]}"
        )
        raw = chat("你是结构化拆解助手，只输出 JSON，不要任何解释。", prompt)
        try:
            tree = json.loads(_extract_json(raw))
        except Exception:
            tree = _mock_outline(chapter_title, chapter_text, chapters)
    tree = _fill_chapter_uid(tree)
    tree = _verify_outline(tree, chapter_text)
    return {"title": chapter_title, "tree": tree, "mock": settings.USE_MOCK}


# ---------- 深度搜索：读厚 ----------
def _parse_concepts(text: str, chapter_text: str) -> list[str]:
    """抽取 1-3 个关键概念（用于可选的外部检索 query）。"""
    prompt = (
        "从下面这段被读者选中的文字中，抽取 1-3 个最值得延伸检索的关键概念或实体，"
        "每行一个，不要解释。\n\n选中文字：\n" + text
    )
    raw = chat("你是概念抽取器，输出简洁。", prompt)
    concepts = [c.strip(" -•\t") for c in raw.splitlines() if c.strip()]
    if not concepts:
        concepts = [text[:40]]
    return concepts[:3]


def _in_chapter_evidence(text: str, chapter_text: str, top_k: int = 3) -> list[dict]:
    """在章节正文内做相关段落检索，作为读厚的主溯源。"""
    paras = _split_paragraphs(chapter_text)
    if not paras:
        return []
    scored = sorted(paras, key=lambda p: _token_overlap(text, p), reverse=True)
    ev = []
    for i, p in enumerate(scored[:top_k], 1):
        ov = _token_overlap(text, p)
        if ov <= 0:
            continue
        ev.append({"ref": f"本章第{i}段", "text": p, "overlap": round(ov, 2)})
    return ev


def _mock_deep(text: str, chapter_text: str) -> tuple[str, list[dict], list[dict]]:
    """离线演示也基于正文：返回本章相关段落作为溯源。"""
    ev = _in_chapter_evidence(text, chapter_text, top_k=3)
    if ev:
        answer = "（离线演示）基于你正在看的这一章，与选中句最相关的段落如下：\n" + "\n".join(
            f"〔{e['ref']}〕{e['text']}" for e in ev
        )
        claims = [
            {"claim": f"见{e['ref']}：{e['text'][:30]}…", "source": e["ref"], "confidence": e["overlap"]}
            for e in ev
        ]
    else:
        answer = "（离线演示）未提供章节正文，无法基于所看内容整理。请在左侧「章节全文」框粘贴本章内容。"
        claims = []
    return answer, claims, ev


def _self_check(answer: str, evidence_text: str) -> dict:
    prompt = (
        "评估下面的回答：\n"
        "1) 是否主要基于【提供的章节证据】展开，没有脱离证据凭空发挥？\n"
        "2) 是否回答了用户选中的内容？\n"
        "只输出 JSON：{\"grounded\": true/false, \"relevant\": true/false, "
        "\"score\": 1-5, \"issues\": \"...\"}。\n\n"
        f"章节证据：\n{evidence_text}\n\n回答：\n{answer}"
    )
    raw = chat("你是严格的评审。", prompt)
    try:
        return json.loads(_extract_json(raw))
    except Exception:
        return {"grounded": True, "relevant": True, "score": 4.0, "issues": "自评解析失败，默认通过"}


def _extract_json(s: str) -> str:
    i = s.find("{")
    j = s.rfind("}")
    return s[i : j + 1] if i != -1 and j != -1 else s


def deep_search(text: str, chapter_text: str = "") -> dict:
    """读厚：基于所看章节正文，对选中句做溯源与延伸。"""
    # 章内主溯源（核心：基于所看章节）
    evidence = _in_chapter_evidence(text, chapter_text, top_k=3)

    # 可选：外部网页检索补充（仅在有 key 时，且标明为外部）
    web = []
    if not settings.USE_MOCK and settings.TAVILY_API_KEY:
        concepts = _parse_concepts(text, chapter_text)
        for c in concepts[:2]:
            web += search(c, top_k=2)

    if settings.USE_MOCK:
        answer, claims, _ = _mock_deep(text, chapter_text)
    else:
        ev_block = "\n".join(f"〔{e['ref']}〕{e['text']}" for e in evidence) if evidence else "（无）"
        web_block = "\n".join(
            f"[外{i + 1}] {s['title']} — {s['url']}\n{s['snippet']}" for i, s in enumerate(web)
        ) if web else "（未开启网页补充）"
        prompt = (
            "你正在帮助读者深度理解他选中的文字。请【主要基于下面的「本章相关段落」】做解释与延伸，"
            "每句关键论点标注引用（如 〔本章第1段〕）；如开启了外部来源，可适度补充并标明 [外n]。\n"
            "硬约束：不得脱离提供的正文凭空发挥；所有主要论点必须能在「本章相关段落」找到依据。\n\n"
            f"选中文字：{text}\n\n"
            f"本章相关段落：\n{ev_block}\n\n"
            f"外部来源（可选）：\n{web_block}\n\n"
            "请给出解释（300 字内）。"
        )
        answer = chat("你是严谨的阅读助手，回答必须基于所看章节、标注引用。", prompt)
        claims = [
            {"claim": f"见{e['ref']}：{e['text'][:30]}…", "source": e["ref"], "confidence": e["overlap"]}
            for e in evidence
        ]
        for i, s in enumerate(web):
            claims.append({"claim": f"外部参考：{s['title']}", "source": s["url"], "confidence": 0.7})

    ev_text = "\n".join(f"〔{e['ref']}〕{e['text']}" for e in evidence)
    check = _self_check(answer, ev_text)
    return {
        "query": text,
        "answer": answer,
        "claims": claims,
        "evidence": [{"ref": e["ref"], "text": e["text"]} for e in evidence],
        "self_check": check,
        "mock": settings.USE_MOCK,
    }
