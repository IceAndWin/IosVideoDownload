import Combine
import Foundation
import Photos

enum PhotoSaveError: LocalizedError, Sendable {
    case permissionDenied
    case audioNotSupported
    case fileMissing
    case saveFailed(String)

    var errorDescription: String? {
        switch self {
        case .permissionDenied:
            return L10n.t(
                ru: "Нет доступа к «Фото». Разрешите добавление в Настройках iOS → ClipVault → Фото.",
                en: "No access to Photos. Allow adding in iOS Settings → ClipVault → Photos."
            )
        case .audioNotSupported:
            return L10n.t(
                ru: "Аудиофайлы (MP3) нельзя сохранить в «Фото». Используйте «Поделиться», чтобы сохранить в «Файлы».",
                en: "Audio files (MP3) cannot be saved to Photos. Use Share to save to Files."
            )
        case .fileMissing:
            return L10n.t(
                ru: "Локальный файл не найден на устройстве.",
                en: "Local file not found on device."
            )
        case .saveFailed(let message):
            return L10n.t(
                ru: "Не удалось сохранить в «Фото»: \(message)",
                en: "Failed to save to Photos: \(message)"
            )
        }
    }
}

@MainActor
final class LibraryStore: ObservableObject {
    @Published private(set) var downloadedItems: [DownloadedItem] = []
    @Published private(set) var recentItems: [RecentLinkItem] = []
    @Published private(set) var totalStorageBytes: Int64 = 0

    private let maxRecentItems = 30
    private let fileManager = FileManager.default

    init() {
        ensureDirectoriesExist()
        loadMetadata()
    }

    // MARK: - Paths (Safe Across App Sandbox Updates)

    nonisolated static func documentsDirectoryURL() -> URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }

    nonisolated static func downloadsDirectoryURL() -> URL {
        documentsDirectoryURL().appendingPathComponent("Downloads", isDirectory: true)
    }

    nonisolated static func metadataFileURL() -> URL {
        documentsDirectoryURL().appendingPathComponent("clipvault_metadata.json")
    }

    nonisolated static func ensureDownloadsDirectoryExists() throws -> URL {
        var dir = downloadsDirectoryURL()
        if !FileManager.default.fileExists(atPath: dir.path) {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        var resourceValues = URLResourceValues()
        resourceValues.isExcludedFromBackup = true
        try? dir.setResourceValues(resourceValues)
        return dir
    }

    func fileURL(for item: DownloadedItem) -> URL {
        let baseDir = Self.downloadsDirectoryURL().standardizedFileURL
        let safeFileName = (item.fileName as NSString).lastPathComponent
        let sanitized = (safeFileName.isEmpty || safeFileName == "." || safeFileName == "..")
            ? item.id.uuidString
            : safeFileName
        let candidate = baseDir.appendingPathComponent(sanitized).standardizedFileURL
        let basePrefix = baseDir.path.hasSuffix("/") ? baseDir.path : baseDir.path + "/"
        guard candidate.path.hasPrefix(basePrefix) else {
            return baseDir.appendingPathComponent(item.id.uuidString)
        }
        return candidate
    }

    func fileExists(for item: DownloadedItem) -> Bool {
        isValidDownloadedFile(at: fileURL(for: item))
    }

    private func isValidDownloadedFile(at url: URL) -> Bool {
        guard fileManager.fileExists(atPath: url.path),
              let attrs = try? fileManager.attributesOfItem(atPath: url.path),
              let size = attrs[.size] as? NSNumber else {
            return false
        }
        return size.int64Value > 0
    }

    func downloadedItem(forRecent recent: RecentLinkItem) -> DownloadedItem? {
        if let id = recent.downloadedItemId,
           let match = downloadedItems.first(where: { $0.id == id }) {
            return match
        }
        return downloadedItems.first(where: { $0.sourceURL == recent.sourceURL })
    }

    // MARK: - Mutations

    func recordRecentExtraction(_ extract: ExtractResponse) {
        let existingDownloadedId = downloadedItems.first(where: { $0.sourceURL == extract.url })?.id
            ?? recentItems.first(where: { $0.sourceURL == extract.url })?.downloadedItemId

        recentItems.removeAll(where: { $0.sourceURL == extract.url })

        let recent = RecentLinkItem(
            id: UUID(),
            sourceURL: extract.url,
            title: extract.title,
            uploader: extract.uploader,
            platform: extract.platform,
            platformName: extract.platformName,
            thumbnailURL: extract.thumbnailURL,
            duration: extract.duration,
            createdAt: Date(),
            downloadedItemId: existingDownloadedId
        )

        recentItems.insert(recent, at: 0)
        if recentItems.count > maxRecentItems {
            recentItems = Array(recentItems.prefix(maxRecentItems))
        }
        saveMetadata()
    }

    func addDownloadedItem(_ item: DownloadedItem) {
        downloadedItems.removeAll(where: { $0.id == item.id })
        downloadedItems.insert(item, at: 0)

        let existingIndex = recentItems.firstIndex(where: { $0.sourceURL == item.sourceURL })
        if let idx = existingIndex {
            var updated = recentItems.remove(at: idx)
            updated.downloadedItemId = item.id
            recentItems.insert(updated, at: 0)
        } else {
            let recent = RecentLinkItem(
                id: UUID(),
                sourceURL: item.sourceURL,
                title: item.title,
                uploader: item.uploader,
                platform: item.platform,
                platformName: item.platformName,
                thumbnailURL: item.thumbnailURL,
                duration: item.duration,
                createdAt: item.downloadedAt,
                downloadedItemId: item.id
            )
            recentItems.insert(recent, at: 0)
        }

        if recentItems.count > maxRecentItems {
            recentItems = Array(recentItems.prefix(maxRecentItems))
        }

        recalculateStorage()
        saveMetadata()
    }

    func deleteDownloadedItem(_ item: DownloadedItem) {
        let url = fileURL(for: item)
        if fileManager.fileExists(atPath: url.path) {
            try? fileManager.removeItem(at: url)
        }
        downloadedItems.removeAll(where: { $0.id == item.id })

        for index in recentItems.indices where recentItems[index].downloadedItemId == item.id {
            recentItems[index].downloadedItemId = nil
        }

        recalculateStorage()
        saveMetadata()
    }

    func deleteAllDownloads() {
        let dir = Self.downloadsDirectoryURL()
        if let files = try? fileManager.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil) {
            for file in files {
                try? fileManager.removeItem(at: file)
            }
        }
        downloadedItems.removeAll()
        for index in recentItems.indices {
            recentItems[index].downloadedItemId = nil
        }
        recalculateStorage()
        saveMetadata()
    }

    func clearRecentHistory() {
        recentItems.removeAll()
        saveMetadata()
    }

    func clearCache() {
        URLCache.shared.removeAllCachedResponses()
    }

    // MARK: - Save to Photos

    func saveVideoToPhotos(_ item: DownloadedItem) async throws {
        if item.isAudioOnly || item.fileExtension.lowercased() == "mp3" {
            throw PhotoSaveError.audioNotSupported
        }

        let targetURL = fileURL(for: item)
        guard fileManager.fileExists(atPath: targetURL.path) else {
            throw PhotoSaveError.fileMissing
        }

        let status = await requestAddOnlyPhotoAuthorization()
        guard status == .authorized || status == .limited else {
            throw PhotoSaveError.permissionDenied
        }

        do {
            try await PHPhotoLibrary.shared().performChanges {
                PHAssetChangeRequest.creationRequestForAssetFromVideo(atFileURL: targetURL)
            }
        } catch {
            throw PhotoSaveError.saveFailed(error.localizedDescription)
        }
    }

    private func requestAddOnlyPhotoAuthorization() async -> PHAuthorizationStatus {
        let current = PHPhotoLibrary.authorizationStatus(for: .addOnly)
        if current == .authorized || current == .limited {
            return current
        }
        if current == .notDetermined {
            return await PHPhotoLibrary.requestAuthorization(for: .addOnly)
        }
        return current
    }

    // MARK: - Persistence

    private func ensureDirectoriesExist() {
        _ = try? Self.ensureDownloadsDirectoryExists()
    }

    private func loadMetadata() {
        let url = Self.metadataFileURL()
        guard fileManager.fileExists(atPath: url.path) else {
            recalculateStorage()
            return
        }

        do {
            let data = try Data(contentsOf: url)
            let decoder = JSONDecoder()
            decoder.dateDecodingStrategy = .iso8601
            let store = try decoder.decode(ClipVaultMetadataStore.self, from: data)

            // Keep only items whose local files still exist on disk and are non-empty (> 0 bytes)
            var prunedDownloads: [DownloadedItem] = []
            var didPrune = false

            for item in store.downloadedItems {
                let itemURL = fileURL(for: item)
                if isValidDownloadedFile(at: itemURL) {
                    prunedDownloads.append(item)
                } else {
                    didPrune = true
                    if fileManager.fileExists(atPath: itemURL.path) {
                        // Clean up corrupted 0-byte file on disk
                        try? fileManager.removeItem(at: itemURL)
                    }
                }
            }

            self.downloadedItems = prunedDownloads
            let validIds = Set(prunedDownloads.map(\.id))
            self.recentItems = store.recentItems.map { recent in
                var copy = recent
                if let dlId = copy.downloadedItemId, !validIds.contains(dlId) {
                    copy.downloadedItemId = nil
                    didPrune = true
                }
                return copy
            }
            recalculateStorage()

            if didPrune {
                saveMetadata()
            }
        } catch {
            // Preserve unreadable metadata file for recovery/debugging instead of silently overwriting it
            let backupURL = Self.documentsDirectoryURL().appendingPathComponent("clipvault_metadata.corrupt.json")
            try? fileManager.removeItem(at: backupURL)
            try? fileManager.copyItem(at: url, to: backupURL)
            self.downloadedItems = []
            self.recentItems = []
            recalculateStorage()
        }
    }

    private func saveMetadata() {
        let store = ClipVaultMetadataStore(
            downloadedItems: downloadedItems,
            recentItems: recentItems
        )
        do {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            encoder.dateEncodingStrategy = .iso8601
            let data = try encoder.encode(store)
            try data.write(to: Self.metadataFileURL(), options: [.atomic])
        } catch {
            // Ignore write error silently; metadata remains in memory
        }
    }

    private func recalculateStorage() {
        var total: Int64 = 0
        for item in downloadedItems {
            let path = fileURL(for: item).path
            if let attrs = try? fileManager.attributesOfItem(atPath: path),
               let size = attrs[.size] as? NSNumber {
                total += size.int64Value
            } else {
                total += item.fileSizeBytes
            }
        }
        totalStorageBytes = total
    }
}
