import AppKit
import Foundation
import Observation

@MainActor
@Observable
final class AppStore {
    var report: AuditReport?
    var selectedIDs: Set<String> = []
    var activeSection: SidebarSection = .all
    var searchText: String = ""
    var isBusy: Bool = false
    var statusMessage: String = "Ready"
    var errorMessage: String?
    var activeSheet: ActiveSheet?
    var needsFullDiskAccess: Bool = false
    var dismissedFDABanner: Bool = false

    private let backend: MacOptBackend

    init(backend: MacOptBackend = BackendService()) {
        self.backend = backend
        self.needsFullDiskAccess = !Self.hasFullDiskAccess()
    }

    static func hasFullDiskAccess() -> Bool {
        let trashURL = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".Trash")
        guard FileManager.default.fileExists(atPath: trashURL.path) else {
            return true
        }
        do {
            _ = try FileManager.default.contentsOfDirectory(atPath: trashURL.path)
            return true
        } catch {
            return false
        }
    }

    func openFullDiskAccessSettings() {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles") {
            NSWorkspace.shared.open(url)
        }
    }

    func recheckPermissions() {
        needsFullDiskAccess = !Self.hasFullDiskAccess()
        if !needsFullDiskAccess {
            dismissedFDABanner = false
        }
    }

    var allItems: [CleanableItem] {
        report?.items ?? []
    }

    var filteredItems: [CleanableItem] {
        let query = searchText.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        return allItems
            .filter { item in
                let matchesSection = activeSection == .all || item.category == activeSection.rawValue
                guard matchesSection else { return false }
                if query.isEmpty { return true }
                return item.title.lowercased().contains(query)
                    || item.description.lowercased().contains(query)
                    || item.path.lowercased().contains(query)
            }
            .sorted { $0.sizeBytes > $1.sizeBytes }
    }

    var selectedItems: [CleanableItem] {
        allItems.filter { selectedIDs.contains($0.id) }
    }

    var selectedCompressibleItems: [CleanableItem] {
        selectedItems.filter(\.isCompressible)
    }

    var selectedBytes: Int64 {
        selectedItems.reduce(0) { $0 + $1.sizeBytes }
    }

    func count(for section: SidebarSection) -> Int {
        if section == .all { return allItems.count }
        return allItems.filter { $0.category == section.rawValue }.count
    }

    func bytes(for section: SidebarSection) -> Int64 {
        if section == .all { return allItems.reduce(0) { $0 + $1.sizeBytes } }
        return allItems
            .filter { $0.category == section.rawValue }
            .reduce(0) { $0 + $1.sizeBytes }
    }

    func toggleSelection(_ id: String) {
        if selectedIDs.contains(id) {
            selectedIDs.remove(id)
        } else {
            selectedIDs.insert(id)
        }
    }

    func selectSafe() {
        selectedIDs = Set(
            allItems
                .filter { $0.risk == .safe && $0.sizeBytes > 0 }
                .map(\.id)
        )
    }

    func deselectAll() {
        selectedIDs.removeAll()
    }

    func scan() async {
        guard !isBusy else { return }
        recheckPermissions()
        isBusy = true
        errorMessage = nil
        statusMessage = "Scanning storage targets…"
        defer { isBusy = false }

        do {
            let latest = try await backend.audit()
            report = latest
            // Non-destructive default: select only SAFE items with size > 0
            selectedIDs = Set(
                latest.items
                    .filter { $0.risk == .safe && $0.sizeBytes > 0 }
                    .map(\.id)
            )
            statusMessage = "Scanned \(latest.items.count) items"
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = "Scan failed"
        }
    }

    func requestDryRun() {
        guard !isBusy, !selectedItems.isEmpty else { return }
        activeSheet = .confirm(kind: .dryRun, items: selectedItems)
    }

    func requestClean() {
        guard !isBusy, !selectedItems.isEmpty else { return }
        activeSheet = .confirm(kind: .clean, items: selectedItems)
    }

    func requestCompress() {
        let targets = selectedCompressibleItems
        guard !isBusy, !targets.isEmpty else { return }
        activeSheet = .confirm(kind: .compress, items: targets)
    }

    func performAction(kind: ActionKind, items: [CleanableItem]) async {
        guard !isBusy else { return }
        isBusy = true
        errorMessage = nil
        let ids = items.map(\.id)

        switch kind {
        case .dryRun:
            statusMessage = "Running dry-run preview…"
        case .clean:
            statusMessage = "Cleaning \(items.count) item(s)…"
        case .compress:
            statusMessage = "Compressing \(items.count) file(s)…"
        }

        do {
            let result: ActionResult
            switch kind {
            case .dryRun:
                result = try await backend.clean(ids: ids, dryRun: true)
            case .clean:
                result = try await backend.clean(ids: ids, dryRun: false)
            case .compress:
                result = try await backend.compress(ids: ids)
            }

            isBusy = false
            activeSheet = .result(kind: kind, result: result)
            statusMessage = "\(kind.spaceLabel) \(ByteFormat.string(result.freedBytes))"

            if kind != .dryRun {
                await scan()
            }
        } catch {
            isBusy = false
            errorMessage = error.localizedDescription
            statusMessage = "Operation failed"
        }
    }
}
