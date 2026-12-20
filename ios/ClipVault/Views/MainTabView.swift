import SwiftUI

struct MainTabView: View {
    @EnvironmentObject private var libraryStore: LibraryStore
    @EnvironmentObject private var downloadManager: DownloadManager
    @Environment(\.appLanguage) private var appLanguage

    var body: some View {
        TabView(selection: $downloadManager.selectedTab) {
            HomeView(selectedTab: $downloadManager.selectedTab)
                .tabItem {
                    Label(L10n.t(ru: "Главная", en: "Home", language: appLanguage), systemImage: "arrow.down.circle.fill")
                }
                .tag(0)

            DownloadsView()
                .tabItem {
                    Label(L10n.t(ru: "Загрузки", en: "Downloads", language: appLanguage), systemImage: "film.stack.fill")
                }
                .badge(libraryStore.downloadedItems.count)
                .tag(1)

            SettingsView()
                .tabItem {
                    Label(L10n.t(ru: "Настройки", en: "Settings", language: appLanguage), systemImage: "gearshape.fill")
                }
                .tag(2)
        }
        .tint(Color.accentColor)
    }
}
