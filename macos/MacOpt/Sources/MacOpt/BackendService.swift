import Foundation

enum BackendError: LocalizedError, Sendable {
    case backendNotFound
    case processFailed(String)
    case invalidJSON(String)

    var errorDescription: String? {
        switch self {
        case .backendNotFound:
            return "Could not locate bundled mac_opt backend."
        case .processFailed(let message):
            return message.isEmpty ? "mac-opt backend exited with an error." : message
        case .invalidJSON(let message):
            return "Failed to decode backend output: \(message)"
        }
    }
}

protocol MacOptBackend: Sendable {
    func audit() async throws -> AuditReport
    func clean(ids: [String], dryRun: Bool) async throws -> ActionResult
    func compress(ids: [String]) async throws -> ActionResult
}

actor BackendService: MacOptBackend {
    private let decoder = JSONDecoder()

    func audit() async throws -> AuditReport {
        let output = try await runCLI(args: ["--audit", "--json"])
        do {
            return try decoder.decode(AuditReport.self, from: output.stdout)
        } catch {
            throw BackendError.invalidJSON(error.localizedDescription)
        }
    }

    func clean(ids: [String], dryRun: Bool) async throws -> ActionResult {
        var args = ["--clean-ids", ids.joined(separator: ","), "--json"]
        if dryRun {
            args.append("--dry-run")
        }
        let output = try await runCLI(args: args, allowNonZeroWithJSON: true)
        do {
            return try decoder.decode(ActionResult.self, from: output.stdout)
        } catch {
            throw BackendError.invalidJSON(output.stderrText.isEmpty ? error.localizedDescription : output.stderrText)
        }
    }

    func compress(ids: [String]) async throws -> ActionResult {
        let args = ["--compress-ids", ids.joined(separator: ","), "--json"]
        let output = try await runCLI(args: args, allowNonZeroWithJSON: true)
        do {
            return try decoder.decode(ActionResult.self, from: output.stdout)
        } catch {
            throw BackendError.invalidJSON(output.stderrText.isEmpty ? error.localizedDescription : output.stderrText)
        }
    }

    private struct CommandOutput {
        let status: Int32
        let stdout: Data
        let stderr: Data

        var stderrText: String {
            String(data: stderr, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        }
    }

    private func resolveBackendPath() -> String? {
        // 1. Self-contained .app bundle resource
        if let resURL = Bundle.main.resourceURL {
            let bundled = resURL.appendingPathComponent("backend")
            let pkg = bundled.appendingPathComponent("mac_opt/cli.py")
            if FileManager.default.fileExists(atPath: pkg.path) {
                return bundled.path
            }
        }

        // 2. Development fallback relative to working directory or executable
        let cwd = FileManager.default.currentDirectoryPath
        let candidates = [
            cwd,
            URL(fileURLWithPath: cwd).deletingLastPathComponent().path,
            URL(fileURLWithPath: cwd).deletingLastPathComponent().deletingLastPathComponent().path,
        ]
        for candidate in candidates {
            let cli = URL(fileURLWithPath: candidate).appendingPathComponent("mac_opt/cli.py")
            if FileManager.default.fileExists(atPath: cli.path) {
                return candidate
            }
        }
        return nil
    }

    private func resolvePythonExecutable() -> String {
        let candidates = [
            "/usr/bin/python3",
            "/opt/homebrew/bin/python3",
            "/usr/local/bin/python3",
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            return path
        }
        return "/usr/bin/env"
    }

    private func runCLI(args: [String], allowNonZeroWithJSON: Bool = false) async throws -> CommandOutput {
        guard let backendPath = resolveBackendPath() else {
            throw BackendError.backendNotFound
        }

        let python = resolvePythonExecutable()
        let fullArgs = python == "/usr/bin/env"
            ? ["python3", "-m", "mac_opt.cli"] + args
            : ["-m", "mac_opt.cli"] + args

        return try await withCheckedThrowingContinuation { continuation in
            DispatchQueue.global(qos: .userInitiated).async {
                let process = Process()
                process.executableURL = URL(fileURLWithPath: python)
                process.arguments = fullArgs

                var env = ProcessInfo.processInfo.environment
                env["PYTHONPATH"] = backendPath
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                process.environment = env

                let outPipe = Pipe()
                let errPipe = Pipe()
                process.standardOutput = outPipe
                process.standardError = errPipe

                do {
                    try process.run()
                    let stdoutData = outPipe.fileHandleForReading.readDataToEndOfFile()
                    let stderrData = errPipe.fileHandleForReading.readDataToEndOfFile()
                    process.waitUntilExit()

                    let output = CommandOutput(
                        status: process.terminationStatus,
                        stdout: stdoutData,
                        stderr: stderrData
                    )

                    if output.status != 0 && !(allowNonZeroWithJSON && !stdoutData.isEmpty) {
                        continuation.resume(throwing: BackendError.processFailed(output.stderrText))
                    } else {
                        continuation.resume(returning: output)
                    }
                } catch {
                    continuation.resume(throwing: BackendError.processFailed(error.localizedDescription))
                }
            }
        }
    }
}
