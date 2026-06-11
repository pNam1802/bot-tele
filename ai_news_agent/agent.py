"""
agent.py — Entry point: pipeline orchestration + scheduler.

Cách chạy:
  # Chạy ngay 1 lần (dùng cho CI/test):
  RUN_NOW=true python agent.py

  # Chạy daemon, tự gửi theo lịch:
  python agent.py
"""

import asyncio
import logging
import sys
from datetime import datetime

from config import Config
from core.collector import DataCollector
from core.seen_store import SeenStore
from core.summarizer import Summarizer
from core.telegram_sender import TelegramSender

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


# ── Pipeline chính ────────────────────────────────────────────────────────────

async def run_daily_briefing(config: Config) -> None:
    """Pipeline: collect → summarize → send."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    logger.info(f"🚀 Bắt đầu bản tin AI lúc {now}")

    collector = DataCollector(config)
    summarizer = Summarizer(config)
    sender = TelegramSender(config)

    # 0️⃣ Nạp lịch sử tin đã gửi (để tránh trùng)
    seen = SeenStore(config.seen_store_path, retention=config.seen_retention)
    seen.load()

    # 1️⃣ Thu thập (loại sẵn bài đã gửi trước đó)
    logger.info("📡 Bước 1: Thu thập tin tức...")
    try:
        articles = await collector.collect_all(exclude_urls=seen.seen_urls())
    except Exception as e:
        logger.error(f"❌ Thu thập thất bại hoàn toàn: {e}")
        await sender.send(f"⚠️ *Bản tin AI* — Lỗi thu thập tin tức: {e}")
        return

    if not articles:
        logger.warning("⚠️ Không có bài MỚI nào sau khi lọc.")
        await sender.send("⚠️ *Bản tin AI* — Không có tin AI mới kể từ lần gửi trước.")
        return

    # 2️⃣ Tóm tắt
    logger.info(f"✍️  Bước 2: Tóm tắt {len(articles)} bài...")
    try:
        summary = await summarizer.summarize(articles)
    except Exception as e:
        logger.error(f"❌ Tóm tắt thất bại: {e}")
        summary = f"⚠️ Tóm tắt lỗi: {e}\n\nTop 3 bài:\n"
        for a in articles[:3]:
            summary += f"• [{a['title'][:60]}]({a['url']})\n"

    # 3️⃣ Gửi
    logger.info("📤 Bước 3: Gửi về Telegram...")
    try:
        await sender.send(summary)
        logger.info("🎉 Gửi bản tin thành công!")
    except Exception as e:
        logger.error(f"❌ Gửi Telegram thất bại: {e}")
        raise

    # 4️⃣ Đánh dấu đã gửi + lưu lịch sử (chỉ sau khi gửi OK)
    seen.mark_sent(articles)
    seen.save()


# ── Main ──────────────────────────────────────────────────────────────────────

async def main() -> None:
    config = Config()

    # Validate secrets trước khi làm gì
    try:
        config.validate()
    except ValueError as e:
        logger.error(str(e))
        sys.exit(1)

    if config.run_now:
        # Chạy ngay 1 lần rồi thoát (dùng cho GitHub Actions và test)
        logger.info("⚡ RUN_NOW=true — chạy ngay và thoát")
        await run_daily_briefing(config)
    else:
        # Chạy daemon với scheduler
        try:
            from apscheduler.schedulers.asyncio import AsyncIOScheduler
        except ImportError:
            logger.error("❌ apscheduler chưa được cài: pip install apscheduler")
            sys.exit(1)

        scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")
        scheduler.add_job(
            run_daily_briefing,
            "cron",
            hour=config.schedule_hour,
            minute=0,
            args=[config],
            id="daily_briefing",
        )
        scheduler.start()
        logger.info(
            f"⏰ Scheduler khởi động — sẽ gửi lúc {config.schedule_hour:02d}:00 giờ VN mỗi ngày"
        )
        logger.info("   Nhấn Ctrl+C để dừng.")

        try:
            # Giữ event loop sống
            while True:
                await asyncio.sleep(3600)
        except (KeyboardInterrupt, SystemExit):
            logger.info("👋 Đang tắt scheduler...")
            scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
