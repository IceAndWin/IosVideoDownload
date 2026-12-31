import AVFoundation
import AVKit
import Combine
import SwiftUI

struct VideoPlayerSheet: View {
    let item: DownloadedItem
    let fileURL: URL
    var onSaveToPhotos: (() async throws -> Void)? = nil

    @Environment(\.dismiss) private var dismiss
    @Environment(\.appLanguage) private var appLanguage

    @StateObject private var sessionState = PlaybackSessionState()
    @State private var isSharePresented = false
    @State private var isSavingToPhotos = false
    @State private var toastState: (icon: String, message: String, color: Color)?
    @State private var toastDismissTask: Task<Void, Never>?

    var body: some View {
        NavigationStack {
            ZStack(alignment: .top) {
                Color.black.ignoresSafeArea()

                if let player = sessionState.player {
                    AVPlayerViewControllerWrapper(player: player, sessionState: sessionState)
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
                        Text("\(item.platform.resolvedDisplayName(customName: item.platformName, in: appLanguage)) · \(MediaFormatting.localizedQualityLabel(item.qualityLabel, language: appLanguage)) · \(item.formattedFileSize)")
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
            let artistName = (item.uploader?.isEmpty == false ? item.uploader : nil)
                ?? item.platform.resolvedDisplayName(customName: item.platformName, in: appLanguage)
            sessionState.startIfNeeded(
                url: fileURL,
                title: item.title,
                artist: artistName,
                isAudioOnly: item.isAudioOnly
            )
        }
        .onDisappear {
            toastDismissTask?.cancel()
            sessionState.handleSheetDisappear()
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

// MARK: - Playback & PiP Session State

@MainActor
private final class PlaybackSessionState: ObservableObject {
    private static var activePiPSession: PlaybackSessionState?

    @Published private(set) var player: AVPlayer?
    weak var playerViewController: AVPlayerViewController?
    private var retainedControllerForPiP: AVPlayerViewController?
    private var retainedDelegateForPiP: AVPlayerViewControllerDelegate?
    private(set) var isPiPActive: Bool = false
    private(set) var isSheetVisible: Bool = false

    func startIfNeeded(url: URL, title: String, artist: String, isAudioOnly: Bool) {
        isSheetVisible = true
        guard player == nil else { return }

        if let existing = Self.activePiPSession, existing !== self {
            existing.cleanup()
        }

        configureAudioSession(isAudioOnly: isAudioOnly)
        let playerItem = AVPlayerItem(url: url)
        playerItem.externalMetadata = Self.buildExternalMetadata(title: title, artist: artist)

        let avPlayer = AVPlayer(playerItem: playerItem)
        avPlayer.allowsExternalPlayback = true
        player = avPlayer
        avPlayer.play()
    }

    func handleSheetDisappear() {
        isSheetVisible = false
        if isPiPActive {
            // Preserve active player, controller, delegate, and audio session while PiP continues
            retainedControllerForPiP = playerViewController
            retainedDelegateForPiP = playerViewController?.delegate
            Self.activePiPSession = self
        } else {
            cleanup()
        }
    }

    func handlePiPWillStart(controller: AVPlayerViewController) {
        isPiPActive = true
        playerViewController = controller
        retainedControllerForPiP = controller
        retainedDelegateForPiP = controller.delegate
        Self.activePiPSession = self
    }

    func handlePiPDidStop() {
        isPiPActive = false
        retainedControllerForPiP = nil
        retainedDelegateForPiP = nil
        if Self.activePiPSession === self {
            Self.activePiPSession = nil
        }
        if !isSheetVisible {
            cleanup()
        }
    }

    func cleanup() {
        player?.pause()
        player?.replaceCurrentItem(with: nil)
        player = nil
        playerViewController?.player = nil
        playerViewController = nil
        retainedControllerForPiP = nil
        retainedDelegateForPiP = nil
        isPiPActive = false
        if Self.activePiPSession === self {
            Self.activePiPSession = nil
        }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    private func configureAudioSession(isAudioOnly: Bool) {
        do {
            let mode: AVAudioSession.Mode = isAudioOnly ? .default : .moviePlayback
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: mode)
            try AVAudioSession.sharedInstance().setActive(true)
        } catch {
            // Non-fatal: AVPlayer still attempts playback
        }
    }

    private static func buildExternalMetadata(title: String, artist: String) -> [AVMetadataItem] {
        var items: [AVMetadataItem] = []

        let titleItem = AVMutableMetadataItem()
        titleItem.identifier = .commonIdentifierTitle
        titleItem.value = title as NSString
        titleItem.extendedLanguageTag = "und"
        items.append(titleItem)

        let artistItem = AVMutableMetadataItem()
        artistItem.identifier = .commonIdentifierArtist
        artistItem.value = artist as NSString
        artistItem.extendedLanguageTag = "und"
        items.append(artistItem)

        return items
    }
}

// MARK: - AVPlayerViewControllerRepresentable

private struct AVPlayerViewControllerWrapper: UIViewControllerRepresentable {
    let player: AVPlayer
    let sessionState: PlaybackSessionState

    func makeCoordinator() -> Coordinator {
        Coordinator(sessionState: sessionState)
    }

    func makeUIViewController(context: Context) -> AVPlayerViewController {
        let controller = AVPlayerViewController()
        controller.player = player
        controller.allowsPictureInPicturePlayback = true
        controller.canStartPictureInPictureAutomaticallyFromInline = true
        controller.entersFullScreenWhenPlaybackBegins = false
        controller.updatesNowPlayingInfoCenter = true
        controller.delegate = context.coordinator
        sessionState.playerViewController = controller
        return controller
    }

    func updateUIViewController(_ uiViewController: AVPlayerViewController, context: Context) {
        if uiViewController.player !== player {
            uiViewController.player = player
        }
        if uiViewController.delegate !== context.coordinator {
            uiViewController.delegate = context.coordinator
        }
        sessionState.playerViewController = uiViewController
    }

    final class Coordinator: NSObject, AVPlayerViewControllerDelegate {
        private let sessionState: PlaybackSessionState

        init(sessionState: PlaybackSessionState) {
            self.sessionState = sessionState
        }

        func playerViewControllerWillStartPictureInPicture(_ playerViewController: AVPlayerViewController) {
            MainActor.assumeIsolated {
                sessionState.handlePiPWillStart(controller: playerViewController)
            }
        }

        func playerViewControllerDidStopPictureInPicture(_ playerViewController: AVPlayerViewController) {
            MainActor.assumeIsolated {
                sessionState.handlePiPDidStop()
            }
        }

        func playerViewController(
            _ playerViewController: AVPlayerViewController,
            restoreUserInterfaceForPictureInPictureStopWithCompletionHandler completionHandler: @escaping (Bool) -> Void
        ) {
            MainActor.assumeIsolated {
                completionHandler(sessionState.isSheetVisible)
            }
        }
    }
}
