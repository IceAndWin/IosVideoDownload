import Foundation
import SwiftUI

// MARK: - App Theme

enum AppTheme: String, CaseIterable, Identifiable, Sendable {
    case system
    case light
    case dark

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .system: return "Системная"
        case .light: return "Светлая"
        case .dark: return "Тёмная"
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
        case .other: return "Другое"
        }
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
        switch self {
        case .all: return "Все"
        case .tiktok: return "TikTok"
        case .youtube: return "YouTube"
        case .instagram: return "Instagram"
        case .other: return "Другие"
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
    case offline(String)

    var badgeText: String {
        switch self {
        case .unknown: return "Проверка..."
        case .checking: return "Подключение..."
        case .wakingUp: return "Просыпается"
        case .online: return "Онлайн"
        case .offline: return "Недоступен"
        }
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
    case serverError(detail: String, code: String?)
    case notFound
    case networkError(String)
    case timeout
    case cancelled
    case invalidResponse
    case fileMoveFailed(String)

    var errorDescription: String? {
        switch self {
        case .invalidBackendURL:
            return "Указан некорректный адрес сервера в настройках."
        case .invalidVideoURL:
            return "Вставьте корректную ссылку на видео (http:// или https://)."
        case .unauthorized(let detail):
            if let detail = detail?.trimmingCharacters(in: .whitespacesAndNewlines),
               !detail.isEmpty,
               Self.containsCyrillic(detail) {
                return detail
            }
            return "Доступ к серверу отклонён (401). Проверьте API-ключ в дополнительных настройках сервера."
        case .rateLimited(let detail):
            if let detail = detail?.trimmingCharacters(in: .whitespacesAndNewlines),
               !detail.isEmpty,
               Self.containsCyrillic(detail) {
                return detail
            }
            return "Превышен лимит запросов к серверу (429). Пожалуйста, подождите немного и попробуйте снова."
        case .serverError(let detail, let code):
            return Self.localizedServerMessage(detail, code: code)
        case .notFound:
            return "Задача загрузки не найдена на сервере."
        case .networkError(let message):
            return "Ошибка сети: \(message)"
        case .timeout:
            return "Сервер долго не отвечает (возможно, просыпается на Render). Попробуйте ещё раз."
        case .cancelled:
            return "Загрузка отменена."
        case .invalidResponse:
            return "Получен некорректный ответ от сервера."
        case .fileMoveFailed(let reason):
            return "Не удалось сохранить файл на устройство: \(reason)"
        }
    }

    private static func localizedServerMessage(_ detail: String, code: String?) -> String {
        let upperCode = code?.uppercased()
        if upperCode == "UNAUTHORIZED" {
            return unauthorized(detail: detail).errorDescription ?? detail
        }
        if upperCode == "RATE_LIMITED" {
            return rateLimited(detail: detail).errorDescription ?? detail
        }

        let lower = detail.lowercased()
        if lower.contains("unauthorized") || lower.contains("invalid api key") || lower.contains("api key") {
            return unauthorized(detail: detail).errorDescription ?? detail
        }
        if lower.contains("rate limit") || lower.contains("too many requests") {
            return rateLimited(detail: detail).errorDescription ?? detail
        }
        if lower.contains("unsupported") || lower.contains("unable to extract") {
            return "Не удалось извлечь видео по этой ссылке. Проверьте, что ролик публичный и ссылка верная."
        }
        if lower.contains("private") || lower.contains("login") || lower.contains("sign in") {
            return "Это видео скрыто или требует авторизации на платформе."
        }
        if lower.contains("too large") || lower.contains("size") {
            return "Файл слишком большой для обработки. Выберите качество ниже."
        }
        return detail
    }

    private static func containsCyrillic(_ text: String) -> Bool {
        text.unicodeScalars.contains { scalar in
            (0x0400...0x04FF).contains(scalar.value)
        }
    }
}

// MARK: - Formatting Helpers

enum MediaFormatting {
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

    static func formatSpeed(_ bps: Int64) -> String {
        let clamped = max(0, bps)
        if clamped >= 1_000_000 {
            return String(format: "%.1f МБ/с", Double(clamped) / 1_000_000.0)
        }
        if clamped >= 1_000 {
            let kbps = Int((Double(clamped) / 1_000.0).rounded())
            return "\(kbps) КБ/с"
        }
        return "\(clamped) Б/с"
    }

    static func formatETA(_ seconds: Int?) -> String? {
        guard let seconds, seconds > 0 else { return nil }
        if seconds < 60 {
            return "~\(seconds)с"
        }
        let minutes = seconds / 60
        let secs = seconds % 60
        if minutes < 60 {
            return secs > 0 ? "~\(minutes)м \(secs)с" : "~\(minutes)м"
        }
        let hours = minutes / 60
        let remMinutes = minutes % 60
        return remMinutes > 0 ? "~\(hours)ч \(remMinutes)м" : "~\(hours)ч"
    }
}
