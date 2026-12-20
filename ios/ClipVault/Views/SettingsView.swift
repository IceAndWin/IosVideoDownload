import SwiftUI

struct SettingsView: View {
    @AppStorage("appTheme") private var appThemeRaw: String = AppTheme.system.rawValue
    @AppStorage("backendBaseURL") private var backendBaseURL: String = APIClient.defaultBaseURL
    @AppStorage("backendAPIKey") private var backendAPIKey: String = APIClient.defaultAPIKey

    @EnvironmentObject private var libraryStore: LibraryStore
    @EnvironmentObject private var downloadManager: DownloadManager
    @Environment(\.openURL) private var openURL

    @State private var isClearHistoryConfirmPresented = false
    @State private var isDeleteAllDownloadsConfirmPresented = false
    @State private var isServerAdvancedExpanded = false
    @State private var feedbackMessage: String?
    @State private var isFeedbackAlertPresented = false

    private var selectedTheme: Binding<AppTheme> {
        Binding(
            get: { AppTheme(rawValue: appThemeRaw) ?? .system },
            set: { appThemeRaw = $0.rawValue }
        )
    }

    var body: some View {
        NavigationStack {
            Form {
                // MARK: - Оформление
                Section {
                    Picker("Тема оформления", selection: selectedTheme) {
                        ForEach(AppTheme.allCases) { theme in
                            Text(theme.displayName).tag(theme)
                        }
                    }
                    .pickerStyle(.segmented)
                } header: {
                    Text("Оформление")
                } footer: {
                    Text("Изменения темы применяются мгновенно ко всему приложению.")
                }

                // MARK: - Поддержка и вопросы
                Section {
                    Button {
                        if let url = URL(string: "https://t.me/Sto1xx") {
                            openURL(url)
                        }
                    } label: {
                        HStack(spacing: 14) {
                            ZStack {
                                RoundedRectangle(cornerRadius: 10, style: .continuous)
                                    .fill(Color(red: 0.14, green: 0.63, blue: 0.95))
                                    .frame(width: 38, height: 38)
                                Image(systemName: "paperplane.fill")
                                    .font(.body.weight(.semibold))
                                    .foregroundColor(.white)
                            }

                            VStack(alignment: .leading, spacing: 2) {
                                Text("По вопросам: @Sto1xx")
                                    .font(.subheadline.weight(.semibold))
                                    .foregroundColor(.primary)
                                Text("Написать в Telegram")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }

                            Spacer()

                            Image(systemName: "arrow.up.right")
                                .font(.caption.weight(.semibold))
                                .foregroundColor(.secondary)
                        }
                        .padding(.vertical, 4)
                    }
                    .buttonStyle(.plain)
                } header: {
                    Text("Поддержка и вопросы")
                }

                // MARK: - Конфиденциальность
                Section {
                    NavigationLink {
                        PrivacyPolicyView()
                    } label: {
                        Label("Политика конфиденциальности", systemImage: "hand.raised.fill")
                    }

                    Button(role: .destructive) {
                        isClearHistoryConfirmPresented = true
                    } label: {
                        HStack {
                            Label("Очистить историю последних видео", systemImage: "clock.arrow.circlepath")
                            Spacer()
                            if !libraryStore.recentItems.isEmpty {
                                Text("\(libraryStore.recentItems.count)")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .disabled(libraryStore.recentItems.isEmpty)

                    Button(role: .destructive) {
                        isDeleteAllDownloadsConfirmPresented = true
                    } label: {
                        HStack {
                            Label("Удалить все скачанные видео", systemImage: "trash.fill")
                            Spacer()
                            if !libraryStore.downloadedItems.isEmpty {
                                Text(MediaFormatting.formatBytes(libraryStore.totalStorageBytes))
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .disabled(libraryStore.downloadedItems.isEmpty)

                    Button {
                        libraryStore.clearCache()
                        feedbackMessage = "Кэш изображений и сетевых превью очищен."
                        isFeedbackAlertPresented = true
                    } label: {
                        Label("Очистить кэш превью", systemImage: "sparkles")
                    }
                } header: {
                    Text("Конфиденциальность и данные")
                }

                // MARK: - Сервер (Бэкенд Render)
                Section {
                    HStack {
                        Text("Статус сервера")
                        Spacer()
                        HStack(spacing: 6) {
                            Circle()
                                .fill(downloadManager.serverHealth.badgeColor)
                                .frame(width: 8, height: 8)
                            Text(downloadManager.serverHealth.badgeText)
                                .font(.subheadline.weight(.medium))
                                .foregroundColor(.secondary)
                        }
                    }

                    if case .online(let health) = downloadManager.serverHealth {
                        HStack {
                            Text("Версия API / yt-dlp")
                            Spacer()
                            Text("v\(health.version)\(health.ytDlpVersion.map { " · \($0)" } ?? "")")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    } else if case .offline(let reason) = downloadManager.serverHealth {
                        Text(reason)
                            .font(.caption)
                            .foregroundColor(.red)
                    }

                    Button {
                        Task {
                            await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                        }
                    } label: {
                        HStack {
                            Label("Проверить соединение", systemImage: "antenna.radiowaves.left.and.right")
                            Spacer()
                            if case .checking = downloadManager.serverHealth {
                                ProgressView()
                            } else if case .wakingUp = downloadManager.serverHealth {
                                ProgressView()
                            }
                        }
                    }

                    DisclosureGroup("Дополнительные настройки сервера", isExpanded: $isServerAdvancedExpanded) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text("Адрес бэкенда (URL)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                            TextField("https://clipvault-api-aq3o.onrender.com", text: $backendBaseURL)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled(true)
                                .keyboardType(.URL)
                                .font(.subheadline)
                        }
                        .padding(.vertical, 4)

                        VStack(alignment: .leading, spacing: 6) {
                            Text("API-ключ сервера (опционально)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                            SecureField("Оставьте пустым, если не требуется", text: $backendAPIKey)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled(true)
                                .font(.subheadline)
                        }
                        .padding(.vertical, 4)

                        if backendBaseURL != APIClient.defaultBaseURL || !backendAPIKey.isEmpty {
                            Button("Сбросить по умолчанию") {
                                backendBaseURL = APIClient.defaultBaseURL
                                backendAPIKey = APIClient.defaultAPIKey
                                Task {
                                    await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                                }
                            }
                        }
                    }
                } header: {
                    Text("Сервер (Бэкенд Render)")
                } footer: {
                    Text("Бесплатный сервер на Render засыпает при простое. Первый запрос после паузы может занять 30–50 секунд.")
                }

                // MARK: - Footer
                Section {
                    HStack {
                        Spacer()
                        VStack(spacing: 4) {
                            Text("ClipVault v1.0")
                                .font(.footnote.weight(.semibold))
                                .foregroundColor(.secondary)
                            Text("Все видео хранятся локально на вашем устройстве")
                                .font(.caption2)
                                .foregroundColor(.secondary.opacity(0.8))
                        }
                        Spacer()
                    }
                    .listRowBackground(Color.clear)
                }
            }
            .navigationTitle("Настройки")
            .confirmationDialog(
                "Очистить историю последних видео?",
                isPresented: $isClearHistoryConfirmPresented,
                titleVisibility: .visible
            ) {
                Button("Очистить историю", role: .destructive) {
                    libraryStore.clearRecentHistory()
                }
                Button("Отмена", role: .cancel) {}
            } message: {
                Text("Список недавних ссылок на главном экране будет удалён. Скачанные файлы останутся в разделе «Загрузки».")
            }
            .confirmationDialog(
                "Удалить все скачанные видео?",
                isPresented: $isDeleteAllDownloadsConfirmPresented,
                titleVisibility: .visible
            ) {
                Button("Удалить всё", role: .destructive) {
                    libraryStore.deleteAllDownloads()
                }
                Button("Отмена", role: .cancel) {}
            } message: {
                Text("Все сохранённые видео и аудио будут безвозвратно удалены из памяти приложения.")
            }
            .alert("Готово", isPresented: $isFeedbackAlertPresented) {
                Button("ОК", role: .cancel) {}
            } message: {
                Text(feedbackMessage ?? "")
            }
        }
    }
}

// MARK: - Privacy Policy View

struct PrivacyPolicyView: View {
    @Environment(\.openURL) private var openURL

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                policyBlock(
                    icon: "lock.shield.fill",
                    title: "Без регистрации и отслеживания",
                    description: "ClipVault не требует создания аккаунта, не собирает персональные данные, не использует рекламные трекеры и не передаёт аналитику третьим лицам."
                )

                policyBlock(
                    icon: "link.badge.plus",
                    title: "Обработка ссылок",
                    description: "Когда вы вставляете ссылку и нажимаете «Найти видео» или «Скачать», на наш сервер обработки (Render API) отправляется только сама ссылка на медиафайл для извлечения потоков и передачи видеопотока. История ваших запросов на сервере не сохраняется в личных профилях."
                )

                policyBlock(
                    icon: "iphone.and.arrow.forward",
                    title: "Локальное хранение на устройстве",
                    description: "Все скачанные видео и аудиофайлы, а также список «Последние видео» хранятся исключительно в локальной памяти вашего iPhone/iPad. Доступ к медиатеке «Фото» запрашивается только тогда, когда вы сами нажимаете «Сохранить в Фото»."
                )

                policyBlock(
                    icon: "trash.circle.fill",
                    title: "Управление и удаление данных",
                    description: "Вы можете в любой момент удалить отдельные файлы в разделе «Загрузки» или полностью очистить историю, кэш и все локальные загрузки в разделе «Настройки → Конфиденциальность и данные»."
                )

                policyBlock(
                    icon: "doc.text.fill",
                    title: "Условия использования и авторские права",
                    description: "ClipVault предназначен для сохранения общедоступного контента и собственных медиафайлов пользователя для личного офлайн-просмотра. Вы обязуетесь соблюдать правила соответствующих платформ и законодательство об авторском праве."
                )

                Divider()
                    .padding(.vertical, 4)

                VStack(alignment: .leading, spacing: 8) {
                    Text("Обратная связь")
                        .font(.headline)
                    Text("Если у вас возникли вопросы по работе приложения или конфиденциальности, напишите разработчику в Telegram:")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    Button {
                        if let url = URL(string: "https://t.me/Sto1xx") {
                            openURL(url)
                        }
                    } label: {
                        Label("По вопросам: @Sto1xx", systemImage: "paperplane.fill")
                            .font(.subheadline.weight(.semibold))
                            .padding(.horizontal, 14)
                            .padding(.vertical, 10)
                            .background(Color.accentColor.opacity(0.14))
                            .foregroundColor(.accentColor)
                            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(20)
        }
        .background(Color(.systemGroupedBackground).ignoresSafeArea())
        .navigationTitle("Конфиденциальность")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func policyBlock(icon: String, title: String, description: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 10) {
                Image(systemName: icon)
                    .font(.title3)
                    .foregroundColor(.accentColor)
                Text(title)
                    .font(.headline)
            }
            Text(description)
                .font(.subheadline)
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}
