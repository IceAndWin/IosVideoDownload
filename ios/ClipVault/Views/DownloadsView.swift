import SwiftUI

struct DownloadsView: View {
    @EnvironmentObject private var libraryStore: LibraryStore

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
            .navigationTitle("Загрузки")
            .searchable(text: $searchText, prompt: "Поиск по названию или платформе")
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
                "Удалить видео?",
                isPresented: $isDeleteConfirmPresented,
                titleVisibility: .visible
            ) {
                Button("Удалить", role: .destructive) {
                    if let target = itemPendingDelete {
                        withAnimation {
                            libraryStore.deleteDownloadedItem(target)
                        }
                        showToast(icon: "trash.fill", message: "Файл удалён с устройства", color: .secondary)
                    }
                    itemPendingDelete = nil
                }
                Button("Отмена", role: .cancel) {
                    itemPendingDelete = nil
                }
            } message: {
                if let target = itemPendingDelete {
                    Text("«\(target.title)» будет удалено с устройства.")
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
                Text("\(libraryStore.downloadedItems.count) \(pluralizedFiles(libraryStore.downloadedItems.count)) · \(MediaFormatting.formatBytes(libraryStore.totalStorageBytes))")
                    .font(.subheadline.weight(.semibold))
                Text("Хранится локально на устройстве")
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
                        Text(filter.title)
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
                        Text(item.qualityLabel)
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
                        Text(Self.dateFormatter.string(from: item.downloadedAt))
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
                    Label("Открыть", systemImage: "play.fill")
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
                        Label("В Фото", systemImage: "photo.on.rectangle.angled")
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
                    Label("Поделиться", systemImage: "square.and.arrow.up")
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
                .accessibilityLabel("Удалить")
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
        .contextMenu {
            Button {
                playingItem = item
            } label: {
                Label("Воспроизвести", systemImage: "play.fill")
            }

            if !item.isAudioOnly {
                Button {
                    saveToPhotos(item)
                } label: {
                    Label("Сохранить в Фото", systemImage: "square.and.arrow.down.on.square")
                }
            }

            Button {
                sharingItem = item
            } label: {
                Label("Поделиться", systemImage: "square.and.arrow.up")
            }

            Divider()

            Button(role: .destructive) {
                itemPendingDelete = item
                isDeleteConfirmPresented = true
            } label: {
                Label("Удалить", systemImage: "trash")
            }
        }
    }

    // MARK: - Empty States

    private var emptyLibraryView: some View {
        VStack(spacing: 14) {
            Image(systemName: "film.stack")
                .font(.system(size: 52))
                .foregroundColor(.secondary.opacity(0.7))

            Text("Пока нет загрузок")
                .font(.title3.weight(.bold))

            Text("Скачанные видео и аудиофайлы появятся здесь. Вы сможете смотреть их офлайн, сохранять в «Фото» и отправлять друзьям.")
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
            Text("Ничего не найдено")
                .font(.headline)
            Text("Попробуйте изменить поисковый запрос или фильтр платформы")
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
                    message: "Видео сохранено в «Фото»",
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

    private func pluralizedFiles(_ count: Int) -> String {
        let mod10 = count % 10
        let mod100 = count % 100
        if mod10 == 1 && mod100 != 11 {
            return "файл"
        } else if (2...4).contains(mod10) && !(12...14).contains(mod100) {
            return "файла"
        }
        return "файлов"
    }

    private static let dateFormatter: DateFormatter = {
        let df = DateFormatter()
        df.locale = Locale(identifier: "ru_RU")
        df.dateStyle = .short
        df.timeStyle = .short
        return df
    }()
}
