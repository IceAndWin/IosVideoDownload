import SwiftUI

struct HomeView: View {
    @Binding var selectedTab: ClipVaultTab

    @EnvironmentObject private var downloadManager: DownloadManager
    @EnvironmentObject private var libraryStore: LibraryStore
    @AppStorage("backendBaseURL") private var backendBaseURL: String = APIClient.defaultBaseURL

    @FocusState private var isInputFocused: Bool
    @State private var playingItem: DownloadedItem?

    private let supportedPlatforms: [(name: String, symbol: String, color: Color)] = [
        ("TikTok", MediaPlatform.tiktok.sfSymbol, MediaPlatform.tiktok.brandColor),
        ("YouTube", MediaPlatform.youtube.sfSymbol, MediaPlatform.youtube.brandColor),
        ("Instagram", MediaPlatform.instagram.sfSymbol, MediaPlatform.instagram.brandColor),
        ("X", MediaPlatform.twitter.sfSymbol, MediaPlatform.twitter.brandColor),
        ("VK", MediaPlatform.vk.sfSymbol, MediaPlatform.vk.brandColor),
        ("Reddit", MediaPlatform.reddit.sfSymbol, MediaPlatform.reddit.brandColor),
        ("+1000", "sparkles", .accentColor)
    ]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 18) {
                    heroHeader
                    supportedPlatformsStrip
                    urlInputCard

                    if let error = downloadManager.errorMessage {
                        errorBanner(error)
                    }

                    if downloadManager.isExtracting {
                        extractingStatusCard
                    }

                    if downloadManager.isDownloading {
                        downloadProgressCard
                    }

                    if let completed = downloadManager.lastCompletedItem, !downloadManager.isDownloading {
                        completedBanner(completed)
                    }

                    if let extract = downloadManager.extractResult, !downloadManager.isExtracting {
                        extractPreviewCard(extract)
                    }

                    recentVideosSection
                }
                .padding(.horizontal, 16)
                .padding(.top, 8)
                .padding(.bottom, 28)
            }
            .background(Color(.systemGroupedBackground).ignoresSafeArea())
            .toolbar(.hidden, for: .navigationBar)
            .onTapGesture {
                isInputFocused = false
            }
            .fullScreenCover(item: $playingItem) { item in
                VideoPlayerSheet(
                    item: item,
                    fileURL: libraryStore.fileURL(for: item),
                    onSaveToPhotos: {
                        try await libraryStore.saveVideoToPhotos(item)
                    }
                )
            }
        }
    }

    // MARK: - Hero Header

    private var heroHeader: some View {
        HStack(alignment: .center, spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 14, style: .continuous)
                    .fill(
                        LinearGradient(
                            colors: [Color(red: 0.25, green: 0.16, blue: 0.58), Color.accentColor],
                            startPoint: .topLeading,
                            endPoint: .bottomTrailing
                        )
                    )
                    .frame(width: 46, height: 46)

                Image(systemName: "arrow.down.circle.fill")
                    .font(.title2.weight(.semibold))
                    .foregroundColor(.white)
            }

            VStack(alignment: .leading, spacing: 2) {
                Text("ClipVault")
                    .font(.title2.weight(.bold))
                Text("Сохраняйте видео без ограничений")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            Button {
                Task {
                    await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                }
            } label: {
                HStack(spacing: 6) {
                    Circle()
                        .fill(downloadManager.serverHealth.badgeColor)
                        .frame(width: 8, height: 8)
                    Text(downloadManager.serverHealth.badgeText)
                        .font(.caption.weight(.semibold))
                        .foregroundColor(.primary)
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Color(.secondarySystemGroupedBackground))
                .clipShape(Capsule())
                .overlay(
                    Capsule()
                        .stroke(Color(.separator).opacity(0.35), lineWidth: 0.5)
                )
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Статус сервера: \(downloadManager.serverHealth.badgeText)")
        }
        .padding(.top, 4)
    }

    // MARK: - Supported Platforms Strip

    private var supportedPlatformsStrip: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(supportedPlatforms, id: \.name) { item in
                    HStack(spacing: 5) {
                        Image(systemName: item.symbol)
                            .font(.caption2.weight(.semibold))
                            .foregroundColor(item.color)
                        Text(item.name)
                            .font(.caption.weight(.medium))
                            .foregroundColor(.secondary)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 6)
                    .background(Color(.secondarySystemGroupedBackground))
                    .clipShape(Capsule())
                }
            }
        }
    }

    // MARK: - URL Input Card

    private var urlInputCard: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 8) {
                Text("Ссылка на видео")
                    .font(.subheadline.weight(.semibold))
                Spacer()
                if let platform = downloadManager.detectedPlatform {
                    PlatformBadge(platform: platform, compact: true)
                        .transition(.scale.combined(with: .opacity))
                }
            }

            HStack(spacing: 10) {
                Image(systemName: "link")
                    .foregroundColor(.secondary)
                    .font(.subheadline.weight(.medium))

                TextField(
                    "Вставьте ссылку на видео...",
                    text: Binding(
                        get: { downloadManager.urlInput },
                        set: { downloadManager.updateInput($0) }
                    )
                )
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled(true)
                .keyboardType(.URL)
                .submitLabel(.search)
                .focused($isInputFocused)
                .onSubmit {
                    triggerExtract()
                }

                if !downloadManager.urlInput.isEmpty {
                    Button {
                        downloadManager.clearInput()
                    } label: {
                        Image(systemName: "xmark.circle.fill")
                            .foregroundColor(.secondary)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Очистить ссылку")
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 12)
            .background(Color(.tertiarySystemGroupedBackground))
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))

            HStack(spacing: 10) {
                Button {
                    isInputFocused = false
                    downloadManager.pasteFromClipboard()
                } label: {
                    Label("Вставить", systemImage: "doc.on.clipboard")
                        .font(.subheadline.weight(.semibold))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 12)
                        .background(Color(.tertiarySystemGroupedBackground))
                        .foregroundColor(.primary)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
                .buttonStyle(.plain)
                .disabled(downloadManager.isBusy)

                Button {
                    triggerExtract()
                } label: {
                    Label("Найти видео", systemImage: "magnifyingglass")
                        .font(.subheadline.weight(.semibold))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 12)
                        .background(canSubmitURL ? Color.accentColor : Color.accentColor.opacity(0.45))
                        .foregroundColor(.white)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
                .buttonStyle(.plain)
                .disabled(!canSubmitURL || downloadManager.isBusy)

                Button {
                    triggerQuickDownload()
                } label: {
                    Image(systemName: "bolt.fill")
                        .font(.subheadline.weight(.bold))
                        .padding(.horizontal, 14)
                        .padding(.vertical, 12)
                        .background(canSubmitURL ? Color.orange : Color.orange.opacity(0.4))
                        .foregroundColor(.white)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
                .buttonStyle(.plain)
                .disabled(!canSubmitURL || downloadManager.isBusy)
                .accessibilityLabel("Быстрое скачивание в лучшем качестве")
            }

            Text("Подсказка: можно вставить весь текст из кнопки «Поделиться» — ссылка извлечётся автоматически. Молния ⚡ скачивает сразу в лучшем качестве.")
                .font(.caption2)
                .foregroundColor(.secondary)
        }
        .padding(16)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
    }

    private var canSubmitURL: Bool {
        !downloadManager.urlInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    // MARK: - Extracting & Download Status Cards

    private var extractingStatusCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 12) {
                ProgressView()
                VStack(alignment: .leading, spacing: 2) {
                    Text("Анализируем ссылку...")
                        .font(.subheadline.weight(.semibold))
                    if downloadManager.isServerWakingUpHint {
                        if downloadManager.isServerOnline {
                            Text("Обрабатываем форматы на сервере, ещё пару секунд...")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        } else {
                            Text("Сервер просыпается, подождите...")
                                .font(.caption)
                                .foregroundColor(.orange)
                        }
                    } else {
                        Text("Получаем доступные форматы и превью")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
                Spacer()
                Button("Отмена") {
                    downloadManager.cancelCurrentOperation()
                }
                .font(.caption.weight(.semibold))
                .foregroundColor(.red)
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var downloadStatusLabel: (text: String, isWarning: Bool) {
        switch downloadManager.downloadPhase {
        case .preparing:
            if !downloadManager.isServerOnline && downloadManager.isServerWakingUpHint {
                return ("Сервер просыпается, подождите...", true)
            }
            return ("Подготовка потока...", false)
        case .serverDownloading(let percent, let speedBps, let etaSeconds):
            var parts = ["Загрузка на сервере: \(Int(min(100, max(0, percent)).rounded()))%"]
            if let speedBps, speedBps > 0 {
                parts.append(MediaFormatting.formatSpeed(speedBps))
            }
            if let etaText = MediaFormatting.formatETA(etaSeconds) {
                parts.append(etaText)
            }
            return (parts.joined(separator: " · "), false)
        case .serverMerging:
            return ("Сборка MP4 со звуком...", false)
        case .transferring(let progress):
            if let progress {
                return ("Сохранение на iPhone: \(Int(min(100, max(0, progress * 100)).rounded()))%", false)
            }
            return ("Подключение к потоку...", false)
        }
    }

    private var downloadProgressCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                Image(systemName: "arrow.down.circle.fill")
                    .font(.title3)
                    .foregroundColor(.accentColor)

                VStack(alignment: .leading, spacing: 2) {
                    Text(downloadManager.activeDownloadTitle ?? "Загрузка медиа...")
                        .font(.subheadline.weight(.semibold))
                        .lineLimit(1)

                    let status = downloadStatusLabel
                    Text(status.text)
                        .font(.caption.monospacedDigit())
                        .foregroundColor(status.isWarning ? .orange : .secondary)
                        .lineLimit(2)
                }

                Spacer()

                Button {
                    downloadManager.cancelCurrentOperation()
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.title3)
                        .foregroundColor(.secondary)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Отменить загрузку")
            }

            if let progress = downloadManager.downloadProgress {
                ProgressView(value: min(1.0, max(0.0, progress)), total: 1.0)
                    .progressViewStyle(.linear)
                    .tint(Color.accentColor)
            } else {
                ProgressView()
                    .progressViewStyle(.linear)
                    .tint(Color.accentColor)
            }
        }
        .padding(16)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    // MARK: - Error & Success Banners

    private func errorBanner(_ message: String) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 10) {
                Image(systemName: "exclamationmark.triangle.fill")
                    .foregroundColor(.red)
                    .font(.body)

                Text(message)
                    .font(.subheadline)
                    .foregroundColor(.primary)
                    .fixedSize(horizontal: false, vertical: true)

                Spacer(minLength: 0)
            }

            if downloadManager.lastFailedAction != nil {
                HStack {
                    Spacer()
                    Button {
                        Task {
                            await downloadManager.retryLastAction(baseURL: backendBaseURL)
                        }
                    } label: {
                        Label("Повторить", systemImage: "arrow.clockwise")
                            .font(.caption.weight(.semibold))
                            .padding(.horizontal, 12)
                            .padding(.vertical, 6)
                            .background(Color.red.opacity(0.14))
                            .foregroundColor(.red)
                            .clipShape(Capsule())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .padding(14)
        .background(Color.red.opacity(0.08))
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Color.red.opacity(0.28), lineWidth: 1)
        )
    }

    private func completedBanner(_ item: DownloadedItem) -> some View {
        HStack(spacing: 12) {
            Image(systemName: "checkmark.circle.fill")
                .font(.title2)
                .foregroundColor(.green)

            VStack(alignment: .leading, spacing: 2) {
                Text("Видео сохранено!")
                    .font(.subheadline.weight(.semibold))
                Text("\(item.qualityLabel) · \(item.formattedFileSize)")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            Button("Смотреть") {
                playingItem = item
            }
            .font(.caption.weight(.semibold))
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(Color.green.opacity(0.16))
            .foregroundColor(.green)
            .clipShape(Capsule())

            Button("Загрузки") {
                selectedTab = .downloads
            }
            .font(.caption.weight(.semibold))
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(Color.accentColor.opacity(0.15))
            .foregroundColor(.accentColor)
            .clipShape(Capsule())
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.green.opacity(0.35), lineWidth: 1)
        )
    }

    // MARK: - Extracted Video Preview & Quality Card

    private func extractPreviewCard(_ extract: ExtractResponse) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            GeometryReader { geo in
                MediaThumbnailView(
                    thumbnailURL: extract.thumbnailURL,
                    platform: extract.platform,
                    isAudioOnly: false,
                    durationText: extract.formattedDuration,
                    width: geo.size.width,
                    height: 190
                )
            }
            .frame(height: 190)

            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 8) {
                    PlatformBadge(platform: extract.platform, customName: extract.platformName, compact: true)
                    if let uploader = extract.uploader, !uploader.isEmpty {
                        Text(uploader)
                            .font(.caption)
                            .foregroundColor(.secondary)
                            .lineLimit(1)
                    }
                    Spacer()
                }

                Text(extract.title)
                    .font(.headline)
                    .lineLimit(3)
            }

            if !extract.formats.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Выберите качество")
                        .font(.caption.weight(.semibold))
                        .foregroundColor(.secondary)

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(extract.formats) { format in
                                formatChip(format)
                            }
                        }
                    }
                }
            }

            Button {
                guard let format = downloadManager.selectedFormat ?? extract.formats.first else { return }
                Task {
                    await downloadManager.startDownload(
                        extract: extract,
                        format: format,
                        baseURL: backendBaseURL
                    )
                }
            } label: {
                HStack(spacing: 8) {
                    Image(systemName: "arrow.down.to.line")
                    if let format = downloadManager.selectedFormat ?? extract.formats.first {
                        Text("Скачать · \(format.quality)")
                    } else {
                        Text("Скачать")
                    }
                }
                .font(.headline)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 14)
                .background(Color.accentColor)
                .foregroundColor(.white)
                .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
            }
            .buttonStyle(.plain)
            .disabled(downloadManager.isBusy || extract.formats.isEmpty)
        }
        .padding(16)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
    }

    private func formatChip(_ format: VideoFormat) -> some View {
        let isSelected = downloadManager.selectedFormat?.id == format.id
        return Button {
            downloadManager.selectedFormat = format
        } label: {
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 5) {
                    Image(systemName: format.isAudioOnly ? "music.note" : "film")
                        .font(.caption.weight(.semibold))
                    Text(format.quality.isEmpty ? format.label : format.quality)
                        .font(.subheadline.weight(.semibold))
                }
                HStack(spacing: 4) {
                    Text(format.ext.uppercased())
                        .font(.caption2.weight(.medium))
                    if let size = format.formattedFileSize {
                        Text("· \(size)")
                            .font(.caption2)
                    }
                }
                .opacity(0.85)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 9)
            .background(isSelected ? Color.accentColor : Color(.tertiarySystemGroupedBackground))
            .foregroundColor(isSelected ? .white : .primary)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .stroke(isSelected ? Color.accentColor : Color.clear, lineWidth: 1.5)
            )
        }
        .buttonStyle(.plain)
    }

    // MARK: - Recent Videos Section

    private var recentVideosSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Последние видео")
                    .font(.title3.weight(.bold))
                Spacer()
                if !libraryStore.recentItems.isEmpty {
                    Text("\(libraryStore.recentItems.count)")
                        .font(.caption.weight(.semibold))
                        .foregroundColor(.secondary)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(Color(.secondarySystemGroupedBackground))
                        .clipShape(Capsule())
                }
            }

            if libraryStore.recentItems.isEmpty {
                VStack(spacing: 10) {
                    Image(systemName: "clock.arrow.circlepath")
                        .font(.system(size: 32))
                        .foregroundColor(.secondary)
                    Text("Пока нет недавних видео")
                        .font(.subheadline.weight(.semibold))
                    Text("Вставьте ссылку выше, чтобы найти и сохранить первое видео")
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 28)
                .padding(.horizontal, 16)
                .background(Color(.secondarySystemGroupedBackground))
                .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
            } else {
                LazyVStack(spacing: 10) {
                    ForEach(libraryStore.recentItems) { recent in
                        recentRow(recent)
                    }
                }
            }
        }
    }

    private func recentRow(_ recent: RecentLinkItem) -> some View {
        let downloaded = libraryStore.downloadedItem(forRecent: recent)

        return HStack(spacing: 12) {
            MediaThumbnailView(
                thumbnailURL: recent.thumbnailURL,
                platform: recent.platform,
                isAudioOnly: downloaded?.isAudioOnly ?? false,
                durationText: recent.formattedDuration,
                width: 92,
                height: 58
            )

            VStack(alignment: .leading, spacing: 4) {
                Text(recent.title)
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(2)

                HStack(spacing: 6) {
                    Image(systemName: recent.platform.sfSymbol)
                        .font(.caption2)
                        .foregroundColor(recent.platform.brandColor)
                    Text(recent.platformName)
                        .font(.caption2.weight(.medium))
                        .foregroundColor(.secondary)

                    Text("·")
                        .font(.caption2)
                        .foregroundColor(.secondary)

                    Text(recent.createdAt, style: .relative)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }

                if downloaded != nil {
                    Text("Скачано")
                        .font(.caption2.weight(.semibold))
                        .foregroundColor(.green)
                        .padding(.horizontal, 7)
                        .padding(.vertical, 2)
                        .background(Color.green.opacity(0.14))
                        .clipShape(Capsule())
                }
            }

            Spacer(minLength: 4)

            if let downloaded {
                Button {
                    playingItem = downloaded
                } label: {
                    Image(systemName: "play.circle.fill")
                        .font(.title2)
                        .foregroundColor(.accentColor)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Воспроизвести")
            } else {
                Button {
                    downloadManager.loadRecentForReDownload(recent, baseURL: backendBaseURL)
                } label: {
                    Image(systemName: "arrow.down.circle")
                        .font(.title2)
                        .foregroundColor(.accentColor)
                }
                .buttonStyle(.plain)
                .disabled(downloadManager.isBusy)
                .accessibilityLabel("Загрузить снова")
            }
        }
        .padding(12)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .contentShape(Rectangle())
        .onTapGesture {
            if let downloaded {
                playingItem = downloaded
            } else if !downloadManager.isBusy {
                downloadManager.loadRecentForReDownload(recent, baseURL: backendBaseURL)
            }
        }
    }

    // MARK: - Actions

    private func triggerExtract() {
        isInputFocused = false
        Task {
            await downloadManager.extractVideo(baseURL: backendBaseURL)
        }
    }

    private func triggerQuickDownload() {
        isInputFocused = false
        Task {
            await downloadManager.quickDownload(baseURL: backendBaseURL)
        }
    }
}
