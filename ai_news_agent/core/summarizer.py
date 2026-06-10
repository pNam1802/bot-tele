"""
summarizer.py — Tóm tắt tin tức AI bằng OpenAI API.
"""

import logging
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

PROMPT_VI = """\
Bạn là một curator tin tức AI chuyên nghiệp viết bản tin hàng ngày bằng tiếng Việt cho dân kỹ thuật và AI enthusiast.

Dưới đây là danh sách bài viết hôm nay, KÈM THEO nội dung tóm tắt của từng bài. Hãy CHỌN 4-6 bài quan trọng nhất, đọc kỹ nội dung tóm tắt, và viết bản tin theo định dạng:

🤖 *Bản Tin AI Hôm Nay*

Với mỗi bài, viết một mục theo cấu trúc:

[emoji phù hợp] *[Tiêu đề ngắn gọn, dễ hiểu bằng tiếng Việt]*
[Đoạn mô tả 3-5 câu giải thích: (1) chuyện gì đang xảy ra, (2) tại sao điều này quan trọng / ý nghĩa ra sao, (3) ai làm hoặc ai bị ảnh hưởng, (4) có gì mới/khác biệt so với trước. Viết như đang giải thích cho đồng nghiệp — không clickbait, không sáo rỗng.]
[nguồn](url)

(để 1 dòng trống giữa các bài)

💡 *Điểm đáng chú ý hôm nay:* [2-3 câu tổng kết XU HƯỚNG hoặc CHỦ ĐỀ chung nổi lên trong ngày — không nhắc lại bullet phía trên]

QUY TẮC QUAN TRỌNG:
- Mỗi bài PHẢI có 3-5 câu mô tả thực sự, KHÔNG được chỉ dịch lại tiêu đề
- Chỉ dựa vào nội dung tóm tắt được cung cấp, TUYỆT ĐỐI KHÔNG bịa thông tin/số liệu/tên
- Nếu một bài không có đủ nội dung tóm tắt để giải thích chi tiết → BỎ bài đó, chọn bài khác
- Ưu tiên bài có score cao + nội dung phong phú
- Tổng độ dài 2500-3500 ký tự (Telegram cho phép 4096)
- Markdown Telegram: in đậm bằng `*text*` (một dấu sao), link `[text](url)`. KHÔNG dùng `**`, KHÔNG dùng `#`
- Giữ nguyên tên model/sản phẩm/công ty tiếng Anh (GPT-4, Claude, OpenAI, Anthropic, Llama...)
- Dịch các thuật ngữ kỹ thuật phổ thông sang tiếng Việt khi hợp lý

Danh sách bài (định dạng `[nguồn] tiêu đề — url` rồi tới khối `NỘI DUNG: ...`):
{articles}
"""

PROMPT_EN = """\
You are a professional AI news curator writing a daily newsletter for technical/AI enthusiast readers.

Below is today's article list WITH a content excerpt for each. SELECT the 4-6 most important articles, read the excerpts carefully, then write the newsletter in this format:

🤖 *AI News Today*

For each article, write an entry with this structure:

[relevant emoji] *[Clear, descriptive title]*
[A 3-5 sentence paragraph explaining: (1) what's happening, (2) why it matters, (3) who's involved or affected, (4) what's new/different vs. before. Write like you're explaining to a colleague — no clickbait, no fluff.]
[source](url)

(blank line between articles)

💡 *Key takeaway:* [2-3 sentence summary of the overarching TREND or THEME of the day — not a repeat of the bullets above]

CRITICAL RULES:
- Each article MUST have 3-5 real sentences, NOT just a rephrased title
- Base writing strictly on the provided excerpt, NEVER fabricate facts/numbers/names
- If an article lacks enough excerpt content to explain in detail → DROP it, pick another
- Prioritize articles with high score + rich content
- Total length 2500-3500 characters (Telegram allows 4096)
- Telegram Markdown: bold via `*text*` (single asterisk), link `[text](url)`. Do NOT use `**` or `#`

Article list (format: `[source] title — url` followed by `CONTENT: ...` block):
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
                max_tokens=2000,
                temperature=0.6,
            )
            summary = response.choices[0].message.content.strip()
            logger.info(f"✅ OpenAI trả về {len(summary)} ký tự")
            return summary

        except Exception as e:
            logger.error(f"❌ OpenAI lỗi: {e} — dùng fallback")
            return self._fallback_summary(articles)

    def _format_articles_for_prompt(self, articles: list[dict]) -> str:
        """Chuyển list articles thành text giàu ngữ cảnh cho prompt.
        Quan trọng: gửi cả `text` (excerpt) vào để model có nội dung thật để tóm tắt,
        không phải đoán mò từ tiêu đề.
        """
        import re

        def clean_excerpt(raw: str, max_chars: int = 600) -> str:
            if not raw:
                return ""
            # Bỏ HTML tag thô từ RSS summary
            text = re.sub(r"<[^>]+>", " ", raw)
            # Gom whitespace
            text = re.sub(r"\s+", " ", text).strip()
            if len(text) > max_chars:
                text = text[:max_chars].rsplit(" ", 1)[0] + "..."
            return text

        blocks = []
        for i, a in enumerate(articles, 1):
            score_str = f" [score: {a['score']}]" if a.get("score") else ""
            title = (a.get("title") or "Không có tiêu đề")[:200]
            url = a.get("url", "")
            source = a.get("source", "?")
            excerpt = clean_excerpt(a.get("text", ""))

            block = f"{i}. [{source}]{score_str} {title} — {url}"
            if excerpt:
                block += f"\n   NỘI DUNG: {excerpt}"
            else:
                block += f"\n   NỘI DUNG: (không có tóm tắt — chỉ dùng nếu cực kỳ quan trọng)"
            blocks.append(block)

        return "\n\n".join(blocks)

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
