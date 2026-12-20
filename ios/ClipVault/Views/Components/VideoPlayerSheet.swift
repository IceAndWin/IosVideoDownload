import AVFoundation
import AVKit
import MediaPlayer
import SwiftUI

struct VideoPlayerSheet: View {
    let item: DownloadedItem
    let fileURL: URL
    var onSaveToPhotos: (() async throws -> Void)? = nil

    @Environment(\.dismiss) private var dismiss
    @Environment(\.appLanguage) private var appLanguage
    @State private var player: AVPlayer?
    @State private var isSharePresented = false
    @State private var isSavingToPhotos = false
    @State private var toastState: (icon: String, message: String, color: Color)?
    @State private var toastDismissTask: Task<Void, Never>?

    var body: some View {
        NavigationStack {
            ZStack(alignment: .top) {
                Color.black.ignoresSafeArea()

                if let player {
                    AVPlayerViewControllerWrapper(player: player)
                        .ignoresSafeArea(edges: .bottom)
                } else {
                    VStack(spacing: 12) {
                        ProgressView()
                            .tint(.white)
                        Text(L10n.t(ru: "Загрузка плеера...", en: "Loading player...", language: appLanguage))
                            .font(.subheadline)
                            .foregroundColor(.white.opacity(0.8))
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }

                if let toast = toastState {
                    ToastBanner(icon: toast.icon, message: toast.message, color: toast.color)
                        .padding(.top, 12)
                        .transition(.move(edge: .top).combined(with: .opacity))
                        .zIndex(10)
                }
            }
            .navigationBarTitleDisplayMode(.inline)
            .toolbarBackground(.visible, for: .navigationBar)
            .toolbarBackground(Color.black.opacity(0.85), for: .navigationBar)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .principal) {
                    VStack(spacing: 2) {
                        Text(item.title)
                            .font(.subheadline.weight(.semibold))
                            .foregroundColor(.white)
                            .lineLimit(1)
                        Text("\(item.platformName) · \(item.qualityLabel) · \(item.formattedFileSize)")
                            .font(.caption2)
                            .foregroundColor(.white.opacity(0.7))
                    }
                }

                ToolbarItem(placement: .navigationBarLeading) {
                    Button(L10n.t(ru: "Закрыть", en: "Close", language: appLanguage)) {
                        dismiss()
                    }
                    .foregroundColor(.white)
                }

                ToolbarItemGroup(placement: .navigationBarTrailing) {
                    if !item.isAudioOnly, let onSaveToPhotos {
                        Button {
                            guard !isSavingToPhotos else { return }
                            isSavingToPhotos = true
                            Task {
                                defer { isSavingToPhotos = false }
                                do {
                                    try await onSaveToPhotos()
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
                        } label: {
                            if isSavingToPhotos {
                                ProgressView()
                                    .tint(.white)
                            } else {
                                Image(systemName: "square.and.arrow.down.on.square")
                                    .foregroundColor(.white)
                            }
                        }
                        .disabled(isSavingToPhotos)
                        .accessibilityLabel(L10n.t(ru: "Сохранить в Фото", en: "Save to Photos", language: appLanguage))
                    }

                    Button {
                        isSharePresented = true
                    } label: {
                        Image(systemName: "square.and.arrow.up")
                            .foregroundColor(.white)
                    }
                    .accessibilityLabel(L10n.t(ru: "Поделиться", en: "Share", language: appLanguage))
                }
            }
            .sheet(isPresented: $isSharePresented) {
                ShareSheet(activityItems: [fileURL])
            }
        }
        .onAppear {
            configureAudioSession()
            let playerItem = AVPlayerItem(url: fileURL)
            playerItem.externalMetadata = buildExternalMetadata()
            let avPlayer = AVPlayer(playerItem: playerItem)
            avPlayer.allowsExternalPlayback = true
            self.player = avPlayer
            updateNowPlayingInfo()
            avPlayer.play()
        }
        .onDisappear {
            toastDismissTask?.cancel()
            player?.pause()
            player = nil
            clearNowPlayingInfo()
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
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

    private func configureAudioSession() {
        do {
            let mode: AVAudioSession.Mode = item.isAudioOnly ? .default : .moviePlayback
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: mode)
            try AVAudioSession.sharedInstance().setActive(true)
        } catch {
            // Non-fatal: AVPlayer still attempts playback
        }
    }

    private func buildExternalMetadata() -> [AVMetadataItem] {
        var items: [AVMetadataItem] = []

        let titleItem = AVMutableMetadataItem()
        titleItem.identifier = .commonIdentifierTitle
        titleItem.value = item.title as NSString
        titleItem.extendedLanguageTag = "und"
        items.append(titleItem)

        let artistName = (item.uploader?.isEmpty == false ? item.uploader : nil) ?? item.platformName
        let artistItem = AVMutableMetadataItem()
        artistItem.identifier = .commonIdentifierArtist
        artistItem.value = artistName as NSString
        artistItem.extendedLanguageTag = "und"
        items.append(artistItem)

        return items
    }

    private func updateNowPlayingInfo() {
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: item.title,
            MPMediaItemPropertyArtist: (item.uploader?.isEmpty == false ? item.uploader : nil) ?? item.platformName,
            MPNowPlayingInfoPropertyElapsedPlaybackTime: 0.0,
            MPNowPlayingInfoPropertyPlaybackRate: 1.0
        ]
        if let duration = item.duration, duration.isFinite, duration > 0 {
            info[MPMediaItemPropertyPlaybackDuration] = duration
        }
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
    }

    private func clearNowPlayingInfo() {
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
    }
}

private struct AVPlayerViewControllerWrapper: UIViewControllerRepresentable {
    let player: AVPlayer

    func makeUIViewController(context: Context) -> AVPlayerViewController {
        let controller = AVPlayerViewController()
        controller.player = player
        controller.allowsPictureInPicturePlayback = true
        controller.canStartPictureInPictureAutomaticallyFromInline = true
        controller.entersFullScreenWhenPlaybackBegins = false
        controller.updatesNowPlayingInfoCenter = true
        return controller
    }

    func updateUIViewController(_ uiViewController: AVPlayerViewController, context: Context) {
        if uiViewController.player !== player {
            uiViewController.player = player
        }
    }
}
