import Foundation

struct DownloadResult: Sendable {
    let fileName: String
    let fileExtension: String
    let fileSizeBytes: Int64
    let headerTitle: String?
    let headerPlatform: String?
}

final class APIClient: Sendable {
    static let defaultBaseURL = "https://clipvault-go.duckdns.org"
    static let defaultAPIKey = ""

    let apiKey: String

    init(apiKey: String = APIClient.defaultAPIKey) {
        self.apiKey = apiKey.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    // MARK: - URL Extraction & Platform Detection

    static func extractFirstURL(from rawText: String) -> String? {
        let trimmed = rawText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }

        if let detector = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue) {
            let range = NSRange(trimmed.startIndex..., in: trimmed)
            let matches = detector.matches(in: trimmed, options: [], range: range)
            for match in matches {
                if let url = match.url,
                   let scheme = url.scheme?.lowercased(),
                   scheme == "http" || scheme == "https" {
                    return cleanTrailingPunctuation(url.absoluteString)
                }
            }
        }

        // Fallback regex scan for http(s)://
        let pattern = #"https?://[^\s<>\"'\]\)]+"#
        if let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]),
           let match = regex.firstMatch(in: trimmed, range: NSRange(trimmed.startIndex..., in: trimmed)),
           let swiftRange = Range(match.range, in: trimmed) {
            return cleanTrailingPunctuation(String(trimmed[swiftRange]))
        }

        return nil
    }

    private static func cleanTrailingPunctuation(_ urlString: String) -> String {
        var result = urlString
        let trailingChars = CharacterSet(charactersIn: ".,;:!?\"'»)")
        while let last = result.unicodeScalars.last, trailingChars.contains(last) {
            result.removeLast()
        }
        return result
    }

    private static func matchesDomain(_ host: String, _ domain: String) -> Bool {
        host == domain || host.hasSuffix("." + domain)
    }

    static func detectPlatform(from urlString: String) -> MediaPlatform? {
        guard let extracted = extractFirstURL(from: urlString),
              let url = URL(string: extracted),
              let host = url.host?.lowercased() else {
            return nil
        }

        if matchesDomain(host, "tiktok.com") { return .tiktok }
        if matchesDomain(host, "youtube.com") || matchesDomain(host, "youtu.be") { return .youtube }
        if matchesDomain(host, "instagram.com") || matchesDomain(host, "instagr.am") { return .instagram }
        if matchesDomain(host, "x.com") || matchesDomain(host, "twitter.com") || host == "t.co" {
            return .twitter
        }
        if matchesDomain(host, "reddit.com") || matchesDomain(host, "redd.it") { return .reddit }
        if matchesDomain(host, "vk.com") || matchesDomain(host, "vk.ru") || matchesDomain(host, "vkvideo.ru") {
            return .vk
        }
        if matchesDomain(host, "vimeo.com") { return .vimeo }
        if matchesDomain(host, "pinterest.com") || host.hasPrefix("pinterest.") || host.contains(".pinterest.") || matchesDomain(host, "pin.it") {
            return .pinterest
        }
        if matchesDomain(host, "twitch.tv") { return .twitch }
        if matchesDomain(host, "facebook.com") || matchesDomain(host, "fb.watch") || matchesDomain(host, "fb.com") {
            return .facebook
        }
        return .other
    }

    // MARK: - Base URL Validation

    static func normalizedBaseURL(_ raw: String) throws -> URL {
        var cleaned = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        while cleaned.hasSuffix("/") {
            cleaned.removeLast()
        }
        guard !cleaned.isEmpty,
              let url = URL(string: cleaned),
              let scheme = url.scheme?.lowercased(),
              scheme == "http" || scheme == "https",
              url.host != nil else {
            throw ClipVaultError.invalidBackendURL
        }
        return url
    }

    // MARK: - Health Check

    func checkHealth(baseURL: String, apiKey overrideKey: String? = nil) async throws -> HealthResponse {
        let base = try Self.normalizedBaseURL(baseURL)
        let endpoint = base.appendingPathComponent("health")

        var request = URLRequest(url: endpoint)
        request.httpMethod = "GET"
        request.timeoutInterval = 45
        applyAuthHeader(to: &request, overrideKey: overrideKey)

        let (data, response) = try await performDataRequest(request)
        guard let http = response as? HTTPURLResponse else {
            throw ClipVaultError.invalidResponse
        }
        guard (200...299).contains(http.statusCode) else {
            throw Self.makeServerError(from: data, statusCode: http.statusCode)
        }

        do {
            return try JSONDecoder().decode(HealthResponse.self, from: data)
        } catch {
            throw ClipVaultError.invalidResponse
        }
    }

    // MARK: - Video Metadata Extraction

    func extractVideo(
        url videoURL: String,
        baseURL: String,
        apiKey overrideKey: String? = nil
    ) async throws -> ExtractResponse {
        let base = try Self.normalizedBaseURL(baseURL)
        let endpoint = base.appendingPathComponent("api/v1/extract")

        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.timeoutInterval = 90
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        applyAuthHeader(to: &request, overrideKey: overrideKey)
        request.httpBody = try JSONEncoder().encode(ExtractRequest(url: videoURL))

        let (data, response) = try await performDataRequest(request)
        guard let http = response as? HTTPURLResponse else {
            throw ClipVaultError.invalidResponse
        }
        guard (200...299).contains(http.statusCode) else {
            throw Self.makeServerError(from: data, statusCode: http.statusCode)
        }

        do {
            return try JSONDecoder().decode(ExtractResponse.self, from: data)
        } catch {
            throw ClipVaultError.invalidResponse
        }
    }

    // MARK: - Server Download Jobs API

    func createDownloadJob(
        url videoURL: String,
        formatId: String,
        baseURL: String,
        apiKey overrideKey: String? = nil
    ) async throws -> JobStatusResponse {
        let base = try Self.normalizedBaseURL(baseURL)
        let endpoint = base.appendingPathComponent("api/v1/jobs")

        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        applyAuthHeader(to: &request, overrideKey: overrideKey)
        request.httpBody = try JSONEncoder().encode(DownloadRequest(url: videoURL, formatId: formatId))

        let (data, response) = try await performDataRequest(request)
        guard let http = response as? HTTPURLResponse else {
            throw ClipVaultError.invalidResponse
        }
        if http.statusCode == 404 {
            let decoded = try? JSONDecoder().decode(APIErrorResponse.self, from: data)
            let hasErrorCode = decoded?.errorCode.map { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty } ?? false
            if !hasErrorCode {
                throw ClipVaultError.notFound
            }
        }
        guard (200...299).contains(http.statusCode) else {
            throw Self.makeServerError(from: data, statusCode: http.statusCode)
        }

        do {
            return try JSONDecoder().decode(JobStatusResponse.self, from: data)
        } catch {
            throw ClipVaultError.invalidResponse
        }
    }

    func getDownloadJob(
        jobId: String,
        baseURL: String,
        apiKey overrideKey: String? = nil
    ) async throws -> JobStatusResponse {
        let base = try Self.normalizedBaseURL(baseURL)
        let endpoint = base
            .appendingPathComponent("api/v1/jobs")
            .appendingPathComponent(jobId)

        var request = URLRequest(url: endpoint)
        request.httpMethod = "GET"
        request.timeoutInterval = 30
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        applyAuthHeader(to: &request, overrideKey: overrideKey)

        let (data, response) = try await performDataRequest(request)
        guard let http = response as? HTTPURLResponse else {
            throw ClipVaultError.invalidResponse
        }
        if http.statusCode == 404 {
            let decoded = try? JSONDecoder().decode(APIErrorResponse.self, from: data)
            let hasErrorCode = decoded?.errorCode.map { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty } ?? false
            if !hasErrorCode {
                throw ClipVaultError.notFound
            }
        }
        guard (200...299).contains(http.statusCode) else {
            throw Self.makeServerError(from: data, statusCode: http.statusCode)
        }

        do {
            return try JSONDecoder().decode(JobStatusResponse.self, from: data)
        } catch {
            throw ClipVaultError.invalidResponse
        }
    }

    func cancelDownloadJob(jobId: String, baseURL: String, apiKey overrideKey: String? = nil) async {
        guard let base = try? Self.normalizedBaseURL(baseURL) else { return }
        let endpoint = base
            .appendingPathComponent("api/v1/jobs")
            .appendingPathComponent(jobId)

        var request = URLRequest(url: endpoint)
        request.httpMethod = "DELETE"
        request.timeoutInterval = 10
        applyAuthHeader(to: &request, overrideKey: overrideKey)

        _ = try? await URLSession.shared.data(for: request)
    }

    func downloadJobFile(
        jobId: String,
        preferredExt: String,
        baseURL: String,
        apiKey overrideKey: String? = nil,
        onProgress: @Sendable @escaping (Double?) -> Void
    ) async throws -> DownloadResult {
        let base = try Self.normalizedBaseURL(baseURL)
        let endpoint = base
            .appendingPathComponent("api/v1/jobs")
            .appendingPathComponent(jobId)
            .appendingPathComponent("file")

        var request = URLRequest(url: endpoint)
        request.httpMethod = "GET"
        request.timeoutInterval = 180
        applyAuthHeader(to: &request, overrideKey: overrideKey)

        return try await performDownload(
            request: request,
            preferredExt: preferredExt,
            onProgress: onProgress
        )
    }

    // MARK: - Streaming Disk Download (URLSessionDownloadTask + Delegate)

    func downloadMedia(
        url videoURL: String,
        formatId: String,
        preferredExt: String,
        baseURL: String,
        apiKey overrideKey: String? = nil,
        onProgress: @Sendable @escaping (Double?) -> Void
    ) async throws -> DownloadResult {
        let base = try Self.normalizedBaseURL(baseURL)
        let downloadEndpoint = base.appendingPathComponent("api/v1/download")

        var request = URLRequest(url: downloadEndpoint)
        request.httpMethod = "POST"
        request.timeoutInterval = 180
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        applyAuthHeader(to: &request, overrideKey: overrideKey)
        request.httpBody = try JSONEncoder().encode(DownloadRequest(url: videoURL, formatId: formatId))

        return try await performDownload(
            request: request,
            preferredExt: preferredExt,
            onProgress: onProgress
        )
    }

    private func performDownload(
        request: URLRequest,
        preferredExt: String,
        onProgress: @Sendable @escaping (Double?) -> Void
    ) async throws -> DownloadResult {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 180
        config.timeoutIntervalForResource = 600
        config.waitsForConnectivity = true

        let delegate = DownloadTaskDelegate(
            preferredExt: preferredExt,
            onProgress: onProgress
        )
        let delegateQueue = OperationQueue()
        delegateQueue.maxConcurrentOperationCount = 1
        delegateQueue.name = "com.sto1xx.clipvault.downloadDelegate"

        let session = URLSession(configuration: config, delegate: delegate, delegateQueue: delegateQueue)

        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                guard delegate.attach(continuation: continuation, session: session) else {
                    return
                }
                let task = session.downloadTask(with: request)
                if delegate.attach(task: task) {
                    task.resume()
                }
            }
        } onCancel: {
            delegate.cancel()
        }
    }

    // MARK: - Helpers

    private func applyAuthHeader(to request: inout URLRequest, overrideKey: String?) {
        let rawKey = overrideKey ?? apiKey
        let cleaned = rawKey.trimmingCharacters(in: .whitespacesAndNewlines)
        if !cleaned.isEmpty {
            request.setValue(cleaned, forHTTPHeaderField: "X-API-Key")
        }
    }

    private func performDataRequest(_ request: URLRequest) async throws -> (Data, URLResponse) {
        do {
            return try await URLSession.shared.data(for: request)
        } catch let urlError as URLError {
            switch urlError.code {
            case .timedOut:
                throw ClipVaultError.timeout
            case .cancelled:
                throw ClipVaultError.cancelled
            default:
                throw ClipVaultError.networkError(urlError.localizedDescription)
            }
        } catch {
            if Task.isCancelled {
                throw ClipVaultError.cancelled
            }
            throw ClipVaultError.networkError(error.localizedDescription)
        }
    }

    static func makeServerError(
        from data: Data?,
        statusCode: Int,
        isDownload: Bool = false
    ) -> ClipVaultError {
        let decoded = data.flatMap { try? JSONDecoder().decode(APIErrorResponse.self, from: $0) }
        let codeUpper = decoded?.errorCode?
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .uppercased()

        if codeUpper == "UNAUTHORIZED" || statusCode == 401 {
            return .unauthorized(detail: decoded?.detail)
        }
        if codeUpper == "RATE_LIMITED" {
            return .rateLimited(detail: decoded?.detail)
        }
        if codeUpper == "GEO_BLOCKED" {
            return .geoBlocked
        }
        if let decoded, let codeUpper, !codeUpper.isEmpty {
            return .serverError(detail: decoded.detail, code: codeUpper)
        }
        if statusCode == 429 {
            return .rateLimited(detail: decoded?.detail)
        }
        if let decoded {
            return .serverError(detail: decoded.detail, code: decoded.errorCode)
        }
        return .httpStatus(statusCode: statusCode, isDownload: isDownload)
    }
}

// MARK: - URLSessionDownloadDelegate Bridge

private final class DownloadTaskDelegate: NSObject, URLSessionDownloadDelegate, @unchecked Sendable {
    private let lock = NSLock()
    private let preferredExt: String
    private let onProgress: @Sendable (Double?) -> Void

    private var continuation: CheckedContinuation<DownloadResult, Error>?
    private var session: URLSession?
    private weak var task: URLSessionDownloadTask?
    private var isCompleted = false
    private var isCancelled = false
    private var lastReportedProgress: Double?
    private var lastProgressReportTime: CFAbsoluteTime = 0
    private var hasReportedIndeterminate = false

    init(preferredExt: String, onProgress: @Sendable @escaping (Double?) -> Void) {
        self.preferredExt = preferredExt
        self.onProgress = onProgress
    }

    func attach(continuation: CheckedContinuation<DownloadResult, Error>, session: URLSession) -> Bool {
        lock.lock()
        if isCompleted || isCancelled {
            isCompleted = true
            lock.unlock()
            session.finishTasksAndInvalidate()
            continuation.resume(throwing: ClipVaultError.cancelled)
            return false
        }
        self.continuation = continuation
        self.session = session
        lock.unlock()
        return true
    }

    func attach(task: URLSessionDownloadTask) -> Bool {
        lock.lock()
        let shouldCancel = isCancelled || isCompleted
        self.task = task
        lock.unlock()
        if shouldCancel {
            task.cancel()
            return false
        }
        return true
    }

    func cancel() {
        lock.lock()
        isCancelled = true
        let currentTask = task
        lock.unlock()
        currentTask?.cancel()
        finish(with: .failure(ClipVaultError.cancelled))
    }

    private func finish(with result: Result<DownloadResult, Error>) {
        lock.lock()
        guard !isCompleted else {
            lock.unlock()
            return
        }
        isCompleted = true
        let cont = continuation
        let sess = session
        continuation = nil
        session = nil
        lock.unlock()

        sess?.finishTasksAndInvalidate()
        switch result {
        case .success(let value):
            cont?.resume(returning: value)
        case .failure(let error):
            cont?.resume(throwing: error)
        }
    }

    // MARK: URLSessionDownloadDelegate

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didWriteData bytesWritten: Int64,
        totalBytesWritten: Int64,
        totalBytesExpectedToWrite: Int64
    ) {
        if let http = downloadTask.response as? HTTPURLResponse,
           !(200..<300).contains(http.statusCode) {
            return
        }

        let now = CFAbsoluteTimeGetCurrent()
        let progressToEmit: Double?
        let shouldEmit: Bool

        lock.lock()
        if isCompleted || isCancelled {
            lock.unlock()
            return
        }

        if totalBytesExpectedToWrite > 0 {
            let fraction = min(1.0, max(0.0, Double(totalBytesWritten) / Double(totalBytesExpectedToWrite)))
            if lastReportedProgress == nil
                || fraction >= 1.0
                || abs(fraction - (lastReportedProgress ?? 0)) >= 0.01
                || (now - lastProgressReportTime) >= 0.1 {
                lastReportedProgress = fraction
                lastProgressReportTime = now
                progressToEmit = fraction
                shouldEmit = true
            } else {
                progressToEmit = nil
                shouldEmit = false
            }
        } else if !hasReportedIndeterminate || (now - lastProgressReportTime) >= 0.25 {
            hasReportedIndeterminate = true
            lastProgressReportTime = now
            progressToEmit = nil
            shouldEmit = true
        } else {
            progressToEmit = nil
            shouldEmit = false
        }
        lock.unlock()

        if shouldEmit {
            onProgress(progressToEmit)
        }
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        lock.lock()
        let alreadyFinishedOrCancelled = isCompleted || isCancelled
        lock.unlock()
        if alreadyFinishedOrCancelled {
            try? FileManager.default.removeItem(at: location)
            return
        }

        if let http = downloadTask.response as? HTTPURLResponse,
           !(200...299).contains(http.statusCode) {
            let error = parseErrorFromDownloadedTempFile(location: location, statusCode: http.statusCode)
            finish(with: .failure(error))
            return
        }

        let http = downloadTask.response as? HTTPURLResponse
        let rawExt = http?.value(forHTTPHeaderField: "X-Media-Ext") ?? preferredExt
        let cleanExt = sanitizeExtension(rawExt)
        let headerTitle = http?.value(forHTTPHeaderField: "X-Video-Title")?.removingPercentEncoding
            ?? http?.value(forHTTPHeaderField: "X-Video-Title")
        let headerPlatform = http?.value(forHTTPHeaderField: "X-Video-Platform")

        do {
            let downloadsDir = try LibraryStore.ensureDownloadsDirectoryExists()
            let fileName = "\(UUID().uuidString).\(cleanExt)"
            let destinationURL = downloadsDir.appendingPathComponent(fileName)

            if FileManager.default.fileExists(atPath: destinationURL.path) {
                try FileManager.default.removeItem(at: destinationURL)
            }
            try FileManager.default.moveItem(at: location, to: destinationURL)

            let attrs = try FileManager.default.attributesOfItem(atPath: destinationURL.path)
            let fileSize = (attrs[.size] as? NSNumber)?.int64Value ?? 0
            guard fileSize > 0 else {
                try? FileManager.default.removeItem(at: destinationURL)
                finish(with: .failure(ClipVaultError.invalidResponse))
                return
            }

            onProgress(1.0)
            let result = DownloadResult(
                fileName: fileName,
                fileExtension: cleanExt,
                fileSizeBytes: fileSize,
                headerTitle: headerTitle,
                headerPlatform: headerPlatform
            )
            finish(with: .success(result))
        } catch {
            finish(with: .failure(ClipVaultError.fileMoveFailed(error.localizedDescription)))
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        guard let error else {
            // No-op if didFinishDownloadingTo already completed the continuation; prevents hang otherwise.
            finish(with: .failure(ClipVaultError.invalidResponse))
            return
        }
        if let urlError = error as? URLError {
            switch urlError.code {
            case .cancelled:
                finish(with: .failure(ClipVaultError.cancelled))
            case .timedOut:
                finish(with: .failure(ClipVaultError.timeout))
            default:
                finish(with: .failure(ClipVaultError.networkError(urlError.localizedDescription)))
            }
            return
        }
        finish(with: .failure(ClipVaultError.networkError(error.localizedDescription)))
    }

    private func parseErrorFromDownloadedTempFile(location: URL, statusCode: Int) -> ClipVaultError {
        var payload: Data?
        if let handle = try? FileHandle(forReadingFrom: location) {
            defer { try? handle.close() }
            payload = handle.readData(ofLength: 65_536)
        }
        return APIClient.makeServerError(
            from: payload,
            statusCode: statusCode,
            isDownload: true
        )
    }

    private func sanitizeExtension(_ raw: String) -> String {
        let lower = raw
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .lowercased()
            .replacingOccurrences(of: ".", with: "")
        let allowed = CharacterSet.alphanumerics
        let filtered = String(lower.unicodeScalars.filter { allowed.contains($0) })
        return filtered.isEmpty ? "mp4" : filtered
    }
}
