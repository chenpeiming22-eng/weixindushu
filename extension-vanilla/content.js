/*
 * 微信读书插件 · 单栏（读薄 · 章节架构图，可点击跳转章节）
 * v0.6 零构建纯 JS 版 · 官方 API 自动载入
 *
 * 产品形态：只保留左栏「读薄」章节架构图，砍掉右栏「读厚」深度搜索。
 *   - 从 URL 提取 bookId（deepLink 的 v）→ 调后端 /api/weread/load（微信读书官方 Skills API）
 *     拉取本书真实划线 + 章节目录 + 想法，自动填入素材框。
 *   - 点「生成架构图」：后端基于本书划线/笔记聚类成论点层级（读薄），每个节点带 chapterUid。
 *   - 架构图节点可点击：展示该章划线/想法详情，并一键跳转到微信读书对应章节
 *     （URL 由后端 generate，前端只需 chapter_url）。
 */

const OUTLINE = "http://127.0.0.1:8000/api/outline";
const WEREAD_LOAD = "http://127.0.0.1:8000/api/weread/load";
const HEALTH = "http://127.0.0.1:8000/health";

let chapterText = "";      // 本书素材（划线/笔记），架构图基于它
let currentLoad = null;    // /api/weread/load 全量返回
let currentBookId = null;  // 数字 bookId
let currentTree = null;    // 最近一次生成的架构图树（用于持久化恢复）

/* ============ 左栏：读薄 · 章节架构图 + 官方 API 自动载入 ============ */
function createOutlinePanel() {
  if (document.getElementById("wrs-host-left")) return;

  const host = document.createElement("div");
  host.id = "wrs-host-left";
  host.style.cssText =
    "position:fixed;left:12px;top:80px;width:376px;max-height:86vh;" +
    "overflow:auto;z-index:2147483646;";
  document.body.appendChild(host);

  const shadow = host.attachShadow({ mode: "open" });
  shadow.innerHTML = `
    <style>
      * { box-sizing: border-box; }
      .panel {
        background:#fff;border:1px solid #e2e2e2;border-radius:12px;
        box-shadow:0 6px 24px rgba(0,0,0,.12);
        font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
        font-size:13px;color:#1a1a1a;padding:12px;
      }
      .header{font-weight:600;color:#0a7d4f;margin-bottom:2px;}
      .status{font-size:11px;color:#666;margin-bottom:8px;line-height:1.5;}
      input[type=text], textarea.cf{
        width:100%;padding:6px 8px;border:1px solid #d0d0d0;border-radius:8px;
        font-size:13px;font-family:inherit;margin-bottom:8px;line-height:1.5;
      }
      textarea.cf{height:80px;resize:vertical;}
      .btn{
        width:100%;padding:8px;background:#0a7d4f;color:#fff;border:none;
        border-radius:8px;cursor:pointer;font-size:13px;margin-bottom:6px;
      }
      .btn.alt{background:#e7f4ee;color:#10301f;}
      .btn.jump{background:#185fa5;margin-top:8px;}
      .btn:disabled{opacity:.6;cursor:not-allowed;}
      #omap{margin-top:10px;border-top:1px solid #eee;padding-top:8px;overflow:auto;}
      .node:hover rect{stroke:#0a7d4f;stroke-width:2;}
      #detail{margin-top:10px;border-top:1px solid #eee;padding-top:8px;
        max-height:42vh;overflow:auto;}
      .d-title{font-weight:600;color:#10301f;margin-bottom:2px;}
      .d-meta{font-size:11px;color:#666;margin-bottom:6px;}
      .d-sub{font-size:11px;color:#0a7d4f;font-weight:600;margin:6px 0 2px;}
      .d-list{margin:0;padding-left:16px;}
      .d-list li{font-size:12px;line-height:1.6;margin-bottom:2px;color:#333;
        white-space:pre-wrap;word-break:break-word;}
      .err{color:#c0392b;font-size:12px;}
      .hint{color:#999;font-size:11px;margin-top:6px;}
      .diag{font-size:11px;color:#444;margin-top:6px;line-height:1.7;
        background:#f6f8fa;padding:6px 8px;border-radius:8px;white-space:pre-wrap;}
    </style>
    <div class="panel">
      <div class="header">读薄 · 章节架构图</div>
      <div class="status" id="ost">点「自动载入本书划线」拉取你的微信读书笔记</div>
      <input type="text" id="bkid" placeholder="本书 bookId（自动提取，可改）"/>
      <input type="text" id="ct" placeholder="书名（自动填入）"/>
      <textarea id="cf" class="cf" placeholder="本书划线素材（自动载入 / 手动粘贴均可；架构图基于它）"></textarea>
      <button class="btn" id="loadbtn">自动载入本书划线</button>
      <button class="btn alt" id="ogen">生成架构图</button>
      <div id="omap"><div class="hint">生成后点击任意节点查看该章划线 / 想法，并跳转章节。</div></div>
      <div id="detail" style="display:none"></div>
      <div class="diag" id="diag">bookId：未识别</div>
      <div class="hint">基于你的真实划线/笔记生成架构图（微信读书官方 API），非模型凭空生成。</div>
    </div>
  `;

  const bkid = shadow.getElementById("bkid");
  const ct = shadow.getElementById("ct");
  const cf = shadow.getElementById("cf");
  const loadbtn = shadow.getElementById("loadbtn");
  const ogen = shadow.getElementById("ogen");
  const omap = shadow.getElementById("omap");
  const detail = shadow.getElementById("detail");
  const diag = shadow.getElementById("diag");

  cf.addEventListener("input", function () { chapterText = cf.value.trim(); });

  const autoId = extractBookId();
  if (autoId) bkid.value = autoId;
  diag.textContent = "bookId：" + (autoId ? autoId : "未识别，请手动填入或确认在读书页");

  loadbtn.addEventListener("click", function () {
    const bid = (bkid.value || "").trim();
    if (!bid) { setOStatus("请先填入本书 bookId", "#c0392b"); return; }
    loadbtn.disabled = true;
    loadbtn.textContent = "载入中…";
    fetch(WEREAD_LOAD, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ book_id: bid }),
    })
      .then(function (resp) { if (!resp.ok) throw new Error("HTTP " + resp.status); return resp.json(); })
      .then(function (d) {
        currentLoad = d;
        currentBookId = d.book_id || null;
        if (d.source_text) { cf.value = d.source_text; chapterText = d.source_text; }
        if (d.book_title) ct.value = d.book_title;
        const mode = d.mock ? "（演示数据）" : "（真实 API）";
        setOStatus(
          "已载入《" + (d.book_title || "") + "》· " + (d.highlight_count || 0) +
          " 条划线 · " + (d.chapter_count || 0) + " 章 " + mode,
          "#1a7f37"
        );
        let dg = "bookId：" + bid + (d.book_id ? " → " + d.book_id : "") +
          " · " + (d.mock ? "演示模式" : "真实 API");
        if (d.note) dg += "\n" + d.note;
        diag.textContent = dg;
        detail.style.display = "none";
        saveBookState();
      })
      .catch(function (e) { setOStatus("载入失败：" + escapeHtml(String(e)), "#c0392b"); })
      .finally(function () { loadbtn.disabled = false; loadbtn.textContent = "自动载入本书划线"; });
  });

  ogen.addEventListener("click", function () {
    const title = (ct.value || "").trim() || "本书";
    if (!chapterText) { setOStatus("请先「自动载入本书划线」或手动粘贴素材", "#c0392b"); return; }
    ct.value = title;
    ogen.disabled = true;
    ogen.textContent = "生成中…";
    const chapters = (currentLoad && currentLoad.chapters) || [];
    fetch(OUTLINE, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chapter_title: title, chapter_text: chapterText, chapters: chapters }),
    })
      .then(function (resp) { if (!resp.ok) throw new Error("HTTP " + resp.status); return resp.json(); })
      .then(function (d) {
        currentTree = d.tree || d;
        renderMindmap(omap, currentTree);
        setOStatus("架构图已生成" + (d.mock ? "（离线演示）" : "（基于本书划线）"), "#1a7f37");
        detail.style.display = "none";
        saveBookState();
      })
      .catch(function (e) { setOStatus("生成失败：" + escapeHtml(String(e)), "#c0392b"); })
      .finally(function () { ogen.disabled = false; ogen.textContent = "生成架构图"; });
  });

  const obs = new MutationObserver(function () {
    if (!document.getElementById("wrs-host-left")) { obs.disconnect(); setTimeout(createOutlinePanel, 300); }
  });
  obs.observe(document.body, { childList: true });

  // 跨跳转持久化：切章 / 刷新 / 新标签后，自动把架构图带回来
  restoreIfSaved();
}

/* ============ 从 URL 提取 bookId（/web/reader/xxx 里的 xxx 是 deepLink v，
   后端用 /shelf/sync 解析成数字 bookId，再生成章节跳转链接） ============ */
function extractBookId() {
  try {
    const href = location.href;
    let m = href.match(/[?&]v=([A-Za-z0-9_-]+)/);
    if (m) return m[1];
    m = href.match(/weread\.qq\.com\/book\/detail\/([A-Za-z0-9_-]+)/);
    if (m) return m[1];
    m = href.match(/weread\.qq\.com\/web\/reader\/([A-Za-z0-9_-]+)/);
    if (m) return m[1];
  } catch (e) {}
  return "";
}

/* ============ 自绘思维导图（节点可点击） ============ */
function renderMindmap(container, data) {
  try {
    const root = { label: data.title || "本书", chapterUid: null, children: data.nodes || [] };
    const ys = { y: 18 };
    assignPos(root, 0, ys);
    const W = computeMaxX(root) + 132;
    const H = ys.y + 22;
    let svg =
      '<svg width="' + W + '" height="' + H +
      '" xmlns="http://www.w3.org/2000/svg" style="font-family:sans-serif;">';
    svg += drawEdges(root);
    svg += drawNodes(root);
    svg += "</svg>";
    container.innerHTML = svg;
    container.querySelectorAll("g.node").forEach(function (g) {
      g.addEventListener("click", function () {
        showDetail(g.getAttribute("data-uid"), g.getAttribute("data-label"));
      });
    });
  } catch (e) {
    container.innerHTML = '<div class="err">架构图渲染失败：' + escapeHtml(String(e)) + "</div>";
  }
}
function assignPos(node, depth, ys) {
  node.x = 12 + depth * 130;
  if (!node.children || node.children.length === 0) { node.y = ys.y; ys.y += 34; }
  else {
    for (const c of node.children) assignPos(c, depth + 1, ys);
    node.y = (node.children[0].y + node.children[node.children.length - 1].y) / 2;
  }
}
function computeMaxX(node) {
  let m = node.x;
  if (node.children) for (const c of node.children) m = Math.max(m, computeMaxX(c));
  return m;
}
function drawEdges(node) {
  let s = "";
  if (node.children) {
    for (const c of node.children) {
      s += '<line x1="' + (node.x + 120) + '" y1="' + (node.y + 12) +
        '" x2="' + c.x + '" y2="' + (c.y + 12) + '" stroke="#b8c4d0" stroke-width="1.5"/>';
      s += drawEdges(c);
    }
  }
  return s;
}
function drawNodes(node) {
  const isRoot = node.x === 12;
  const fill = isRoot ? "#0a7d4f" : "#e7f4ee";
  const fg = isRoot ? "#fff" : "#10301f";
  const uid = node.chapterUid != null ? node.chapterUid : "";
  let s = '<g class="node" data-uid="' + escapeAttr(String(uid)) +
    '" data-label="' + escapeAttr(node.label || "") + '" style="cursor:pointer">';
  s += '<rect x="' + node.x + '" y="' + node.y +
    '" width="120" height="24" rx="6" fill="' + fill + '"/>' +
    '<text x="' + (node.x + 60) + '" y="' + (node.y + 15) +
    '" font-size="11" fill="' + fg + '" text-anchor="middle">' +
    escapeHtml(trunc(node.label, 9)) + "</text></g>";
  if (node.children) for (const c of node.children) s += drawNodes(c);
  return s;
}
function trunc(s, n) { s = s || ""; return s.length > n ? s.slice(0, n) + "…" : s; }

/* ============ 节点详情 + 章节跳转 ============ */
function showDetail(uid, label) {
  const detail = panelShadow().getElementById("detail");
  if (!detail) return;
  const load = currentLoad;
  if (!load) { detail.style.display = "block"; detail.innerHTML = '<div class="hint">请先「自动载入本书划线」。</div>'; return; }

  // 根节点：本书总览
  if (uid === "" || uid == null) {
    let html = '<div class="d-title">' + escapeHtml(load.book_title || "本书") + '</div>';
    html += '<div class="d-meta">' + (load.chapter_count || 0) + ' 章 · ' +
      (load.highlight_count || 0) + ' 条划线 · ' + (load.thought_count || 0) + ' 条想法</div>';
    html += '<div class="hint">点击具体章节节点查看该章划线并跳转。</div>';
    detail.style.display = "block";
    detail.innerHTML = html;
    return;
  }

  const ch = (load.chapters || []).find(function (c) { return String(c.chapterUid) === String(uid); });
  if (!ch) { detail.style.display = "block"; detail.innerHTML = '<div class="hint">该节点未关联到具体章节。</div>'; return; }

  const hls = (load.highlights || [])
    .filter(function (h) { return String(h.chapterUid) === String(uid); })
    .map(function (h) { return h.markText; });
  const ths = (load.thoughts || [])
    .filter(function (t) { return (t.chapterName || "") === (ch.title || ""); })
    .map(function (t) { return t.content; });

  let html = '<div class="d-title">' + escapeHtml(ch.title || label) + '</div>';
  html += '<div class="d-meta">' + hls.length + ' 条划线 · ' + ths.length + ' 条想法</div>';
  if (hls.length) {
    html += '<div class="d-sub">划线</div><ul class="d-list">';
    for (const m of hls.slice(0, 40)) html += "<li>" + escapeHtml(m) + "</li>";
    html += "</ul>";
  }
  if (ths.length) {
    html += '<div class="d-sub">想法</div><ul class="d-list">';
    for (const t of ths.slice(0, 20)) html += "<li>" + escapeHtml(t) + "</li>";
    html += "</ul>";
  }
  if (ch.chapter_url) {
    html += '<button class="btn jump" data-jump="' + escapeAttr(ch.chapter_url) + '">在微信读书打开本章 ↗</button>';
  } else {
    html += '<div class="hint">未获取到章节链接（演示模式）。配置 WEREAD_API_KEY 后可用。</div>';
  }
  detail.style.display = "block";
  detail.innerHTML = html;
  const jb = detail.querySelector("[data-jump]");
  if (jb) jb.addEventListener("click", function (ev) {
    ev.preventDefault();
    const url = jb.getAttribute("data-jump");
    // 新标签打开，原标签架构图保持不动
    const a = document.createElement("a");
    a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer";
    (document.body || document.documentElement).appendChild(a);
    a.click();
    a.remove();
  });
}

/* ============ 入口 ============ */
if (window.top === window) {
  window.__wrsReady = true;
  createOutlinePanel();
  fetch(HEALTH)
    .then(function (resp) { return resp.ok; })
    .then(function (ok) {
      setOStatus(ok ? "扩展已加载 · 后端已连接 ✓" : "后端未就绪（请运行 python main.py）");
    })
    .catch(function () {});
}

/* ============ 工具 ============ */
function panelShadow() {
  const host = document.getElementById("wrs-host-left");
  return host ? host.shadowRoot : null;
}
function setOStatus(msg, color) {
  const sh = panelShadow();
  const el = sh && sh.getElementById("ost");
  if (el) { el.textContent = msg; el.style.color = color || "#666"; }
}

/* ============ 跨跳转持久化：让架构图在切章 / 刷新 / 新标签后依然在 ============ */
function bookKey() {
  const v = extractBookId();
  return v ? "wrs_book_" + v : null;
}
function saveBookState() {
  const k = bookKey();
  if (!k) return;
  try {
    const sh = panelShadow();
    const ctEl = sh && sh.getElementById("ct");
    const state = {
      reader_v: extractBookId(),
      bookId: currentBookId,
      book_title: ctEl ? ctEl.value : "",
      source_text: chapterText,
      load: currentLoad,
      tree: currentTree,
      ts: Date.now(),
    };
    localStorage.setItem(k, JSON.stringify(state));
  } catch (e) {}
}
function getBookState() {
  const k = bookKey();
  if (k) {
    try { const s = JSON.parse(localStorage.getItem(k) || "null"); if (s) return s; } catch (e) {}
  }
  // 回退：新标签 URL 带了章节后缀，但包含原 reader_v，用子串匹配找回
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.indexOf("wrs_book_") === 0) {
        const s = JSON.parse(localStorage.getItem(key) || "null");
        if (s && s.reader_v && location.href.indexOf(s.reader_v) !== -1) return s;
      }
    }
  } catch (e) {}
  return null;
}
function restoreIfSaved() {
  const s = getBookState();
  if (!s) return;
  const sh = panelShadow();
  if (!sh) return;
  currentLoad = s.load || null;
  currentBookId = s.bookId || null;
  chapterText = s.source_text || "";
  const cf = sh.getElementById("cf");
  const ct = sh.getElementById("ct");
  const bkid = sh.getElementById("bkid");
  if (cf && s.source_text) cf.value = s.source_text;
  if (ct && s.book_title) ct.value = s.book_title;
  if (bkid) bkid.value = s.bookId || extractBookId();
  setOStatus("已恢复《" + (s.book_title || "") + "》的架构图（切章 / 刷新 / 新标签后仍在）", "#1a7f37");
  if (s.tree) renderMindmap(sh.getElementById("omap"), s.tree);
  const diag = sh.getElementById("diag");
  if (diag) diag.textContent = "bookId：" + (extractBookId() || "") +
    (s.bookId ? " → " + s.bookId : "") + " · 已恢复上次架构图";
}
function escapeHtml(s) {
  return (s || "").replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}
function escapeAttr(s) { return escapeHtml(s); }
