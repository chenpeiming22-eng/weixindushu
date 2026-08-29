"""全局配置。无 LLM key 时自动进入 mock 模式，保证可演示。"""
import os


class Settings:
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    MODEL: str = os.getenv("MODEL", "gpt-4o-mini")
    TAVILY_API_KEY: str | None = os.getenv("TAVILY_API_KEY")
    # 没 key 就走 mock，保证离线也能跑通闭环
    USE_MOCK: bool = not bool(OPENAI_API_KEY)


settings = Settings()
