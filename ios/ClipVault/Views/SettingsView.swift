import SwiftUI

struct SettingsView: View {
    @AppStorage("appTheme") private var appThemeRaw: String = AppTheme.system.rawValue
    @AppStorage("appLanguage") private var appLanguageRaw: String = AppLanguage.system.rawValue
    @AppStorage("backendBaseURL") private var backendBaseURL: String = APIClient.defaultBaseURL

    @State private var backendAPIKey: String = KeychainHelper.loadAPIKey()

    @EnvironmentObject private var libraryStore: LibraryStore
    @EnvironmentObject private var downloadManager: DownloadManager
    @Environment(\.openURL) private var openURL
    @Environment(\.appLanguage) private var appLanguage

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

    private var selectedLanguage: Binding<AppLanguage> {
        Binding(
            get: { AppLanguage(rawValue: appLanguageRaw) ?? .system },
            set: { appLanguageRaw = $0.rawValue }
        )
    }

    var body: some View {
        NavigationStack {
            Form {
                // MARK: - Appearance & Language
                Section {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(L10n.t(ru: "Тема оформления", en: "Theme", language: appLanguage))
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                        Picker(L10n.t(ru: "Тема оформления", en: "Theme", language: appLanguage), selection: selectedTheme) {
                            ForEach(AppTheme.allCases) { theme in
                                Text(theme.displayName(in: appLanguage)).tag(theme)
                            }
                        }
                        .pickerStyle(.segmented)
                    }
                    .padding(.vertical, 2)

                    Picker(L10n.t(ru: "Язык / Language", en: "Language", language: appLanguage), selection: selectedLanguage) {
                        ForEach(AppLanguage.allCases) { lang in
                            Text(lang.displayName(in: appLanguage)).tag(lang)
                        }
                    }
                } header: {
                    Text(L10n.t(ru: "Оформление и язык", en: "Appearance & Language", language: appLanguage))
                } footer: {
                    Text(
                        L10n.t(
                            ru: "Изменения темы и языка применяются мгновенно ко всему приложению.",
                            en: "Theme and language changes apply instantly across the entire app.",
                            language: appLanguage
                        )
                    )
                }

                // MARK: - Support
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
                                Text(L10n.t(ru: "По вопросам: @Sto1xx", en: "Support: @Sto1xx", language: appLanguage))
                                    .font(.subheadline.weight(.semibold))
                                    .foregroundColor(.primary)
                                Text(L10n.t(ru: "Написать в Telegram", en: "Message on Telegram", language: appLanguage))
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
                    Text(L10n.t(ru: "Поддержка и вопросы", en: "Support & Questions", language: appLanguage))
                }

                // MARK: - Privacy & Data
                Section {
                    NavigationLink {
                        PrivacyPolicyView()
                    } label: {
                        Label(
                            L10n.t(ru: "Политика конфиденциальности", en: "Privacy Policy", language: appLanguage),
                            systemImage: "hand.raised.fill"
                        )
                    }

                    Button(role: .destructive) {
                        isClearHistoryConfirmPresented = true
                    } label: {
                        HStack {
                            Label(
                                L10n.t(ru: "Очистить историю последних видео", en: "Clear recent video history", language: appLanguage),
                                systemImage: "clock.arrow.circlepath"
                            )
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
                            Label(
                                L10n.t(ru: "Удалить все скачанные видео", en: "Delete all downloaded videos", language: appLanguage),
                                systemImage: "trash.fill"
                            )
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
                        feedbackMessage = L10n.t(
                            ru: "Кэш изображений и сетевых превью очищен.",
                            en: "Image and network preview cache cleared.",
                            language: appLanguage
                        )
                        isFeedbackAlertPresented = true
                    } label: {
                        Label(
                            L10n.t(ru: "Очистить кэш превью", en: "Clear preview cache", language: appLanguage),
                            systemImage: "sparkles"
                        )
                    }
                } header: {
                    Text(L10n.t(ru: "Конфиденциальность и данные", en: "Privacy & Data", language: appLanguage))
                }

                // MARK: - Server (Render Backend)
                Section {
                    HStack {
                        Text(L10n.t(ru: "Статус сервера", en: "Server status", language: appLanguage))
                        Spacer()
                        HStack(spacing: 6) {
                            Circle()
                                .fill(downloadManager.serverHealth.badgeColor)
                                .frame(width: 8, height: 8)
                            Text(downloadManager.serverHealth.badgeText(in: appLanguage))
                                .font(.subheadline.weight(.medium))
                                .foregroundColor(.secondary)
                        }
                    }

                    if case .online(let health) = downloadManager.serverHealth {
                        HStack {
                            Text(L10n.t(ru: "Версия API / yt-dlp", en: "API / yt-dlp version", language: appLanguage))
                            Spacer()
                            Text("v\(health.version)\(health.ytDlpVersion.map { " · \($0)" } ?? "")")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    } else if let reason = downloadManager.serverHealth.offlineMessage(in: appLanguage) {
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
                            Label(
                                L10n.t(ru: "Проверить соединение", en: "Check connection", language: appLanguage),
                                systemImage: "antenna.radiowaves.left.and.right"
                            )
                            Spacer()
                            if case .checking = downloadManager.serverHealth {
                                ProgressView()
                            } else if case .wakingUp = downloadManager.serverHealth {
                                ProgressView()
                            }
                        }
                    }

                    DisclosureGroup(
                        L10n.t(ru: "Дополнительные настройки сервера", en: "Advanced server settings", language: appLanguage),
                        isExpanded: $isServerAdvancedExpanded
                    ) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(L10n.t(ru: "Адрес бэкенда (URL)", en: "Backend URL", language: appLanguage))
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
                            Text(L10n.t(ru: "API-ключ сервера (опционально)", en: "Server API key (optional)", language: appLanguage))
                                .font(.caption)
                                .foregroundColor(.secondary)
                            SecureField(
                                L10n.t(ru: "Оставьте пустым, если не требуется", en: "Leave empty if not required", language: appLanguage),
                                text: $backendAPIKey
                            )
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled(true)
                            .font(.subheadline)
                        }
                        .padding(.vertical, 4)

                        if backendBaseURL != APIClient.defaultBaseURL || !backendAPIKey.isEmpty {
                            Button(L10n.t(ru: "Сбросить по умолчанию", en: "Reset to default", language: appLanguage)) {
                                backendBaseURL = APIClient.defaultBaseURL
                                backendAPIKey = APIClient.defaultAPIKey
                                KeychainHelper.deleteAPIKey()
                                Task {
                                    await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                                }
                            }
                        }
                    }
                } header: {
                    Text(L10n.t(ru: "Сервер (Бэкенд Render)", en: "Server (Render Backend)", language: appLanguage))
                } footer: {
                    Text(
                        L10n.t(
                            ru: "Бесплатный сервер на Render засыпает при простое. Первый запрос после паузы может занять 30–50 секунд.",
                            en: "The free Render server sleeps when idle. The first request after a pause may take 30–50 seconds.",
                            language: appLanguage
                        )
                    )
                }

                // MARK: - Footer
                Section {
                    HStack {
                        Spacer()
                        VStack(spacing: 4) {
                            Text("ClipVault v\(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0")")
                                .font(.footnote.weight(.semibold))
                                .foregroundColor(.secondary)
                            Text(
                                L10n.t(
                                    ru: "Все видео хранятся локально на вашем устройстве",
                                    en: "All videos are stored locally on your device",
                                    language: appLanguage
                                )
                            )
                            .font(.caption2)
                            .foregroundColor(.secondary.opacity(0.8))
                        }
                        Spacer()
                    }
                    .listRowBackground(Color.clear)
                }
            }
            .navigationTitle(L10n.t(ru: "Настройки", en: "Settings", language: appLanguage))
            .confirmationDialog(
                L10n.t(ru: "Очистить историю последних видео?", en: "Clear recent video history?", language: appLanguage),
                isPresented: $isClearHistoryConfirmPresented,
                titleVisibility: .visible
            ) {
                Button(L10n.t(ru: "Очистить историю", en: "Clear History", language: appLanguage), role: .destructive) {
                    libraryStore.clearRecentHistory()
                }
                Button(L10n.t(ru: "Отмена", en: "Cancel", language: appLanguage), role: .cancel) {}
            } message: {
                Text(
                    L10n.t(
                        ru: "Список недавних ссылок на главном экране будет удалён. Скачанные файлы останутся в разделе «Загрузки».",
                        en: "The recent links list on the Home screen will be removed. Downloaded files will remain in Downloads.",
                        language: appLanguage
                    )
                )
            }
            .confirmationDialog(
                L10n.t(ru: "Удалить все скачанные видео?", en: "Delete all downloaded videos?", language: appLanguage),
                isPresented: $isDeleteAllDownloadsConfirmPresented,
                titleVisibility: .visible
            ) {
                Button(L10n.t(ru: "Удалить всё", en: "Delete All", language: appLanguage), role: .destructive) {
                    libraryStore.deleteAllDownloads()
                }
                Button(L10n.t(ru: "Отмена", en: "Cancel", language: appLanguage), role: .cancel) {}
            } message: {
                Text(
                    L10n.t(
                        ru: "Все сохранённые видео и аудио будут безвозвратно удалены из памяти приложения.",
                        en: "All saved videos and audio will be permanently deleted from app storage.",
                        language: appLanguage
                    )
                )
            }
            .alert(L10n.t(ru: "Готово", en: "Done", language: appLanguage), isPresented: $isFeedbackAlertPresented) {
                Button(L10n.t(ru: "ОК", en: "OK", language: appLanguage), role: .cancel) {}
            } message: {
                Text(feedbackMessage ?? "")
            }
            .onAppear {
                backendAPIKey = KeychainHelper.loadAPIKey()
            }
            .onChange(of: backendAPIKey) { newValue in
                KeychainHelper.saveAPIKey(newValue)
            }
        }
    }
}

// MARK: - Privacy Policy View

struct PrivacyPolicyView: View {
    @Environment(\.openURL) private var openURL
    @Environment(\.appLanguage) private var appLanguage

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                policyBlock(
                    icon: "lock.shield.fill",
                    title: L10n.t(ru: "Без регистрации и отслеживания", en: "No Sign-Up & No Tracking", language: appLanguage),
                    description: L10n.t(
                        ru: "ClipVault не требует создания аккаунта, не собирает персональные данные, не использует рекламные трекеры и не передаёт аналитику третьим лицам.",
                        en: "ClipVault requires no account, collects no personal data, uses no ad trackers, and shares no analytics with third parties.",
                        language: appLanguage
                    )
                )

                policyBlock(
                    icon: "link.badge.plus",
                    title: L10n.t(ru: "Обработка ссылок", en: "Link Processing", language: appLanguage),
                    description: L10n.t(
                        ru: "Когда вы вставляете ссылку и нажимаете «Найти видео» или «Скачать», на наш сервер обработки (Render API) отправляется только сама ссылка на медиафайл для извлечения потоков и передачи видеопотока. История ваших запросов на сервере не сохраняется в личных профилях.",
                        en: "When you paste a link and tap Find Video or Download, only the media URL itself is sent to our processing server (Render API) to extract streams and deliver the media. Request history is not stored in personal profiles on the server.",
                        language: appLanguage
                    )
                )

                policyBlock(
                    icon: "iphone.and.arrow.forward",
                    title: L10n.t(ru: "Локальное хранение на устройстве", en: "Local Device Storage", language: appLanguage),
                    description: L10n.t(
                        ru: "Все скачанные видео и аудиофайлы, а также список «Последние видео» хранятся исключительно в локальной памяти вашего iPhone/iPad. Доступ к медиатеке «Фото» запрашивается только тогда, когда вы сами нажимаете «Сохранить в Фото».",
                        en: "All downloaded videos, audio files, and the Recent Videos list are stored exclusively in local storage on your iPhone/iPad. Photos library access is requested only when you tap Save to Photos.",
                        language: appLanguage
                    )
                )

                policyBlock(
                    icon: "trash.circle.fill",
                    title: L10n.t(ru: "Управление и удаление данных", en: "Data Control & Deletion", language: appLanguage),
                    description: L10n.t(
                        ru: "Вы можете в любой момент удалить отдельные файлы в разделе «Загрузки» или полностью очистить историю, кэш и все локальные загрузки в разделе «Настройки → Конфиденциальность и данные».",
                        en: "You can delete individual files anytime in Downloads, or completely clear history, cache, and all local downloads in Settings → Privacy & Data.",
                        language: appLanguage
                    )
                )

                policyBlock(
                    icon: "doc.text.fill",
                    title: L10n.t(ru: "Условия использования и авторские права", en: "Terms of Use & Copyright", language: appLanguage),
                    description: L10n.t(
                        ru: "ClipVault предназначен для сохранения общедоступного контента и собственных медиафайлов пользователя для личного офлайн-просмотра. Вы обязуетесь соблюдать правила соответствующих платформ и законодательство об авторском праве.",
                        en: "ClipVault is intended for saving publicly available content and your own media files for personal offline viewing. You agree to comply with platform terms of service and applicable copyright laws.",
                        language: appLanguage
                    )
                )

                Divider()
                    .padding(.vertical, 4)

                VStack(alignment: .leading, spacing: 8) {
                    Text(L10n.t(ru: "Обратная связь", en: "Feedback", language: appLanguage))
                        .font(.headline)
                    Text(
                        L10n.t(
                            ru: "Если у вас возникли вопросы по работе приложения или конфиденциальности, напишите разработчику в Telegram:",
                            en: "If you have questions about the app or privacy, message the developer on Telegram:",
                            language: appLanguage
                        )
                    )
                    .font(.subheadline)
                    .foregroundColor(.secondary)

                    Button {
                        if let url = URL(string: "https://t.me/Sto1xx") {
                            openURL(url)
                        }
                    } label: {
                        Label(
                            L10n.t(ru: "По вопросам: @Sto1xx", en: "Support: @Sto1xx", language: appLanguage),
                            systemImage: "paperplane.fill"
                        )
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
        .navigationTitle(L10n.t(ru: "Конфиденциальность", en: "Privacy", language: appLanguage))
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
