(() => {
  "use strict";

  const STORAGE_KEYS = {
    lang: "clipvault_lang",
    theme: "clipvault_theme",
    history: "clipvault_web_history",
    installDismissed: "clipvault_install_dismissed",
    autoSearch: "clipvault_auto_search",
  };

  const I18N = {
    ru: {
      pageTitle: "ClipVault — Скачать видео",
      tagline: "Быстрое скачивание видео",
      statusChecking: "Проверка...",
      statusOnline: "Онлайн",
      statusOffline: "Офлайн",
      navDownload: "Скачать",
      navHistory: "История",
      navInstall: "На экран",
      installTitle: "Установите ClipVault как приложение",
      installDesc: "Работает на главном экране iPhone и Android без App Store",
      installCta: "Установить",
      moreSites: "+1000 сайтов",
      inputLabel: "Ссылка на видео",
      autoSearch: "Авто-поиск",
      inputPlaceholder: "https://youtube.com/... или tiktok.com/...",
      paste: "Вставить",
      findVideo: "Найти видео",
      searching: "Ищем видео...",
      quickHd: "1080p",
      errorHeading: "Ошибка",
      retry: "Повторить",
      chooseQuality: "Выберите качество",
      copyDirectAppLink: "Ссылка ClipVault",
      download: "Скачать",
      downloadVideo: "Скачать {quality}",
      downloadAudio: "Скачать {ext}",
      preparing: "Подготовка видео...",
      downloadingOnServer: "Скачивание на сервере...",
      mergingOnServer: "Обработка и склейка видео...",
      cancel: "Отмена",
      fileReadyTitle: "Готово к сохранению!",
      fileReadyDesc: "Нажмите кнопку ниже, чтобы сохранить файл на устройство.",
      saveToDevice: "Сохранить на устройство",
      downloadAgain: "Скачать ещё раз",
      iosSaveTip: "На iPhone файл сохранится в «Файлы → Загрузки». Откройте его там → Поделиться → «Сохранить видео» для переноса в Фото.",
      recentLinks: "Недавние ссылки",
      clearHistory: "Очистить всё",
      historySearchPlaceholder: "Поиск по истории...",
      historyEmptyTitle: "Пока пусто",
      historyEmptyDesc: "Ссылки, которые вы найдёте, автоматически сохранятся здесь на вашем устройстве.",
      historyNoMatches: "Ничего не найдено",
      shareWithFriends: "Поделиться с друзьями",
      howToInstall: "Установка и Shortcuts",
      footerNote: "Без регистрации и рекламы · Безопасные токены загрузки · Файлы удаляются сразу после передачи",
      modalTitle: "Как установить ClipVault",
      modalIosHeader: "iPhone / iPad (Safari)",
      step1: "Откройте эту страницу в <strong>Safari</strong> и нажмите кнопку <strong>«Поделиться»</strong> (квадрат со стрелкой вверх).",
      step2: "Пролистайте вниз и выберите <strong>«На экран «Домой»»</strong> (Add to Home Screen).",
      step3: "Нажмите <strong>«Добавить»</strong> — иконка ClipVault появится на экране навсегда без App Store.",
      modalShortcutsHeader: "Быстрый шаринг (Android и iOS Shortcuts)",
      modalShortcutsDesc: "На Android после установки PWA ClipVault сразу появится в системном меню «Поделиться». На iPhone можно создать команду в «Быстрых командах» (Shortcuts): «Открыть URL» с адресом ниже:",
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
      quotaTooltip: "Осталось скачиваний сегодня: {rem} из {lim}",
      toastCopiedLink: "Ссылка скопирована!",
      toastCopiedApp: "Ссылка на ClipVault скопирована — отправьте друзьям!",
      toastCopiedShortcut: "Шаблон для iOS Shortcuts скопирован!",
      toastClipboardEmpty: "Буфер обмена пуст или нет доступа — вставьте ссылку вручную.",
      toastSharedUrlDetected: "Ссылка получена — ищем видео...",
      toastDownloadStarted: "Загрузка файла началась!",
      toastPreparingAgain: "Готовим файл повторно...",
      errInvalidUrl: "Вставьте корректную ссылку http:// или https:// на видео.",
      errNetwork: "Не удалось связаться с сервером. Проверьте интернет и попробуйте снова.",
      errTimeout: "Сервер отвечает слишком долго. Попробуйте ещё раз.",
      errRateLimited: "Превышен лимит запросов. Повторите через {sec} сек.",
      errDailyLimit: "Суточный лимит скачиваний с вашего IP исчерпан. Попробуйте позже.",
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
      statusChecking: "Checking...",
      statusOnline: "Online",
      statusOffline: "Offline",
      navDownload: "Download",
      navHistory: "History",
      navInstall: "Install",
      installTitle: "Install ClipVault as an App",
      installDesc: "Works from your iPhone or Android Home Screen with no App Store",
      installCta: "Install",
      moreSites: "+1000 sites",
      inputLabel: "Video link",
      autoSearch: "Auto-find",
      inputPlaceholder: "https://youtube.com/... or tiktok.com/...",
      paste: "Paste",
      findVideo: "Find Video",
      searching: "Searching...",
      quickHd: "1080p",
      errorHeading: "Error",
      retry: "Try again",
      chooseQuality: "Choose quality",
      copyDirectAppLink: "ClipVault Link",
      download: "Download",
      downloadVideo: "Download {quality}",
      downloadAudio: "Download {ext}",
      preparing: "Preparing video...",
      downloadingOnServer: "Downloading on server...",
      mergingOnServer: "Processing & merging video...",
      cancel: "Cancel",
      fileReadyTitle: "Ready to save!",
      fileReadyDesc: "Tap the button below to save the file to your device.",
      saveToDevice: "Save to Device",
      downloadAgain: "Download again",
      iosSaveTip: "On iPhone, the file saves to Files → Downloads. Open it → Share → Save Video to move it to Photos.",
      recentLinks: "Recent links",
      clearHistory: "Clear all",
      historySearchPlaceholder: "Search history...",
      historyEmptyTitle: "No history yet",
      historyEmptyDesc: "Videos you look up are automatically saved here on your device.",
      historyNoMatches: "No matching links",
      shareWithFriends: "Share with friends",
      howToInstall: "Install & Shortcuts",
      footerNote: "No sign-up or ads · Signed download tokens · Files deleted immediately after transfer",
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
      quotaTooltip: "Downloads left today: {rem} of {lim}",
      toastCopiedLink: "Link copied!",
      toastCopiedApp: "ClipVault link copied — share it with friends!",
      toastCopiedShortcut: "iOS Shortcuts URL prefix copied!",
      toastClipboardEmpty: "Clipboard is empty or blocked — paste the link manually.",
      toastSharedUrlDetected: "Shared link received — finding video...",
      toastDownloadStarted: "Download started!",
      toastPreparingAgain: "Preparing file again...",
      errInvalidUrl: "Please paste a valid http:// or https:// video link.",
      errNetwork: "Cannot reach the server. Check your internet connection and retry.",
      errTimeout: "Server took too long to respond. Please try again.",
      errRateLimited: "Rate limit exceeded. Please try again in {sec}s.",
      errDailyLimit: "Daily download quota reached for your IP. Please try again later.",
      errServerBusy: "Server is busy with another download. Please try again in a few seconds.",
      errGeoBlocked: "This video is unavailable in the server's region or removed.",
      errBotCheck: "Platform temporarily requested verification (429/CAPTCHA). Please try again shortly.",
      errPrivateVideo: "This video is private, removed, or requires sign-in.",
      errUnsupportedUrl: "This URL or live stream is not supported.",
      errTooLong: "Video is too long (max 20 min) or exceeds the 200 MB limit.",
      errGeneric: "Failed to process video. Try another quality or link.",
    },
  };

  // Safe localStorage wrappers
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
      // Ignore storage quota / private mode errors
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

  // State
  const savedLang = safeGetStorage(STORAGE_KEYS.lang);
  const browserIsRu = (navigator.language || "ru").toLowerCase().startsWith("ru");
  const savedTheme = safeGetStorage(STORAGE_KEYS.theme);
  const prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;

  const state = {
    lang: savedLang === "en" || savedLang === "ru" ? savedLang : (browserIsRu ? "ru" : "en"),
    theme: savedTheme === "light" || savedTheme === "dark" ? savedTheme : (prefersLight ? "light" : "dark"),
    autoSearch: safeGetStorage(STORAGE_KEYS.autoSearch, "1") !== "0",
    activeTab: "download",
    extractData: null,
    selectedFormatId: null,
    activeJobId: null,
    activeJobToken: null,
    activeJobMode: null,
    fileConsumed: false,
    isExtracting: false,
    isDownloading: false,
    lastFailedAction: null,
    deferredInstallPrompt: null,
    extractController: null,
    extractSeq: 0,
    downloadSeq: 0,
    pollTimer: null,
    toastTimer: null,
    history: [],
    quota: null,
    lastFocusedBeforeModal: null,
  };

  // DOM References
  const $ = (id) => document.getElementById(id);
  const dom = {
    themeColorMeta: $("themeColorMeta"),
    statusPill: $("statusPill"),
    statusText: $("statusText"),
    quotaPill: $("quotaPill"),
    quotaText: $("quotaText"),
    themeBtn: $("themeBtn"),
    themeIcon: $("themeIcon"),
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
    autoSearchToggle: $("autoSearchToggle"),
    clearBtn: $("clearBtn"),
    pasteBtn: $("pasteBtn"),
    extractBtn: $("extractBtn"),
    extractSpinner: $("extractSpinner"),
    extractBtnLabel: $("extractBtnLabel"),
    quickHdBtn: $("quickHdBtn"),
    errorBox: $("errorBox"),
    errorTitle: $("errorTitle"),
    errorMsg: $("errorMsg"),
    retryBtn: $("retryBtn"),
    skeletonCard: $("skeletonCard"),
    previewCard: $("previewCard"),
    videoThumb: $("videoThumb"),
    videoDuration: $("videoDuration"),
    videoPlatform: $("videoPlatform"),
    videoTitle: $("videoTitle"),
    videoUploader: $("videoUploader"),
    shareVideoLinkBtn: $("shareVideoLinkBtn"),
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
    saveFileLink: $("saveFileLink"),
    saveFileLabel: $("saveFileLabel"),
    iosSaveTip: $("iosSaveTip"),
    clearHistoryBtn: $("clearHistoryBtn"),
    historySearchInput: $("historySearchInput"),
    historyList: $("historyList"),
    historyEmpty: $("historyEmpty"),
    shareAppBtn: $("shareAppBtn"),
    howToInstallBtn: $("howToInstallBtn"),
    installModal: $("installModal"),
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
    dom.themeIcon.textContent = state.theme === "dark" ? "☀️" : "🌙";
    if (dom.themeColorMeta) {
      dom.themeColorMeta.setAttribute("content", state.theme === "dark" ? "#070916" : "#f1f5f9");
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
        // Static trusted translation snippets only
        el.innerHTML = t(key);
      } else {
        el.textContent = t(key);
      }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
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
      dom.saveFileLabel.textContent = state.fileConsumed ? t("downloadAgain") : t("saveToDevice");
    }
    updateQuotaPill();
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

  // Formatting helpers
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
      if (fallbackDetail && /суточн|daily/i.test(fallbackDetail)) {
        return t("errDailyLimit");
      }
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

  // Health & Quota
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

  async function refreshQuota() {
    try {
      const { res, json } = await fetchJson("/api/v1/quota", { method: "GET" }, 8000);
      if (res.ok && json) {
        state.quota = json;
        updateQuotaPill();
      }
    } catch {
      // Non-fatal
    }
  }

  function updateQuotaPill() {
    const q = state.quota;
    if (!q || !q.rate_limit_enabled || !q.downloads_limit_per_day) {
      dom.quotaPill.classList.add("hidden");
      return;
    }
    const rem = Math.max(0, q.downloads_remaining_today);
    const lim = q.downloads_limit_per_day;
    dom.quotaText.textContent = `${rem}/${lim}`;
    dom.quotaPill.title = t("quotaTooltip", { rem, lim });
    dom.quotaPill.classList.remove("hidden", "low", "empty");
    if (rem === 0) dom.quotaPill.classList.add("empty");
    else if (rem <= 5) dom.quotaPill.classList.add("low");
  }

  // Error UI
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

  // Extract Video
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

  // Download Flow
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

      refreshQuota();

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
        showReadyCard(directUrl);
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
        showReadyCard(`/api/v1/jobs/${encodeURIComponent(jobId)}/file${fileTokenQs}`);
        return;
      }

      const pct = Math.min(99, Math.max(0, Math.round(Number(json.percent) || 0)));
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

  function showReadyCard(downloadHref) {
    state.isDownloading = false;
    state.fileConsumed = false;
    dom.downloadBtn.disabled = false;
    dom.quickHdBtn.disabled = false;
    dom.progressCard.classList.add("hidden");

    dom.saveFileLink.setAttribute("href", downloadHref);
    dom.saveFileLabel.textContent = t("saveToDevice");
    dom.iosSaveTip.classList.toggle("hidden", !isIOS);
    dom.readyCard.classList.remove("hidden");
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
  }

  function saveHistoryItem(data) {
    const entry = {
      url: data.url,
      title: data.title || data.url,
      platform: data.platform_name || data.platform || "Video",
      thumb: safeHttpUrl(data.thumbnail_url) || "",
      ts: Date.now(),
    };
    state.history = [entry, ...state.history.filter((x) => x.url !== entry.url)].slice(0, 25);
    safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
    updateHistoryBadges();
    renderHistory();
  }

  function removeHistoryItem(url) {
    state.history = state.history.filter((x) => x.url !== url);
    safeSetStorage(STORAGE_KEYS.history, JSON.stringify(state.history));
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

      const sub = document.createElement("div");
      sub.className = "history-sub";
      sub.textContent = `${item.platform || "Video"} · ${item.url}`;

      meta.append(title, sub);
      btn.appendChild(meta);

      btn.addEventListener("click", () => {
        switchTab("download");
        dom.urlInput.value = item.url;
        updateInputMeta();
        extractVideo();
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "history-del-btn";
      delBtn.setAttribute("aria-label", "Удалить");
      delBtn.textContent = "✕";
      delBtn.addEventListener("click", () => removeHistoryItem(item.url));

      row.append(btn, delBtn);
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

  // Incoming ?url= or Web Share Target (?text=...)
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

  // Event Listeners
  function bindEvents() {
    dom.themeBtn.addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      applyTheme();
    });

    dom.langBtn.addEventListener("click", () => {
      state.lang = state.lang === "ru" ? "en" : "ru";
      applyLanguage();
    });

    dom.autoSearchToggle.checked = state.autoSearch;
    dom.autoSearchToggle.addEventListener("change", () => {
      state.autoSearch = dom.autoSearchToggle.checked;
      safeSetStorage(STORAGE_KEYS.autoSearch, state.autoSearch ? "1" : "0");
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
      if (!dom.urlInput.value.trim()) hideError();
    });

    dom.urlInput.addEventListener("paste", (e) => {
      const pasted = e.clipboardData?.getData("text") || "";
      const found = extractFirstUrl(pasted);
      if (found && state.autoSearch && !state.isExtracting) {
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

    dom.clearBtn.addEventListener("click", () => {
      dom.urlInput.value = "";
      updateInputMeta();
      hideError();
      cancelActiveJob(false);
      state.extractData = null;
      dom.previewCard.classList.add("hidden");
      dom.readyCard.classList.add("hidden");
      dom.urlInput.focus();
    });

    dom.pasteBtn.addEventListener("click", async () => {
      try {
        const text = await navigator.clipboard.readText();
        const found = extractFirstUrl(text);
        if (found) {
          dom.urlInput.value = found;
          updateInputMeta();
          if (state.autoSearch) {
            extractVideo();
          }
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

    dom.quickHdBtn.addEventListener("click", () => {
      const currentClean = extractFirstUrl(dom.urlInput.value);
      if (state.extractData && currentClean && state.extractData.url === currentClean) {
        state.selectedFormatId = pickPreferredFormat(state.extractData.formats || []);
        renderFormats();
        updateDownloadCta();
        startDownload();
      } else {
        extractVideo({ autoDownloadBest: true });
      }
    });

    dom.retryBtn.addEventListener("click", () => {
      if (typeof state.lastFailedAction === "function") {
        state.lastFailedAction();
      }
    });

    dom.downloadBtn.addEventListener("click", () => startDownload());
    dom.cancelBtn.addEventListener("click", () => cancelActiveJob(false));

    dom.saveFileLink.addEventListener("click", (e) => {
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

    dom.shareVideoLinkBtn.addEventListener("click", () => {
      if (!state.extractData?.url) return;
      const appLink = `${window.location.origin}/?url=${encodeURIComponent(state.extractData.url)}`;
      copyToClipboard(appLink, t("toastCopiedLink"));
    });

    dom.videoThumb.addEventListener("error", () => {
      dom.videoThumb.classList.add("hidden");
    });

    dom.historySearchInput.addEventListener("input", () => renderHistory());
    dom.clearHistoryBtn.addEventListener("click", () => {
      state.history = [];
      safeSetStorage(STORAGE_KEYS.history, "[]");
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
  refreshQuota();
  handleIncomingQueryParams();
})();
