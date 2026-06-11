"""
collector.py — Thu thập tin tức AI từ nhiều nguồn song song.

Mỗi bài trả về dict: {"title", "url", "source", "score", "text"}
"""

import asyncio
import logging
from typing import Any

import feedparser
import httpx

logger = logging.getLogger(__name__)

# Danh sách Nitter instances dự phòng
NITTER_INSTANCES = [
    "https://nitter.net",
    "https://nitter.privacydev.net",
    "https://nitter.poast.org",
]


class DataCollector:
    def __init__(self, config) -> None:
        self.config = config

    # ── Public API ────────────────────────────────────────────────────────────

    async def collect_all(self, exclude_urls: set[str] | None = None) -> list[dict]:
        """Thu thập song song từ tất cả nguồn, lọc và trả về danh sách bài.

        exclude_urls: tập URL đã gửi trước đó — loại bỏ TRƯỚC khi cắt còn
        max_articles để bản tin luôn đủ bài mới.
        """
        exclude_urls = exclude_urls or set()
        tasks = [
            self._collect_hackernews(),
            self._collect_rss_feeds(),
        ]

        # Nguồn optional
        if self.config.has_youtube:
            tasks.append(self._collect_youtube())

        # Twitter/X qua Nitter (không cần key)
        tasks.append(self._collect_twitter_nitter())

        logger.info(f"🔍 Bắt đầu thu thập từ {len(tasks)} nguồn song song...")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_articles: list[dict] = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"⚠️  Một nguồn lỗi (bỏ qua): {result}")
                continue
            if isinstance(result, list):
                all_articles.extend(result)

        logger.info(f"📦 Tổng thu thập thô: {len(all_articles)} bài")

        # Post-processing
        filtered = self._filter_ai_keywords(all_articles)
        deduped = self._dedup_by_title(filtered)

        # Loại bài đã gửi trước đó (theo URL) TRƯỚC khi cắt max_articles
        if exclude_urls:
            before = len(deduped)
            deduped = [a for a in deduped if a.get("url") not in exclude_urls]
            logger.info(f"  🔁 Loại bài đã gửi: {before} → {len(deduped)} bài")

        sorted_articles = sorted(deduped, key=lambda x: x.get("score", 0), reverse=True)
        final = sorted_articles[: self.config.max_articles]

        logger.info(f"✅ Sau lọc/dedup/sort: {len(final)} bài")
        return final

    # ── HackerNews ────────────────────────────────────────────────────────────

    async def _collect_hackernews(self) -> list[dict]:
        """Lấy top stories từ HackerNews Firebase API, fetch chi tiết song song."""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    "https://hacker-news.firebaseio.com/v0/topstories.json"
                )
                resp.raise_for_status()
                story_ids: list[int] = resp.json()[:50]  # lấy top 50 để lọc

                # Fetch chi tiết song song
                tasks = [self._fetch_hn_item(client, sid) for sid in story_ids]
                items = await asyncio.gather(*tasks, return_exceptions=True)

            articles = []
            for item in items:
                if isinstance(item, Exception) or not isinstance(item, dict):
                    continue
                if item.get("type") != "story":
                    continue
                articles.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", f"https://news.ycombinator.com/item?id={item.get('id')}"),
                    "source": "HackerNews",
                    "score": item.get("score", 0),
                    "text": item.get("text", ""),
                })

            logger.info(f"  HackerNews: {len(articles)} bài")
            return articles
        except Exception as e:
            logger.warning(f"  ⚠️  HackerNews lỗi: {e}")
            return []

    async def _fetch_hn_item(self, client: httpx.AsyncClient, item_id: int) -> dict:
        resp = await client.get(
            f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json"
        )
        resp.raise_for_status()
        return resp.json()

    # ── RSS Feeds ─────────────────────────────────────────────────────────────

    async def _collect_rss_feeds(self) -> list[dict]:
        """Fetch tất cả RSS feeds song song."""
        tasks = [self._fetch_one_rss(feed) for feed in self.config.rss_feeds]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        articles = []
        for result in results:
            if isinstance(result, list):
                articles.extend(result)
        logger.info(f"  RSS feeds: {len(articles)} bài")
        return articles

    async def _fetch_one_rss(self, feed: dict) -> list[dict]:
        """Fetch một RSS feed, dùng thread executor vì feedparser là sync."""
        try:
            loop = asyncio.get_event_loop()
            parsed = await loop.run_in_executor(None, feedparser.parse, feed["url"])

            articles = []
            for entry in parsed.entries[:15]:  # giới hạn 15 bài mỗi feed
                articles.append({
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "source": feed["name"],
                    "score": 0,  # RSS không có score
                    "text": entry.get("summary", ""),
                })
            return articles
        except Exception as e:
            logger.warning(f"  ⚠️  RSS '{feed['name']}' lỗi: {e}")
            return []

    # ── YouTube ───────────────────────────────────────────────────────────────

    async def _collect_youtube(self) -> list[dict]:
        """Lấy videos mới từ YouTube Data API v3."""
        try:
            articles = []
            async with httpx.AsyncClient(timeout=15) as client:
                for channel in self.config.youtube_channels:
                    try:
                        resp = await client.get(
                            "https://www.googleapis.com/youtube/v3/search",
                            params={
                                "key": self.config.youtube_api_key,
                                "channelId": channel["id"],
                                "part": "snippet",
                                "order": "date",
                                "maxResults": 5,
                                "type": "video",
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()

                        for item in data.get("items", []):
                            snippet = item.get("snippet", {})
                            video_id = item.get("id", {}).get("videoId", "")
                            articles.append({
                                "title": snippet.get("title", ""),
                                "url": f"https://youtube.com/watch?v={video_id}",
                                "source": f"YouTube/{channel['name']}",
                                "score": 0,
                                "text": snippet.get("description", "")[:500],
                            })
                    except Exception as e:
                        logger.warning(f"  ⚠️  YouTube/{channel['name']} lỗi: {e}")

            logger.info(f"  YouTube: {len(articles)} bài")
            return articles
        except Exception as e:
            logger.warning(f"  ⚠️  YouTube lỗi: {e}")
            return []

    # ── Twitter/X qua Nitter RSS ──────────────────────────────────────────────

    async def _collect_twitter_nitter(self) -> list[dict]:
        """Lấy tweets qua Nitter RSS (không cần API key chính thức)."""
        articles = []
        async with httpx.AsyncClient(timeout=10) as client:
            for account in self.config.twitter_accounts:
                for instance in NITTER_INSTANCES:
                    try:
                        url = f"{instance}/{account}/rss"
                        resp = await client.get(url)
                        if resp.status_code != 200:
                            continue

                        loop = asyncio.get_event_loop()
                        parsed = await loop.run_in_executor(
                            None, feedparser.parse, resp.text
                        )

                        for entry in parsed.entries[:5]:
                            articles.append({
                                "title": entry.get("title", "")[:200],
                                "url": entry.get("link", ""),
                                "source": f"Twitter/@{account}",
                                "score": 0,
                                "text": entry.get("summary", "")[:500],
                            })
                        break  # thành công → không thử instance khác
                    except Exception:
                        continue  # thử instance tiếp theo

        logger.info(f"  Twitter/Nitter: {len(articles)} bài")
        return articles

    # ── Post-processing ───────────────────────────────────────────────────────

    def _filter_ai_keywords(self, articles: list[dict]) -> list[dict]:
        """Giữ lại bài có ít nhất một keyword AI trong title hoặc text."""
        keywords = [kw.lower() for kw in self.config.ai_keywords]

        def is_ai_related(article: dict) -> bool:
            combined = (
                (article.get("title") or "").lower()
                + " "
                + (article.get("text") or "").lower()
                + " "
                + (article.get("source") or "").lower()
            )
            return any(kw in combined for kw in keywords)

        filtered = [a for a in articles if is_ai_related(a)]
        logger.info(f"  Lọc AI keywords: {len(articles)} → {len(filtered)} bài")
        return filtered

    def _dedup_by_title(self, articles: list[dict]) -> list[dict]:
        """Loại bài trùng title (giữ bài đầu tiên xuất hiện)."""
        seen: set[str] = set()
        unique = []
        for article in articles:
            key = article.get("title", "").strip().lower()[:100]
            if key and key not in seen:
                seen.add(key)
                unique.append(article)
        return unique
