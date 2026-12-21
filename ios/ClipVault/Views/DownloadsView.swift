import SwiftUI

struct DownloadsView: View {
    @EnvironmentObject private var libraryStore: LibraryStore
    @Environment(\.appLanguage) private var appLanguage

    @State private var searchText: String = ""
    @State private var selectedFilter: DownloadsPlatformFilter = .all

    @State private var playingItem: DownloadedItem?
    @State private var sharingItem: DownloadedItem?
    @State private var itemPendingDelete: DownloadedItem?
    @State private var isDeleteConfirmPresented = false

    @State private var toastState: (icon: String, message: String, color: Color)?
    @State private var toastDismissTask: Task<Void, Never>?

    private var filteredItems: [DownloadedItem] {
        libraryStore.downloadedItems.filter { item in
            let matchesPlatform = selectedFilter.matches(item.platform)
            let query = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
            if query.isEmpty {
                return matchesPlatform
            }
            let lower = query.lowercased()
            let matchesText = item.title.lowercased().contains(lower)
                || (item.uploader?.lowercased().contains(lower) ?? false)
                || item.platformName.lowercased().contains(lower)
            return matchesPlatform && matchesText
        }
    }

    var body: some View {
        NavigationStack {
            ZStack(alignment: .top) {
                Color(.systemGroupedBackground).ignoresSafeArea()

                if libraryStore.downloadedItems.isEmpty {
                    emptyLibraryView
                } else {
                    ScrollView {
                        VStack(spacing: 14) {
                            storageSummaryCard
                            platformFilterStrip

                            if filteredItems.isEmpty {
                                noMatchesView
                            } else {
                                LazyVStack(spacing: 12) {
                                    ForEach(filteredItems) { item in
                                        downloadCard(item)
                                    }
                                }
                            }
                        }
                        .padding(.horizontal, 16)
                        .padding(.top, 8)
                        .padding(.bottom, 28)
                    }
                }

                if let toast = toastState {
                    ToastBanner(icon: toast.icon, message: toast.message, color: toast.color)
                        .padding(.top, 8)
                        .transition(.move(edge: .top).combined(with: .opacity))
                        .zIndex(10)
                }
            }
            .navigationTitle(L10n.t(ru: "Загрузки", en: "Downloads", language: appLanguage))
            .searchable(
                text: $searchText,
                prompt: L10n.t(ru: "Поиск по названию или платформе", en: "Search by title or platform", language: appLanguage)
            )
            .fullScreenCover(item: $playingItem) { item in
                VideoPlayerSheet(
                    item: item,
                    fileURL: libraryStore.fileURL(for: item),
                    onSaveToPhotos: {
                        try await libraryStore.saveVideoToPhotos(item)
                    }
                )
            }
            .sheet(item: $sharingItem) { item in
                ShareSheet(activityItems: [libraryStore.fileURL(for: item)])
            }
            .confirmationDialog(
                L10n.t(ru: "Удалить видео?", en: "Delete video?", language: appLanguage),
                isPresented: $isDeleteConfirmPresented,
                titleVisibility: .visible
            ) {
                Button(L10n.t(ru: "Удалить", en: "Delete", language: appLanguage), role: .destructive) {
                    if let target = itemPendingDelete {
                        withAnimation {
                            libraryStore.deleteDownloadedItem(target)
                        }
                        showToast(
                            icon: "trash.fill",
                            message: L10n.t(ru: "Файл удалён с устройства", en: "File deleted from device", language: appLanguage),
                            color: .secondary
                        )
                    }
                    itemPendingDelete = nil
                }
                Button(L10n.t(ru: "Отмена", en: "Cancel", language: appLanguage), role: .cancel) {
                    itemPendingDelete = nil
                }
            } message: {
                if let target = itemPendingDelete {
                    Text(
                        L10n.t(
                            ru: "«\(target.title)» будет удалено с устройства.",
                            en: "\"\(target.title)\" will be deleted from your device.",
                            language: appLanguage
                        )
                    )
                }
            }
        }
    }

    // MARK: - Storage Summary & Filters

    private var storageSummaryCard: some View {
        HStack(spacing: 12) {
            ZStack {
                Circle()
                    .fill(Color.accentColor.opacity(0.15))
                    .frame(width: 40, height: 40)
                Image(systemName: "internaldrive.fill")
                    .font(.body.weight(.semibold))
                    .foregroundColor(.accentColor)
            }

            VStack(alignment: .leading, spacing: 2) {
                Text("\(libraryStore.downloadedItems.count) \(L10n.pluralFiles(libraryStore.downloadedItems.count, language: appLanguage)) · \(MediaFormatting.formatBytes(libraryStore.totalStorageBytes))")
                    .font(.subheadline.weight(.semibold))
                Text(L10n.t(ru: "Хранится локально на устройстве", en: "Stored locally on device", language: appLanguage))
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var platformFilterStrip: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(DownloadsPlatformFilter.allCases) { filter in
                    let isSelected = selectedFilter == filter
                    Button {
                        withAnimation(.easeInOut(duration: 0.2)) {
                            selectedFilter = filter
                        }
                    } label: {
                        Text(filter.title(in: appLanguage))
                            .font(.subheadline.weight(.semibold))
                            .padding(.horizontal, 14)
                            .padding(.vertical, 8)
                            .background(isSelected ? Color.accentColor : Color(.secondarySystemGroupedBackground))
                            .foregroundColor(isSelected ? .white : .primary)
                            .clipShape(Capsule())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    // MARK: - Download Card

    private func downloadCard(_ item: DownloadedItem) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .top, spacing: 12) {
                MediaThumbnailView(
                    thumbnailURL: item.thumbnailURL,
                    platform: item.platform,
                    isAudioOnly: item.isAudioOnly,
                    durationText: item.formattedDuration,
                    width: 110,
                    height: 68
                )

                VStack(alignment: .leading, spacing: 5) {
                    Text(item.title)
                        .font(.subheadline.weight(.semibold))
                        .lineLimit(2)

                    HStack(spacing: 6) {
                        PlatformBadge(platform: item.platform, customName: item.platformName, compact: true)
                        Text(MediaFormatting.localizedQualityLabel(item.qualityLabel, language: appLanguage))
                            .font(.caption2.weight(.semibold))
                            .foregroundColor(.secondary)
                            .padding(.horizontal, 6)
                            .padding(.vertical, 3)
                            .background(Color(.tertiarySystemGroupedBackground))
                            .clipShape(Capsule())
                    }

                    HStack(spacing: 6) {
                        Text(item.formattedFileSize)
                            .font(.caption2)
                            .foregroundColor(.secondary)
                        Text("·")
                            .font(.caption2)
                            .foregroundColor(.secondary)
                        Text(L10n.formattedDate(item.downloadedAt, language: appLanguage))
                            .font(.caption2)
                            .foregroundColor(.secondary)
                    }
                }

                Spacer(minLength: 0)
            }
            .contentShape(Rectangle())
            .onTapGesture {
                playingItem = item
            }

            Divider()

            HStack(spacing: 8) {
                Button {
                    playingItem = item
                } label: {
                    Label(L10n.t(ru: "Открыть", en: "Open", language: appLanguage), systemImage: "play.fill")
                        .font(.caption.weight(.semibold))
                        .padding(.horizontal, 12)
                        .padding(.vertical, 7)
                        .background(Color.accentColor.opacity(0.14))
                        .foregroundColor(.accentColor)
                        .clipShape(Capsule())
                }
                .buttonStyle(.plain)

                if !item.isAudioOnly {
                    Button {
                        saveToPhotos(item)
                    } label: {
                        Label(L10n.t(ru: "В Фото", en: "Photos", language: appLanguage), systemImage: "photo.on.rectangle.angled")
                            .font(.caption.weight(.semibold))
                            .padding(.horizontal, 12)
                            .padding(.vertical, 7)
                            .background(Color(.tertiarySystemGroupedBackground))
                            .foregroundColor(.primary)
                            .clipShape(Capsule())
                    }
                    .buttonStyle(.plain)
                }

                Button {
                    sharingItem = item
                } label: {
                    Label(L10n.t(ru: "Поделиться", en: "Share", language: appLanguage), systemImage: "square.and.arrow.up")
                        .font(.caption.weight(.semibold))
                        .padding(.horizontal, 12)
                        .padding(.vertical, 7)
                        .background(Color(.tertiarySystemGroupedBackground))
                        .foregroundColor(.primary)
                        .clipShape(Capsule())
                }
                .buttonStyle(.plain)

                Spacer()

                Button {
                    itemPendingDelete = item
                    isDeleteConfirmPresented = true
                } label: {
                    Image(systemName: "trash")
                        .font(.caption.weight(.semibold))
                        .padding(8)
                        .background(Color.red.opacity(0.12))
                        .foregroundColor(.red)
                        .clipShape(Circle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(L10n.t(ru: "Удалить", en: "Delete", language: appLanguage))
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
        .contextMenu {
            Button {
                playingItem = item
            } label: {
                Label(L10n.t(ru: "Воспроизвести", en: "Play", language: appLanguage), systemImage: "play.fill")
            }

            if !item.isAudioOnly {
                Button {
                    saveToPhotos(item)
                } label: {
                    Label(L10n.t(ru: "Сохранить в Фото", en: "Save to Photos", language: appLanguage), systemImage: "square.and.arrow.down.on.square")
                }
            }

            Button {
                sharingItem = item
            } label: {
                Label(L10n.t(ru: "Поделиться", en: "Share", language: appLanguage), systemImage: "square.and.arrow.up")
            }

            Divider()

            Button(role: .destructive) {
                itemPendingDelete = item
                isDeleteConfirmPresented = true
            } label: {
                Label(L10n.t(ru: "Удалить", en: "Delete", language: appLanguage), systemImage: "trash")
            }
        }
    }

    // MARK: - Empty States

    private var emptyLibraryView: some View {
        VStack(spacing: 14) {
            Image(systemName: "film.stack")
                .font(.system(size: 52))
                .foregroundColor(.secondary.opacity(0.7))

            Text(L10n.t(ru: "Пока нет загрузок", en: "No downloads yet", language: appLanguage))
                .font(.title3.weight(.bold))

            Text(
                L10n.t(
                    ru: "Скачанные видео и аудиофайлы появятся здесь. Вы сможете смотреть их офлайн, сохранять в «Фото» и отправлять друзьям.",
                    en: "Downloaded videos and audio files will appear here. You can watch them offline, save to Photos, and share with friends.",
                    language: appLanguage
                )
            )
            .font(.subheadline)
            .foregroundColor(.secondary)
            .multilineTextAlignment(.center)
            .padding(.horizontal, 32)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var noMatchesView: some View {
        VStack(spacing: 10) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 34))
                .foregroundColor(.secondary)
            Text(L10n.t(ru: "Ничего не найдено", en: "Nothing found", language: appLanguage))
                .font(.headline)
            Text(
                L10n.t(
                    ru: "Попробуйте изменить поисковый запрос или фильтр платформы",
                    en: "Try changing your search query or platform filter",
                    language: appLanguage
                )
            )
            .font(.caption)
            .foregroundColor(.secondary)
            .multilineTextAlignment(.center)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 40)
        .padding(.horizontal, 20)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    // MARK: - Actions & Helpers

    private func saveToPhotos(_ item: DownloadedItem) {
        Task {
            do {
                try await libraryStore.saveVideoToPhotos(item)
                showToast(
                    icon: "checkmark.circle.fill",
                    message: L10n.t(ru: "Видео сохранено в «Фото»", en: "Video saved to Photos", language: appLanguage),
                    color: .green
                )
            } catch {
                showToast(
                    icon: "exclamationmark.triangle.fill",
                    message: error.localizedDescription,
                    color: .red
                )
            }
        }
    }

    private func showToast(icon: String, message: String, color: Color) {
        toastDismissTask?.cancel()
        withAnimation(.spring(response: 0.3, dampingFraction: 0.85)) {
            toastState = (icon, message, color)
        }
        toastDismissTask = Task {
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            guard !Task.isCancelled else { return }
            withAnimation(.easeOut(duration: 0.25)) {
                toastState = nil
            }
        }
    }
}
