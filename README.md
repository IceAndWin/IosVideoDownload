# ClipVault — iOS Video Downloader

Нативное iOS-приложение (SwiftUI, iOS 16+) + Docker-бэкенд (FastAPI + `yt-dlp` + `ffmpeg` + `deno`) для скачивания видео по ссылке с **TikTok, YouTube (включая Shorts), Instagram (Reels/Posts)** и 1000+ других платформ (X/Twitter, Reddit, VK, Vimeo, Pinterest, Twitch, Facebook и др.).

---

## Структура проекта

- `ios/ClipVault.xcodeproj` — готовый Xcode-проект нативного iOS-приложения (**ClipVault**):
  - **Главная** — умное поле ввода ссылки (вставка из буфера, авто-извлечение URL из текста, автоопределение платформы, выбор качества `1080p`/`720p`/`480p`/`MP3`), прогресс-бар и блок «Последние видео».
  - **Загрузки** — локальная библиотека скачанных видео (`Documents/Downloads/`), полноэкранный `AVPlayer`, сохранение в «Фото» (`PHPhotoLibrary`), Share Sheet, поиск, фильтр по платформам и удаление.
  - **Настройки** — тема оформления (Системная / Светлая / Тёмная), конфиденциальность и очистка данных, ссылка в Telegram **@Sto1xx** (`https://t.me/Sto1xx`), статус и URL бэкенда Render.
- `backend/` — FastAPI + `yt-dlp` + `ffmpeg` + `deno` (Docker):
  - Защита от SSRF (DNS-проверка, IPv4/IPv6 `ipv4_mapped` / `sixtofour` / `teredo`, валидация цепочки HTTP-редиректов).
  - Совместимость с iOS (`H.264 + AAC + faststart`) и оптимизация под 512 МБ RAM Render (`-c:v copy`, потоковая отдача чанками 64 КБ, автоматическая очистка `/tmp`).
- `render.yaml` — Render Blueprint для автодеплоя Docker Web Service.
- `assets/AppIcon-1024.png` — иконка приложения `1024×1024 RGB` (без альфа-канала).
- `scripts/generate_icon.swift` — генератор иконки на CoreGraphics.

---

## Быстрый старт

### 1. Бэкенд локально
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2. Бэкенд на Render (задеплоен)
- Боевой URL: `https://clipvault-api-aq3o.onrender.com`
- Healthcheck: `https://clipvault-api-aq3o.onrender.com/health`
- Swagger API Docs: `https://clipvault-api-aq3o.onrender.com/docs`
- *(Опционально)* Если YouTube/Instagram запросит авторизацию с облачного IP Render, добавьте в Environment Variables на Render переменную `YTDLP_COOKIES_B64` (cookies.txt в формате Netscape, закодированный в Base64).

### 3. Запуск iOS-приложения
1. Откройте `ios/ClipVault.xcodeproj` в Xcode (iOS 16.0+).
2. Выберите iPhone или iOS Simulator и нажмите **Run (`⌘R`)**.
3. URL вашего Render-сервиса можно менять прямо в приложении во вкладке **Настройки → Сервер**.

---

## Контакты и вопросы
По всем вопросам: Telegram **[@Sto1xx](https://t.me/Sto1xx)**
