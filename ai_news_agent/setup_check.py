"""
setup_check.py — Kiểm tra cấu hình và kết nối trước khi chạy agent.

Cách dùng:
  python setup_check.py
"""

import asyncio
import os
import sys

# Đảm bảo import được config từ cùng thư mục
sys.path.insert(0, os.path.dirname(__file__))
from config import Config
from core.telegram_sender import TelegramSender

TICK = "✅"
CROSS = "❌"
WARN = "⚠️ "


def print_section(title: str) -> None:
    print(f"\n{'─' * 50}")
    print(f"  {title}")
    print(f"{'─' * 50}")


def check_secrets(config: Config) -> bool:
    print_section("🔑 Kiểm tra Secrets")
    ok = True

    required = [
        ("OPENAI_API_KEY",      config.openai_api_key,      True),
        ("TELEGRAM_BOT_TOKEN",  config.telegram_bot_token,  True),
        ("TELEGRAM_CHAT_ID",    config.telegram_chat_id,    True),
    ]
    optional = [
        ("YOUTUBE_API_KEY",     config.youtube_api_key,     False),
    ]

    for name, value, required_flag in required:
        if value:
            masked = value[:4] + "..." + value[-4:] if len(value) > 8 else "***"
            print(f"  {TICK} {name}: {masked}")
        else:
            print(f"  {CROSS} {name}: CHƯA SET (BẮT BUỘC)")
            ok = False

    print()
    for name, value, _ in optional:
        if value:
            masked = value[:4] + "..." if len(value) > 4 else "***"
            print(f"  {TICK} {name}: {masked} (optional)")
        else:
            print(f"  {WARN}{name}: chưa set (optional — nguồn tương ứng sẽ bị bỏ qua)")

    return ok


async def check_telegram(config: Config) -> bool:
    print_section("📱 Kiểm tra kết nối Telegram")
    if not config.telegram_bot_token:
        print(f"  {CROSS} Bỏ qua (TELEGRAM_BOT_TOKEN chưa set)")
        return False

    try:
        sender = TelegramSender(config)
        bot_info = await sender.test_connection()
        username = bot_info.get("username", "?")
        first_name = bot_info.get("first_name", "?")
        print(f"  {TICK} Bot kết nối OK: @{username} ({first_name})")
        print(f"  {TICK} Chat ID: {config.telegram_chat_id}")
        return True
    except Exception as e:
        print(f"  {CROSS} Kết nối thất bại: {e}")
        return False


def check_sources(config: Config) -> None:
    print_section("📡 Nguồn dữ liệu đang bật")
    print(f"  {TICK} HackerNews — luôn bật")
    print(f"  {TICK} RSS Feeds ({len(config.rss_feeds)} nguồn) — luôn bật")

    if config.has_youtube:
        print(f"  {TICK} YouTube ({len(config.youtube_channels)} channels) — đã cấu hình")
    else:
        print(f"  {WARN}YouTube — tắt (cần YOUTUBE_API_KEY)")

    print(f"  {TICK} Twitter/X qua Nitter RSS ({len(config.twitter_accounts)} accounts) — luôn bật")


def check_settings(config: Config) -> None:
    print_section("⚙️  Cài đặt")
    print(f"  Model OpenAI   : {config.openai_model}")
    print(f"  Ngôn ngữ       : {'🇻🇳 Tiếng Việt' if config.summary_language == 'vi' else '🇬🇧 English'}")
    print(f"  Giờ gửi (VN)   : {config.schedule_hour:02d}:00")
    print(f"  Số bài tối đa  : {config.max_articles}")
    print(f"  RUN_NOW        : {config.run_now}")


async def main() -> None:
    print("\n" + "=" * 50)
    print("  🤖 AI News Agent — Setup Check")
    print("=" * 50)

    config = Config()

    secrets_ok = check_secrets(config)
    telegram_ok = await check_telegram(config)
    check_sources(config)
    check_settings(config)

    # ── Kết quả tổng ─────────────────────────────────────────────────────────
    print_section("📋 Kết quả tổng")
    if secrets_ok and telegram_ok:
        print(f"  {TICK} Tất cả OK! Agent sẵn sàng chạy.\n")
        print("  Lệnh tiếp theo:")
        print("    # Chạy thử ngay (gửi 1 bản tin test):")
        print("    RUN_NOW=true python agent.py\n")
        print("    # Chạy daemon (gửi theo lịch mỗi ngày):")
        print("    python agent.py")
    else:
        print(f"  {CROSS} Có vấn đề cần khắc phục:\n")
        if not secrets_ok:
            print("    1. Copy .env.example → .env và điền đủ secrets bắt buộc")
        if not telegram_ok:
            print("    2. Kiểm tra lại TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID")
        print("\n  Xem README.md để biết hướng dẫn chi tiết.")

    print()


if __name__ == "__main__":
    asyncio.run(main())
