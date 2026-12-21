import SwiftUI

struct HomeView: View {
    @Binding var selectedTab: Int

    @EnvironmentObject private var downloadManager: DownloadManager
    @EnvironmentObject private var libraryStore: LibraryStore
    @Environment(\.appLanguage) private var appLanguage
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

                    if let error = downloadManager.localizedErrorMessage(in: appLanguage) {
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
            .scrollDismissesKeyboard(.interactively)
            .background(Color(.systemGroupedBackground).ignoresSafeArea())
            .toolbar(.hidden, for: .navigationBar)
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
                Text(L10n.t(ru: "Сохраняйте видео без ограничений", en: "Save videos without limits", language: appLanguage))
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
                    Text(downloadManager.serverHealth.badgeText(in: appLanguage))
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
            .accessibilityLabel(
                L10n.t(
                    ru: "Статус сервера: \(downloadManager.serverHealth.badgeText(in: appLanguage))",
                    en: "Server status: \(downloadManager.serverHealth.badgeText(in: appLanguage))",
                    language: appLanguage
                )
            )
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
                Text(L10n.t(ru: "Ссылка на видео", en: "Video link", language: appLanguage))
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
                    L10n.t(ru: "Вставьте ссылку на видео...", en: "Paste a video link...", language: appLanguage),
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
                    .accessibilityLabel(L10n.t(ru: "Очистить ссылку", en: "Clear link", language: appLanguage))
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
                    Label(L10n.t(ru: "Вставить", en: "Paste", language: appLanguage), systemImage: "doc.on.clipboard")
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
                    Label(L10n.t(ru: "Найти видео", en: "Find Video", language: appLanguage), systemImage: "magnifyingglass")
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
                .accessibilityLabel(L10n.t(ru: "Быстрое скачивание в лучшем качестве", en: "Quick download in best quality", language: appLanguage))
            }

            Text(
                L10n.t(
                    ru: "Подсказка: можно вставить весь текст из кнопки «Поделиться» — ссылка извлечётся автоматически. Молния ⚡ скачивает сразу в лучшем качестве.",
                    en: "Tip: you can paste full Share text — the link is extracted automatically. Lightning ⚡ downloads immediately in best quality.",
                    language: appLanguage
                )
            )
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
                    Text(L10n.t(ru: "Анализируем ссылку...", en: "Analyzing link...", language: appLanguage))
                        .font(.subheadline.weight(.semibold))
                    if downloadManager.isServerWakingUpHint {
                        if downloadManager.isServerOnline {
                            Text(L10n.t(ru: "Обрабатываем форматы на сервере, ещё пару секунд...", en: "Processing formats on server, a few more seconds...", language: appLanguage))
                                .font(.caption)
                                .foregroundColor(.secondary)
                        } else {
                            Text(L10n.t(ru: "Сервер просыпается, подождите...", en: "Server is waking up, please wait...", language: appLanguage))
                                .font(.caption)
                                .foregroundColor(.orange)
                        }
                    } else {
                        Text(L10n.t(ru: "Получаем доступные форматы и превью", en: "Fetching available formats and preview", language: appLanguage))
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
                Spacer()
                Button(L10n.t(ru: "Отмена", en: "Cancel", language: appLanguage)) {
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
                return (L10n.t(ru: "Сервер просыпается, подождите...", en: "Server is waking up, please wait...", language: appLanguage), true)
            }
            return (L10n.t(ru: "Подготовка потока...", en: "Preparing stream...", language: appLanguage), false)
        case .serverDownloading(let percent, let speedBps, let etaSeconds):
            let pct = Int(min(100, max(0, percent)).rounded())
            var parts = [
                L10n.t(
                    ru: "Загрузка на сервере: \(pct)%",
                    en: "Downloading on server: \(pct)%",
                    language: appLanguage
                )
            ]
            if let speedBps, speedBps > 0 {
                parts.append(MediaFormatting.formatSpeed(speedBps, language: appLanguage))
            }
            if let etaText = MediaFormatting.formatETA(etaSeconds, language: appLanguage) {
                parts.append(etaText)
            }
            return (parts.joined(separator: " · "), false)
        case .serverMerging:
            return (L10n.t(ru: "Сборка MP4 со звуком...", en: "Merging MP4 with audio...", language: appLanguage), false)
        case .transferring(let progress):
            if let progress {
                let pct = Int(min(100, max(0, progress * 100)).rounded())
                return (
                    L10n.t(
                        ru: "Сохранение на iPhone: \(pct)%",
                        en: "Saving to iPhone: \(pct)%",
                        language: appLanguage
                    ),
                    false
                )
            }
            return (L10n.t(ru: "Подключение к потоку...", en: "Connecting to stream...", language: appLanguage), false)
        }
    }

    private var downloadProgressCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                Image(systemName: "arrow.down.circle.fill")
                    .font(.title3)
                    .foregroundColor(.accentColor)

                VStack(alignment: .leading, spacing: 2) {
                    Text(downloadManager.activeDownloadTitle ?? L10n.t(ru: "Загрузка медиа...", en: "Downloading media...", language: appLanguage))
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
                .accessibilityLabel(L10n.t(ru: "Отменить загрузку", en: "Cancel download", language: appLanguage))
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
                        Label(L10n.t(ru: "Повторить", en: "Retry", language: appLanguage), systemImage: "arrow.clockwise")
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
                Text(L10n.t(ru: "Видео сохранено!", en: "Video saved!", language: appLanguage))
                    .font(.subheadline.weight(.semibold))
                Text("\(MediaFormatting.localizedQualityLabel(item.qualityLabel, language: appLanguage)) · \(item.formattedFileSize)")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            Button(L10n.t(ru: "Смотреть", en: "Watch", language: appLanguage)) {
                playingItem = item
            }
            .font(.caption.weight(.semibold))
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(Color.green.opacity(0.16))
            .foregroundColor(.green)
            .clipShape(Capsule())

            Button(L10n.t(ru: "Загрузки", en: "Downloads", language: appLanguage)) {
                selectedTab = 1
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
                    Text(L10n.t(ru: "Выберите качество", en: "Select quality", language: appLanguage))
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
                        let qualityText = MediaFormatting.localizedQualityLabel(
                            format.quality.isEmpty ? format.label : format.quality,
                            language: appLanguage
                        )
                        Text("\(L10n.t(ru: "Скачать", en: "Download", language: appLanguage)) · \(qualityText)")
                    } else {
                        Text(L10n.t(ru: "Скачать", en: "Download", language: appLanguage))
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
                    Text(
                        MediaFormatting.localizedQualityLabel(
                            format.quality.isEmpty ? format.label : format.quality,
                            language: appLanguage
                        )
                    )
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
                Text(L10n.t(ru: "Последние видео", en: "Recent Videos", language: appLanguage))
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
                    Text(L10n.t(ru: "Пока нет недавних видео", en: "No recent videos yet", language: appLanguage))
                        .font(.subheadline.weight(.semibold))
                    Text(L10n.t(ru: "Вставьте ссылку выше, чтобы найти и сохранить первое видео", en: "Paste a link above to find and save your first video", language: appLanguage))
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
                    Text(recent.platform.resolvedDisplayName(customName: recent.platformName, in: appLanguage))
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
                    Text(L10n.t(ru: "Скачано", en: "Downloaded", language: appLanguage))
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
                .accessibilityLabel(L10n.t(ru: "Воспроизвести", en: "Play", language: appLanguage))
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
                .accessibilityLabel(L10n.t(ru: "Загрузить снова", en: "Download again", language: appLanguage))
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
