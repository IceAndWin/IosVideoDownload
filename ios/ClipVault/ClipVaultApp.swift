import SwiftUI

@main
struct ClipVaultApp: App {
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("appTheme") private var appThemeRaw: String = AppTheme.system.rawValue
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

    var body: some Scene {
        WindowGroup {
            MainTabView()
                .environmentObject(libraryStore)
                .environmentObject(downloadManager)
                .preferredColorScheme(appTheme.colorScheme)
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
