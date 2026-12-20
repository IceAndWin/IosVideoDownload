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
    @Published var selectedTab: Int = 0
    @Published var serverHealth: ServerHealthState = .unknown
    @Published var urlInput: String = ""
    @Published var detectedPlatform: MediaPlatform?

    @Published var isExtracting: Bool = false
    @Published var extractResult: ExtractResponse?
    @Published var selectedFormat: VideoFormat?

    @Published var isDownloading: Bool = false
    @Published var downloadProgress: Double?
    @Published var downloadPhase: DownloadPhase = .preparing
    @Published var isServerWakingUpHint: Bool = false
    @Published var activeDownloadTitle: String?
    @Published var lastCompletedItem: DownloadedItem?

    @Published var errorMessage: String?
    @Published var lastFailedAction: FailedAction?

    private let apiClient: APIClient
    private let libraryStore: LibraryStore
    private var activeTask: Task<Void, Never>?
    private var activeOperationID = UUID()
    private var activeServerJobId: String?
    private var activeJobBaseURL: String?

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

    func handleIncomingDeepLink(_ incomingURL: URL, baseURL: String) {
        guard incomingURL.scheme?.lowercased() == "clipvault" else { return }
        guard let components = URLComponents(url: incomingURL, resolvingAgainstBaseURL: false) else { return }
        let host = components.host?.lowercased() ?? ""
        let path = components.path.lowercased()
        guard host == "download" || path == "/download" else { return }

        guard let rawParam = components.queryItems?.first(where: { $0.name == "url" })?.value else {
            return
        }

        let trimmed = rawParam.trimmingCharacters(in: .whitespacesAndNewlines)
        selectedTab = 0

        guard let cleanURL = APIClient.extractFirstURL(from: trimmed) else {
            urlInput = trimmed
            detectedPlatform = APIClient.detectPlatform(from: trimmed)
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
            let health = try await apiClient.checkHealth(baseURL: baseURL, apiKey: currentAPIKey)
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

        cancelActiveServerJobIfNeeded()
        activeTask?.cancel()
        let opID = UUID()
        activeOperationID = opID
        isExtracting = true
        isDownloading = false
        downloadProgress = nil
        downloadPhase = .preparing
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
                let response = try await self.apiClient.extractVideo(
                    url: cleanURL,
                    baseURL: baseURL,
                    apiKey: self.currentAPIKey
                )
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
        cancelActiveServerJobIfNeeded()
        activeTask?.cancel()
        let opID = UUID()
        activeOperationID = opID
        activeJobBaseURL = baseURL
        errorMessage = nil
        lastFailedAction = nil
        lastCompletedItem = nil
        isExtracting = false
        isDownloading = true
        downloadProgress = nil
        downloadPhase = .preparing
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
                    self.downloadPhase = .preparing
                    self.isServerWakingUpHint = false
                    self.activeDownloadTitle = nil
                    self.activeServerJobId = nil
                    self.activeJobBaseURL = nil
                }
            }

            do {
                let result = try await self.performDownloadFlow(
                    extract: extract,
                    format: format,
                    baseURL: baseURL,
                    opID: opID
                )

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
            } catch is CancellationError {
                // Cancelled intentionally by user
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

    private func performDownloadFlow(
        extract: ExtractResponse,
        format: VideoFormat,
        baseURL: String,
        opID: UUID
    ) async throws -> DownloadResult {
        let createdJob: JobStatusResponse?
        do {
            createdJob = try await apiClient.createDownloadJob(
                url: extract.url,
                formatId: format.id,
                baseURL: baseURL,
                apiKey: currentAPIKey
            )
        } catch ClipVaultError.notFound {
            // Backward compatibility with servers that do not expose /api/v1/jobs
            createdJob = nil
        }

        guard !Task.isCancelled, activeOperationID == opID else {
            throw ClipVaultError.cancelled
        }

        guard let job = createdJob else {
            return try await downloadDirectStream(
                extract: extract,
                format: format,
                baseURL: baseURL,
                opID: opID
            )
        }

        if job.mode == "direct" {
            return try await downloadDirectStream(
                extract: extract,
                format: format,
                baseURL: baseURL,
                opID: opID
            )
        }

        return try await runServerJobAndDownload(
            initialJob: job,
            preferredExt: format.ext,
            baseURL: baseURL,
            opID: opID
        )
    }

    private func downloadDirectStream(
        extract: ExtractResponse,
        format: VideoFormat,
        baseURL: String,
        opID: UUID
    ) async throws -> DownloadResult {
        isServerWakingUpHint = false
        downloadPhase = .transferring(progress: nil)

        return try await apiClient.downloadMedia(
            url: extract.url,
            formatId: format.id,
            preferredExt: format.ext,
            baseURL: baseURL,
            apiKey: currentAPIKey
        ) { [weak self] progress in
            Task { @MainActor in
                guard let self, self.activeOperationID == opID else { return }
                self.isServerWakingUpHint = false
                self.downloadPhase = .transferring(progress: progress)
                self.downloadProgress = progress
            }
        }
    }

    private func runServerJobAndDownload(
        initialJob: JobStatusResponse,
        preferredExt: String,
        baseURL: String,
        opID: UUID
    ) async throws -> DownloadResult {
        activeServerJobId = initialJob.jobId
        var currentJob = initialJob

        while true {
            try Task.checkCancellation()
            guard activeOperationID == opID else {
                throw ClipVaultError.cancelled
            }

            if currentJob.status == "failed" || currentJob.stage == "failed" {
                if currentJob.errorCode?.uppercased() == "GEO_BLOCKED" {
                    throw ClipVaultError.geoBlocked
                }
                throw ClipVaultError.serverError(
                    detail: currentJob.detail ?? L10n.t(ru: "Не удалось скачать видео.", en: "Failed to download video."),
                    code: currentJob.errorCode
                )
            }

            if currentJob.status == "ready" || currentJob.stage == "ready" {
                break
            }

            isServerWakingUpHint = false
            if currentJob.stage == "merging" || currentJob.status == "merging" {
                downloadPhase = .serverMerging
                downloadProgress = 0.78
            } else {
                downloadPhase = .serverDownloading(
                    percent: currentJob.percent,
                    speedBps: currentJob.speedBps,
                    etaSeconds: currentJob.etaSeconds
                )
                downloadProgress = min(0.75, max(0.0, (currentJob.percent / 100.0) * 0.75))
            }

            try await Task.sleep(nanoseconds: 600_000_000)
            try Task.checkCancellation()
            guard activeOperationID == opID else {
                throw ClipVaultError.cancelled
            }

            currentJob = try await apiClient.getDownloadJob(
                jobId: initialJob.jobId,
                baseURL: baseURL,
                apiKey: currentAPIKey
            )
        }

        guard !Task.isCancelled, activeOperationID == opID else {
            throw ClipVaultError.cancelled
        }

        downloadPhase = .transferring(progress: 0)
        downloadProgress = 0.80

        let result = try await apiClient.downloadJobFile(
            jobId: initialJob.jobId,
            preferredExt: preferredExt,
            baseURL: baseURL,
            apiKey: currentAPIKey
        ) { [weak self] progress in
            Task { @MainActor in
                guard let self, self.activeOperationID == opID else { return }
                self.isServerWakingUpHint = false
                self.downloadPhase = .transferring(progress: progress)
                if let progress {
                    self.downloadProgress = 0.80 + (min(1.0, max(0.0, progress)) * 0.20)
                } else {
                    self.downloadProgress = 0.80
                }
            }
        }

        if activeOperationID == opID {
            activeServerJobId = nil
        }
        return result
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
        cancelActiveServerJobIfNeeded()
        activeOperationID = UUID()
        activeTask?.cancel()
        activeTask = nil
        isExtracting = false
        isDownloading = false
        downloadProgress = nil
        downloadPhase = .preparing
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

    private var currentAPIKey: String {
        UserDefaults.standard.string(forKey: "backendAPIKey") ?? APIClient.defaultAPIKey
    }

    private func cancelActiveServerJobIfNeeded() {
        guard let jobId = activeServerJobId, let baseURL = activeJobBaseURL else {
            activeServerJobId = nil
            activeJobBaseURL = nil
            return
        }
        activeServerJobId = nil
        activeJobBaseURL = nil
        let client = apiClient
        let key = currentAPIKey
        Task.detached {
            await client.cancelDownloadJob(jobId: jobId, baseURL: baseURL, apiKey: key)
        }
    }

    private func startColdStartTimer(for opID: UUID) -> Task<Void, Never> {
        Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 4_000_000_000)
            guard !Task.isCancelled, let self, self.activeOperationID == opID else { return }
            if self.isExtracting || (self.isDownloading && self.downloadPhase == .preparing && self.downloadProgress == nil) {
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
