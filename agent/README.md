# Agent 后端 · 多步溯源内核

FastAPI 服务，暴露 `POST /api/deep-search`，接收选中文字 + 上下文，返回结构化带溯源结果。

## 工作流

```
解析(抽概念) → 检索(多源) → 聚合(去重) → 生成(带引用) → 自评(grounded/relevant/score)
```

输出结构：

```json
{
  "query": "选中文字",
  "concepts": ["关键概念"],
  "answer": "解释文本",
  "claims": [{"claim": "...", "source": "https://...", "confidence": 0.6}],
  "self_check": {"grounded": true, "relevant": true, "score": 4.5, "issues": ""},
  "mock": false
}
```

## 本地运行

```bash
cd agent
pip install -r requirements.txt
python main.py          # 默认 127.0.0.1:8000
# 或生产： uvicorn main:app --host 0.0.0.0 --port 8000
```

健康检查：`GET /health`

## 环境变量（可选，接入真实能力）

- `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `MODEL`：真实 LLM 调用。**未配置则自动进入 mock 模式**，不依赖任何 key 也能跑通闭环。
- `TAVILY_API_KEY`：真实网页检索。**未配置则用结构真实的占位来源**演示溯源。

## 自测（无需 key）

```bash
python -c "import json; from agent_core import deep_search; print(json.dumps(deep_search('什么是机会成本？','经济学'), ensure_ascii=False, indent=2))"
```

## 文件

- `config.py` — 配置与 mock 开关
- `llm.py` — LLM 客户端（openai 兼容 + mock）
- `retrieve.py` — 检索（Tavily + mock）
- `agent_core.py` — 多步工作流编排（可独立迁移到任何阅读器）
- `main.py` — FastAPI 入口
