/*
 * 微信读书插件 · 读厚（v0.1 最小闭环）
 * 在 weread.qq.com 注入右侧固定面板，监听划词，调用本地 Agent 后端做深度搜索，
 * 展示带引用的解释。Plasmo 默认将 content script UI 包裹在 Shadow DOM 中隔离样式。
 */
import { useEffect, useState } from "react"
import type { PlasmoCSConfig } from "plasmo"
import "./style.css"

export const config: PlasmoCSConfig = {
  matches: ["https://weread.qq.com/*"],
}

const API = "http://127.0.0.1:8000/api/deep-search"

function Index() {
  const [text, setText] = useState("")
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  // 监听划词：选中书中文字后自动填入查询框
  useEffect(() => {
    const onUp = () => {
      const t = window.getSelection()?.toString().trim()
      if (t && t.length > 2) setText(t)
    }
    document.addEventListener("mouseup", onUp)
    return () => document.removeEventListener("mouseup", onUp)
  }, [])

  const run = async () => {
    if (!text) return
    setLoading(true)
    setResult(null)
    try {
      const r = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, context: "" }),
      })
      setResult(await r.json())
    } catch (e) {
      setResult({ answer: "连接后端失败，请确认 agent 已启动在 127.0.0.1:8000", claims: [] })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="wrs-panel">
      <div className="wrs-header">读厚 · 深度搜索</div>
      <div className="wrs-query">{text || "选中书中文字后点击搜索"}</div>
      <button className="wrs-btn" disabled={!text || loading} onClick={run}>
        {loading ? "检索中…" : "深度搜索"}
      </button>

      {result && (
        <div className="wrs-result">
          <p className="wrs-answer">{result.answer}</p>
          <ul className="wrs-claims">
            {result.claims?.map((c: any, i: number) => (
              <li key={i}>
                <a href={c.source} target="_blank" rel="noreferrer">
                  {c.claim}
                </a>
                <span className="wrs-conf">置信 {c.confidence}</span>
              </li>
            ))}
          </ul>
          <div className="wrs-check">
            自评相关性 {result.self_check?.score}/5
            {result.mock ? " · 离线演示" : ""}
          </div>
        </div>
      )}
    </div>
  )
}

export default Index
