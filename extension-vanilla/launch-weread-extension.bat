@echo off
chcp 65001 >nul
echo [微信读书插件] 正在关闭 Chrome 以强制重载最新扩展...
taskkill /IM chrome.exe /F >nul 2>&1
timeout /t 1 /nobreak >nul
echo [微信读书插件] 启动 Chrome 并加载扩展...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --load-extension="E:\worktable\weread-plugin-mvp\extension-vanilla" "https://weread.qq.com"
echo [微信读书插件] 已启动。进任意书按 F5，看右侧面板顶部状态。
pause
