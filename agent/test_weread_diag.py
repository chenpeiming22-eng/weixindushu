"""诊断 OpenWeRead 网关调用，打印完整请求/响应。"""
import json
import os
import ssl
import urllib.error
import urllib.request

KEY = os.environ.get("WEREAD_API_KEY", "")
GATEWAY = "https://i.weread.qq.com/api/agent/gateway"
BOOK_ID = "2bb32ff0813ab6ffcg014315"

print(f"KEY present: {bool(KEY)}")

def call(api_name: str, skill_version: str, **params):
    body = {"api_name": api_name, "skill_version": skill_version}
    body.update(params)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    print(f"\n--- {api_name} (v={skill_version}) ---")
    print(f"Body: {data.decode('utf-8')}")

    req = urllib.request.Request(
        GATEWAY,
        data=data,
        headers={
            "Authorization": f"Bearer {KEY}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
        method="POST",
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            raw = resp.read()
            print(f"HTTP {resp.status}: {raw.decode('utf-8', errors='replace')[:1500]}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"HTTPError {e.code}: {body[:1500]}")
    except Exception as e:
        print(f"Other error: {type(e).__name__}: {e}")

# 尝试不同 skill_version 和 bookId 变体
for v in ["0.1.3", "1.0.1", "1.0.3", "1.0.4", "2.0.0"]:
    call("/store/search", v, keyword="经济学", count=3)

print("\n========== 同一本书不同接口 ==========")
# 可能 bookId 要换成数字 ID？先搜这本书
for v in ["0.1.3", "1.0.3", "1.0.4", "2.0.0"]:
    call("/store/search", v, keyword="经济学通识", count=5)
