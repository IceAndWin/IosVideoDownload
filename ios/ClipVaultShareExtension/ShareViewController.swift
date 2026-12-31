import UIKit
import UniformTypeIdentifiers

@objc(ShareViewController)
final class ShareViewController: UIViewController {
    private let cardView = UIVisualEffectView(effect: UIBlurEffect(style: .systemMaterial))
    private let stackView = UIStackView()
    private let iconContainer = UIView()
    private let iconImageView = UIImageView()
    private let activityIndicator = UIActivityIndicatorView(style: .medium)
    private let titleLabel = UILabel()
    private let subtitleLabel = UILabel()
    private let linkContainer = UIView()
    private let linkLabel = UILabel()
    private let buttonsStack = UIStackView()
    private let copyButton = UIButton(type: .system)
    private let closeButton = UIButton(type: .system)

    private var hasAppeared = false
    private var pendingSourceURLString: String?
    private var pendingDeepLinkURL: URL?
    private var extractionCompleted = false
    private var didAttemptHandoff = false
    private var didFinishRequest = false
    private var handoffTimeoutWorkItem: DispatchWorkItem?

    private var isRussianLocale: Bool {
        Locale.preferredLanguages.first?.lowercased().hasPrefix("ru") == true
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        configureUI()
        extractSharedURL()
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        hasAppeared = true
        attemptHandoffIfReady()
    }

    // MARK: - UI Setup

    private func configureUI() {
        view.backgroundColor = UIColor.black.withAlphaComponent(0.32)

        cardView.translatesAutoresizingMaskIntoConstraints = false
        cardView.layer.cornerRadius = 22
        cardView.layer.masksToBounds = true
        view.addSubview(cardView)

        NSLayoutConstraint.activate([
            cardView.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            cardView.centerYAnchor.constraint(equalTo: view.centerYAnchor),
            cardView.widthAnchor.constraint(lessThanOrEqualToConstant: 310),
            cardView.leadingAnchor.constraint(greaterThanOrEqualTo: view.leadingAnchor, constant: 28),
            cardView.trailingAnchor.constraint(lessThanOrEqualTo: view.trailingAnchor, constant: -28)
        ])

        stackView.axis = .vertical
        stackView.alignment = .center
        stackView.spacing = 12
        stackView.translatesAutoresizingMaskIntoConstraints = false
        cardView.contentView.addSubview(stackView)

        NSLayoutConstraint.activate([
            stackView.topAnchor.constraint(equalTo: cardView.contentView.topAnchor, constant: 24),
            stackView.bottomAnchor.constraint(equalTo: cardView.contentView.bottomAnchor, constant: -22),
            stackView.leadingAnchor.constraint(equalTo: cardView.contentView.leadingAnchor, constant: 22),
            stackView.trailingAnchor.constraint(equalTo: cardView.contentView.trailingAnchor, constant: -22)
        ])

        iconContainer.translatesAutoresizingMaskIntoConstraints = false
        iconContainer.backgroundColor = UIColor.systemIndigo.withAlphaComponent(0.16)
        iconContainer.layer.cornerRadius = 16
        NSLayoutConstraint.activate([
            iconContainer.widthAnchor.constraint(equalToConstant: 56),
            iconContainer.heightAnchor.constraint(equalToConstant: 56)
        ])

        let config = UIImage.SymbolConfiguration(pointSize: 26, weight: .semibold)
        iconImageView.image = UIImage(systemName: "arrow.down.circle.fill", withConfiguration: config)
        iconImageView.tintColor = .systemIndigo
        iconImageView.translatesAutoresizingMaskIntoConstraints = false
        iconContainer.addSubview(iconImageView)

        NSLayoutConstraint.activate([
            iconImageView.centerXAnchor.constraint(equalTo: iconContainer.centerXAnchor),
            iconImageView.centerYAnchor.constraint(equalTo: iconContainer.centerYAnchor)
        ])

        titleLabel.font = .preferredFont(forTextStyle: .headline)
        titleLabel.textColor = .label
        titleLabel.textAlignment = .center
        titleLabel.numberOfLines = 0
        titleLabel.text = isRussianLocale ? "Открываем ClipVault..." : "Opening ClipVault..."

        subtitleLabel.font = .preferredFont(forTextStyle: .subheadline)
        subtitleLabel.textColor = .secondaryLabel
        subtitleLabel.textAlignment = .center
        subtitleLabel.numberOfLines = 0
        subtitleLabel.text = isRussianLocale ? "Передаём ссылку для загрузки" : "Passing video link for download"

        linkContainer.translatesAutoresizingMaskIntoConstraints = false
        linkContainer.backgroundColor = UIColor.secondarySystemFill
        linkContainer.layer.cornerRadius = 10
        linkContainer.isHidden = true

        linkLabel.translatesAutoresizingMaskIntoConstraints = false
        linkLabel.font = .preferredFont(forTextStyle: .caption1)
        linkLabel.textColor = .secondaryLabel
        linkLabel.textAlignment = .center
        linkLabel.numberOfLines = 2
        linkLabel.lineBreakMode = .byTruncatingMiddle
        linkContainer.addSubview(linkLabel)

        NSLayoutConstraint.activate([
            linkLabel.topAnchor.constraint(equalTo: linkContainer.topAnchor, constant: 8),
            linkLabel.bottomAnchor.constraint(equalTo: linkContainer.bottomAnchor, constant: -8),
            linkLabel.leadingAnchor.constraint(equalTo: linkContainer.leadingAnchor, constant: 10),
            linkLabel.trailingAnchor.constraint(equalTo: linkContainer.trailingAnchor, constant: -10)
        ])

        activityIndicator.startAnimating()

        buttonsStack.axis = .vertical
        buttonsStack.spacing = 8
        buttonsStack.alignment = .fill
        buttonsStack.translatesAutoresizingMaskIntoConstraints = false
        buttonsStack.isHidden = true

        copyButton.configuration = Self.makeButtonConfiguration(
            title: isRussianLocale ? "Скопировать ссылку" : "Copy Link",
            backgroundColor: .systemIndigo,
            foregroundColor: .white,
            font: .preferredFont(forTextStyle: .headline)
        )
        copyButton.isHidden = true
        copyButton.addTarget(self, action: #selector(didTapCopyLink), for: .touchUpInside)

        closeButton.configuration = Self.makeButtonConfiguration(
            title: isRussianLocale ? "Закрыть" : "Close",
            backgroundColor: .secondarySystemFill,
            foregroundColor: .label,
            font: .preferredFont(forTextStyle: .subheadline)
        )
        closeButton.isHidden = true
        closeButton.addTarget(self, action: #selector(didTapClose), for: .touchUpInside)

        buttonsStack.addArrangedSubview(copyButton)
        buttonsStack.addArrangedSubview(closeButton)

        stackView.addArrangedSubview(iconContainer)
        stackView.addArrangedSubview(titleLabel)
        stackView.addArrangedSubview(subtitleLabel)
        stackView.addArrangedSubview(linkContainer)
        stackView.addArrangedSubview(activityIndicator)
        stackView.addArrangedSubview(buttonsStack)

        NSLayoutConstraint.activate([
            linkContainer.widthAnchor.constraint(equalTo: stackView.widthAnchor),
            buttonsStack.widthAnchor.constraint(equalTo: stackView.widthAnchor)
        ])
    }

    // MARK: - Share Item Extraction

    private func extractSharedURL() {
        guard let items = extensionContext?.inputItems as? [NSExtensionItem] else {
            finishExtraction(with: nil)
            return
        }

        let urlType = UTType.url.identifier
        let textType = UTType.plainText.identifier

        var providers: [(provider: NSItemProvider, typeIdentifier: String)] = []
        var fallbackTexts: [String] = []

        for item in items {
            for provider in item.attachments ?? [] {
                if provider.hasItemConformingToTypeIdentifier(urlType) {
                    providers.append((provider, urlType))
                }
            }
        }
        for item in items {
            for provider in item.attachments ?? [] {
                if provider.hasItemConformingToTypeIdentifier(textType) {
                    providers.append((provider, textType))
                }
            }
            if let contentText = item.attributedContentText?.string,
               !contentText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                fallbackTexts.append(contentText)
            }
            if let titleText = item.attributedTitle?.string,
               !titleText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                fallbackTexts.append(titleText)
            }
        }

        guard !providers.isEmpty else {
            finishExtraction(with: Self.extractFirstHTTPURL(fromCandidates: fallbackTexts))
            return
        }

        loadNextProvider(from: providers, index: 0, fallbackTexts: fallbackTexts)
    }

    private func loadNextProvider(
        from providers: [(provider: NSItemProvider, typeIdentifier: String)],
        index: Int,
        fallbackTexts: [String]
    ) {
        guard index < providers.count else {
            finishExtraction(with: Self.extractFirstHTTPURL(fromCandidates: fallbackTexts))
            return
        }

        let entry = providers[index]
        entry.provider.loadItem(forTypeIdentifier: entry.typeIdentifier, options: nil) { [weak self] item, _ in
            let extracted = Self.extractURLString(from: item)
            DispatchQueue.main.async {
                guard let self else { return }
                if let extracted {
                    self.finishExtraction(with: extracted)
                } else {
                    self.loadNextProvider(from: providers, index: index + 1, fallbackTexts: fallbackTexts)
                }
            }
        }
    }

    private func finishExtraction(with urlString: String?) {
        extractionCompleted = true
        if let urlString, let deepLink = Self.buildDeepLinkURL(for: urlString) {
            pendingSourceURLString = urlString
            pendingDeepLinkURL = deepLink
        } else {
            pendingSourceURLString = nil
            pendingDeepLinkURL = nil
        }
        attemptHandoffIfReady()
    }

    private func attemptHandoffIfReady() {
        guard hasAppeared, extractionCompleted, !didAttemptHandoff else { return }
        didAttemptHandoff = true

        guard let deepLink = pendingDeepLinkURL else {
            showNoURLFallback()
            return
        }

        openDeepLink(deepLink)
    }

    // MARK: - Deep Link Handoff

    private func openDeepLink(_ url: URL) {
        let selector = NSSelectorFromString("openURL:options:completionHandler:")
        var responder: UIResponder? = self

        while let current = responder {
            if current.responds(to: selector), let imp = current.method(for: selector) {
                typealias OpenURLFunc = @convention(c) (
                    AnyObject,
                    Selector,
                    NSURL,
                    NSDictionary,
                    (@convention(block) (Bool) -> Void)?
                ) -> Void

                let watchdog = DispatchWorkItem { [weak self] in
                    self?.showOpenFailedFallback()
                }
                handoffTimeoutWorkItem?.cancel()
                handoffTimeoutWorkItem = watchdog
                DispatchQueue.main.asyncAfter(deadline: .now() + 2.0, execute: watchdog)

                let openFunc = unsafeBitCast(imp, to: OpenURLFunc.self)
                openFunc(current, selector, url as NSURL, [:] as NSDictionary) { [weak self] success in
                    DispatchQueue.main.async {
                        guard let self else { return }
                        self.handoffTimeoutWorkItem?.cancel()
                        self.handoffTimeoutWorkItem = nil
                        if success {
                            self.completeExtensionRequest()
                        } else {
                            self.showOpenFailedFallback()
                        }
                    }
                }
                return
            }
            responder = current.next
        }

        showOpenFailedFallback()
    }

    private func completeExtensionRequest() {
        guard !didFinishRequest else { return }
        didFinishRequest = true
        handoffTimeoutWorkItem?.cancel()
        handoffTimeoutWorkItem = nil
        extensionContext?.completeRequest(returningItems: nil, completionHandler: nil)
    }

    // MARK: - Fallback UI

    private func showNoURLFallback() {
        guard !didFinishRequest else { return }
        activityIndicator.stopAnimating()
        activityIndicator.isHidden = true
        linkContainer.isHidden = true
        buttonsStack.isHidden = false
        copyButton.isHidden = true
        closeButton.isHidden = false

        let config = UIImage.SymbolConfiguration(pointSize: 24, weight: .semibold)
        iconImageView.image = UIImage(systemName: "link.badge.plus", withConfiguration: config)
        iconImageView.tintColor = .systemOrange
        iconContainer.backgroundColor = UIColor.systemOrange.withAlphaComponent(0.16)

        titleLabel.text = isRussianLocale ? "Ссылка не найдена" : "No link found"
        subtitleLabel.text = isRussianLocale
            ? "Поделитесь публикацией или текстом, содержащим http/https ссылку на видео."
            : "Share a post or text containing an http/https video link."
    }

    private func showOpenFailedFallback() {
        guard !didFinishRequest else { return }
        handoffTimeoutWorkItem?.cancel()
        handoffTimeoutWorkItem = nil
        activityIndicator.stopAnimating()
        activityIndicator.isHidden = true

        buttonsStack.isHidden = false
        closeButton.isHidden = false

        if let urlString = pendingSourceURLString {
            linkLabel.text = urlString
            linkContainer.isHidden = false
            copyButton.isHidden = false
        } else {
            linkContainer.isHidden = true
            copyButton.isHidden = true
        }

        let config = UIImage.SymbolConfiguration(pointSize: 24, weight: .semibold)
        iconImageView.image = UIImage(systemName: "doc.on.clipboard.fill", withConfiguration: config)
        iconImageView.tintColor = .systemIndigo
        iconContainer.backgroundColor = UIColor.systemIndigo.withAlphaComponent(0.16)

        titleLabel.text = isRussianLocale ? "Откройте ClipVault" : "Open ClipVault"
        subtitleLabel.text = isRussianLocale
            ? "Скопируйте ссылку и вставьте её в приложении ClipVault для скачивания."
            : "Copy the link and paste it into ClipVault to download."
    }

    @objc private func didTapCopyLink() {
        guard let urlString = pendingSourceURLString else {
            completeExtensionRequest()
            return
        }

        UIPasteboard.general.string = urlString
        copyButton.isEnabled = false
        closeButton.isEnabled = false

        let config = UIImage.SymbolConfiguration(pointSize: 24, weight: .semibold)
        iconImageView.image = UIImage(systemName: "checkmark.circle.fill", withConfiguration: config)
        iconImageView.tintColor = .systemGreen
        iconContainer.backgroundColor = UIColor.systemGreen.withAlphaComponent(0.16)

        copyButton.configuration = Self.makeButtonConfiguration(
            title: isRussianLocale ? "Скопировано!" : "Copied!",
            backgroundColor: .systemGreen,
            foregroundColor: .white,
            font: .preferredFont(forTextStyle: .headline)
        )

        DispatchQueue.main.asyncAfter(deadline: .now() + 0.45) { [weak self] in
            self?.completeExtensionRequest()
        }
    }

    private static func makeButtonConfiguration(
        title: String,
        backgroundColor: UIColor,
        foregroundColor: UIColor,
        font: UIFont
    ) -> UIButton.Configuration {
        var config = UIButton.Configuration.filled()
        config.title = title
        config.baseBackgroundColor = backgroundColor
        config.baseForegroundColor = foregroundColor
        config.cornerStyle = .large
        config.contentInsets = NSDirectionalEdgeInsets(top: 11, leading: 16, bottom: 11, trailing: 16)
        config.titleTextAttributesTransformer = UIConfigurationTextAttributesTransformer { incoming in
            var outgoing = incoming
            outgoing.font = font
            return outgoing
        }
        return config
    }

    @objc private func didTapClose() {
        completeExtensionRequest()
    }

    // MARK: - URL Parsing & Percent Encoding

    nonisolated private static func buildDeepLinkURL(for rawURL: String) -> URL? {
        var allowed = CharacterSet.alphanumerics
        allowed.insert(charactersIn: "-._~")
        guard let encoded = rawURL.addingPercentEncoding(withAllowedCharacters: allowed) else {
            return nil
        }

        var components = URLComponents()
        components.scheme = "clipvault"
        components.host = "download"
        components.percentEncodedQuery = "url=\(encoded)"
        return components.url
    }

    nonisolated private static func extractFirstHTTPURL(fromCandidates candidates: [String]) -> String? {
        for candidate in candidates {
            if let found = extractFirstHTTPURL(from: candidate) {
                return found
            }
        }
        return nil
    }

    nonisolated private static let maxSharedPayloadBytes = 65_536
    nonisolated private static let maxTextScanChars = 32_768

    nonisolated private static func readBoundedPrefix(from fileURL: URL, maxBytes: Int = maxSharedPayloadBytes) -> Data? {
        guard let handle = try? FileHandle(forReadingFrom: fileURL) else {
            return nil
        }
        defer { try? handle.close() }
        return try? handle.read(upToCount: maxBytes)
    }

    nonisolated private static func extractURLString(from item: NSSecureCoding?) -> String? {
        if let url = item as? URL {
            if url.isFileURL, let data = readBoundedPrefix(from: url) {
                return extractURLString(fromData: data)
            }
            return validateHTTPURL(url.absoluteString)
        }
        if let nsURL = item as? NSURL, let url = nsURL as URL? {
            if url.isFileURL, let data = readBoundedPrefix(from: url) {
                return extractURLString(fromData: data)
            }
            if let abs = nsURL.absoluteString {
                return validateHTTPURL(abs)
            }
        }
        if let text = item as? String {
            return extractFirstHTTPURL(from: text)
        }
        if let attr = item as? NSAttributedString {
            return extractFirstHTTPURL(from: attr.string)
        }
        if let data = item as? Data {
            let bounded = data.count > maxSharedPayloadBytes ? data.prefix(maxSharedPayloadBytes) : data
            return extractURLString(fromData: Data(bounded))
        }
        return nil
    }

    nonisolated private static func extractURLString(fromData data: Data) -> String? {
        if let plist = try? PropertyListSerialization.propertyList(from: data, options: [], format: nil),
           let plistURL = extractURLFromPropertyList(plist) {
            return plistURL
        }
        if let text = String(data: data, encoding: .utf8),
           let utf8URL = extractFirstHTTPURL(from: text) {
            return utf8URL
        }
        if let text = String(data: data, encoding: .utf16),
           let utf16URL = extractFirstHTTPURL(from: text) {
            return utf16URL
        }
        return nil
    }

    nonisolated private static func extractURLFromPropertyList(_ plist: Any) -> String? {
        if let string = plist as? String {
            return validateHTTPURL(string)
        }
        if let url = plist as? URL {
            return validateHTTPURL(url.absoluteString)
        }
        if let array = plist as? [Any] {
            for element in array {
                if let found = extractURLFromPropertyList(element) {
                    return found
                }
            }
        }
        if let dict = plist as? [AnyHashable: Any] {
            for (_, value) in dict {
                if let found = extractURLFromPropertyList(value) {
                    return found
                }
            }
        }
        return nil
    }

    nonisolated private static func validateHTTPURL(_ raw: String) -> String? {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let url = URL(string: trimmed),
              let scheme = url.scheme?.lowercased(),
              scheme == "http" || scheme == "https",
              url.host != nil else {
            return extractFirstHTTPURL(from: trimmed)
        }
        return trimmed
    }

    nonisolated private static func extractFirstHTTPURL(from rawText: String) -> String? {
        let trimmed = String(rawText.prefix(maxTextScanChars)).trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }

        if let detector = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue) {
            let range = NSRange(trimmed.startIndex..., in: trimmed)
            let matches = detector.matches(in: trimmed, options: [], range: range)
            for match in matches {
                if let url = match.url,
                   let scheme = url.scheme?.lowercased(),
                   scheme == "http" || scheme == "https" {
                    return cleanTrailingPunctuation(url.absoluteString)
                }
            }
        }

        let pattern = #"https?://[^\s<>\"'\]\)]+"#
        if let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]),
           let match = regex.firstMatch(in: trimmed, range: NSRange(trimmed.startIndex..., in: trimmed)),
           let swiftRange = Range(match.range, in: trimmed) {
            return cleanTrailingPunctuation(String(trimmed[swiftRange]))
        }

        return nil
    }

    nonisolated private static func cleanTrailingPunctuation(_ urlString: String) -> String {
        var result = urlString
        let trailingChars = CharacterSet(charactersIn: ".,;:!?\"'»)")
        while let last = result.unicodeScalars.last, trailingChars.contains(last) {
            result.removeLast()
        }
        return result
    }
}
