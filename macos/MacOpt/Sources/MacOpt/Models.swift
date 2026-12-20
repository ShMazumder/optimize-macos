import Foundation
import SwiftUI

enum RiskLevel: String, Codable, Sendable {
    case safe = "SAFE"
    case review = "REVIEW"
    case caution = "CAUTION"

    var color: Color {
        switch self {
        case .safe: return .green
        case .review: return .orange
        case .caution: return .red
        }
    }

    var icon: String {
        switch self {
        case .safe: return "checkmark.shield.fill"
        case .review: return "exclamationmark.triangle.fill"
        case .caution: return "octagon.fill"
        }
    }
}

enum SidebarSection: String, CaseIterable, Identifiable, Sendable {
    case all = "All Items"
    case quickClean = "Quick Clean"
    case developer = "Developer Tools"
    case chromeProfiles = "Chrome Profiles"
    case aiIDE = "AI & IDEs"
    case largeFiles = "Large Files"

    var id: String { rawValue }

    var symbol: String {
        switch self {
        case .all: return "tray.full.fill"
        case .quickClean: return "bolt.fill"
        case .developer: return "hammer.fill"
        case .chromeProfiles: return "globe"
        case .aiIDE: return "cpu.fill"
        case .largeFiles: return "doc.zipper"
        }
    }
}

struct DiskInfo: Codable, Sendable, Equatable {
    let containerName: String
    let totalBytes: Int64
    let usedBytes: Int64
    let freeBytes: Int64
    let percentUsed: Double

    enum CodingKeys: String, CodingKey {
        case containerName = "container_name"
        case totalBytes = "total_bytes"
        case usedBytes = "used_bytes"
        case freeBytes = "free_bytes"
        case percentUsed = "percent_used"
    }

    var statusLabel: String {
        if percentUsed < 50 { return "Healthy" }
        if percentUsed < 75 { return "Moderate" }
        return "Critical"
    }

    var statusColor: Color {
        if percentUsed < 50 { return .green }
        if percentUsed < 75 { return .orange }
        return .red
    }
}

struct AuditSummary: Codable, Sendable, Equatable {
    let itemCount: Int
    let totalReclaimableBytes: Int64
    let safeReclaimableBytes: Int64

    enum CodingKeys: String, CodingKey {
        case itemCount = "item_count"
        case totalReclaimableBytes = "total_reclaimable_bytes"
        case safeReclaimableBytes = "safe_reclaimable_bytes"
    }
}

struct CleanableItem: Codable, Identifiable, Sendable, Equatable {
    let id: String
    let title: String
    let category: String
    let risk: RiskLevel
    let path: String
    let sizeBytes: Int64
    let sizeHuman: String
    let description: String

    enum CodingKeys: String, CodingKey {
        case id, title, category, risk, path, description
        case sizeBytes = "size_bytes"
        case sizeHuman = "size_human"
    }

    static let compressibleExtensions: Set<String> = [
        "sql", "log", "txt", "csv", "json", "tar",
    ]

    var isCompressible: Bool {
        guard category == SidebarSection.largeFiles.rawValue else { return false }
        let ext = (path as NSString).pathExtension.lowercased()
        return Self.compressibleExtensions.contains(ext)
    }

    var hasFilesystemPath: Bool {
        path.hasPrefix("/") || path.hasPrefix("~")
    }
}

struct AuditReport: Codable, Sendable, Equatable {
    let disk: DiskInfo
    let summary: AuditSummary
    let items: [CleanableItem]
}

struct ActionResult: Codable, Sendable, Equatable {
    let freedBytes: Int64
    let logs: [String]
    let hasErrors: Bool

    enum CodingKeys: String, CodingKey {
        case logs
        case freedBytes = "freed_bytes"
        case hasErrors = "has_errors"
    }
}

enum ActionKind: String, Sendable {
    case dryRun
    case clean
    case compress

    var title: String {
        switch self {
        case .dryRun: return "Dry Run Preview"
        case .clean: return "Confirm Deletion"
        case .compress: return "Confirm Gzip Compression"
        }
    }

    var buttonLabel: String {
        switch self {
        case .dryRun: return "Run Preview"
        case .clean: return "Clean Selected"
        case .compress: return "Compress"
        }
    }

    var resultTitle: String {
        switch self {
        case .dryRun: return "Dry Run Results"
        case .clean: return "Cleanup Complete"
        case .compress: return "Compression Complete"
        }
    }

    var spaceLabel: String {
        switch self {
        case .dryRun: return "Would reclaim"
        case .clean: return "Reclaimed"
        case .compress: return "Saved"
        }
    }
}

enum ActiveSheet: Identifiable, Sendable {
    case confirm(kind: ActionKind, items: [CleanableItem])
    case result(kind: ActionKind, result: ActionResult)

    var id: String {
        switch self {
        case .confirm(let kind, let items):
            return "confirm-\(kind.rawValue)-\(items.count)"
        case .result(let kind, let result):
            return "result-\(kind.rawValue)-\(result.logs.count)-\(result.freedBytes)"
        }
    }
}

enum ByteFormat {
    static func string(_ bytes: Int64) -> String {
        guard bytes > 0 else { return "0 B" }
        let units = ["B", "KB", "MB", "GB", "TB", "PB"]
        var value = Double(bytes)
        var idx = 0
        while value >= 1024.0 && idx < units.count - 1 {
            value /= 1024.0
            idx += 1
        }
        if idx == 0 {
            return String(format: "%.0f %@", value, units[idx])
        }
        return String(format: "%.1f %@", value, units[idx])
    }
}

func isErrorLog(_ line: String) -> Bool {
    let lower = line.lowercased()
    return lower.hasPrefix("error")
        || lower.hasPrefix("partial error")
        || lower.hasPrefix("failed")
}
