import Combine
import Foundation
import UIKit

enum FailedAction: Equatable, Sendable {
    case extract(url: String)
    case download(extract: ExtractResponse, format: VideoFormat)
    case quickDownload(url: String)
}

@MainActor
final class DownloadManager: ObservableObject {
    @Published var serverHealth: ServerHealthState = .unknown
    @Published var urlInput: String = ""
    @Published var detectedPlatform: MediaPlatform?

    @Published var isExtracting: Bool = false
    @Published var extractResult: ExtractResponse?
    @Published var selectedFormat: VideoFormat?

    @Published var isDownloading: Bool = false
    @Published var downloadProgress: Double?
    @Published var isServerWakingUpHint: Bool = false
    @Published var activeDownloadTitle: String?
    @Published var lastCompletedItem: DownloadedItem?

    @Published var errorMessage: String?
    @Published var lastFailedAction: FailedAction?

    private let apiClient: APIClient
    private let libraryStore: LibraryStore
    private var activeTask: Task<Void, Never>?
    private var activeOperationID = UUID()

    init(libraryStore: LibraryStore, apiClient: APIClient = APIClient()) {
        self.libraryStore = libraryStore
        self.apiClient = apiClient
    }

    var isBusy: Bool {
        isExtracting || isDownloading
    }

    var isServerOnline: Bool {
        if case .online = serverHealth {
            return true
        }
        return false
    }

    // MARK: - Input Helpers

    func updateInput(_ newValue: String) {
        urlInput = newValue
        detectedPlatform = APIClient.detectPlatform(from: newValue)
        if newValue.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            errorMessage = nil
            lastFailedAction = nil
        }
    }

    func pasteFromClipboard() {
        guard let raw = UIPasteboard.general.string else { return }
        if let extracted = APIClient.extractFirstURL(from: raw) {
            urlInput = extracted
        } else {
            urlInput = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        detectedPlatform = APIClient.detectPlatform(from: urlInput)
        errorMessage = nil
        lastFailedAction = nil
        lastCompletedItem = nil
    }

    func clearInput() {
        urlInput = ""
        detectedPlatform = nil
        extractResult = nil
        selectedFormat = nil
        errorMessage = nil
        lastFailedAction = nil
        lastCompletedItem = nil
    }

    func loadRecentForReDownload(_ recent: RecentLinkItem, baseURL: String) {
        urlInput = recent.sourceURL
        detectedPlatform = recent.platform
        errorMessage = nil
        lastCompletedItem = nil
        Task {
            await extractVideo(baseURL: baseURL)
        }
    }

    // MARK: - Server Health

    func checkServerHealth(baseURL: String) async {
        serverHealth = .checking

        let wakeupTimer = Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 4_000_000_000)
            guard !Task.isCancelled else { return }
            if case .checking = self?.serverHealth {
                self?.serverHealth = .wakingUp
            }
        }

        defer { wakeupTimer.cancel() }

        do {
            let health = try await apiClient.checkHealth(baseURL: baseURL)
            serverHealth = .online(health)
        } catch {
            serverHealth = .offline(error.localizedDescription)
        }
    }

    // MARK: - Extract Video Metadata

    func extractVideo(baseURL: String) async {
        guard let cleanURL = APIClient.extractFirstURL(from: urlInput) else {
            errorMessage = ClipVaultError.invalidVideoURL.localizedDescription
            lastFailedAction = nil
            return
        }

        urlInput = cleanURL
        detectedPlatform = APIClient.detectPlatform(from: cleanURL)
        errorMessage = nil
        lastFailedAction = nil
        lastCompletedItem = nil
        extractResult = nil
        selectedFormat = nil

        activeTask?.cancel()
        let opID = UUID()
        activeOperationID = opID
        isExtracting = true
        isDownloading = false
        downloadProgress = nil
        activeDownloadTitle = nil
        isServerWakingUpHint = false

        let wakeupTask = startColdStartTimer(for: opID)

        let task = Task { @MainActor [weak self] in
            guard let self else { return }
            defer {
                wakeupTask.cancel()
                if self.activeOperationID == opID {
                    self.isExtracting = false
                    self.isServerWakingUpHint = false
                }
            }

            do {
                let response = try await self.apiClient.extractVideo(url: cleanURL, baseURL: baseURL)
                guard !Task.isCancelled, self.activeOperationID == opID else { return }
                self.extractResult = response
                self.selectedFormat = Self.pickPreferredFormat(from: response.formats)
                self.libraryStore.recordRecentExtraction(response)
            } catch let error as ClipVaultError where error == .cancelled {
                // Cancelled intentionally by user
            } catch {
                guard !Task.isCancelled, self.activeOperationID == opID else { return }
                self.errorMessage = error.localizedDescription
                self.lastFailedAction = .extract(url: cleanURL)
            }
        }

        activeTask = task
        await task.value
    }

    // MARK: - Download Media

    func startDownload(extract: ExtractResponse, format: VideoFormat, baseURL: String) async {
        activeTask?.cancel()
        let opID = UUID()
        activeOperationID = opID
        errorMessage = nil
        lastFailedAction = nil
        lastCompletedItem = nil
        isExtracting = false
        isDownloading = true
        downloadProgress = nil
        activeDownloadTitle = extract.title
        isServerWakingUpHint = false

        let wakeupTask = startColdStartTimer(for: opID)

        let task = Task { @MainActor [weak self] in
            guard let self else { return }
            defer {
                wakeupTask.cancel()
                if self.activeOperationID == opID {
                    self.isDownloading = false
                    self.downloadProgress = nil
                    self.isServerWakingUpHint = false
                    self.activeDownloadTitle = nil
                }
            }

            do {
                let result = try await self.apiClient.downloadMedia(
                    url: extract.url,
                    formatId: format.id,
                    preferredExt: format.ext,
                    baseURL: baseURL
                ) { [weak self] progress in
                    Task { @MainActor in
                        guard let self, self.activeOperationID == opID else { return }
                        self.isServerWakingUpHint = false
                        self.downloadProgress = progress
                    }
                }

                guard !Task.isCancelled, self.activeOperationID == opID else { return }

                let item = DownloadedItem(
                    id: UUID(),
                    videoId: extract.id,
                    sourceURL: extract.url,
                    title: extract.title,
                    uploader: extract.uploader,
                    platform: extract.platform,
                    platformName: extract.platformName,
                    qualityLabel: format.quality.isEmpty ? format.label : format.quality,
                    formatId: format.id,
                    fileExtension: result.fileExtension,
                    fileName: result.fileName,
                    fileSizeBytes: result.fileSizeBytes,
                    duration: extract.duration,
                    thumbnailURL: extract.thumbnailURL,
                    isAudioOnly: format.isAudioOnly || result.fileExtension.lowercased() == "mp3",
                    downloadedAt: Date()
                )

                self.libraryStore.addDownloadedItem(item)
                self.lastCompletedItem = item
            } catch let error as ClipVaultError where error == .cancelled {
                // Cancelled intentionally by user
            } catch {
                guard !Task.isCancelled, self.activeOperationID == opID else { return }
                self.errorMessage = error.localizedDescription
                self.lastFailedAction = .download(extract: extract, format: format)
            }
        }

        activeTask = task
        await task.value
    }

    // MARK: - Quick 1-Tap Download

    func quickDownload(baseURL: String) async {
        guard let cleanURL = APIClient.extractFirstURL(from: urlInput) else {
            errorMessage = ClipVaultError.invalidVideoURL.localizedDescription
            lastFailedAction = nil
            return
        }

        urlInput = cleanURL
        detectedPlatform = APIClient.detectPlatform(from: cleanURL)
        await extractVideo(baseURL: baseURL)

        if let extract = extractResult,
           let format = selectedFormat ?? Self.pickPreferredFormat(from: extract.formats) {
            await startDownload(extract: extract, format: format, baseURL: baseURL)
        } else if errorMessage != nil {
            lastFailedAction = .quickDownload(url: cleanURL)
        }
    }

    // MARK: - Cancel & Retry

    func cancelCurrentOperation() {
        activeOperationID = UUID()
        activeTask?.cancel()
        activeTask = nil
        isExtracting = false
        isDownloading = false
        downloadProgress = nil
        isServerWakingUpHint = false
        activeDownloadTitle = nil
    }

    func retryLastAction(baseURL: String) async {
        guard let action = lastFailedAction else { return }
        switch action {
        case .extract(let url):
            urlInput = url
            await extractVideo(baseURL: baseURL)
        case .download(let extract, let format):
            extractResult = extract
            selectedFormat = format
            await startDownload(extract: extract, format: format, baseURL: baseURL)
        case .quickDownload(let url):
            urlInput = url
            await quickDownload(baseURL: baseURL)
        }
    }

    // MARK: - Helpers

    private func startColdStartTimer(for opID: UUID) -> Task<Void, Never> {
        Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 4_000_000_000)
            guard !Task.isCancelled, let self, self.activeOperationID == opID else { return }
            if self.isExtracting || (self.isDownloading && self.downloadProgress == nil) {
                self.isServerWakingUpHint = true
            }
        }
    }

    private static func pickPreferredFormat(from formats: [VideoFormat]) -> VideoFormat? {
        let videoFormats = formats.filter { !$0.isAudioOnly }
        if let f1080 = videoFormats.first(where: { $0.quality.contains("1080") || $0.id.contains("1080") }) {
            return f1080
        }
        if let f720 = videoFormats.first(where: { $0.quality.contains("720") || $0.id.contains("720") }) {
            return f720
        }
        return videoFormats.first ?? formats.first
    }
}
