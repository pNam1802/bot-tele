"""
telegram_sender.py — Gửi tin nhắn qua Telegram Bot API.
"""

import logging
import httpx

logger = logging.getLogger(__name__)

TELEGRAM_MAX_LENGTH = 4096
CHUNK_SIZE = 4000  # Cắt sớm hơn giới hạn để an toàn


class TelegramSender:
    def __init__(self, config) -> None:
        self.config = config
        self.base_url = f"https://api.telegram.org/bot{config.telegram_bot_token}"

    async def send(self, text: str) -> None:
        """Gửi text tới Telegram, tự chia chunk nếu quá dài."""
        chunks = self._split_message(text)
        logger.info(f"📤 Gửi {len(chunks)} chunk(s) tới Telegram...")

        async with httpx.AsyncClient(timeout=30) as client:
            for i, chunk in enumerate(chunks, 1):
                try:
                    await self._send_chunk(client, chunk, parse_mode="Markdown")
                    logger.info(f"  ✅ Chunk {i}/{len(chunks)} gửi thành công")
                except httpx.HTTPStatusError as e:
                    # Markdown parse lỗi → retry với plain text
                    logger.warning(
                        f"  ⚠️  Markdown lỗi (chunk {i}): {e.response.text} — thử plain text"
                    )
                    try:
                        await self._send_chunk(client, chunk, parse_mode=None)
                        logger.info(f"  ✅ Chunk {i}/{len(chunks)} gửi plain text thành công")
                    except Exception as e2:
                        logger.error(f"  ❌ Gửi plain text cũng thất bại: {e2}")
                        raise
                except Exception as e:
                    logger.error(f"  ❌ Chunk {i} lỗi: {e}")
                    raise

    async def test_connection(self) -> dict:
        """Gọi /getMe để kiểm tra token hợp lệ."""
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{self.base_url}/getMe")
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise ValueError(f"Telegram API trả về lỗi: {data}")
            return data["result"]

    async def _send_chunk(
        self,
        client: httpx.AsyncClient,
        text: str,
        parse_mode: str | None,
    ) -> None:
        payload: dict = {
            "chat_id": self.config.telegram_chat_id,
            "text": text,
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode

        resp = await client.post(f"{self.base_url}/sendMessage", json=payload)
        resp.raise_for_status()

    def _split_message(self, text: str) -> list[str]:
        """Chia message thành các chunk ≤ CHUNK_SIZE, cắt ở dấu xuống dòng."""
        if len(text) <= CHUNK_SIZE:
            return [text]

        chunks = []
        while text:
            if len(text) <= CHUNK_SIZE:
                chunks.append(text)
                break

            # Tìm vị trí cắt gần nhất (ưu tiên dòng mới)
            cut_at = text.rfind("\n", 0, CHUNK_SIZE)
            if cut_at == -1:
                cut_at = CHUNK_SIZE  # không có dòng mới → cắt cứng

            chunks.append(text[:cut_at].strip())
            text = text[cut_at:].strip()

        return [c for c in chunks if c]  # loại bỏ chunk rỗng
