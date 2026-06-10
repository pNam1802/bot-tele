# 🤖 AI News Agent → Telegram

Agent Python tự động thu thập tin tức AI từ nhiều nguồn, tóm tắt bằng OpenAI GPT-4o-mini, và gửi về Telegram mỗi ngày lúc 6h sáng. Chạy hoàn toàn tự động trên GitHub Actions (không cần máy tính mở).

## ✨ Tính năng

- 📡 **Đa nguồn**: HackerNews, RSS (ArXiv, HuggingFace, VentureBeat...), YouTube, Twitter/X
- 🤖 **AI Summary**: Tóm tắt thông minh bằng GPT-4o-mini, hỗ trợ tiếng Việt và tiếng Anh
- ⚡ **Async**: Thu thập song song, một nguồn lỗi không ảnh hưởng cả pipeline
- 📱 **Telegram**: Tự chia message nếu quá dài, retry plain text nếu Markdown lỗi
- ☁️ **GitHub Actions**: Chạy tự động lúc 6h sáng VN, không cần máy tính bật

## 📁 Cấu trúc

```
ai_news_agent/
├── agent.py                 # Entry point: pipeline orchestration + scheduler
├── config.py                # Đọc .env, validate, chứa nguồn dữ liệu
├── setup_check.py           # Script kiểm tra config trước khi chạy
├── requirements.txt
├── .env.example             # Template biến môi trường
├── .gitignore
├── core/
│   ├── collector.py         # Thu thập song song từ các nguồn
│   ├── summarizer.py        # Tóm tắt bằng OpenAI API
│   └── telegram_sender.py   # Gửi qua Telegram Bot API
└── .github/workflows/
    └── daily_briefing.yml   # GitHub Actions cron job
```

## 🚀 Cài đặt

### 1. Clone & cài dependencies

```bash
git clone <your-repo>
cd ai_news_agent
pip install -r requirements.txt
```

### 2. Lấy Telegram Bot Token

1. Nhắn tin cho **@BotFather** trên Telegram
2. Gõ `/newbot` và làm theo hướng dẫn
3. Lưu lại **Bot Token** (dạng `123456789:AAF...`)

### 3. Lấy Telegram Chat ID

```
# Gửi /start cho bot của bạn trước, rồi gọi URL này:
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates

# Tìm "chat" > "id" trong JSON trả về
```

Hoặc dùng bot **@userinfobot** — gõ `/start` để lấy ID ngay.

### 4. Tạo file .env

```bash
cp .env.example .env
# Mở .env và điền các giá trị
```

### 5. Kiểm tra cấu hình

```bash
python setup_check.py
```

### 6. Chạy thử

```bash
# Windows:
set RUN_NOW=true && python agent.py

# Linux/Mac:
RUN_NOW=true python agent.py
```

## ⚙️ Tùy chỉnh

| Biến môi trường | Mô tả | Default |
|---|---|---|
| `SCHEDULE_HOUR` | Giờ gửi tin (0-23, múi giờ VN) | `8` |
| `SUMMARY_LANGUAGE` | Ngôn ngữ tóm tắt (`vi`/`en`) | `vi` |
| `OPENAI_MODEL` | Model OpenAI sử dụng | `gpt-4o-mini` |
| `MAX_ARTICLES` | Số bài tối đa sau lọc | `20` |

**Thêm nguồn RSS**: Sửa list `rss_feeds` trong `config.py`.

## ☁️ Deploy GitHub Actions

### 1. Push code lên GitHub

```bash
git init
git add .
git commit -m "feat: AI news agent"
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```

### 2. Thêm Secrets vào GitHub

Vào **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Bắt buộc |
|---|---|
| `OPENAI_API_KEY` | ✅ |
| `TELEGRAM_BOT_TOKEN` | ✅ |
| `TELEGRAM_CHAT_ID` | ✅ |
| `YOUTUBE_API_KEY` | ❌ optional |

### 3. Kích hoạt workflow

Vào tab **Actions** → chọn workflow → nhấn **Run workflow** để test.

Sau đó workflow sẽ tự chạy lúc **6:00 sáng VN** mỗi ngày.

## 🔧 Chạy local (daemon)

```bash
# Gửi theo lịch mỗi ngày (SCHEDULE_HOUR=8 mặc định)
python agent.py
```

## 📋 Yêu cầu

- Python 3.11+
- OpenAI API key (có phí, ~$0.001/lần chạy với gpt-4o-mini)
- Telegram Bot Token (miễn phí)
