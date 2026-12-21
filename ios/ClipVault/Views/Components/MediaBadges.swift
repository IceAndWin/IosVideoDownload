import SwiftUI

struct PlatformBadge: View {
    let platform: MediaPlatform
    var customName: String? = nil
    var compact: Bool = false

    @Environment(\.appLanguage) private var appLanguage

    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: platform.sfSymbol)
                .font(compact ? .caption2.weight(.semibold) : .caption.weight(.semibold))
            Text(platform.resolvedDisplayName(customName: customName, in: appLanguage))
                .font(compact ? .caption2.weight(.semibold) : .caption.weight(.semibold))
                .lineLimit(1)
        }
        .foregroundColor(platform.brandColor)
        .padding(.horizontal, compact ? 7 : 9)
        .padding(.vertical, compact ? 3 : 5)
        .background(platform.brandColor.opacity(0.14))
        .clipShape(Capsule())
    }
}

struct MediaThumbnailView: View {
    let thumbnailURL: String?
    let platform: MediaPlatform
    let isAudioOnly: Bool
    var durationText: String? = nil
    var width: CGFloat = 112
    var height: CGFloat = 68

    var body: some View {
        ZStack(alignment: .bottomTrailing) {
            Group {
                if let urlStr = thumbnailURL, let url = URL(string: urlStr) {
                    AsyncImage(url: url) { phase in
                        switch phase {
                        case .success(let image):
                            image
                                .resizable()
                                .aspectRatio(contentMode: .fill)
                        case .failure:
                            placeholderView
                        case .empty:
                            ZStack {
                                Color(.secondarySystemFill)
                                ProgressView()
                                    .scaleEffect(0.8)
                            }
                        @unknown default:
                            placeholderView
                        }
                    }
                } else {
                    placeholderView
                }
            }
            .frame(width: width, height: height)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))

            if let durationText {
                Text(durationText)
                    .font(.caption2.weight(.bold).monospacedDigit())
                    .foregroundColor(.white)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(Color.black.opacity(0.75))
                    .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
                    .padding(5)
            } else if isAudioOnly {
                Image(systemName: "waveform")
                    .font(.caption2.weight(.bold))
                    .foregroundColor(.white)
                    .padding(5)
                    .background(Color.black.opacity(0.7))
                    .clipShape(Circle())
                    .padding(5)
            }
        }
        .frame(width: width, height: height)
    }

    private var placeholderView: some View {
        ZStack {
            LinearGradient(
                colors: [platform.brandColor.opacity(0.28), platform.brandColor.opacity(0.10)],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
            Image(systemName: isAudioOnly ? "music.note" : platform.sfSymbol)
                .font(.title3.weight(.semibold))
                .foregroundColor(platform.brandColor)
        }
    }
}

struct ToastBanner: View {
    let icon: String
    let message: String
    let color: Color

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: icon)
                .font(.body.weight(.semibold))
                .foregroundColor(color)
            Text(message)
                .font(.subheadline.weight(.medium))
                .foregroundColor(.primary)
                .lineLimit(2)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 12)
        .background(.ultraThinMaterial)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(color.opacity(0.35), lineWidth: 1)
        )
        .shadow(color: Color.black.opacity(0.12), radius: 10, y: 4)
        .padding(.horizontal, 16)
    }
}
