# 微信读书插件 · 扩展（Plasmo）

在 weread.qq.com 注入右侧固定面板，监听划词，调用本地 Agent 后端（127.0.0.1:8000）做深度搜索，展示带引用的解释。

Plasmo 默认将 content script UI 包裹在 Shadow DOM 中，样式不会与微信读书互相污染。

## 本地运行

```bash
cd extension
pnpm install        # 或 npm install
pnpm dev            # 开发模式，生成 build/chrome-mv3-dev
```

打开 Chrome → 扩展程序 → 开发者模式 → 加载已解压的扩展程序 → 选择 `build/chrome-mv3-dev`。

访问 https://weread.qq.com 打开任意书，选中一段文字 → 右侧面板点「深度搜索」。

## 生产构建

```bash
pnpm build          # 生成 build/chrome-mv3-prod，可打包发布
```

## 依赖

- 后端需在 `127.0.0.1:8000` 运行（见 `../agent/README.md`）。
- `package.json` 的 `manifest.host_permissions` 已包含 `weread.qq.com` 与 `127.0.0.1:8000`。

## 下一步（v0.2）

- 左侧加章节架构图面板（read 薄）。
- SPA 路由切换用 `MutationObserver` 重新挂载面板。
- 划词时带上章节上下文（抓取正文 DOM）传给后端。
