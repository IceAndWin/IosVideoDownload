import SwiftUI

enum ClipVaultTab: Hashable {
    case home
    case downloads
    case settings
}

struct MainTabView: View {
    @EnvironmentObject private var libraryStore: LibraryStore
    @State private var selectedTab: ClipVaultTab = .home

    var body: some View {
        TabView(selection: $selectedTab) {
            HomeView(selectedTab: $selectedTab)
                .tabItem {
                    Label("Главная", systemImage: "arrow.down.circle.fill")
                }
                .tag(ClipVaultTab.home)

            DownloadsView()
                .tabItem {
                    Label("Загрузки", systemImage: "film.stack.fill")
                }
                .badge(libraryStore.downloadedItems.count)
                .tag(ClipVaultTab.downloads)

            SettingsView()
                .tabItem {
                    Label("Настройки", systemImage: "gearshape.fill")
                }
                .tag(ClipVaultTab.settings)
        }
        .tint(Color.accentColor)
    }
}
