import Foundation
import XCTest
@testable import MacOpt

final class MacOptTests: XCTestCase {
    func testAuditReportDecoding() throws {
        let json = """
        {
          "disk": {
            "container_name": "Macintosh HD",
            "total_bytes": 1000,
            "used_bytes": 750,
            "free_bytes": 250,
            "percent_used": 75.0
          },
          "summary": {
            "item_count": 2,
            "total_reclaimable_bytes": 300,
            "safe_reclaimable_bytes": 100
          },
          "items": [
            {
              "id": "cache_uv",
              "title": "Python UV Cache",
              "category": "Quick Clean",
              "risk": "SAFE",
              "path": "/Users/test/.cache/uv",
              "size_bytes": 100,
              "size_human": "100.0 B",
              "description": "Cached wheels"
            },
            {
              "id": "large_1",
              "title": "dump.sql",
              "category": "Large Files",
              "risk": "REVIEW",
              "path": "/Users/test/Downloads/dump.sql",
              "size_bytes": 200,
              "size_human": "200.0 B",
              "description": "SQL dump"
            }
          ]
        }
        """.data(using: .utf8)!

        let report = try JSONDecoder().decode(AuditReport.self, from: json)
        XCTAssertEqual(report.disk.statusLabel, "Critical")
        XCTAssertEqual(report.items.count, 2)
        XCTAssertFalse(report.items[0].isCompressible)
        XCTAssertTrue(report.items[1].isCompressible)
    }

    @MainActor
    func testSelectSafeOnlySelectsNonZeroSafeItems() async {
        let sample = AuditReport(
            disk: DiskInfo(containerName: "Macintosh HD", totalBytes: 1000, usedBytes: 200, freeBytes: 800, percentUsed: 20),
            summary: AuditSummary(itemCount: 3, totalReclaimableBytes: 600, safeReclaimableBytes: 100),
            items: [
                CleanableItem(id: "safe_nonzero", title: "Safe", category: "Quick Clean", risk: .safe, path: "/tmp/a", sizeBytes: 100, sizeHuman: "100 B", description: "d"),
                CleanableItem(id: "safe_zero", title: "Zero", category: "Quick Clean", risk: .safe, path: "/tmp/b", sizeBytes: 0, sizeHuman: "0 B", description: "d"),
                CleanableItem(id: "review", title: "Profile", category: "Chrome Profiles", risk: .review, path: "/tmp/c", sizeBytes: 500, sizeHuman: "500 B", description: "d"),
            ]
        )
        let store = AppStore(backend: MockBackend(report: sample))
        await store.scan()
        XCTAssertEqual(store.selectedIDs, ["safe_nonzero"])

        store.toggleSelection("review")
        XCTAssertTrue(store.selectedIDs.contains("review"))
        store.selectSafe()
        XCTAssertEqual(store.selectedIDs, ["safe_nonzero"])
    }

    func testIsErrorLog() {
        XCTAssertTrue(isErrorLog("Error cleaning cache: boom"))
        XCTAssertTrue(isErrorLog("Partial error cleaning logs: 1 failed"))
        XCTAssertTrue(isErrorLog("Failed to delete"))
        XCTAssertFalse(isErrorLog("Cleaned UV cache"))
    }
}

private actor MockBackend: MacOptBackend {
    let report: AuditReport

    init(report: AuditReport) {
        self.report = report
    }

    func audit() async throws -> AuditReport {
        report
    }

    func clean(ids: [String], dryRun: Bool) async throws -> ActionResult {
        ActionResult(freedBytes: 100, logs: ["OK"], hasErrors: false)
    }

    func compress(ids: [String]) async throws -> ActionResult {
        ActionResult(freedBytes: 50, logs: ["Compressed"], hasErrors: false)
    }
}
