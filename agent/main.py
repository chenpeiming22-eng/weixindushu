"""FastAPI 服务入口。

端点：
  POST /api/deep-search  {text, context} -> 结构化溯源结果
  GET  /health          -> 健康检查

本地运行（debug）：
  python main.py
生产运行：
  uvicorn main:app --host 0.0.0.0 --port 8000
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent_core import deep_search, build_outline
from weread_client import load_book

app = FastAPI(title="Weread Deep-Search Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class DeepSearchReq(BaseModel):
    text: str
    chapter_text: str = ""
    context: str = ""  # 兼容旧字段


class OutlineReq(BaseModel):
    chapter_title: str
    chapter_text: str = ""
    chapters: list = []


class WereadLoadReq(BaseModel):
    book_id: str


@app.post("/api/deep-search")
def api_deep_search(req: DeepSearchReq):
    chapter = req.chapter_text or req.context
    return deep_search(req.text, chapter)


@app.post("/api/outline")
def api_outline(req: OutlineReq):
    return build_outline(req.chapter_title, req.chapter_text, req.chapters)


@app.post("/api/weread/load")
def api_weread_load(req: WereadLoadReq):
    """拉取本书真实划线 + 章节目录 + 想法（微信读书官方 API）。无 key 回退演示数据。"""
    return load_book(req.book_id)


@app.get("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
