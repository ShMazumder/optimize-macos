import SwiftUI

struct DiskGaugeView: View {
    let disk: DiskInfo

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label(disk.containerName, systemImage: "internaldrive.fill")
                    .font(.headline)
                Spacer()
                Text(disk.statusLabel)
                    .font(.caption.weight(.semibold))
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(disk.statusColor.opacity(0.16), in: Capsule())
                    .foregroundStyle(disk.statusColor)
            }

            ProgressView(value: min(max(disk.percentUsed, 0), 100), total: 100)
                .tint(disk.statusColor)
                .scaleEffect(x: 1, y: 1.5, anchor: .center)

            HStack {
                metric(label: "Free", value: ByteFormat.string(disk.freeBytes), color: .green)
                Spacer()
                metric(label: "Used", value: ByteFormat.string(disk.usedBytes), color: .primary)
                Spacer()
                metric(label: "Total", value: ByteFormat.string(disk.totalBytes), color: .secondary)
                Spacer()
                Text(String(format: "%.1f%%", disk.percentUsed))
                    .font(.subheadline.monospacedDigit().weight(.semibold))
                    .foregroundStyle(disk.statusColor)
            }
        }
        .padding(14)
        .background(.quaternary.opacity(0.35), in: RoundedRectangle(cornerRadius: 12))
    }

    private func metric(label: String, value: String, color: Color) -> some View {
        HStack(spacing: 4) {
            Text("\(label):")
                .font(.caption)
                .foregroundStyle(.secondary)
            Text(value)
                .font(.caption.monospacedDigit().weight(.semibold))
                .foregroundStyle(color)
        }
    }
}
