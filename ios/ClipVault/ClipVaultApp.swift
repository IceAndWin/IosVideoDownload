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
        Self.migrateLegacyBackendURLIfNeeded()
        let store = LibraryStore()
        _libraryStore = StateObject(wrappedValue: store)
        _downloadManager = StateObject(wrappedValue: DownloadManager(libraryStore: store))
    }

    private static func migrateLegacyBackendURLIfNeeded() {
        let key = "backendBaseURL"
        guard let stored = UserDefaults.standard.string(forKey: key)?
            .trimmingCharacters(in: .whitespacesAndNewlines),
            !stored.isEmpty else {
            return
        }
        let lower = stored.lowercased()
        let retiredHosts = [
            "clipvault-api-aq3o.onrender.com",
            "3-6-227-207.sslip.io"
        ]
        if retiredHosts.contains(where: { lower.contains($0) }) {
            UserDefaults.standard.set(APIClient.defaultBaseURL, forKey: key)
        }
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
