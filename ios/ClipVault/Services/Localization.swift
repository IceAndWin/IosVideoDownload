import Foundation
import SwiftUI

enum ResolvedLanguage: String, Sendable {
    case ru
    case en
}

enum AppLanguage: String, CaseIterable, Identifiable, Codable, Sendable {
    case system
    case ru
    case en

    var id: String { rawValue }

    var resolved: ResolvedLanguage {
        switch self {
        case .ru:
            return .ru
        case .en:
            return .en
        case .system:
            let preferred = Locale.preferredLanguages.first?.lowercased() ?? "en"
            return preferred.hasPrefix("ru") ? .ru : .en
        }
    }

    var locale: Locale {
        switch resolved {
        case .ru: return Locale(identifier: "ru_RU")
        case .en: return Locale(identifier: "en_US")
        }
    }

    func displayName(in language: AppLanguage) -> String {
        switch self {
        case .system:
            return L10n.t(ru: "Системный", en: "System", language: language)
        case .ru:
            return "Русский"
        case .en:
            return "English"
        }
    }

    static func currentSelection() -> AppLanguage {
        let raw = UserDefaults.standard.string(forKey: "appLanguage") ?? AppLanguage.system.rawValue
        return AppLanguage(rawValue: raw) ?? .system
    }
}

private struct AppLanguageEnvironmentKey: EnvironmentKey {
    static let defaultValue: AppLanguage = .system
}

extension EnvironmentValues {
    var appLanguage: AppLanguage {
        get { self[AppLanguageEnvironmentKey.self] }
        set { self[AppLanguageEnvironmentKey.self] = newValue }
    }
}

enum L10n {
    static func t(
        ru: String,
        en: String,
        language: AppLanguage = AppLanguage.currentSelection()
    ) -> String {
        switch language.resolved {
        case .ru: return ru
        case .en: return en
        }
    }

    static func pluralFiles(_ count: Int, language: AppLanguage = AppLanguage.currentSelection()) -> String {
        switch language.resolved {
        case .ru:
            let mod10 = count % 10
            let mod100 = count % 100
            if mod10 == 1 && mod100 != 11 {
                return "файл"
            } else if (2...4).contains(mod10) && !(12...14).contains(mod100) {
                return "файла"
            }
            return "файлов"
        case .en:
            return count == 1 ? "file" : "files"
        }
    }

    static func formattedDate(_ date: Date, language: AppLanguage = AppLanguage.currentSelection()) -> String {
        let formatter = DateFormatter()
        formatter.locale = language.locale
        formatter.dateStyle = .short
        formatter.timeStyle = .short
        return formatter.string(from: date)
    }
}
