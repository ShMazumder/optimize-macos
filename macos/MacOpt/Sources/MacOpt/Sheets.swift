import AppKit
import SwiftUI

struct ConfirmActionSheet: View {
    let kind: ActionKind
    let items: [CleanableItem]
    let onConfirm: () -> Void
    @Environment(\.dismiss) private var dismiss

    private var totalBytes: Int64 {
        items.reduce(0) { $0 + $1.sizeBytes }
    }

    private var hasCaution: Bool {
        items.contains { $0.risk == .caution }
    }

    private var hasReview: Bool {
        items.contains { $0.risk == .review }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text(kind.title)
                    .font(.title2.weight(.semibold))
                Spacer()
                Text("\(items.count) item(s) · \(ByteFormat.string(totalBytes))")
                    .font(.subheadline.monospacedDigit())
                    .foregroundStyle(.secondary)
            }

            if kind == .clean && hasCaution {
                warningBanner(
                    text: "Includes CAUTION items. Verify paths carefully before deleting.",
                    color: .red
                )
            } else if kind == .clean && hasReview {
                warningBanner(
                    text: "Includes REVIEW items (profiles, runtimes, or user files) that may require re-downloading or re-login.",
                    color: .orange
                )
            } else if kind == .compress {
                warningBanner(
                    text: "Files are compressed atomically to .gz before removing the original.",
                    color: .blue
                )
            }

            ScrollView {
                LazyVStack(alignment: .leading, spacing: 8) {
                    ForEach(items) { item in
                        HStack {
                            Image(systemName: item.risk.icon)
                                .foregroundStyle(item.risk.color)
                            VStack(alignment: .leading, spacing: 1) {
                                Text(item.title)
                                    .font(.callout.weight(.medium))
                                if item.hasFilesystemPath {
                                    Text(item.path)
                                        .font(.caption2.monospaced())
                                        .foregroundStyle(.secondary)
                                        .lineLimit(1)
                                        .truncationMode(.middle)
                                }
                            }
                            Spacer()
                            Text(item.sizeHuman)
                                .font(.callout.monospacedDigit())
                        }
                        .padding(.vertical, 2)
                        Divider()
                    }
                }
            }
            .frame(minHeight: 160, maxHeight: 320)

            HStack {
                Spacer()
                Button("Cancel", role: .cancel) {
                    dismiss()
                }
                .keyboardShortcut(.cancelAction)

                Button(kind.buttonLabel, role: kind == .clean ? .destructive : nil) {
                    dismiss()
                    onConfirm()
                }
                .keyboardShortcut(.defaultAction)
                .buttonStyle(.borderedProminent)
                .tint(kind == .clean ? .red : .accentColor)
            }
        }
        .padding(20)
        .frame(width: 560)
    }

    private func warningBanner(text: String, color: Color) -> some View {
        HStack(spacing: 8) {
            Image(systemName: "exclamationmark.triangle.fill")
            Text(text)
                .font(.callout)
        }
        .foregroundStyle(color)
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(color.opacity(0.12), in: RoundedRectangle(cornerRadius: 8))
    }
}

struct ResultLogSheet: View {
    let kind: ActionKind
    let result: ActionResult
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Image(systemName: result.hasErrors ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
                    .font(.title2)
                    .foregroundStyle(result.hasErrors ? .orange : .green)
                Text(result.hasErrors ? "\(kind.resultTitle) (with issues)" : kind.resultTitle)
                    .font(.title2.weight(.semibold))
                Spacer()
                Text("\(kind.spaceLabel): \(ByteFormat.string(result.freedBytes))")
                    .font(.subheadline.monospacedDigit().weight(.semibold))
                    .foregroundStyle(.green)
            }

            ScrollView {
                VStack(alignment: .leading, spacing: 6) {
                    if result.logs.isEmpty {
                        Text("No actions logged.")
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(Array(result.logs.enumerated()), id: \.offset) { _, line in
                            Text("• \(line)")
                                .font(.caption.monospaced())
                                .foregroundStyle(logColor(for: line))
                                .textSelection(.enabled)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                }
                .padding(10)
            }
            .background(.quaternary.opacity(0.3), in: RoundedRectangle(cornerRadius: 8))
            .frame(minHeight: 160, maxHeight: 320)

            HStack {
                Button("Copy Logs") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(result.logs.joined(separator: "\n"), forType: .string)
                }
                Spacer()
                Button("Close") {
                    dismiss()
                }
                .keyboardShortcut(.defaultAction)
                .buttonStyle(.borderedProminent)
            }
        }
        .padding(20)
        .frame(width: 580)
    }

    private func logColor(for line: String) -> Color {
        if line.lowercased().hasPrefix("partial error") { return .orange }
        if isErrorLog(line) { return .red }
        return .primary
    }
}
