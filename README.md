# 微信读书插件 MVP

读薄（章节架构图），单栏嵌在微信读书网页版里。架构图节点可点击查看本章划线/想法，并一键跳转到微信读书对应章节。

> **当前已交付**：v0.1 读厚（划词/手动粘贴 → 本地 Agent 多步溯源 → 右栏带引用解释）+ v0.2 读薄（章节架构图）+ **v0.5 自动载入本书真实划线（微信读书官方开放 Skills API）** + **v0.6 砍掉右栏读厚、架构图可点击跳转章节**。后端内核均自测通过（mock 模式）。

## 目录结构

```
weread-plugin-mvp/
├─ agent/              # 后端：多步溯源 / 架构图 Agent（FastAPI）
│  ├─ agent_core.py    #   工作流编排：解析→检索→聚合→生成→自评 / build_outline
│  ├─ weread_client.py #   微信读书官方开放 Skills API 客户端（划线/目录/想法 + 章节 URL）
│  ├─ llm.py / retrieve.py / config.py / main.py
│  └─ README.md
├─ extension-vanilla/  # 零构建纯 JS 扩展（推荐，加载即用，无需 install/build）
│  ├─ content.js       #   单栏逻辑：左栏架构图 + 自绘 SVG 树 + 节点点击详情/章节跳转
│  ├─ manifest.json / style.css
│  └─ launch-weread-extension.bat   # 一键关 Chrome + 加载扩展 + 开 weread
├─ extension/          # 原 Plasmo 版（需 pnpm 构建，未验证，可选）
├─ MVP技术方案.md / .html
└─ README.md
```

## 快速开始

1. **启动后端**（详见 `agent/README.md`）

   ```bash
   cd agent && pip install -r requirements.txt && python main.py
   ```

   看到 `Uvicorn running on http://127.0.0.1:8000` 即成功。浏览器开 `http://127.0.0.1:8000/health` 应显示 `{"ok":true}`。

2. **加载扩展（零构建版，推荐）**

   - 便捷：双击 `extension-vanilla/launch-weread-extension.bat`（自动关 Chrome、命令行加载最新扩展、打开 weread）。
   - 手动：`chrome://extensions` → 开发者模式 → 加载已解压的扩展程序 → 选 `extension-vanilla/` 文件夹 → 打开 weread 按 `F5`。

3. **使用（核心：基于所看章节，非模型凭空生成）**
   - **左栏「读薄 · 章节架构图」**：左栏自动从 URL 提取本书 `bookId` → 点 **「自动载入本书划线」** → 后端调微信读书官方 API 拉取你的**真实划线 + 章节目录 + 想法**，自动填入「本书素材」框（书名一并填入）→ 点「生成架构图」→ 左栏生成**基于你划线整理**的本书论点思维导图（自绘 SVG，零依赖）。**架构图完全基于你的真实划线/笔记抽取，模型不引入素材外的知识。** 无 key 时返回演示数据；手动粘贴素材也行。
   - **节点可点击**：点架构图任意节点 → 下方详情区展示该章的划线/想法列表，并附「在微信读书打开本章 ↗」按钮，一键跳转到微信读书对应章节（URL 由后端按官方 `encodeWeReadId` 规则生成，免前端加密）。根节点显示全书总览。

   > **为什么用官方 API 而非抓取正文**：微信读书网页版正文是 **Canvas 渲染**（DOM 无文本节点，`getSelection()` 为空，Hook `fillText` 实测调用数=0），纯前端抓正文无解。而用户的**划线 + 笔记 + 章节目录**正是"所看章节"的精华版，且官方开放 Skills API 合法、稳定、不会被封——这比逆向更稳，也契合"基于所看章节整理"的产品本质。
   > **素材来源 = 你这本书在微信读书里的划线/笔记**（经官方 API 拉取）。划词自动填入在微信读书环境下偶发不稳，已降级为「手动粘贴 / 点按钮」可用；不影响演示。

## 环境变量（可选，接入真实能力）

| 变量 | 作用 | 不配会怎样 |
|------|------|------------|
| `OPENAI_API_KEY` | 真实 LLM 调用 | 进入 mock 模式，闭环仍可演示 |
| `OPENAI_BASE_URL` | LLM 端点（默认 `https://api.openai.com/v1`） | 用官方端点 |
| `MODEL` | 模型名（默认 `gpt-4o-mini`） | 用 gpt-4o-mini |
| `TAVILY_API_KEY` | 真实网页检索 | 返回结构真实的占位来源 |
| `WEREAD_API_KEY` | 微信读书官方开放 Skills API（拉取本书真实划线/目录/想法） | 自动载入返回演示数据，深度搜索退化为通用解释 |

> 后端用标准库 `urllib` 直连，接真实 key **无需 `pip install` 任何包**，设好变量重启后端即可。

### Windows 配置（PowerShell / CMD，持久化）

```powershell
# 必填：真实 LLM（不设就一直 mock）
setx OPENAI_API_KEY "sk-你的真实key"

# 选填：真实网页检索（不设则检索结果仍是占位来源，但 LLM 解释是真的）
setx TAVILY_API_KEY "tvly-你的真实key"

# 选填但推荐：微信读书官方 API（拉取本书真实划线/目录/想法，驱动左栏自动载入）
#   免费领取：浏览器打开 https://weread.qq.com/r/weread-skills 登录授权即得 wrk- 格式 key
setx WEREAD_API_KEY "wrk-你的真实key"

# 可选：第三方兼容端点（如 DeepSeek，国内更稳更便宜）
setx OPENAI_BASE_URL "https://api.deepseek.com/v1"
setx MODEL "deepseek-chat"
```

> 设完后**必须重启后端**（`Ctrl+C` 关掉 `python main.py`，重跑 `python main.py`），环境变量才生效。

### 验证是否走真实模式

重启后端后，PowerShell 跑：

```powershell
(Invoke-RestMethod -Uri http://127.0.0.1:8000/api/deep-search -Method Post -ContentType "application/json" -Body '{"text":"什么是机会成本","chapter_text":"资源有限而欲望无限，面对稀缺任何选择都意味着放弃其他可能，这种放弃的最高代价就是机会成本。"}').mock
```

- 返回 `False` → 已接真实 LLM。
- 返回 `True`  → 仍 mock，检查 key 是否设对、后端是否重启。


## 当前进度

- [x] v0.1 后端内核自测跑通（mock 模式，结构化 + 溯源正常）
- [x] v0.1 扩展右栏：深度搜索（手动粘贴/划词 + 带引用结果）
- [x] **v0.2 读薄：左栏章节架构图**（后端 `/api/outline` 已验证 200，前端自绘 SVG 树已写）
- [x] **v0.2.1 自动抽取章节正文**：Hook Canvas `fillText` 重组正文（实测 fillText 调用数=0，微信读书非 Canvas2D 渲染，该路线废弃）
- [x] **v0.5 自动载入本书真实划线（A 路线）**：后端 `weread_client.py` 封装 OpenWeRead 网关（Bearer 鉴权 + 平铺 body），`/api/weread/load` 拉取本书划线+目录+想法；前端从 URL 提取 bookId → 一键载入 → 填入素材框；架构图/深度搜索锚定真实划线。无 key 自动回退演示数据。
- [x] **v0.5.1 修正 bookId 解析**：网页 URL 里的 `v` 是 deepLink 值而非数字 bookId，新增 `resolve_book_id()` 走 `/shelf/sync` 反查，消除 `errcode=-2003`。
- [x] **v0.6 砍掉右栏读厚 · 架构图可点击跳转章节**：只保留左栏读薄；节点带 `chapterUid`，点击展示该章划线/想法并可一键跳转微信读书对应章节（URL 由后端按官方 `encodeWeReadId` 规则生成）。
- [x] **v0.6.1 架构图跨跳转持久化**：载入/生成后写入 `localStorage`（key `wrs_book_<reader_v>`），切章 / 刷新 / 新标签自动恢复架构图。
- [x] **v0.6.2 修复持久化恢复失效**：`restoreIfSaved()` 调用了 `createOutlinePanel()` 内的局部 `setOStatus()`，作用域不可见导致 `ReferenceError`；已将其提到顶层。
- [ ] v0.3 闭环：导出到个人知识库（Obsidian Markdown）
- [ ] 评估集 benchmark + LLM-judge（可评估体系）

## 设计铁律

- 内核（agent/）不依赖微信读书，可独立运行、可迁移到 Obsidian / 其他阅读器。插件只是入口，不是护城河。
- **所有输出锚定在读者提供的「所看章节素材」上**：素材 = 读者在微信读书的真实划线/笔记（经官方 API 拉取），或手动粘贴。架构图只从素材抽论点层级，深度搜索只在素材内做溯源/延伸，模型不引入素材之外的知识（除非显式开启 `TAVILY_API_KEY` 网页补充）。这是"把书读薄/读厚"的本质，杜绝"大模型凭空生成"。
