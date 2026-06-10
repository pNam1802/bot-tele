AI News Agent → Telegram
Mục tiêu
Xây dựng một agent Python thu thập tin tức AI từ nhiều nguồn, tóm tắt bằng OpenAI API, và gửi về Telegram mỗi ngày lúc 6h sáng (giờ Việt Nam). Deploy bằng GitHub Actions (chạy được khi máy tính tắt).
Stack bắt buộc
Python 3.11
`openai` (SDK chính thức, dùng AsyncOpenAI)
`httpx` (async HTTP)
`feedparser` (đọc RSS)
`apscheduler` (lên lịch khi chạy local)
`python-dotenv` (đọc .env)
`praw` (Reddit, optional)
Yêu cầu kiến trúc
Tách thành các module rõ ràng, mỗi module một trách nhiệm:
```
ai_news_agent/
├── agent.py                    # entry point: scheduler + pipeline orchestration
├── config.py                   # đọc .env, validate, chứa toàn bộ constants/nguồn
├── setup_check.py              # script test config + kết nối Telegram trước khi chạy
├── requirements.txt
├── .env.example
├── .gitignore                  # PHẢI ignore .env
├── README.md
├── core/
│   ├── collector.py            # thu thập song song từ các nguồn
│   ├── summarizer.py           # gọi OpenAI tóm tắt
│   └── telegram_sender.py      # gửi qua Telegram Bot API
└── .github/workflows/
    └── daily_briefing.yml      # cron job
```
Chi tiết từng module
config.py
Đọc tất cả từ biến môi trường qua `os.getenv()`, có default hợp lý.
Secrets bắt buộc: `OPENAI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
Optional: `REDDIT_CLIENT_ID/SECRET`, `YOUTUBE_API_KEY`.
Settings: `SCHEDULE_HOUR` (default 8), `SUMMARY_LANGUAGE` ("vi"/"en"), `RUN_NOW` (bool), `OPENAI_MODEL` (default "gpt-4o-mini"), `MAX_ARTICLES` (default 20).
Chứa các list nguồn: `RSS_FEEDS` (ArXiv cs.AI, cs.LG, Towards Data Science, MarkTechPost, HuggingFace blog), `REDDIT_SUBREDDITS` (MachineLearning, artificial, LocalLLaMA, singularity), `YOUTUBE_CHANNELS`, `TWITTER_ACCOUNTS`.
Có `AI_KEYWORDS` để lọc bài liên quan.
Method `validate()` raise ValueError nếu thiếu secret bắt buộc.
core/collector.py — QUAN TRỌNG NHẤT
Class `DataCollector(config)` với method async `collect_all() -> list[dict]`.
Mỗi bài là dict: `{"title", "url", "source", "score", "text"}`.
Thu thập SONG SONG bằng `asyncio.gather(*tasks, return_exceptions=True)` — một nguồn lỗi KHÔNG được làm hỏng cả pipeline.
Các nguồn KHÔNG cần API key (luôn chạy): HackerNews (firebaseio API), RSS feeds.
Các nguồn optional (chỉ chạy nếu có key): Reddit (praw), YouTube (Data API v3).
Twitter/X qua Nitter RSS (không cần API key chính thức).
HackerNews: lấy topstories, fetch chi tiết từng item song song.
Sau khi gom: lọc theo `AI_KEYWORDS`, dedup theo title, sort theo score giảm dần, cắt còn `MAX_ARTICLES`.
core/summarizer.py
Class `Summarizer(config)` dùng `AsyncOpenAI`.
Method async `summarize(articles) -> str`.
Prompt có cấu trúc: vai trò "AI news curator", format markdown Telegram (emoji + 3-5 điểm nổi bật + link nguồn), ràng buộc < 1500 ký tự, ưu tiên bài score cao.
Có 2 phiên bản prompt: tiếng Việt và tiếng Anh, chọn theo `SUMMARY_LANGUAGE`.
FALLBACK: nếu OpenAI lỗi, tạo bản tin thủ công (liệt kê 5 bài đầu) thay vì crash.
core/telegram_sender.py
Class `TelegramSender(config)`, base_url = `https://api.telegram.org/bot{token}`.
Method async `send(text)`: POST tới `/sendMessage`, parse_mode Markdown.
Telegram giới hạn 4096 ký tự → tự chia message thành chunk ~4000, cắt ở dấu xuống dòng.
Nếu gửi Markdown lỗi (parse error), retry gửi plain text.
Method `test_connection()` gọi `/getMe` để verify token.
agent.py
Async `run_daily_briefing()`: collect → summarize → send, có logging từng bước.
Nếu `RUN_NOW=true`: chạy ngay 1 lần rồi thoát (cho CI/test).
Nếu không: dùng `AsyncIOScheduler` (timezone Asia/Ho_Chi_Minh) cron chạy lúc `SCHEDULE_HOUR`.
Logging tiếng Việt, có emoji cho dễ đọc.
.github/workflows/daily_briefing.yml
Trigger: `schedule` cron `'0 23 * * *'` (= 6h sáng VN, UTC+7) + `workflow_dispatch` (chạy thủ công).
Steps: checkout → setup-python 3.11 (cache pip) → install requirements → run `python agent.py`.
Inject secrets qua `env:` từ `${{ secrets.* }}`.
Set `RUN_NOW: "true"` để CI chạy 1 lần rồi thoát.
timeout-minutes: 15.
setup_check.py
Script standalone in ra trạng thái: secret nào đã set, test kết nối Telegram bot, liệt kê nguồn nào đang bật, giờ gửi tin.
Hướng dẫn câu lệnh chạy tiếp theo.
README.md
Hướng dẫn cài đặt, lấy Telegram token qua @BotFather, lấy Chat ID qua getUpdates API.
Bảng tùy chỉnh (giờ gửi, ngôn ngữ, thêm nguồn).
Hướng dẫn deploy GitHub Actions + thêm Secrets.
Nguyên tắc code
Async/await xuyên suốt cho I/O (httpx, openai).
Mỗi nguồn dữ liệu wrap try/except riêng, log warning khi lỗi, không raise lên trên.
Không hardcode secret — tất cả qua env var.
Type hints cho function signatures.
Comment tiếng Việt ở các chỗ logic quan trọng.
Kiểm thử
Sau khi build xong, chạy `python setup_check.py` phải pass, và `RUN_NOW=true python agent.py` phải gửi được tin nhắn test về Telegram.