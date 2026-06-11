"""
seen_store.py — Lưu danh sách URL bài đã gửi để tránh gửi trùng giữa các lần chạy.

Cách hoạt động:
- Lưu vào file JSON dạng {url: timestamp_iso}.
- Trên GitHub Actions, file này được persist qua actions/cache giữa các lần chạy.
- Mỗi lần chạy: load() → filter_new() để bỏ bài đã gửi → sau khi gửi thành công
  mới mark_sent() + save() để không "đánh dấu đã gửi" cho bài chưa gửi được.
"""

import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class SeenStore:
    def __init__(self, path: str, retention: int = 1000) -> None:
        # path: đường dẫn file JSON; retention: số URL tối đa giữ lại (tránh phình vô hạn)
        self.path = path
        self.retention = retention
        self._seen: dict[str, str] = {}

    def load(self) -> None:
        """Đọc danh sách URL đã gửi từ file (nếu có)."""
        if not os.path.exists(self.path):
            logger.info(f"  📭 Chưa có lịch sử tin đã gửi (file {self.path} chưa tồn tại)")
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._seen = data
            logger.info(f"  📂 Đã nạp {len(self._seen)} URL từ lịch sử")
        except Exception as e:
            logger.warning(f"  ⚠️  Không đọc được lịch sử tin ({e}) — coi như rỗng")
            self._seen = {}

    def seen_urls(self) -> set[str]:
        """Trả về tập URL đã gửi (dùng để truyền vào collector)."""
        return set(self._seen.keys())

    def filter_new(self, articles: list[dict]) -> list[dict]:
        """Trả về các bài có URL CHƯA từng được gửi."""
        fresh = [a for a in articles if a.get("url") and a["url"] not in self._seen]
        skipped = len(articles) - len(fresh)
        if skipped:
            logger.info(f"  🔁 Bỏ {skipped} bài đã gửi trước đó, còn {len(fresh)} bài mới")
        return fresh

    def mark_sent(self, articles: list[dict]) -> None:
        """Đánh dấu các bài này là đã gửi (gọi sau khi gửi Telegram thành công)."""
        now = datetime.now(timezone.utc).isoformat()
        for a in articles:
            url = a.get("url")
            if url:
                self._seen[url] = now

    def save(self) -> None:
        """Ghi danh sách xuống file, cắt bớt còn `retention` URL mới nhất."""
        # Giữ lại N url mới nhất theo timestamp để file không phình mãi
        if len(self._seen) > self.retention:
            items = sorted(self._seen.items(), key=lambda kv: kv[1], reverse=True)
            self._seen = dict(items[: self.retention])

        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._seen, f, ensure_ascii=False, indent=0)
            logger.info(f"  💾 Đã lưu {len(self._seen)} URL vào lịch sử")
        except Exception as e:
            logger.warning(f"  ⚠️  Không lưu được lịch sử tin: {e}")
