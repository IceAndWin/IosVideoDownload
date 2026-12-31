import Foundation
import Security

enum KeychainHelper {
    private static let service = "com.sto1xx.clipvault"
    private static let apiKeyAccount = "backendAPIKey"
    private static let legacyUserDefaultsKey = "backendAPIKey"

    /// Loads the backend API key from Keychain, migrating and clearing any legacy UserDefaults value.
    static func loadAPIKey() -> String {
        if let legacyValue = UserDefaults.standard.string(forKey: legacyUserDefaultsKey) {
            let trimmed = legacyValue.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                delete(account: apiKeyAccount)
                UserDefaults.standard.removeObject(forKey: legacyUserDefaultsKey)
            } else if upsert(trimmed, account: apiKeyAccount) {
                UserDefaults.standard.removeObject(forKey: legacyUserDefaultsKey)
            }
            return trimmed
        }

        return read(account: apiKeyAccount) ?? ""
    }

    @discardableResult
    static func saveAPIKey(_ value: String) -> Bool {
        UserDefaults.standard.removeObject(forKey: legacyUserDefaultsKey)
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            return delete(account: apiKeyAccount)
        }
        return upsert(trimmed, account: apiKeyAccount)
    }

    @discardableResult
    static func deleteAPIKey() -> Bool {
        UserDefaults.standard.removeObject(forKey: legacyUserDefaultsKey)
        return delete(account: apiKeyAccount)
    }

    // MARK: - Keychain Primitives

    private static func read(account: String) -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]

        var result: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        guard status == errSecSuccess,
              let data = result as? Data,
              let string = String(data: data, encoding: .utf8) else {
            return nil
        }
        return string
    }

    @discardableResult
    private static func upsert(_ value: String, account: String) -> Bool {
        guard let data = value.data(using: .utf8) else { return false }

        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]

        let updateAttributes: [String: Any] = [
            kSecValueData as String: data,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        ]

        let updateStatus = SecItemUpdate(query as CFDictionary, updateAttributes as CFDictionary)
        if updateStatus == errSecSuccess {
            return true
        }

        if updateStatus == errSecItemNotFound {
            var addQuery = query
            addQuery[kSecValueData as String] = data
            addQuery[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
            return SecItemAdd(addQuery as CFDictionary, nil) == errSecSuccess
        }

        return false
    }

    @discardableResult
    private static func delete(account: String) -> Bool {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        let status = SecItemDelete(query as CFDictionary)
        return status == errSecSuccess || status == errSecItemNotFound
    }
}
