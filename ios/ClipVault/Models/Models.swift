import Foundation
import SwiftUI

// MARK: - App Theme

enum AppTheme: String, CaseIterable, Identifiable, Sendable {
    case system
    case light
    case dark

    var id: String { rawValue }

    var displayName: String {
        displayName(in: AppLanguage.currentSelection())
    }

    func displayName(in language: AppLanguage) -> String {
        switch self {
        case .system: return L10n.t(ru: "Системная", en: "System", language: language)
        case .light: return L10n.t(ru: "Светлая", en: "Light", language: language)
        case .dark: return L10n.t(ru: "Тёмная", en: "Dark", language: language)
        }
    }

    var colorScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .light: return .light
        case .dark: return .dark
        }
    }
}

// MARK: - Media Platform

enum MediaPlatform: String, Codable, CaseIterable, Identifiable, Hashable, Sendable {
    case tiktok
    case youtube
    case instagram
    case twitter
    case reddit
    case vk
    case vimeo
    case pinterest
    case twitch
    case facebook
    case other

    var id: String { rawValue }

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        let raw = (try? container.decode(String.self))?.lowercased() ?? "other"
        self = MediaPlatform(rawValue: raw) ?? .other
    }

    var displayName: String {
        displayName(in: AppLanguage.currentSelection())
    }

    func displayName(in language: AppLanguage) -> String {
        switch self {
        case .tiktok: return "TikTok"
        case .youtube: return "YouTube"
        case .instagram: return "Instagram"
        case .twitter: return "X"
        case .reddit: return "Reddit"
        case .vk: return "VK"
        case .vimeo: return "Vimeo"
        case .pinterest: return "Pinterest"
        case .twitch: return "Twitch"
        case .facebook: return "Facebook"
        case .other: return L10n.t(ru: "Другое", en: "Other", language: language)
        }
    }

    func resolvedDisplayName(customName: String?, in language: AppLanguage) -> String {
        let trimmed = customName?.trimmingCharacters(in: .whitespacesAndNewlines)
        if self == .other {
            if let trimmed, !trimmed.isEmpty,
               trimmed != "Другой сайт", trimmed != "Other Site" {
                return trimmed
            }
            return displayName(in: language)
        }
        if let trimmed, !trimmed.isEmpty {
            return trimmed
        }
        return displayName(in: language)
    }

    var sfSymbol: String {
        switch self {
        case .tiktok: return "music.note"
        case .youtube: return "play.rectangle.fill"
        case .instagram: return "camera.aperture"
        case .twitter: return "at"
        case .reddit: return "bubble.left.and.text.bubble.right.fill"
        case .vk: return "person.2.fill"
        case .vimeo: return "film.fill"
        case .pinterest: return "pin.fill"
        case .twitch: return "gamecontroller.fill"
        case .facebook: return "globe"
        case .other: return "link.circle.fill"
        }
    }

    var brandColor: Color {
        switch self {
        case .tiktok: return Color(red: 0.96, green: 0.16, blue: 0.42)
        case .youtube: return Color(red: 0.92, green: 0.12, blue: 0.15)
        case .instagram: return Color(red: 0.85, green: 0.24, blue: 0.56)
        case .twitter: return Color(red: 0.15, green: 0.60, blue: 0.95)
        case .reddit: return Color(red: 1.00, green: 0.31, blue: 0.08)
        case .vk: return Color(red: 0.00, green: 0.47, blue: 1.00)
        case .vimeo: return Color(red: 0.10, green: 0.72, blue: 0.92)
        case .pinterest: return Color(red: 0.85, green: 0.07, blue: 0.16)
        case .twitch: return Color(red: 0.57, green: 0.28, blue: 1.00)
        case .facebook: return Color(red: 0.09, green: 0.46, blue: 0.95)
        case .other: return Color.accentColor
        }
    }
}

enum DownloadsPlatformFilter: String, CaseIterable, Identifiable, Sendable {
    case all
    case tiktok
    case youtube
    case instagram
    case other

    var id: String { rawValue }

    var title: String {
        title(in: AppLanguage.currentSelection())
    }

    func title(in language: AppLanguage) -> String {
        switch self {
        case .all: return L10n.t(ru: "Все", en: "All", language: language)
        case .tiktok: return "TikTok"
        case .youtube: return "YouTube"
        case .instagram: return "Instagram"
        case .other: return L10n.t(ru: "Другие", en: "Other", language: language)
        }
    }

    func matches(_ platform: MediaPlatform) -> Bool {
        switch self {
        case .all: return true
        case .tiktok: return platform == .tiktok
        case .youtube: return platform == .youtube
        case .instagram: return platform == .instagram
        case .other:
            return platform != .tiktok && platform != .youtube && platform != .instagram
        }
    }
}

// MARK: - API Models

struct HealthResponse: Codable, Equatable, Sendable {
    let status: String
    let service: String
    let version: String
    let ytDlpVersion: String?
    let ffmpegAvailable: Bool?

    enum CodingKeys: String, CodingKey {
        case status
        case service
        case version
        case ytDlpVersion = "yt_dlp_version"
        case ffmpegAvailable = "ffmpeg_available"
    }
}

struct ExtractRequest: Codable, Sendable {
    let url: String
}

struct DownloadRequest: Codable, Sendable {
    let url: String
    let formatId: String

    enum CodingKeys: String, CodingKey {
        case url
        case formatId = "format_id"
    }
}

struct VideoFormat: Codable, Identifiable, Hashable, Sendable {
    let id: String
    let label: String
    let quality: String
    let ext: String
    let isAudioOnly: Bool
    let filesizeApprox: Int64?

    enum CodingKeys: String, CodingKey {
        case id
        case label
        case quality
        case ext
        case isAudioOnly = "is_audio_only"
        case filesizeApprox = "filesize_approx"
    }

    var formattedFileSize: String? {
        guard let filesizeApprox, filesizeApprox > 0 else { return nil }
        return MediaFormatting.formatBytes(filesizeApprox)
    }
}

struct ExtractResponse: Codable, Identifiable, Equatable, Sendable {
    let id: String
    let url: String
    let title: String
    let uploader: String?
    let platform: MediaPlatform
    let platformName: String
    let duration: Double?
    let thumbnailURL: String?
    let formats: [VideoFormat]

    enum CodingKeys: String, CodingKey {
        case id
        case url
        case title
        case uploader
        case platform
        case platformName = "platform_name"
        case duration
        case thumbnailURL = "thumbnail_url"
        case formats
    }

    var formattedDuration: String? {
        MediaFormatting.formatDuration(duration)
    }
}

struct APIErrorResponse: Codable, Sendable {
    let detail: String
    let errorCode: String?

    enum CodingKeys: String, CodingKey {
        case detail
        case errorCode = "error_code"
    }
}

struct JobStatusResponse: Codable, Equatable, Sendable {
    let jobId: String
    let mode: String
    let status: String
    let stage: String
    let percent: Double
    let speedBps: Int64?
    let etaSeconds: Int?
    let detail: String?
    let errorCode: String?

    enum CodingKeys: String, CodingKey {
        case jobId = "job_id"
        case mode
        case status
        case stage
        case percent
        case speedBps = "speed_bps"
        case etaSeconds = "eta_seconds"
        case detail
        case errorCode = "error_code"
    }

    init(
        jobId: String,
        mode: String,
        status: String,
        stage: String,
        percent: Double,
        speedBps: Int64?,
        etaSeconds: Int?,
        detail: String?,
        errorCode: String?
    ) {
        self.jobId = jobId
        self.mode = mode
        self.status = status
        self.stage = stage
        self.percent = percent
        self.speedBps = speedBps
        self.etaSeconds = etaSeconds
        self.detail = detail
        self.errorCode = errorCode
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        jobId = try container.decode(String.self, forKey: .jobId)
        mode = try container.decode(String.self, forKey: .mode)
        status = try container.decode(String.self, forKey: .status)
        stage = try container.decodeIfPresent(String.self, forKey: .stage) ?? status
        percent = try container.decodeIfPresent(Double.self, forKey: .percent) ?? 0
        speedBps = try container.decodeIfPresent(Int64.self, forKey: .speedBps)
        etaSeconds = try container.decodeIfPresent(Int.self, forKey: .etaSeconds)
        detail = try container.decodeIfPresent(String.self, forKey: .detail)
        errorCode = try container.decodeIfPresent(String.self, forKey: .errorCode)
    }
}

// MARK: - Local Persistence Models

struct DownloadedItem: Codable, Identifiable, Hashable, Sendable {
    let id: UUID
    let videoId: String
    let sourceURL: String
    let title: String
    let uploader: String?
    let platform: MediaPlatform
    let platformName: String
    let qualityLabel: String
    let formatId: String
    let fileExtension: String
    let fileName: String
    let fileSizeBytes: Int64
    let duration: Double?
    let thumbnailURL: String?
    let isAudioOnly: Bool
    let downloadedAt: Date

    var formattedFileSize: String {
        MediaFormatting.formatBytes(fileSizeBytes)
    }

    var formattedDuration: String? {
        MediaFormatting.formatDuration(duration)
    }
}

struct RecentLinkItem: Codable, Identifiable, Hashable, Sendable {
    let id: UUID
    let sourceURL: String
    let title: String
    let uploader: String?
    let platform: MediaPlatform
    let platformName: String
    let thumbnailURL: String?
    let duration: Double?
    let createdAt: Date
    var downloadedItemId: UUID?

    var formattedDuration: String? {
        MediaFormatting.formatDuration(duration)
    }
}

struct ClipVaultMetadataStore: Codable, Sendable {
    var downloadedItems: [DownloadedItem]
    var recentItems: [RecentLinkItem]

    static let empty = ClipVaultMetadataStore(downloadedItems: [], recentItems: [])
}

// MARK: - Server & Error States

enum ServerHealthState: Equatable, Sendable {
    case unknown
    case checking
    case wakingUp
    case online(HealthResponse)
    case offline(ClipVaultError)

    var badgeText: String {
        badgeText(in: AppLanguage.currentSelection())
    }

    func badgeText(in language: AppLanguage) -> String {
        switch self {
        case .unknown: return L10n.t(ru: "Проверка...", en: "Checking...", language: language)
        case .checking: return L10n.t(ru: "Подключение...", en: "Connecting...", language: language)
        case .wakingUp: return L10n.t(ru: "Просыпается", en: "Waking up", language: language)
        case .online: return L10n.t(ru: "Онлайн", en: "Online", language: language)
        case .offline: return L10n.t(ru: "Недоступен", en: "Offline", language: language)
        }
    }

    func offlineMessage(in language: AppLanguage) -> String? {
        if case .offline(let error) = self {
            return error.localizedDescription(in: language)
        }
        return nil
    }

    var badgeColor: Color {
        switch self {
        case .unknown, .checking: return .secondary
        case .wakingUp: return .orange
        case .online: return .green
        case .offline: return .red
        }
    }
}

enum DownloadPhase: Equatable, Sendable {
    case preparing
    case serverDownloading(percent: Double, speedBps: Int64?, etaSeconds: Int?)
    case serverMerging
    case transferring(progress: Double?)
}

enum ClipVaultError: LocalizedError, Equatable, Sendable {
    case invalidBackendURL
    case invalidVideoURL
    case unauthorized(detail: String? = nil)
    case rateLimited(detail: String? = nil)
    case geoBlocked
    case serverError(detail: String, code: String?)
    case httpStatus(statusCode: Int, isDownload: Bool)
    case notFound
    case networkError(String)
    case timeout
    case cancelled
    case invalidResponse
    case fileMoveFailed(String)

    var errorDescription: String? {
        localizedDescription(in: AppLanguage.currentSelection())
    }

    func localizedDescription(in language: AppLanguage) -> String {
        switch self {
        case .invalidBackendURL:
            return L10n.t(
                ru: "Указан некорректный адрес сервера в настройках.",
                en: "Invalid server URL specified in Settings.",
                language: language
            )
        case .invalidVideoURL:
            return L10n.t(
                ru: "Вставьте корректную ссылку на видео (http:// или https://).",
                en: "Paste a valid video link (http:// or https://).",
                language: language
            )
        case .unauthorized(let detail):
            if let detail = detail?.trimmingCharacters(in: .whitespacesAndNewlines),
               !detail.isEmpty,
               Self.matchesLanguage(detail, language: language) {
                return detail
            }
            return L10n.t(
                ru: "Доступ к серверу отклонён (401). Проверьте API-ключ в дополнительных настройках сервера.",
                en: "Server access denied (401). Check your API key in advanced server settings.",
                language: language
            )
        case .rateLimited(let detail):
            if let detail = detail?.trimmingCharacters(in: .whitespacesAndNewlines),
               !detail.isEmpty,
               Self.matchesLanguage(detail, language: language) {
                return detail
            }
            return L10n.t(
                ru: "Превышен лимит запросов к серверу (429). Пожалуйста, подождите немного и попробуйте снова.",
                en: "Server rate limit exceeded (429). Please wait a moment and try again.",
                language: language
            )
        case .geoBlocked:
            return L10n.t(
                ru: "Видео недоступно в регионе сервера (гео-ограничение или удалено).",
                en: "This video is unavailable in the server's region (geo-restricted or removed).",
                language: language
            )
        case .serverError(let detail, let code):
            return Self.localizedServerMessage(detail: detail, code: code, in: language)
        case .httpStatus(let statusCode, let isDownload):
            let prefix = isDownload
                ? L10n.t(ru: "Ошибка загрузки с сервера", en: "Server download error", language: language)
                : L10n.t(ru: "Ошибка сервера", en: "Server error", language: language)
            let codeWord = L10n.t(ru: "код", en: "code", language: language)
            return "\(prefix) (\(codeWord) \(statusCode))."
        case .notFound:
            return L10n.t(
                ru: "Задача загрузки не найдена на сервере.",
                en: "Download job not found on the server.",
                language: language
            )
        case .networkError(let message):
            return L10n.t(
                ru: "Ошибка сети: \(message)",
                en: "Network error: \(message)",
                language: language
            )
        case .timeout:
            return L10n.t(
                ru: "Сервер долго не отвечает (возможно, просыпается на Render). Попробуйте ещё раз.",
                en: "Server timed out (it may be waking up on Render). Please try again.",
                language: language
            )
        case .cancelled:
            return L10n.t(
                ru: "Загрузка отменена.",
                en: "Download cancelled.",
                language: language
            )
        case .invalidResponse:
            return L10n.t(
                ru: "Получен некорректный ответ от сервера.",
                en: "Received an invalid response from the server.",
                language: language
            )
        case .fileMoveFailed(let reason):
            return L10n.t(
                ru: "Не удалось сохранить файл на устройство: \(reason)",
                en: "Failed to save file to device: \(reason)",
                language: language
            )
        }
    }

    static func localizedServerMessage(detail: String, code: String?, in language: AppLanguage) -> String {
        let upperCode = code?.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        switch upperCode {
        case "BOT_CHECK":
            return L10n.t(
                ru: "Платформа запросила проверку на бота (CAPTCHA). Попробуйте позже или выберите другое видео.",
                en: "The platform requested bot verification (CAPTCHA). Please try again later or try another video.",
                language: language
            )
        case "PRIVATE_VIDEO":
            return L10n.t(
                ru: "Это видео скрыто, удалено или требует авторизации на платформе.",
                en: "This video is private, removed, or requires platform sign-in.",
                language: language
            )
        case "UNSUPPORTED_URL":
            return L10n.t(
                ru: "Этот сайт или формат ссылки пока не поддерживается.",
                en: "This website or link format is not supported yet.",
                language: language
            )
        case "TOO_LONG":
            return L10n.t(
                ru: "Видео слишком длинное или превышает допустимый размер. Попробуйте качество ниже.",
                en: "This video is too long or exceeds the size limit. Try selecting a lower quality.",
                language: language
            )
        case "SERVER_BUSY":
            return L10n.t(
                ru: "Сервер сейчас занят другими загрузками. Подождите немного и повторите попытку.",
                en: "The server is currently busy with other downloads. Please wait a moment and try again.",
                language: language
            )
        case "INVALID_URL":
            return L10n.t(
                ru: "Некорректная ссылка на видео. Проверьте адрес и попробуйте снова.",
                en: "Invalid video URL. Check the link and try again.",
                language: language
            )
        case "GEO_BLOCKED":
            return geoBlocked.localizedDescription(in: language)
        case "RATE_LIMITED":
            return L10n.t(
                ru: "Превышен лимит запросов к серверу (429). Пожалуйста, подождите немного и попробуйте снова.",
                en: "Server rate limit exceeded (429). Please wait a moment and try again.",
                language: language
            )
        case "UNAUTHORIZED":
            return L10n.t(
                ru: "Доступ к серверу отклонён (401). Проверьте API-ключ в дополнительных настройках сервера.",
                en: "Server access denied (401). Check your API key in advanced server settings.",
                language: language
            )
        case "EXTRACTION_FAILED":
            return L10n.t(
                ru: "Не удалось извлечь видео по этой ссылке. Проверьте, что ролик публичный и ссылка верная.",
                en: "Could not extract video from this link. Verify the video is public and the URL is correct.",
                language: language
            )
        case "DOWNLOAD_FAILED":
            return L10n.t(
                ru: "Не удалось скачать видео на сервере. Попробуйте ещё раз или выберите другое качество.",
                en: "Failed to download video on the server. Please try again or choose a different quality.",
                language: language
            )
        case "JOB_NOT_FOUND":
            return L10n.t(
                ru: "Задача загрузки не найдена на сервере или устарела.",
                en: "Download job not found on the server or has expired.",
                language: language
            )
        case "JOB_NOT_READY":
            return L10n.t(
                ru: "Файл ещё подготавливается на сервере. Подождите несколько секунд.",
                en: "The file is still being prepared on the server. Please wait a few seconds.",
                language: language
            )
        default:
            break
        }

        let lower = detail.lowercased()
        if lower.contains("unauthorized") || lower.contains("invalid api key") || lower.contains("api key") {
            return unauthorized(detail: detail).localizedDescription(in: language)
        }
        if lower.contains("rate limit") || lower.contains("too many requests") {
            return rateLimited(detail: detail).localizedDescription(in: language)
        }
        if lower.contains("geo") || lower.contains("not available in your country") || lower.contains("region") {
            return geoBlocked.localizedDescription(in: language)
        }
        if lower.contains("unsupported") || lower.contains("unable to extract") {
            return L10n.t(
                ru: "Не удалось извлечь видео по этой ссылке. Проверьте, что ролик публичный и ссылка верная.",
                en: "Could not extract video from this link. Verify the video is public and the URL is correct.",
                language: language
            )
        }
        if lower.contains("private") || lower.contains("login") || lower.contains("sign in") {
            return L10n.t(
                ru: "Это видео скрыто или требует авторизации на платформе.",
                en: "This video is private or requires platform sign-in.",
                language: language
            )
        }
        if lower.contains("too large") || lower.contains("size") {
            return L10n.t(
                ru: "Файл слишком большой для обработки. Выберите качество ниже.",
                en: "File is too large to process. Try selecting a lower quality.",
                language: language
            )
        }
        let trimmed = detail.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            return L10n.t(
                ru: "Не удалось выполнить запрос на сервере.",
                en: "Failed to complete server request.",
                language: language
            )
        }
        return trimmed
    }

    private static func matchesLanguage(_ text: String, language: AppLanguage) -> Bool {
        switch language.resolved {
        case .ru:
            return containsCyrillic(text)
        case .en:
            return !containsCyrillic(text)
        }
    }

    private static func containsCyrillic(_ text: String) -> Bool {
        text.unicodeScalars.contains { scalar in
            (0x0400...0x04FF).contains(scalar.value)
        }
    }
}

// MARK: - Formatting Helpers

enum MediaFormatting {
    static func localizedQualityLabel(_ raw: String, language: AppLanguage = AppLanguage.currentSelection()) -> String {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        switch trimmed.lowercased() {
        case "best":
            return L10n.t(ru: "Лучшее", en: "Best", language: language)
        case "audio":
            return L10n.t(ru: "Аудио", en: "Audio", language: language)
        default:
            return trimmed
        }
    }

    static func formatBytes(_ bytes: Int64) -> String {
        let formatter = ByteCountFormatter()
        formatter.allowedUnits = [.useKB, .useMB, .useGB]
        formatter.countStyle = .file
        return formatter.string(fromByteCount: max(0, bytes))
    }

    static func formatDuration(_ seconds: Double?) -> String? {
        guard let seconds, seconds.isFinite, seconds > 0 else { return nil }
        let total = Int(seconds.rounded())
        let hours = total / 3600
        let minutes = (total % 3600) / 60
        let secs = total % 60
        if hours > 0 {
            return String(format: "%d:%02d:%02d", hours, minutes, secs)
        }
        return String(format: "%d:%02d", minutes, secs)
    }

    static func formatSpeed(_ bps: Int64, language: AppLanguage = AppLanguage.currentSelection()) -> String {
        let clamped = max(0, bps)
        if clamped >= 1_000_000 {
            let unit = L10n.t(ru: "МБ/с", en: "MB/s", language: language)
            return String(format: "%.1f %@", Double(clamped) / 1_000_000.0, unit)
        }
        if clamped >= 1_000 {
            let kbps = Int((Double(clamped) / 1_000.0).rounded())
            let unit = L10n.t(ru: "КБ/с", en: "KB/s", language: language)
            return "\(kbps) \(unit)"
        }
        let unit = L10n.t(ru: "Б/с", en: "B/s", language: language)
        return "\(clamped) \(unit)"
    }

    static func formatETA(_ seconds: Int?, language: AppLanguage = AppLanguage.currentSelection()) -> String? {
        guard let seconds, seconds > 0 else { return nil }
        let secSuffix = L10n.t(ru: "с", en: "s", language: language)
        let minSuffix = L10n.t(ru: "м", en: "m", language: language)
        let hrSuffix = L10n.t(ru: "ч", en: "h", language: language)
        if seconds < 60 {
            return "~\(seconds)\(secSuffix)"
        }
        let minutes = seconds / 60
        let secs = seconds % 60
        if minutes < 60 {
            return secs > 0 ? "~\(minutes)\(minSuffix) \(secs)\(secSuffix)" : "~\(minutes)\(minSuffix)"
        }
        let hours = minutes / 60
        let remMinutes = minutes % 60
        return remMinutes > 0 ? "~\(hours)\(hrSuffix) \(remMinutes)\(minSuffix)" : "~\(hours)\(hrSuffix)"
    }
}
