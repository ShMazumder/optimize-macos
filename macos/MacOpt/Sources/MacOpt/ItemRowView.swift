import AppKit
import SwiftUI

struct ItemRowView: View {
    let item: CleanableItem
    let isSelected: Bool
    let onToggle: () -> Void

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Button(action: onToggle) {
                Image(systemName: isSelected ? "checkmark.square.fill" : "square")
                    .font(.title3)
                    .foregroundStyle(isSelected ? Color.accentColor : Color.secondary)
            }
            .buttonStyle(.plain)
            .accessibilityLabel(isSelected ? "Deselect \(item.title)" : "Select \(item.title)")

            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 8) {
                    Text(item.title)
                        .font(.body.weight(.medium))
                        .lineLimit(1)

                    riskPill

                    if item.isCompressible {
                        Text("GZIP")
                            .font(.caption2.weight(.semibold))
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(Color.blue.opacity(0.15), in: Capsule())
                            .foregroundStyle(.blue)
                    }
                }

                Text(item.description)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)

                if item.hasFilesystemPath {
                    Text(item.path)
                        .font(.caption2.monospaced())
                        .foregroundStyle(.tertiary)
                        .lineLimit(1)
                        .truncationMode(.middle)
                }
            }

            Spacer(minLength: 12)

            Text(item.sizeHuman)
                .font(.callout.monospacedDigit().weight(.semibold))
                .foregroundStyle(item.sizeBytes > 0 ? .primary : .secondary)
                .frame(minWidth: 74, alignment: .trailing)
        }
        .padding(.vertical, 6)
        .contentShape(Rectangle())
        .onTapGesture(perform: onToggle)
        .contextMenu {
            if item.hasFilesystemPath {
                Button("Reveal in Finder") {
                    let expanded = NSString(string: item.path).expandingTildeInPath
                    NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: expanded)])
                }
                Button("Copy Path") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(item.path, forType: .string)
                }
            }
        }
    }

    private var riskPill: some View {
        HStack(spacing: 3) {
            Image(systemName: item.risk.icon)
                .font(.caption2)
            Text(item.risk.rawValue)
                .font(.caption2.weight(.semibold))
        }
        .padding(.horizontal, 6)
        .padding(.vertical, 2)
        .background(item.risk.color.opacity(0.15), in: Capsule())
        .foregroundStyle(item.risk.color)
    }
}
