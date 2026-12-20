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
    private let closeButton = UIButton(type: .system)

    private var hasAppeared = false
    private var pendingDeepLinkURL: URL?
    private var extractionCompleted = false
    private var didFinishRequest = false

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
            cardView.widthAnchor.constraint(lessThanOrEqualToConstant: 300),
            cardView.leadingAnchor.constraint(greaterThanOrEqualTo: view.leadingAnchor, constant: 32),
            cardView.trailingAnchor.constraint(lessThanOrEqualTo: view.trailingAnchor, constant: -32)
        ])

        stackView.axis = .vertical
        stackView.alignment = .center
        stackView.spacing = 12
        stackView.translatesAutoresizingMaskIntoConstraints = false
        cardView.contentView.addSubview(stackView)

        NSLayoutConstraint.activate([
            stackView.topAnchor.constraint(equalTo: cardView.contentView.topAnchor, constant: 24),
            stackView.bottomAnchor.constraint(equalTo: cardView.contentView.bottomAnchor, constant: -22),
            stackView.leadingAnchor.constraint(equalTo: cardView.contentView.leadingAnchor, constant: 24),
            stackView.trailingAnchor.constraint(equalTo: cardView.contentView.trailingAnchor, constant: -24)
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

        activityIndicator.startAnimating()

        closeButton.setTitle(isRussianLocale ? "Закрыть" : "Close", for: .normal)
        closeButton.titleLabel?.font = .preferredFont(forTextStyle: .headline)
        closeButton.isHidden = true
        closeButton.addTarget(self, action: #selector(didTapClose), for: .touchUpInside)

        stackView.addArrangedSubview(iconContainer)
        stackView.addArrangedSubview(titleLabel)
        stackView.addArrangedSubview(subtitleLabel)
        stackView.addArrangedSubview(activityIndicator)
        stackView.addArrangedSubview(closeButton)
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
        }

        guard !providers.isEmpty else {
            finishExtraction(with: nil)
            return
        }

        loadNextProvider(from: providers, index: 0)
    }

    private func loadNextProvider(
        from providers: [(provider: NSItemProvider, typeIdentifier: String)],
        index: Int
    ) {
        guard index < providers.count else {
            finishExtraction(with: nil)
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
                    self.loadNextProvider(from: providers, index: index + 1)
                }
            }
        }
    }

    private func finishExtraction(with urlString: String?) {
        extractionCompleted = true
        if let urlString, let deepLink = Self.buildDeepLinkURL(for: urlString) {
            pendingDeepLinkURL = deepLink
        } else {
            pendingDeepLinkURL = nil
        }
        attemptHandoffIfReady()
    }

    private func attemptHandoffIfReady() {
        guard hasAppeared, extractionCompleted else { return }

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

                let openFunc = unsafeBitCast(imp, to: OpenURLFunc.self)
                openFunc(current, selector, url as NSURL, [:] as NSDictionary) { [weak self] success in
                    DispatchQueue.main.async {
                        if success {
                            self?.completeExtensionRequest()
                        } else {
                            self?.showOpenFailedFallback()
                        }
                    }
                }

                DispatchQueue.main.asyncAfter(deadline: .now() + 0.9) { [weak self] in
                    self?.completeExtensionRequest()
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
        extensionContext?.completeRequest(returningItems: nil, completionHandler: nil)
    }

    // MARK: - Fallback UI

    private func showNoURLFallback() {
        activityIndicator.stopAnimating()
        activityIndicator.isHidden = true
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
        activityIndicator.stopAnimating()
        activityIndicator.isHidden = true
        closeButton.isHidden = false

        let config = UIImage.SymbolConfiguration(pointSize: 24, weight: .semibold)
        iconImageView.image = UIImage(systemName: "exclamationmark.triangle.fill", withConfiguration: config)
        iconImageView.tintColor = .systemRed
        iconContainer.backgroundColor = UIColor.systemRed.withAlphaComponent(0.16)

        titleLabel.text = isRussianLocale ? "Не удалось открыть ClipVault" : "Couldn't open ClipVault"
        subtitleLabel.text = isRussianLocale
            ? "Откройте приложение ClipVault вручную и вставьте ссылку из буфера обмена."
            : "Open the ClipVault app manually and paste the link."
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

    nonisolated private static func extractURLString(from item: NSSecureCoding?) -> String? {
        if let url = item as? URL {
            return validateHTTPURL(url.absoluteString)
        }
        if let nsURL = item as? NSURL, let abs = nsURL.absoluteString {
            return validateHTTPURL(abs)
        }
        if let text = item as? String {
            return extractFirstHTTPURL(from: text)
        }
        if let attr = item as? NSAttributedString {
            return extractFirstHTTPURL(from: attr.string)
        }
        if let data = item as? Data, let text = String(data: data, encoding: .utf8) {
            return extractFirstHTTPURL(from: text)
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
        let trimmed = rawText.trimmingCharacters(in: .whitespacesAndNewlines)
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
