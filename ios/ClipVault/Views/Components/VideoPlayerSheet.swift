import AVFoundation
import AVKit
import SwiftUI

struct VideoPlayerSheet: View {
    let item: DownloadedItem
    let fileURL: URL
    var onSaveToPhotos: (() async throws -> Void)? = nil

    @Environment(\.dismiss) private var dismiss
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
                    VideoPlayer(player: player)
                        .ignoresSafeArea(edges: .bottom)
                } else {
                    VStack(spacing: 12) {
                        ProgressView()
                            .tint(.white)
                        Text("Загрузка плеера...")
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
                    Button("Закрыть") {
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
                        .accessibilityLabel("Сохранить в Фото")
                    }

                    Button {
                        isSharePresented = true
                    } label: {
                        Image(systemName: "square.and.arrow.up")
                            .foregroundColor(.white)
                    }
                    .accessibilityLabel("Поделиться")
                }
            }
            .sheet(isPresented: $isSharePresented) {
                ShareSheet(activityItems: [fileURL])
            }
        }
        .onAppear {
            configureAudioSession()
            let avPlayer = AVPlayer(url: fileURL)
            self.player = avPlayer
            avPlayer.play()
        }
        .onDisappear {
            toastDismissTask?.cancel()
            player?.pause()
            player = nil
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
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
            try AVAudioSession.sharedInstance().setActive(true)
        } catch {
            // Non-fatal: AVPlayer still attempts playback
        }
    }
}
