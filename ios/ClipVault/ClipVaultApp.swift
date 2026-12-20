import SwiftUI

@main
struct ClipVaultApp: App {
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("appTheme") private var appThemeRaw: String = AppTheme.system.rawValue
    @AppStorage("appLanguage") private var appLanguageRaw: String = AppLanguage.system.rawValue
    @AppStorage("backendBaseURL") private var backendBaseURL: String = APIClient.defaultBaseURL

    @StateObject private var libraryStore: LibraryStore
    @StateObject private var downloadManager: DownloadManager

    init() {
        let store = LibraryStore()
        _libraryStore = StateObject(wrappedValue: store)
        _downloadManager = StateObject(wrappedValue: DownloadManager(libraryStore: store))
    }

    private var appTheme: AppTheme {
        AppTheme(rawValue: appThemeRaw) ?? .system
    }

    private var appLanguage: AppLanguage {
        AppLanguage(rawValue: appLanguageRaw) ?? .system
    }

    var body: some Scene {
        WindowGroup {
            MainTabView()
                .environmentObject(libraryStore)
                .environmentObject(downloadManager)
                .environment(\.appLanguage, appLanguage)
                .environment(\.locale, appLanguage.locale)
                .preferredColorScheme(appTheme.colorScheme)
                .onOpenURL { incomingURL in
                    downloadManager.handleIncomingDeepLink(incomingURL, baseURL: backendBaseURL)
                }
                .task {
                    await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                }
                .onChange(of: scenePhase) { newPhase in
                    if newPhase == .active && !downloadManager.isServerOnline {
                        Task {
                            await downloadManager.checkServerHealth(baseURL: backendBaseURL)
                        }
                    }
                }
        }
    }
}
