"""
config.py — Đọc và validate toàn bộ cấu hình từ biến môi trường.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    # ── Secrets bắt buộc ────────────────────────────────────────────────────
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    telegram_bot_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", ""))
    telegram_chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", ""))

    # ── Optional API keys ────────────────────────────────────────────────────
    youtube_api_key: str = field(default_factory=lambda: os.getenv("YOUTUBE_API_KEY", ""))

    # ── Settings ─────────────────────────────────────────────────────────────
    schedule_hour: int = field(default_factory=lambda: int(os.getenv("SCHEDULE_HOUR", "8")))
    summary_language: str = field(default_factory=lambda: os.getenv("SUMMARY_LANGUAGE", "vi"))
    run_now: bool = field(
        default_factory=lambda: os.getenv("RUN_NOW", "false").lower() in ("true", "1", "yes")
    )
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    max_articles: int = field(default_factory=lambda: int(os.getenv("MAX_ARTICLES", "20")))

    # File lưu URL đã gửi để tránh tin trùng (persist qua actions/cache trên CI)
    seen_store_path: str = field(
        default_factory=lambda: os.getenv("SEEN_STORE_PATH", "seen_urls.json")
    )
    seen_retention: int = field(
        default_factory=lambda: int(os.getenv("SEEN_RETENTION", "1000"))
    )

    # ── Nguồn RSS ────────────────────────────────────────────────────────────
    rss_feeds: list[dict] = field(default_factory=lambda: [
        {"name": "ArXiv cs.AI",     "url": "https://rss.arxiv.org/rss/cs.AI"},
        {"name": "ArXiv cs.LG",     "url": "https://rss.arxiv.org/rss/cs.LG"},
        {"name": "Towards Data Science", "url": "https://towardsdatascience.com/feed"},
        {"name": "MarkTechPost",    "url": "https://www.marktechpost.com/feed/"},
        {"name": "HuggingFace Blog","url": "https://huggingface.co/blog/feed.xml"},
        {"name": "MIT News AI",     "url": "https://news.mit.edu/topic/artificial-intelligence2/feed"},
        {"name": "VentureBeat AI",  "url": "https://venturebeat.com/category/ai/feed/"},
        {"name": "The Gradient",    "url": "https://thegradient.pub/rss/"},
    ])

    # ── YouTube channels (channel IDs) ────────────────────────────────────────
    youtube_channels: list[dict] = field(default_factory=lambda: [
        {"name": "Two Minute Papers", "id": "UCbfYPyITQ-7l4upoX8nvctg"},
        {"name": "Yannic Kilcher",    "id": "UCZHmQk67mSJgfCCTn7xBfew"},
    ])

    # ── Twitter/X accounts (qua Nitter RSS, không cần API key) ───────────────
    twitter_accounts: list[str] = field(default_factory=lambda: [
        "karpathy",
        "ylecun",
        "AndrewYNg",
        "sama",
    ])

    # ── Từ khóa lọc bài liên quan AI ─────────────────────────────────────────
    ai_keywords: list[str] = field(default_factory=lambda: [
        "ai", "artificial intelligence", "machine learning", "deep learning",
        "neural network", "llm", "large language model", "gpt", "transformer",
        "diffusion", "stable diffusion", "midjourney", "dall-e", "chatgpt",
        "claude", "gemini", "mistral", "llama", "openai", "anthropic", "deepmind",
        "reinforcement learning", "computer vision", "nlp", "natural language",
        "generative ai", "foundation model", "rag", "fine-tuning", "embedding",
        "multimodal", "agent", "autonomous", "robotics", "self-driving",
        "hugging face", "pytorch", "tensorflow", "benchmark", "arxiv",
    ])

    def validate(self) -> None:
        """Raise ValueError nếu thiếu secret bắt buộc."""
        missing = []
        if not self.openai_api_key:
            missing.append("OPENAI_API_KEY")
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.telegram_chat_id:
            missing.append("TELEGRAM_CHAT_ID")

        if missing:
            raise ValueError(
                f"❌ Thiếu biến môi trường bắt buộc: {', '.join(missing)}\n"
                f"   Xem .env.example để biết cách cấu hình."
            )

    @property
    def has_youtube(self) -> bool:
        return bool(self.youtube_api_key)
