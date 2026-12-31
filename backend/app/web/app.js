(() => {
  "use strict";

  const STORAGE_KEYS = {
    lang: "clipvault_lang",
    theme: "clipvault_theme",
    history: "clipvault_web_history",
    installDismissed: "clipvault_install_dismissed",
  };

  const I18N = {
    ru: {
      pageTitle: "ClipVault — Скачать видео",
      tagline: "Быстрое скачивание видео",
      statusTitle: "Статус сервера",
      statusChecking: "Проверка...",
      statusOnline: "Онлайн",
      statusOffline: "Офлайн",
      toggleTheme: "Сменить тему",
      switchLanguage: "Переключить язык",
      navigationLabel: "Навигация",
      mobileNavAria: "Нижняя навигация",
      installBannerAria: "Установить приложение",
      closeLabel: "Закрыть",
      clearLabel: "Очистить поле",
      videoQualityAria: "Качество видео",
      faqAria: "Частые вопросы",
      navDownload: "Скачать",
      navHistory: "История",
      navInstall: "На экран",
      installTitle: "Установите ClipVault как приложение",
      installDesc: "Работает с главного экрана iPhone и Android без App Store",
      installCta: "Установить",
      inputLabel: "Ссылка на видео",
      inputPlaceholder: "Вставьте ссылку на видео...",
      paste: "Вставить",
      findVideo: "Найти видео",
      searching: "Ищем видео...",
      quickHd: "1080p",
      quickHdTitle: "Быстрое скачивание в 1080p (или из буфера обмена)",
      supportedLine: "TikTok · YouTube · Instagram · X · VK · Reddit · Vimeo · +1000 сайтов",
      errorHeading: "Ошибка",
      retry: "Повторить",
      chooseQuality: "Выберите качество",
      download: "Скачать",
      downloadVideo: "Скачать {quality}",
      downloadAudio: "Скачать {ext}",
      preparing: "Подготовка видео...",
      downloadingOnServer: "Скачивание на сервере...",
      mergingOnServer: "Обработка и склейка видео...",
      transferringToDevice: "Передача файла на устройство...",
      cancel: "Отмена",
      fileReadyTitle: "Готово к сохранению!",
      fileReadyDesc: "Нажмите «Сохранить в галерею» (на iPhone откроется меню с кнопкой «Сохранить видео») или скачайте файл.",
      fileReadyDescDesktop: "Нажмите кнопку ниже, чтобы сохранить файл на устройство.",
      saveToGallery: "Сохранить в галерею",
      saveToDevice: "Сохранить на устройство",
      saveFileSecondary: "Скачать как файл",
      historyGalleryBtn: "В галерею",
      historySaveBtn: "Скачать",
      downloadAgain: "Скачать ещё раз",
      downloadAnother: "Скачать другое видео",
      iosSaveTip: "В открывшемся меню iPhone выберите «Сохранить видео» — ролик сразу попадёт в галерею «Фото». Файл также сохранён во вкладке «История».",
      faqTitle: "Частые вопросы",
      faqQ1: "Как сохранить видео в «Фото» на iPhone?",
      faqA1: "Нажмите «Сохранить в галерею» (на экране результата или во вкладке «История») — откроется системное меню iPhone, где нужно выбрать «Сохранить видео». Для больших файлов (>80 МБ) видео сохраняется в «Файлы → Загрузки».",
      faqQ2: "Какие сайты и форматы поддерживаются?",
      faqA2: "Поддерживаются TikTok, YouTube, Instagram Reels, X (Twitter), VK, Reddit, Vimeo, Twitch и более 1000 других платформ. Видео автоматически собирается в MP4 (H.264 + AAC), полностью совместимый с iOS и Android, также доступно извлечение аудио в MP3.",
      faqQ3: "Как установить ClipVault на экран «Домой»?",
      faqA3: "На iPhone откройте сайт в Safari → нажмите «Поделиться» → «На экран «Домой»». На Android нажмите «Установить» в браузере Chrome — после этого ClipVault появится и в системном меню «Поделиться».",
      faqQ4: "Хранятся ли мои видео или история на сервере?",
      faqA4: "Нет. Каждый скачанный файл привязан к защищённому одноразовому токену и автоматически удаляется с сервера сразу после передачи на устройство. История ссылок хранится только локально в вашем браузере.",
      recentLinks: "Недавние ссылки",
      clearHistory: "Очистить всё",
      historySearchPlaceholder: "Поиск по истории...",
      historyEmptyTitle: "Пока пусто",
      historyEmptyDesc: "Ссылки, которые вы найдёте, автоматически сохранятся здесь на вашем устройстве.",
      historyNoMatches: "Ничего не найдено",
      copyLinkAria: "Копировать ссылку",
      deleteItemAria: "Удалить запись",
      shareWithFriends: "Поделиться с друзьями",
      howToInstall: "Установка и Shortcuts",
      footerNote: "Без регистрации и рекламы · Файлы удаляются сразу после передачи",
      modalTitle: "Как установить ClipVault",
      modalIosHeader: "iPhone / iPad (Safari)",
      step1: "Откройте эту страницу в <strong>Safari</strong> и нажмите кнопку <strong>«Поделиться»</strong> (квадрат со стрелкой вверх).",
      step2: "Пролистайте вниз и выберите <strong>«На экран «Домой»»</strong> (Add to Home Screen).",
      step3: "Нажмите <strong>«Добавить»</strong> — иконка ClipVault появится на экране навсегда без App Store.",
      modalShortcutsHeader: "Быстрый шаринг (Android и iOS Shortcuts)",
      modalShortcutsDesc: "На Android после установки PWA ClipVault сразу появится в системном меню «Поделиться». На iPhone можно создать команду в «Быстрых командах» (Shortcuts) — действие «Открыть URL» с адресом:",
      copy: "Копировать",
      gotIt: "Понятно",
      audioOnly: "Только аудио",
      bestAvailableLabel: "Лучшее качество (MP4)",
      audioMp3Label: "Только аудио (MP3)",
      audioM4aLabel: "Только аудио (M4A)",
      speedUnit: "МБ/с",
      etaUnit: "сек",
      unitKB: "КБ",
      unitMB: "МБ",
      timeJustNow: "только что",
      timeMinAgo: "{n} мин назад",
      timeHourAgo: "{n} ч назад",
      timeYesterday: "вчера",
      timeDaysAgo: "{n} дн назад",
      toastCopiedLink: "Ссылка скопирована!",
      toastCopiedApp: "Ссылка на ClipVault скопирована — отправьте друзьям!",
      toastCopiedShortcut: "Шаблон для iOS Shortcuts скопирован!",
      toastClipboardEmpty: "Буфер обмена пуст — вставьте ссылку вручную.",
      toastPasteFirst: "Вставьте ссылку на видео, и мы сразу скачаем в 1080p.",
      toastSharedUrlDetected: "Ссылка получена — ищем видео...",
      toastDownloadStarted: "Загрузка файла началась!",
      toastPreparingAgain: "Готовим файл повторно...",
      errInvalidUrl: "Вставьте корректную ссылку http:// или https:// на видео.",
      errNetwork: "Не удалось связаться с сервером. Проверьте интернет и попробуйте снова.",
      errTimeout: "Сервер отвечает слишком долго. Попробуйте ещё раз.",
      errRateLimited: "Слишком много запросов. Повторите через {sec} сек.",
      errServerBusy: "Сервер сейчас занят другой загрузкой. Попробуйте через несколько секунд.",
      errGeoBlocked: "Видео недоступно в регионе сервера или удалено.",
      errBotCheck: "Платформа временно запросила проверку (429/CAPTCHA). Попробуйте чуть позже.",
      errPrivateVideo: "Это видео скрыто, удалено или требует входа в аккаунт.",
      errUnsupportedUrl: "Эта ссылка или прямой эфир не поддерживаются.",
      errTooLong: "Видео слишком длинное (макс. 20 мин) или превышает лимит 200 МБ.",
      errGeneric: "Не удалось обработать видео. Попробуйте другое качество или ссылку.",
    },
    en: {
      pageTitle: "ClipVault — Video Downloader",
      tagline: "Fast mobile video downloader",
      statusTitle: "Server status",
      statusChecking: "Checking...",
      statusOnline: "Online",
      statusOffline: "Offline",
      toggleTheme: "Toggle theme",
      switchLanguage: "Switch language",
      navigationLabel: "Navigation",
      mobileNavAria: "Bottom navigation",
      installBannerAria: "Install app",
      closeLabel: "Close",
      clearLabel: "Clear input",
      videoQualityAria: "Video quality",
      faqAria: "Frequently asked questions",
      navDownload: "Download",
      navHistory: "History",
      navInstall: "Install",
      installTitle: "Install ClipVault as an App",
      installDesc: "Works from your iPhone or Android Home Screen with no App Store",
      installCta: "Install",
      inputLabel: "Video link",
      inputPlaceholder: "Paste a video link...",
      paste: "Paste",
      findVideo: "Find Video",
      searching: "Searching...",
      quickHd: "1080p",
      quickHdTitle: "Quick 1080p download (uses clipboard if empty)",
      supportedLine: "TikTok · YouTube · Instagram · X · VK · Reddit · Vimeo · +1000 sites",
      errorHeading: "Error",
      retry: "Try again",
      chooseQuality: "Choose quality",
      download: "Download",
      downloadVideo: "Download {quality}",
      downloadAudio: "Download {ext}",
      preparing: "Preparing video...",
      downloadingOnServer: "Downloading on server...",
      mergingOnServer: "Processing & merging video...",
      transferringToDevice: "Transferring file to device...",
      cancel: "Cancel",
      fileReadyTitle: "Ready to save!",
      fileReadyDesc: "Tap Save to Gallery (opens iPhone Share Sheet with “Save Video”) or save as a file.",
      fileReadyDescDesktop: "Tap the button below to save the file to your device.",
      saveToGallery: "Save to Gallery",
      saveToDevice: "Save to Device",
      saveFileSecondary: "Download as File",
      historyGalleryBtn: "Gallery",
      historySaveBtn: "Save",
      downloadAgain: "Download again",
      downloadAnother: "Download another video",
      iosSaveTip: "In the iPhone Share menu, choose “Save Video” to add it straight to Photos. The file is also cached in the History tab.",
      faqTitle: "FAQ",
      faqQ1: "How do I save a video to Photos on iPhone?",
      faqA1: "Tap “Save to Gallery” (on the ready card or inside the History tab) to open the native iPhone Share Sheet and pick “Save Video”. Larger files (>80 MB) download directly to Files → Downloads.",
      faqQ2: "Which sites and formats are supported?",
      faqA2: "TikTok, YouTube, Instagram Reels, X (Twitter), VK, Reddit, Vimeo, Twitch, and 1000+ other sites. Videos are packaged as iOS/Android-ready MP4 (H.264 + AAC), plus MP3 audio extraction.",
      faqQ3: "How do I add ClipVault to my Home Screen?",
      faqA3: "On iPhone, open this page in Safari → tap Share → Add to Home Screen. On Android, tap Install in Chrome — ClipVault will also appear inside the Android Share sheet.",
      faqQ4: "Are my videos or history stored on the server?",
      faqA4: "No. Every download is protected by a single-use token and deleted from the server immediately after transfer. Your link history stays strictly local in your browser.",
      recentLinks: "Recent links",
      clearHistory: "Clear all",
      historySearchPlaceholder: "Search history...",
      historyEmptyTitle: "No history yet",
      historyEmptyDesc: "Videos you look up are automatically saved here on your device.",
      historyNoMatches: "No matching links",
      copyLinkAria: "Copy link",
      deleteItemAria: "Delete item",
      shareWithFriends: "Share with friends",
      howToInstall: "Install & Shortcuts",
      footerNote: "No sign-up or ads · Files deleted immediately after transfer",
      modalTitle: "Install ClipVault",
      modalIosHeader: "iPhone / iPad (Safari)",
      step1: "Open this page in <strong>Safari</strong> and tap the <strong>Share</strong> button (square with up arrow).",
      step2: "Scroll down and tap <strong>Add to Home Screen</strong>.",
      step3: "Tap <strong>Add</strong> — ClipVault stays on your Home Screen permanently without the App Store.",
      modalShortcutsHeader: "Quick Sharing (Android & iOS Shortcuts)",
      modalShortcutsDesc: "On Android, installing the PWA adds ClipVault directly to the system Share sheet. On iPhone, create an Apple Shortcut with “Open URLs” using this prefix:",
      copy: "Copy",
      gotIt: "Got it",
      audioOnly: "Audio only",
      bestAvailableLabel: "Best Quality (MP4)",
      audioMp3Label: "Audio Only (MP3)",
      audioM4aLabel: "Audio Only (M4A)",
      speedUnit: "MB/s",
      etaUnit: "s",
      unitKB: "KB",
      unitMB: "MB",
      timeJustNow: "just now",
      timeMinAgo: "{n}m ago",
      timeHourAgo: "{n}h ago",
      timeYesterday: "yesterday",
      timeDaysAgo: "{n}d ago",
      toastCopiedLink: "Link copied!",
      toastCopiedApp: "ClipVault link copied — share it with friends!",
      toastCopiedShortcut: "iOS Shortcuts URL prefix copied!",
      toastClipboardEmpty: "Clipboard is empty — paste the link manually.",
      toastPasteFirst: "Paste a video link and we'll download it in 1080p right away.",
      toastSharedUrlDetected: "Shared link received — finding video...",
      toastDownloadStarted: "Download started!",
      toastPreparingAgain: "Preparing file again...",
      errInvalidUrl: "Please paste a valid http:// or https:// video link.",
      errNetwork: "Cannot reach the server. Check your internet connection and retry.",
      errTimeout: "Server took too long to respond. Please try again.",
      errRateLimited: "Too many requests. Please try again in {sec}s.",
      errServerBusy: "Server is busy with another download. Please try again in a few seconds.",
      errGeoBlocked: "This video is unavailable in the server's region or removed.",
      errBotCheck: "Platform temporarily requested verification (429/CAPTCHA). Please try again shortly.",
      errPrivateVideo: "This video is private, removed, or requires sign-in.",
      errUnsupportedUrl: "This URL or live stream is not supported.",
      errTooLong: "Video is too long (max 20 min) or exceeds the 200 MB limit.",
      errGeneric: "Failed to process video. Try another quality or link.",
    },
  };

  function safeGetStorage(key, fallback = null) {
    try {
      const val = window.localStorage.getItem(key);
      return val === null ? fallback : val;
    } catch {
      return fallback;
    }
  }

  function safeSetStorage(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // Ignore private mode / quota errors
    }
  }

  function safeHttpUrl(raw) {
    if (typeof raw !== "string") return null;
    try {
      const parsed = new URL(raw.trim());
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
    } catch {
      return null;
    }
    return null;
  }

  function extractFirstUrl(text) {
    if (!text) return null;
    const match = String(text).match(/https?:\/\/[^\s<>"'\])]+/i);
    if (!match) return null;
    const cleaned = match[0].replace(/[.,;:!?"'»)]+$/, "");
    return safeHttpUrl(cleaned);
  }

  function detectPlatform(urlStr) {
    const clean = extractFirstUrl(urlStr);
    if (!clean) return null;
    try {
      const host = new URL(clean).hostname.toLowerCase();
      const match = (d) => host === d || host.endsWith("." + d);
      if (match("youtube.com") || match("youtu.be")) return "YouTube";
      if (match("tiktok.com")) return "TikTok";
      if (match("instagram.com") || match("instagr.am")) return "Instagram";
      if (match("x.com") || match("twitter.com") || host === "t.co") return "X / Twitter";
      if (match("vk.com") || match("vk.ru") || match("vkvideo.ru")) return "VK";
      if (match("reddit.com") || match("redd.it")) return "Reddit";
      if (match("vimeo.com")) return "Vimeo";
      if (match("twitch.tv")) return "Twitch";
      if (match("facebook.com") || match("fb.watch") || match("fb.com")) return "Facebook";
      if (host.includes("pinterest.") || match("pin.it")) return "Pinterest";
      return host.replace(/^www\./, "");
    } catch {
      return null;
    }
  }

  function makeSvgIcon(type) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("class", "ui-icon ui-icon-xs");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2.2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");

    if (type === "copy") {
      const rect = document.createElementNS(ns, "rect");
      rect.setAttribute("x", "9");
      rect.setAttribute("y", "9");
      rect.setAttribute("width", "13");
      rect.setAttribute("height", "13");
      rect.setAttribute("rx", "2");
      const path = document.createElementNS(ns, "path");
      path.setAttribute("d", "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1");
      svg.append(rect, path);
    } else if (type === "share") {
      const p1 = document.createElementNS(ns, "path");
      p1.setAttribute("d", "M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8");
      const poly = document.createElementNS(ns, "polyline");
      poly.setAttribute("points", "16 6 12 2 8 6");
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", "12");
      line.setAttribute("y1", "2");
      line.setAttribute("x2", "12");
      line.setAttribute("y2", "15");
      svg.append(p1, poly, line);
    } else if (type === "download") {
      const p1 = document.createElementNS(ns, "path");
      p1.setAttribute("d", "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4");
      const poly = document.createElementNS(ns, "polyline");
      poly.setAttribute("points", "7 10 12 15 17 10");
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", "12");
      line.setAttribute("y1", "15");
      line.setAttribute("x2", "12");
      line.setAttribute("y2", "3");
      svg.append(p1, poly, line);
    } else {
      const l1 = document.createElementNS(ns, "line");
      l1.setAttribute("x1", "18");
      l1.setAttribute("y1", "6");
      l1.setAttribute("x2", "6");
      l1.setAttribute("y2", "18");
      const l2 = document.createElementNS(ns, "line");
      l2.setAttribute("x1", "6");
      l2.setAttribute("y1", "6");
      l2.setAttribute("x2", "18");
      l2.setAttribute("y2", "18");
      svg.append(l1, l2);
    }
    return svg;
  }

  // Local IndexedDB Media Cache (enables Gallery Save / Share from History)
  const MEDIA_DB_NAME = "clipvault_media_db";
  const MEDIA_STORE = "files";
  const MAX_LOCAL_BLOB_BYTES = 80 * 1024 * 1024; // 80 MB per file for safe mobile RAM
  const MAX_CACHED_FILES = 8;
  const MAX_CACHED_TOTAL_BYTES = 250 * 1024 * 1024;
  const memoryFileCache = new Map();

  function openMediaDb() {
    return new Promise((resolve, reject) => {
      if (typeof window.indexedDB === "undefined") {
        reject(new Error("IndexedDB unavailable"));
        return;
      }
      const req = window.indexedDB.open(MEDIA_DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(MEDIA_STORE)) {
          db.createObjectStore(MEDIA_STORE, { keyPath: "url" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error || new Error("IndexedDB open error"));
    });
  }

  async function saveLocalMedia(url, file) {
    memoryFileCache.set(url, file);
    try {
      const db = await openMediaDb();
      await new Promise((resolve, reject) => {
        const tx = db.transaction(MEDIA_STORE, "readwrite");
        const store = tx.objectStore(MEDIA_STORE);
        store.put({
          url,
          blob: file,
          fileName: file.name,
          mimeType: file.type || "video/mp4",
          size: file.size,
          ts: Date.now(),
        });
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
      });
      // Prune oldest items if over limit
      const all = await new Promise((resolve, reject) => {
        const tx = db.transaction(MEDIA_STORE, "readonly");
        const req = tx.objectStore(MEDIA_STORE).getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => reject(req.error);
      });
      all.sort((a, b) => (b.ts || 0) - (a.ts || 0));
      let total = 0;
      const toDelete = [];
      all.forEach((rec, idx) => {
        total += rec.size || 0;
        if (idx >= MAX_CACHED_FILES || total > MAX_CACHED_TOTAL_BYTES) {
          toDelete.push(rec.url);
        }
      });
      if (toDelete.length > 0) {
        await new Promise((resolve) => {
          const tx = db.transaction(MEDIA_STORE, "readwrite");
          const store = tx.objectStore(MEDIA_STORE);
          toDelete.forEach((k) => {
            store.delete(k);
            memoryFileCache.delete(k);
          });
          tx.oncomplete = () => resolve();
          tx.onerror = () => resolve();
        });
      }
      db.close();
      return true;
    } catch {
      return false;
    }
  }

  async function getLocalMedia(url) {
    if (memoryFileCache.has(url)) {
      return memoryFileCache.get(url);
    }
    try {
      const db = await openMediaDb();
      const rec = await new Promise((resolve, reject) => {
        const tx = db.transaction(MEDIA_STORE, "readonly");
        const req = tx.objectStore(MEDIA_STORE).get(url);
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => reject(req.error);
      });
      db.close();
      if (!rec || !rec.blob) return null;
      const file =
        rec.blob instanceof File
          ? rec.blob
          : new File([rec.blob], rec.fileName || "clipvault.mp4", {
              type: rec.mimeType || "video/mp4",
            });
      memoryFileCache.set(url, file);
      return file;
    } catch {
      return null;
    }
  }

  async function listLocalMediaKeys() {
    try {
      const db = await openMediaDb();
      const keys = await new Promise((resolve, reject) => {
        const tx = db.transaction(MEDIA_STORE, "readonly");
        const req = tx.objectStore(MEDIA_STORE).getAllKeys();
        req.onsuccess = () => resolve(new Set(req.result || []));
        req.onerror = () => reject(req.error);
      });
      db.close();
      return keys;
    } catch {
      return new Set(memoryFileCache.keys());
    }
  }

  async function deleteLocalMedia(url) {
    memoryFileCache.delete(url);
    try {
      const db = await openMediaDb();
      await new Promise((resolve) => {
        const tx = db.transaction(MEDIA_STORE, "readwrite");
        tx.objectStore(MEDIA_STORE).delete(url);
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      });
      db.close();
    } catch {
      // Ignore
    }
  }

  async function clearAllLocalMedia() {
    memoryFileCache.clear();
    try {
      const db = await openMediaDb();
      await new Promise((resolve) => {
        const tx = db.transaction(MEDIA_STORE, "readwrite");
        tx.objectStore(MEDIA_STORE).clear();
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      });
      db.close();
    } catch {
      // Ignore
    }
  }

  function canShareFile(file) {
    try {
      return Boolean(
        file &&
          typeof navigator.share === "function" &&
          typeof navigator.canShare === "function" &&
          navigator.canShare({ files: [file] })
      );
    } catch {
      return false;
    }
  }

  function triggerBlobDownload(file) {
    const url = URL.createObjectURL(file);
    const a = document.createElement("a");
    a.href = url;
    a.download = file.name || "clipvault.mp4";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    showToast(t("toastDownloadStarted"));
  }

  async function shareOrDownloadFile(file, title) {
    if (!file) return;
    if (canShareFile(file)) {
      try {
        await navigator.share({
          files: [file],
          title: title || file.name,
        });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") {
          return; // User cancelled share sheet
        }
        // Fallback to direct file download if share sheet failed or timed out
      }
    }
    triggerBlobDownload(file);
  }

  function parseFilenameFromHeader(disposition, fallbackTitle, fallbackExt) {
    if (disposition) {
      const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
      if (utf8Match && utf8Match[1]) {
        try {
          return decodeURIComponent(utf8Match[1].trim());
        } catch {
          // Ignore malformed encoding
        }
      }
      const asciiMatch = disposition.match(/filename="([^"]+)"/i);
      if (asciiMatch && asciiMatch[1]) {
        return asciiMatch[1].trim();
      }
    }
    const cleanBase = String(fallbackTitle || "clipvault")
      .replace(/[\\/:*?"<>|\r\n]+/g, "_")
      .trim()
      .slice(0, 80) || "clipvault";
    const ext = String(fallbackExt || "mp4").replace(/[^a-z0-9]/gi, "").toLowerCase() || "mp4";
    return `${cleanBase}.${ext}`;
  }

  // State
  const savedLang = safeGetStorage(STORAGE_KEYS.lang);
  const browserIsRu = (navigator.language || "ru").toLowerCase().startsWith("ru");
  const savedTheme = safeGetStorage(STORAGE_KEYS.theme);
  const prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;

  const state = {
    lang: savedLang === "en" || savedLang === "ru" ? savedLang : (browserIsRu ? "ru" : "en"),
    theme: savedTheme === "light" || savedTheme === "dark" ? savedTheme : (prefersLight ? "light" : "dark"),
    activeTab: "download",
    extractData: null,
    selectedFormatId: null,
    activeJobId: null,
    activeJobToken: null,
    activeJobMode: null,
    readyFile: null,
    readyBlobUrl: null,
    fileConsumed: false,
    isExtracting: false,
    isDownloading: false,
    lastFailedAction: null,
    deferredInstallPrompt: null,
    extractController: null,
    transferController: null,
    extractSeq: 0,
    downloadSeq: 0,
    pollTimer: null,
    toastTimer: null,
    history: [],
    lastFocusedBeforeModal: null,
  };

  const $ = (id) => document.getElementById(id);
  const dom = {
    themeColorMeta: $("themeColorMeta"),
    statusPill: $("statusPill"),
    statusText: $("statusText"),
    themeBtn: $("themeBtn"),
    iconSun: $("iconSun"),
    iconMoon: $("iconMoon"),
    langBtn: $("langBtn"),
    tabDownload: $("tabDownload"),
    tabHistory: $("tabHistory"),
    historyBadge: $("historyBadge"),
    mobileTabDownload: $("mobileTabDownload"),
    mobileTabHistory: $("mobileTabHistory"),
    mobileHistoryBadge: $("mobileHistoryBadge"),
    mobileInstallQuick: $("mobileInstallQuick"),
    panelDownload: $("panelDownload"),
    panelHistory: $("panelHistory"),
    installBanner: $("installBanner"),
    installBtn: $("installBtn"),
    dismissInstallBtn: $("dismissInstallBtn"),
    urlInput: $("urlInput"),
    detectedPlatform: $("detectedPlatform"),
    clearBtn: $("clearBtn"),
    pasteBtn: $("pasteBtn"),
    extractBtn: $("extractBtn"),
    extractSpinner: $("extractSpinner"),
    extractBtnLabel: $("extractBtnLabel"),
    quickHdBtn: $("quickHdBtn"),
    supportedLine: $("supportedLine"),
    errorBox: $("errorBox"),
    errorMsg: $("errorMsg"),
    dismissErrorBtn: $("dismissErrorBtn"),
    retryBtn: $("retryBtn"),
    skeletonCard: $("skeletonCard"),
    previewCard: $("previewCard"),
    videoThumb: $("videoThumb"),
    videoDuration: $("videoDuration"),
    videoPlatform: $("videoPlatform"),
    videoTitle: $("videoTitle"),
    videoUploader: $("videoUploader"),
    formatsGrid: $("formatsGrid"),
    downloadBtn: $("downloadBtn"),
    downloadBtnLabel: $("downloadBtnLabel"),
    progressCard: $("progressCard"),
    progressStage: $("progressStage"),
    progressPct: $("progressPct"),
    progressBar: $("progressBar"),
    progressStats: $("progressStats"),
    cancelBtn: $("cancelBtn"),
    readyCard: $("readyCard"),
    readyDesc: $("readyDesc"),
    saveGalleryBtn: $("saveGalleryBtn"),
    saveGalleryLabel: $("saveGalleryLabel"),
    saveFileLink: $("saveFileLink"),
    saveFileLabel: $("saveFileLabel"),
    downloadAnotherBtn: $("downloadAnotherBtn"),
    iosSaveTip: $("iosSaveTip"),
    clearHistoryBtn: $("clearHistoryBtn"),
    historySearchInput: $("historySearchInput"),
    historyList: $("historyList"),
    historyEmpty: $("historyEmpty"),
    shareAppBtn: $("shareAppBtn"),
    howToInstallBtn: $("howToInstallBtn"),
    installModal: $("installModal"),
    modalCloseX: $("modalCloseX"),
    shortcutTemplate: $("shortcutTemplate"),
    copyShortcutBtn: $("copyShortcutBtn"),
    closeModalBtn: $("closeModalBtn"),
    toast: $("toast"),
  };

  const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const isStandalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;

  function t(key, vars = {}) {
    const dict = I18N[state.lang] || I18N.ru;
    let str = dict[key] || I18N.ru[key] || key;
    for (const [k, v] of Object.entries(vars)) {
      str = str.replaceAll(`{${k}}`, String(v));
    }
    return str;
  }

  function applyTheme() {
    document.documentElement.setAttribute("data-theme", state.theme);
    const isDark = state.theme === "dark";
    dom.iconSun.classList.toggle("hidden", !isDark);
    dom.iconMoon.classList.toggle("hidden", isDark);
    if (dom.themeColorMeta) {
      dom.themeColorMeta.setAttribute("content", isDark ? "#070916" : "#f1f5f9");
    }
    safeSetStorage(STORAGE_KEYS.theme, state.theme);
  }

  function applyLanguage() {
    document.documentElement.lang = state.lang;
    document.title = t("pageTitle");
    dom.langBtn.textContent = state.lang === "ru" ? "EN" : "RU";

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key === "step1" || key === "step2" || key === "step3") {
        el.innerHTML = t(key);
      } else {
        el.textContent = t(key);
      }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
    });

    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria")));
    });

    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
    });

    if (dom.statusPill.classList.contains("online")) {
      dom.statusText.textContent = t("statusOnline");
    } else if (dom.statusPill.classList.contains("offline")) {
      dom.statusText.textContent = t("statusOffline");
    } else {
      dom.statusText.textContent = t("statusChecking");
    }

    if (state.extractData) {
      renderFormats();
      updateDownloadCta();
    }
    if (!dom.readyCard.classList.contains("hidden")) {
      const supportsShare = Boolean(state.readyFile && canShareFile(state.readyFile));
      dom.saveGalleryLabel.textContent = t("saveToGallery");
      if (supportsShare) {
        dom.saveFileLabel.textContent = t("saveFileSecondary");
        dom.readyDesc.textContent = t("fileReadyDesc");
      } else {
        dom.saveFileLabel.textContent = state.fileConsumed && !state.readyFile ? t("downloadAgain") : t("saveToDevice");
        dom.readyDesc.textContent = t("fileReadyDescDesktop");
      }
    }
    renderHistory();
    safeSetStorage(STORAGE_KEYS.lang, state.lang);
  }

  function showToast(message) {
    clearTimeout(state.toastTimer);
    dom.toast.textContent = message;
    dom.toast.classList.remove("hidden");
    state.toastTimer = setTimeout(() => {
      dom.toast.classList.add("hidden");
    }, 2800);
  }

  function scrollIntoViewSmooth(el) {
    if (!el || typeof el.scrollIntoView !== "function") return;
    requestAnimationFrame(() => {
      el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  }

  function switchTab(tabName) {
    state.activeTab = tabName === "history" ? "history" : "download";
    const isDownload = state.activeTab === "download";

    dom.panelDownload.classList.toggle("hidden", !isDownload);
    dom.panelHistory.classList.toggle("hidden", isDownload);

    dom.tabDownload.classList.toggle("active", isDownload);
    dom.tabDownload.setAttribute("aria-selected", String(isDownload));
    dom.tabHistory.classList.toggle("active", !isDownload);
    dom.tabHistory.setAttribute("aria-selected", String(!isDownload));

    dom.mobileTabDownload.classList.toggle("active", isDownload);
    dom.mobileTabHistory.classList.toggle("active", !isDownload);

    if (!isDownload) {
      renderHistory();
    }
  }

  function formatDuration(sec) {
    if (!Number.isFinite(sec) || sec <= 0) return "";
    const total = Math.floor(sec);
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
  }

  function formatSize(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "";
    const mb = bytes / (1024 * 1024);
    if (mb >= 1) return `~${mb.toFixed(1)} ${t("unitMB")}`;
    return `~${Math.max(1, Math.round(bytes / 1024))} ${t("unitKB")}`;
  }

  function formatRelativeTime(ts) {
    if (!Number.isFinite(ts) || ts <= 0) return "";
    const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
    if (diffSec < 60) return t("timeJustNow");
    const mins = Math.floor(diffSec / 60);
    if (mins < 60) return t("timeMinAgo", { n: mins });
    const hours = Math.floor(mins / 60);
    if (hours < 24) return t("timeHourAgo", { n: hours });
    const days = Math.floor(hours / 24);
    if (days === 1) return t("timeYesterday");
    return t("timeDaysAgo", { n: days });
  }

  function localizeFormatLabel(fmt) {
    if (fmt.id === "best") return t("bestAvailableLabel");
    if (fmt.id === "audio_mp3") {
      return String(fmt.ext || "").toLowerCase() === "m4a"
        ? t("audioM4aLabel")
        : t("audioMp3Label");
    }
    return fmt.label;
  }

  function mapErrorMessage(errorCode, fallbackDetail, retryAfterSec) {
    const code = String(errorCode || "").toUpperCase();
    if (code === "RATE_LIMITED") {
      return t("errRateLimited", { sec: retryAfterSec || 30 });
    }
    const map = {
      INVALID_URL: "errInvalidUrl",
      UNSUPPORTED_URL: "errUnsupportedUrl",
      GEO_BLOCKED: "errGeoBlocked",
      BOT_CHECK: "errBotCheck",
      PRIVATE_VIDEO: "errPrivateVideo",
      TOO_LONG: "errTooLong",
      SERVER_BUSY: "errServerBusy",
    };
    if (map[code]) return t(map[code]);
    if (state.lang === "ru" && fallbackDetail) return fallbackDetail;
    return t("errGeneric");
  }

  async function fetchJson(url, options = {}, timeoutMs = 45000) {
    const controller = new AbortController();
    const externalSignal = options.signal;
    const onExternalAbort = () => controller.abort();
    if (externalSignal) {
      if (externalSignal.aborted) controller.abort();
      else externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }

    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...options, signal: controller.signal });
      const text = await res.text();
      let json = null;
      if (text) {
        try {
          json = JSON.parse(text);
        } catch {
          json = null;
        }
      }
      return { res, json };
    } finally {
      clearTimeout(timer);
      if (externalSignal) {
        externalSignal.removeEventListener("abort", onExternalAbort);
      }
    }
  }

  async function checkHealth() {
    try {
      const { res } = await fetchJson("/health", { method: "GET" }, 10000);
      if (res.ok) {
        dom.statusPill.classList.remove("offline");
        dom.statusPill.classList.add("online");
        dom.statusText.textContent = t("statusOnline");
      } else {
        throw new Error("unhealthy");
      }
    } catch {
      dom.statusPill.classList.remove("online");
      dom.statusPill.classList.add("offline");
      dom.statusText.textContent = t("statusOffline");
    }
  }

  function showError(message, failedAction = null) {
    dom.errorMsg.textContent = message;
    dom.errorBox.classList.remove("hidden");
    state.lastFailedAction = failedAction;
    dom.retryBtn.classList.toggle("hidden", !failedAction);
  }

  function hideError() {
    dom.errorBox.classList.add("hidden");
    state.lastFailedAction = null;
  }

  function updateInputMeta() {
    const val = dom.urlInput.value.trim();
    dom.clearBtn.classList.toggle("hidden", !val);
    const platform = detectPlatform(val);
    if (platform) {
      dom.detectedPlatform.textContent = platform;
      dom.detectedPlatform.classList.remove("hidden");
    } else {
      dom.detectedPlatform.classList.add("hidden");
    }
  }

  function resetToNewVideo() {
    dom.urlInput.value = "";
    updateInputMeta();
    hideError();
    cancelActiveJob(false);
    state.extractData = null;
    dom.previewCard.classList.add("hidden");
    dom.readyCard.classList.add("hidden");
    dom.supportedLine.classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
    dom.urlInput.focus();
  }

  async function extractVideo(options = {}) {
    const { autoDownloadBest = false } = options;
    const raw = dom.urlInput.value.trim();
    const cleanUrl = extractFirstUrl(raw);
    if (!cleanUrl) {
      showError(t("errInvalidUrl"));
      return null;
    }

    dom.urlInput.value = cleanUrl;
    updateInputMeta();
    hideError();
    cancelActiveJob(true);

    if (state.extractController) {
      state.extractController.abort();
    }
    const controller = new AbortController();
    state.extractController = controller;
    const seq = ++state.extractSeq;

    state.isExtracting = true;
    dom.extractBtn.disabled = true;
    dom.quickHdBtn.disabled = true;
    dom.extractSpinner.classList.remove("hidden");
    dom.extractBtnLabel.textContent = t("searching");
    dom.previewCard.classList.add("hidden");
    dom.progressCard.classList.add("hidden");
    dom.readyCard.classList.add("hidden");
    dom.supportedLine.classList.add("hidden");
    dom.skeletonCard.classList.remove("hidden");

    try {
      const { res, json } = await fetchJson(
        "/api/v1/extract",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: cleanUrl }),
          signal: controller.signal,
        },
        60000
      );

      if (seq !== state.extractSeq) return null;

      if (!res.ok) {
        const retryAfter = Number(res.headers.get("Retry-After") || "0");
        const msg = mapErrorMessage(json?.error_code, json?.detail, retryAfter);
        dom.supportedLine.classList.remove("hidden");
        showError(msg, () => extractVideo({ autoDownloadBest }));
        return null;
      }

      state.extractData = json;
      state.selectedFormatId = pickPreferredFormat(json.formats || []);
      renderPreview(json);
      saveHistoryItem(json);

      if (autoDownloadBest && state.selectedFormatId) {
        startDownload();
      }
      return json;
    } catch (err) {
      if (seq !== state.extractSeq) return null;
      dom.supportedLine.classList.remove("hidden");
      if (err && err.name === "AbortError") {
        showError(t("errTimeout"), () => extractVideo({ autoDownloadBest }));
      } else {
        showError(t("errNetwork"), () => extractVideo({ autoDownloadBest }));
      }
      return null;
    } finally {
      if (seq === state.extractSeq) {
        state.isExtracting = false;
        dom.extractBtn.disabled = false;
        dom.quickHdBtn.disabled = false;
        dom.extractSpinner.classList.add("hidden");
        dom.extractBtnLabel.textContent = t("findVideo");
        dom.skeletonCard.classList.add("hidden");
      }
    }
  }

  function pickPreferredFormat(formats) {
    const videos = formats.filter((f) => !f.is_audio_only);
    const f1080 = videos.find((f) => f.id === "best_1080" || String(f.quality).includes("1080"));
    if (f1080) return f1080.id;
    const f720 = videos.find((f) => f.id === "best_720" || String(f.quality).includes("720"));
    if (f720) return f720.id;
    return (videos[0] || formats[0] || {}).id || "best";
  }

  function renderPreview(data) {
    const thumbUrl = safeHttpUrl(data.thumbnail_url);
    if (thumbUrl) {
      dom.videoThumb.src = thumbUrl;
      dom.videoThumb.alt = data.title || "Video thumbnail";
      dom.videoThumb.classList.remove("hidden");
    } else {
      dom.videoThumb.removeAttribute("src");
      dom.videoThumb.classList.add("hidden");
    }

    const dur = formatDuration(data.duration);
    dom.videoDuration.textContent = dur;
    dom.videoDuration.classList.toggle("hidden", !dur);

    dom.videoPlatform.textContent = data.platform_name || data.platform || "Video";
    dom.videoTitle.textContent = data.title || data.url;
    dom.videoUploader.textContent = data.uploader || "";
    dom.videoUploader.classList.toggle("hidden", !data.uploader);

    renderFormats();
    updateDownloadCta();
    dom.previewCard.classList.remove("hidden");
  }

  function renderFormats() {
    const formats = state.extractData?.formats || [];
    dom.formatsGrid.replaceChildren();

    formats.forEach((fmt) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "format-btn" + (fmt.id === state.selectedFormatId ? " selected" : "");
      btn.setAttribute("role", "radio");
      btn.setAttribute("aria-checked", String(fmt.id === state.selectedFormatId));

      const labelEl = document.createElement("span");
      labelEl.className = "format-label";
      labelEl.textContent = localizeFormatLabel(fmt);

      const subParts = [];
      subParts.push(fmt.is_audio_only ? t("audioOnly") : String(fmt.ext || "MP4").toUpperCase());
      const sizeStr = formatSize(fmt.filesize_approx);
      if (sizeStr) subParts.push(sizeStr);

      const subEl = document.createElement("span");
      subEl.className = "format-sub";
      subEl.textContent = subParts.join(" · ");

      btn.append(labelEl, subEl);
      btn.addEventListener("click", () => {
        state.selectedFormatId = fmt.id;
        renderFormats();
        updateDownloadCta();
      });

      dom.formatsGrid.appendChild(btn);
    });
  }

  function getSelectedFormat() {
    const formats = state.extractData?.formats || [];
    return formats.find((f) => f.id === state.selectedFormatId) || formats[0] || null;
  }

  function updateDownloadCta() {
    const fmt = getSelectedFormat();
    if (!fmt) {
      dom.downloadBtnLabel.textContent = t("download");
      return;
    }
    if (fmt.is_audio_only) {
      const ext = String(fmt.ext || "MP3").toUpperCase();
      dom.downloadBtnLabel.textContent = t("downloadAudio", { ext });
    } else {
      const q = fmt.quality && fmt.quality !== "best" ? fmt.quality : "MP4";
      dom.downloadBtnLabel.textContent = t("downloadVideo", { quality: q });
    }
  }

  async function startDownload() {
    if (!state.extractData || !state.selectedFormatId) return;
    hideError();
    cancelActiveJob(true);

    const seq = ++state.downloadSeq;
    state.isDownloading = true;
    state.fileConsumed = false;
    dom.downloadBtn.disabled = true;
    dom.quickHdBtn.disabled = true;
    dom.readyCard.classList.add("hidden");
    dom.progressCard.classList.remove("hidden");
    dom.progressStage.textContent = t("preparing");
    dom.progressPct.textContent = "0%";
    dom.progressBar.value = 0;
    dom.progressStats.textContent = "";
    scrollIntoViewSmooth(dom.progressCard);

    try {
      const { res, json } = await fetchJson(
        "/api/v1/jobs",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: state.extractData.url,
            format_id: state.selectedFormatId,
          }),
        },
        45000
      );

      if (seq !== state.downloadSeq) return;

      if (!res.ok) {
        const retryAfter = Number(res.headers.get("Retry-After") || "0");
        const msg = mapErrorMessage(json?.error_code, json?.detail, retryAfter);
        finishDownloadWithError(msg);
        return;
      }

      if (json.mode === "direct") {
        const directUrl = `/api/v1/download?url=${encodeURIComponent(state.extractData.url)}&format_id=${encodeURIComponent(state.selectedFormatId)}`;
        state.activeJobMode = "direct";
        state.activeJobId = null;
        state.activeJobToken = null;
        transferAndCacheMedia(directUrl, seq, false);
        return;
      }

      state.activeJobMode = "server_job";
      state.activeJobId = json.job_id;
      state.activeJobToken = json.download_token || null;
      pollJob(json.job_id, json.download_token || null, seq, 0);
    } catch (err) {
      if (seq !== state.downloadSeq) return;
      const msg = err && err.name === "AbortError" ? t("errTimeout") : t("errNetwork");
      finishDownloadWithError(msg);
    }
  }

  async function pollJob(jobId, token, seq, retries) {
    if (seq !== state.downloadSeq || state.activeJobId !== jobId) return;

    const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";
    try {
      const { res, json } = await fetchJson(`/api/v1/jobs/${encodeURIComponent(jobId)}${tokenQs}`, { method: "GET" }, 15000);
      if (seq !== state.downloadSeq || state.activeJobId !== jobId) return;

      if (!res.ok) {
        finishDownloadWithError(mapErrorMessage(json?.error_code, json?.detail));
        return;
      }

      if (json.status === "failed" || json.stage === "failed") {
        finishDownloadWithError(mapErrorMessage(json.error_code, json.detail));
        return;
      }

      if (json.status === "cancelled" || json.stage === "cancelled") {
        resetDownloadUi();
        return;
      }

      if (json.status === "ready" || json.stage === "ready") {
        const effectiveToken = json.download_token || token;
        const fileTokenQs = effectiveToken ? `?token=${encodeURIComponent(effectiveToken)}` : "";
        transferAndCacheMedia(`/api/v1/jobs/${encodeURIComponent(jobId)}/file${fileTokenQs}`, seq, true);
        return;
      }

      const pct = Math.min(80, Math.max(0, Math.round((Number(json.percent) || 0) * 0.8)));
      dom.progressPct.textContent = `${pct}%`;
      dom.progressBar.value = pct;
      dom.progressStage.textContent =
        json.stage === "merging" || json.status === "merging"
          ? t("mergingOnServer")
          : t("downloadingOnServer");

      const stats = [];
      if (Number.isFinite(json.speed_bps) && json.speed_bps > 0) {
        stats.push(`${(json.speed_bps / (1024 * 1024)).toFixed(1)} ${t("speedUnit")}`);
      }
      if (Number.isFinite(json.eta_seconds) && json.eta_seconds > 0) {
        stats.push(`~${Math.round(json.eta_seconds)} ${t("etaUnit")}`);
      }
      dom.progressStats.textContent = stats.join(" · ");

      state.pollTimer = setTimeout(() => pollJob(jobId, token, seq, 0), 650);
    } catch {
      if (seq !== state.downloadSeq || state.activeJobId !== jobId) return;
      if (retries < 4) {
        state.pollTimer = setTimeout(() => pollJob(jobId, token, seq, retries + 1), 1200);
      } else {
        finishDownloadWithError(t("errNetwork"));
      }
    }
  }

  async function transferAndCacheMedia(downloadHref, seq, canHeadProbe) {
    if (seq !== state.downloadSeq) return;

    const controller = new AbortController();
    state.transferController = controller;
    const fmt = getSelectedFormat();

    try {
      // Check file size before buffering in browser memory (avoid mobile RAM spike >80 MB)
      if (canHeadProbe) {
        const headRes = await fetch(downloadHref, { method: "HEAD", signal: controller.signal });
        if (seq !== state.downloadSeq) return;
        const headLen = Number(headRes.headers.get("Content-Length") || "0");
        if (headLen > MAX_LOCAL_BLOB_BYTES) {
          showReadyCard(downloadHref, null);
          return;
        }
      }

      dom.progressStage.textContent = t("transferringToDevice");
      dom.progressStats.textContent = "";
      dom.progressPct.textContent = "82%";
      dom.progressBar.value = 82;

      const res = await fetch(downloadHref, { method: "GET", signal: controller.signal });
      if (seq !== state.downloadSeq) return;
      if (!res.ok) {
        let errJson = null;
        try {
          errJson = await res.json();
        } catch {
          errJson = null;
        }
        finishDownloadWithError(mapErrorMessage(errJson?.error_code, errJson?.detail));
        return;
      }

      const contentLen = Number(res.headers.get("Content-Length") || "0");
      const mimeType = (res.headers.get("Content-Type") || "").split(";")[0].trim() || (fmt?.is_audio_only ? "audio/mpeg" : "video/mp4");
      const fileName = parseFilenameFromHeader(
        res.headers.get("Content-Disposition"),
        state.extractData?.title,
        fmt?.ext || "mp4"
      );

      let blob;
      if (res.body && typeof res.body.getReader === "function") {
        const reader = res.body.getReader();
        const chunks = [];
        let received = 0;
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (seq !== state.downloadSeq) {
            reader.cancel().catch(() => {});
            return;
          }
          chunks.push(value);
          received += value.byteLength;
          if (contentLen > 0) {
            const pct = Math.min(99, 82 + Math.round((received / contentLen) * 17));
            dom.progressPct.textContent = `${pct}%`;
            dom.progressBar.value = pct;
          }
        }
        blob = new Blob(chunks, { type: mimeType });
      } else {
        blob = await res.blob();
      }

      if (seq !== state.downloadSeq) return;

      const file = new File([blob], fileName, { type: mimeType });
      const sourceUrl = state.extractData?.url;
      if (sourceUrl && file.size > 0 && file.size <= MAX_LOCAL_BLOB_BYTES) {
        await saveLocalMedia(sourceUrl, file);
        markHistoryDownloaded(sourceUrl, {
          fileName,
          fileSize: file.size,
          mimeType,
          qualityLabel: fmt ? (fmt.is_audio_only ? String(fmt.ext || "MP3").toUpperCase() : fmt.quality || "MP4") : "MP4",
        });
      }

      if (state.readyBlobUrl) {
        URL.revokeObjectURL(state.readyBlobUrl);
      }
      const blobUrl = URL.createObjectURL(file);
      state.readyBlobUrl = blobUrl;
      state.activeJobId = null;
      state.activeJobToken = null;
      showReadyCard(blobUrl, file);
    } catch (err) {
      if (seq !== state.downloadSeq) return;
      if (err && err.name === "AbortError") return;
      // Fallback: if direct URL wasn't consumed yet, expose direct link
      if (!canHeadProbe) {
        showReadyCard(downloadHref, null);
      } else {
        finishDownloadWithError(t("errNetwork"));
      }
    } finally {
      if (state.transferController === controller) {
        state.transferController = null;
      }
    }
  }

  function showReadyCard(downloadHref, localFile) {
    state.isDownloading = false;
    state.fileConsumed = false;
    state.readyFile = localFile || null;
    dom.downloadBtn.disabled = false;
    dom.quickHdBtn.disabled = false;
    dom.progressCard.classList.add("hidden");

    const supportsGalleryShare = Boolean(localFile && canShareFile(localFile));
    dom.saveGalleryBtn.classList.toggle("hidden", !supportsGalleryShare);
    dom.saveGalleryLabel.textContent = t("saveToGallery");

    dom.saveFileLink.setAttribute("href", downloadHref);
    if (localFile && localFile.name) {
      dom.saveFileLink.setAttribute("download", localFile.name);
    } else {
      dom.saveFileLink.setAttribute("download", "");
    }

    if (supportsGalleryShare) {
      dom.saveFileLink.classList.add("btn-save-secondary");
      dom.saveFileLabel.textContent = t("saveFileSecondary");
      dom.readyDesc.textContent = t("fileReadyDesc");
    } else {
      dom.saveFileLink.classList.remove("btn-save-secondary");
      dom.saveFileLabel.textContent = t("saveToDevice");
      dom.readyDesc.textContent = t("fileReadyDescDesktop");
    }

    dom.iosSaveTip.classList.toggle("hidden", !isIOS);
    dom.readyCard.classList.remove("hidden");
    scrollIntoViewSmooth(dom.readyCard);
  }

  function finishDownloadWithError(message) {
    resetDownloadUi();
    showError(message, () => startDownload());
  }

  function resetDownloadUi() {
    clearTimeout(state.pollTimer);
    state.pollTimer = null;
    state.isDownloading = false;
    dom.downloadBtn.disabled = false;
    dom.quickHdBtn.disabled = false;
    dom.progressCard.classList.add("hidden");
  }

  function cancelActiveJob(silent = false) {
    clearTimeout(state.pollTimer);
    state.pollTimer = null;
    if (state.transferController) {
      state.transferController.abort();
      state.transferController = null;
    }
    state.downloadSeq++;
    const jobId = state.activeJobId;
    const token = state.activeJobToken;
    state.activeJobId = null;
    state.activeJobToken = null;
    state.activeJobMode = null;

    if (jobId) {
      const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";
      fetch(`/api/v1/jobs/${encodeURIComponent(jobId)}${tokenQs}`, { method: "DELETE" }).catch(() => {});
    }
    if (!silent) {
      resetDownloadUi();
    }
  }

  // History
  function loadHistory() {
    try {
      const raw = safeGetStorage(STORAGE_KEYS.history, "[]");
      const parsed = JSON.parse(raw);
      state.history = Array.isArray(parsed) ? parsed.slice(0, 25) : [];
    } catch {
      state.history = [];
    }
    updateHistoryBadges();
    renderHistory();

    // Sync local file availability with IndexedDB
    listLocalMediaKeys().then((keys) => {
      let changed = false;
      state.history = state.history.map((item) => {
        const hasNow = keys.has(item.url);
        if (Boolean(item.hasLocalFile) !== hasNow) {
          changed = true;
          return { ...item, hasLocalFile: hasNow };
        }
        return item;
      });
      if (changed) {
        safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
        renderHistory();
      }
    });
  }

  function saveHistoryItem(data) {
    const existing = state.history.find((x) => x.url === data.url);
    const entry = {
      url: data.url,
      title: data.title || data.url,
      platform: data.platform_name || data.platform || "Video",
      thumb: safeHttpUrl(data.thumbnail_url) || "",
      ts: Date.now(),
      hasLocalFile: Boolean(existing?.hasLocalFile),
      fileName: existing?.fileName || "",
      fileSize: existing?.fileSize || 0,
      qualityLabel: existing?.qualityLabel || "",
      mimeType: existing?.mimeType || "",
    };
    state.history = [entry, ...state.history.filter((x) => x.url !== entry.url)].slice(0, 25);
    safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
    updateHistoryBadges();
    renderHistory();
  }

  function markHistoryDownloaded(url, meta) {
    state.history = state.history.map((item) =>
      item.url === url
        ? {
            ...item,
            ts: Date.now(),
            hasLocalFile: true,
            fileName: meta.fileName || item.fileName,
            fileSize: meta.fileSize || item.fileSize,
            qualityLabel: meta.qualityLabel || item.qualityLabel,
            mimeType: meta.mimeType || item.mimeType,
          }
        : item
    );
    safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
    renderHistory();
  }

  function removeHistoryItem(url) {
    state.history = state.history.filter((x) => x.url !== url);
    safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
    deleteLocalMedia(url);
    updateHistoryBadges();
    renderHistory();
  }

  function updateHistoryBadges() {
    const count = state.history.length;
    [dom.historyBadge, dom.mobileHistoryBadge].forEach((badge) => {
      badge.textContent = String(count);
      badge.classList.toggle("hidden", count === 0);
    });
    dom.clearHistoryBtn.classList.toggle("hidden", count === 0);
  }

  function renderHistory() {
    const query = (dom.historySearchInput.value || "").trim().toLowerCase();
    const filtered = query
      ? state.history.filter(
          (item) =>
            String(item.title || "").toLowerCase().includes(query) ||
            String(item.platform || "").toLowerCase().includes(query) ||
            String(item.url || "").toLowerCase().includes(query)
        )
      : state.history;

    dom.historyList.replaceChildren();

    if (filtered.length === 0) {
      dom.historyEmpty.classList.remove("hidden");
      const titleEl = dom.historyEmpty.querySelector(".history-empty-title");
      if (titleEl) {
        titleEl.textContent = state.history.length > 0 ? t("historyNoMatches") : t("historyEmptyTitle");
      }
      return;
    }

    dom.historyEmpty.classList.add("hidden");

    filtered.forEach((item) => {
      const row = document.createElement("div");
      row.className = "history-row";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "history-item";

      const safeThumb = safeHttpUrl(item.thumb);
      if (safeThumb) {
        const img = document.createElement("img");
        img.className = "history-thumb";
        img.src = safeThumb;
        img.alt = "";
        img.loading = "lazy";
        img.referrerPolicy = "no-referrer";
        img.addEventListener("error", () => img.classList.add("hidden"));
        btn.appendChild(img);
      }

      const meta = document.createElement("div");
      meta.className = "history-meta";

      const title = document.createElement("div");
      title.className = "history-title";
      title.textContent = item.title || item.url;

      const subParts = [item.platform || "Video"];
      if (item.hasLocalFile && item.qualityLabel) subParts.push(item.qualityLabel);
      if (item.hasLocalFile && item.fileSize) subParts.push(formatSize(item.fileSize));
      const relTime = formatRelativeTime(item.ts);
      if (relTime) subParts.push(relTime);

      const sub = document.createElement("div");
      sub.className = "history-sub";
      sub.textContent = subParts.join(" · ");

      meta.append(title, sub);
      btn.appendChild(meta);

      btn.addEventListener("click", () => {
        switchTab("download");
        dom.urlInput.value = item.url;
        updateInputMeta();
        extractVideo();
      });

      // Primary action on History row: Save to Gallery (if cached locally) OR 1-tap download
      const saveBtn = document.createElement("button");
      saveBtn.type = "button";
      if (item.hasLocalFile) {
        saveBtn.className = "history-action-btn history-save-btn";
        const useShareIcon = isIOS || typeof navigator.share === "function";
        saveBtn.appendChild(makeSvgIcon(useShareIcon ? "share" : "download"));
        const label = document.createElement("span");
        label.textContent = useShareIcon ? t("historyGalleryBtn") : t("historySaveBtn");
        saveBtn.appendChild(label);
        saveBtn.setAttribute("aria-label", t("saveToGallery"));
        saveBtn.setAttribute("title", t("saveToGallery"));
        saveBtn.addEventListener("click", async () => {
          const cachedFile = await getLocalMedia(item.url);
          if (cachedFile) {
            shareOrDownloadFile(cachedFile, item.title);
          } else {
            // File was evicted by browser — re-download seamlessly
            switchTab("download");
            dom.urlInput.value = item.url;
            updateInputMeta();
            extractVideo({ autoDownloadBest: true });
          }
        });
      } else {
        saveBtn.className = "history-action-btn";
        saveBtn.appendChild(makeSvgIcon("download"));
        saveBtn.setAttribute("aria-label", t("download"));
        saveBtn.setAttribute("title", t("download"));
        saveBtn.addEventListener("click", () => {
          switchTab("download");
          dom.urlInput.value = item.url;
          updateInputMeta();
          extractVideo({ autoDownloadBest: true });
        });
      }

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "history-action-btn";
      copyBtn.setAttribute("aria-label", t("copyLinkAria"));
      copyBtn.setAttribute("title", t("copyLinkAria"));
      copyBtn.appendChild(makeSvgIcon("copy"));
      copyBtn.addEventListener("click", () => copyToClipboard(item.url, t("toastCopiedLink")));

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "history-action-btn history-del-btn";
      delBtn.setAttribute("aria-label", t("deleteItemAria"));
      delBtn.setAttribute("title", t("deleteItemAria"));
      delBtn.appendChild(makeSvgIcon("close"));
      delBtn.addEventListener("click", () => removeHistoryItem(item.url));

      const actions = document.createElement("div");
      actions.className = "history-actions";
      actions.append(saveBtn, copyBtn, delBtn);

      row.append(btn, actions);
      dom.historyList.appendChild(row);
    });
  }

  // Install Modal
  function openInstallModal() {
    state.lastFocusedBeforeModal = document.activeElement;
    dom.shortcutTemplate.textContent = `${window.location.origin}/?url=`;
    dom.installModal.classList.remove("hidden");
    document.body.classList.add("modal-open");
    dom.closeModalBtn.focus();
  }

  function closeInstallModal() {
    dom.installModal.classList.add("hidden");
    document.body.classList.remove("modal-open");
    if (state.lastFocusedBeforeModal && typeof state.lastFocusedBeforeModal.focus === "function") {
      state.lastFocusedBeforeModal.focus();
    }
  }

  async function copyToClipboard(text, successMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg);
      return true;
    } catch {
      return false;
    }
  }

  function handleIncomingQueryParams() {
    const params = new URLSearchParams(window.location.search);
    const candidate = params.get("url") || params.get("text") || params.get("title");
    const foundUrl = extractFirstUrl(candidate || "");
    if (foundUrl) {
      dom.urlInput.value = foundUrl;
      updateInputMeta();
      try {
        window.history.replaceState({}, document.title, window.location.pathname);
      } catch {
        // Ignore
      }
      showToast(t("toastSharedUrlDetected"));
      extractVideo();
    }
  }

  async function handleQuickHdClick() {
    let currentClean = extractFirstUrl(dom.urlInput.value);
    if (!currentClean) {
      // Smart UX: try reading clipboard first instead of showing a harsh red error
      try {
        const clipText = await navigator.clipboard.readText();
        const clipUrl = extractFirstUrl(clipText);
        if (clipUrl) {
          dom.urlInput.value = clipUrl;
          updateInputMeta();
          currentClean = clipUrl;
        }
      } catch {
        // Clipboard permission denied — fall through to gentle focus hint
      }
    }

    if (!currentClean) {
      hideError();
      dom.urlInput.focus();
      showToast(t("toastPasteFirst"));
      return;
    }

    if (state.extractData && state.extractData.url === currentClean) {
      state.selectedFormatId = pickPreferredFormat(state.extractData.formats || []);
      renderFormats();
      updateDownloadCta();
      startDownload();
    } else {
      extractVideo({ autoDownloadBest: true });
    }
  }

  function bindEvents() {
    dom.themeBtn.addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      applyTheme();
    });

    dom.langBtn.addEventListener("click", () => {
      state.lang = state.lang === "ru" ? "en" : "ru";
      applyLanguage();
    });

    dom.tabDownload.addEventListener("click", () => switchTab("download"));
    dom.tabHistory.addEventListener("click", () => switchTab("history"));
    dom.mobileTabDownload.addEventListener("click", () => switchTab("download"));
    dom.mobileTabHistory.addEventListener("click", () => switchTab("history"));
    dom.mobileInstallQuick.addEventListener("click", () => {
      if (state.deferredInstallPrompt) {
        state.deferredInstallPrompt.prompt();
        state.deferredInstallPrompt = null;
      } else {
        openInstallModal();
      }
    });

    dom.urlInput.addEventListener("input", () => {
      updateInputMeta();
      if (!dom.urlInput.value.trim()) {
        hideError();
        if (!state.extractData) dom.supportedLine.classList.remove("hidden");
      }
    });

    dom.urlInput.addEventListener("paste", (e) => {
      const pasted = e.clipboardData?.getData("text") || "";
      const found = extractFirstUrl(pasted);
      if (found && !state.isExtracting) {
        e.preventDefault();
        dom.urlInput.value = found;
        updateInputMeta();
        extractVideo();
      }
    });

    dom.urlInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        extractVideo();
      }
    });

    dom.clearBtn.addEventListener("click", resetToNewVideo);
    dom.downloadAnotherBtn.addEventListener("click", resetToNewVideo);

    dom.pasteBtn.addEventListener("click", async () => {
      try {
        const text = await navigator.clipboard.readText();
        const found = extractFirstUrl(text);
        if (found) {
          dom.urlInput.value = found;
          updateInputMeta();
          extractVideo();
        } else if (text && text.trim()) {
          dom.urlInput.value = text.trim();
          updateInputMeta();
        } else {
          showToast(t("toastClipboardEmpty"));
        }
      } catch {
        showToast(t("toastClipboardEmpty"));
        dom.urlInput.focus();
      }
    });

    dom.extractBtn.addEventListener("click", () => extractVideo());
    dom.quickHdBtn.addEventListener("click", handleQuickHdClick);

    dom.dismissErrorBtn.addEventListener("click", hideError);
    dom.retryBtn.addEventListener("click", () => {
      if (typeof state.lastFailedAction === "function") {
        state.lastFailedAction();
      }
    });

    dom.downloadBtn.addEventListener("click", () => startDownload());
    dom.cancelBtn.addEventListener("click", () => cancelActiveJob(false));

    dom.saveGalleryBtn.addEventListener("click", () => {
      if (state.readyFile) {
        shareOrDownloadFile(state.readyFile, state.extractData?.title || state.readyFile.name);
      }
    });

    dom.saveFileLink.addEventListener("click", (e) => {
      if (state.readyFile) {
        showToast(t("toastDownloadStarted"));
        return;
      }
      if (state.activeJobMode === "server_job" && state.fileConsumed) {
        e.preventDefault();
        showToast(t("toastPreparingAgain"));
        startDownload();
        return;
      }
      if (state.activeJobMode === "server_job") {
        state.fileConsumed = true;
        dom.saveFileLabel.textContent = t("downloadAgain");
      }
      showToast(t("toastDownloadStarted"));
    });

    dom.videoThumb.addEventListener("error", () => {
      dom.videoThumb.classList.add("hidden");
    });

    dom.historySearchInput.addEventListener("input", () => renderHistory());
    dom.clearHistoryBtn.addEventListener("click", () => {
      state.history = [];
      safeSetStorage(STORAGE_KEYS.history, "[]");
      clearAllLocalMedia();
      updateHistoryBadges();
      renderHistory();
    });

    dom.shareAppBtn.addEventListener("click", async () => {
      const shareData = {
        title: "ClipVault",
        text: t("tagline"),
        url: window.location.origin,
      };
      if (navigator.share) {
        try {
          await navigator.share(shareData);
          return;
        } catch {
          // Fallback to clipboard
        }
      }
      copyToClipboard(window.location.origin, t("toastCopiedApp"));
    });

    dom.howToInstallBtn.addEventListener("click", openInstallModal);
    dom.installBtn.addEventListener("click", async () => {
      if (state.deferredInstallPrompt) {
        state.deferredInstallPrompt.prompt();
        await state.deferredInstallPrompt.userChoice.catch(() => {});
        state.deferredInstallPrompt = null;
        dom.installBanner.classList.add("hidden");
      } else {
        openInstallModal();
      }
    });

    dom.dismissInstallBtn.addEventListener("click", () => {
      dom.installBanner.classList.add("hidden");
      safeSetStorage(STORAGE_KEYS.installDismissed, "1");
    });

    dom.copyShortcutBtn.addEventListener("click", () => {
      copyToClipboard(`${window.location.origin}/?url=`, t("toastCopiedShortcut"));
    });

    dom.modalCloseX.addEventListener("click", closeInstallModal);
    dom.closeModalBtn.addEventListener("click", closeInstallModal);
    dom.installModal.addEventListener("click", (e) => {
      if (e.target === dom.installModal) closeInstallModal();
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !dom.installModal.classList.contains("hidden")) {
        closeInstallModal();
      }
    });

    window.addEventListener("beforeinstallprompt", (e) => {
      e.preventDefault();
      state.deferredInstallPrompt = e;
      if (!isStandalone && safeGetStorage(STORAGE_KEYS.installDismissed) !== "1") {
        dom.installBanner.classList.remove("hidden");
      }
    });

    window.addEventListener("appinstalled", () => {
      dom.installBanner.classList.add("hidden");
      state.deferredInstallPrompt = null;
    });
  }

  function initInstallBanner() {
    if (!isStandalone && isIOS && safeGetStorage(STORAGE_KEYS.installDismissed) !== "1") {
      dom.installBanner.classList.remove("hidden");
    }
  }

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  // Boot
  applyTheme();
  applyLanguage();
  loadHistory();
  bindEvents();
  initInstallBanner();
  registerServiceWorker();
  checkHealth();
  handleIncomingQueryParams();
})();
