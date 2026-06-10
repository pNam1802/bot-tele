"""
summarizer.py — Tóm tắt tin tức AI bằng OpenAI API.
"""

import logging
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

PROMPT_VI = """\
Bạn là một curator tin tức AI chuyên nghiệp. Dưới đây là danh sách các bài viết/tin tức AI mới nhất hôm nay.

Hãy tạo một bản tin Telegram ngắn gọn, hấp dẫn theo định dạng:

🤖 *Bản Tin AI Hôm Nay*

📌 Tóm tắt 3-5 điểm nổi bật nhất:
• [emoji phù hợp] **[Tiêu đề ngắn]** — [1-2 câu tóm tắt]... [nguồn](url)

💡 *Điểm đáng chú ý:* [1 câu tổng kết xu hướng nổi bật]

Quy tắc:
- Tổng dưới 1500 ký tự
- Ưu tiên bài có score cao
- Dùng Markdown hợp lệ cho Telegram (không dùng # headings)
- Comment bằng tiếng Việt
- Chỉ chọn bài thực sự liên quan AI/ML

Danh sách bài:
{articles}
"""

PROMPT_EN = """\
You are a professional AI news curator. Below is a list of today's latest AI articles/news.

Create a concise, engaging Telegram newsletter in this format:

🤖 *AI News Today*

📌 Top 3-5 highlights:
• [relevant emoji] **[Short title]** — [1-2 sentence summary]... [source](url)

💡 *Key trend:* [1 sentence summarizing the main trend]

Rules:
- Total under 1500 characters
- Prioritize high-score articles
- Use valid Telegram Markdown (no # headings)
- Only include genuinely AI/ML related articles

Article list:
{articles}
"""


class Summarizer:
    def __init__(self, config) -> None:
        self.config = config
        self.client = AsyncOpenAI(api_key=config.openai_api_key)

    async def summarize(self, articles: list[dict]) -> str:
        """Tóm tắt danh sách bài → chuỗi markdown cho Telegram."""
        if not articles:
            return "⚠️ Hôm nay không tìm được tin tức AI nào phù hợp."

        # Format danh sách bài thành text cho prompt
        articles_text = self._format_articles_for_prompt(articles)

        # Chọn ngôn ngữ prompt
        template = PROMPT_VI if self.config.summary_language == "vi" else PROMPT_EN
        prompt = template.format(articles=articles_text)

        try:
            logger.info(f"🤖 Đang gọi OpenAI ({self.config.openai_model})...")
            response = await self.client.chat.completions.create(
                model=self.config.openai_model,
                messages=[
                    {"role": "system", "content": "You are a helpful AI news curator."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=800,
                temperature=0.7,
            )
            summary = response.choices[0].message.content.strip()
            logger.info(f"✅ OpenAI trả về {len(summary)} ký tự")
            return summary

        except Exception as e:
            logger.error(f"❌ OpenAI lỗi: {e} — dùng fallback")
            return self._fallback_summary(articles)

    def _format_articles_for_prompt(self, articles: list[dict]) -> str:
        """Chuyển list articles thành text ngắn gọn cho prompt."""
        lines = []
        for i, a in enumerate(articles, 1):
            score_str = f" [score: {a['score']}]" if a.get("score") else ""
            title = (a.get("title") or "Không có tiêu đề")[:120]
            url = a.get("url", "")
            source = a.get("source", "?")
            lines.append(f"{i}. [{source}]{score_str} {title} — {url}")
        return "\n".join(lines)

    def _fallback_summary(self, articles: list[dict]) -> str:
        """Tạo bản tin thủ công khi OpenAI không khả dụng."""
        if self.config.summary_language == "vi":
            header = "🤖 *Bản Tin AI Hôm Nay* _(bản dự phòng)_\n\n📌 Top bài nổi bật:\n"
            footer = "\n\n_⚠️ Tóm tắt AI tạm thời không khả dụng. Đây là danh sách thủ công._"
        else:
            header = "🤖 *AI News Today* _(fallback mode)_\n\n📌 Top articles:\n"
            footer = "\n\n_⚠️ AI summarization temporarily unavailable. Manual list._"

        top5 = articles[:5]
        lines = []
        for a in top5:
            title = (a.get("title") or "")[:80]
            url = a.get("url", "")
            source = a.get("source", "?")
            lines.append(f"• [{source}] [{title}]({url})")

        return header + "\n".join(lines) + footer
