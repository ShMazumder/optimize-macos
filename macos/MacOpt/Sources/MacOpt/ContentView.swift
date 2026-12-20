import SwiftUI

struct ContentView: View {
    @Bindable var store: AppStore

    var body: some View {
        NavigationSplitView {
            sidebar
                .navigationSplitViewColumnWidth(min: 200, ideal: 230, max: 280)
        } detail: {
            detail
        }
        .searchable(text: $store.searchText, prompt: "Filter by name, description, or path")
        .toolbar {
            ToolbarItemGroup(placement: .primaryAction) {
                Button {
                    Task { await store.scan() }
                } label: {
                    Label("Rescan", systemImage: "arrow.clockwise")
                }
                .disabled(store.isBusy)
                .help("Rescan all storage targets (⌘R)")
            }
        }
        .sheet(item: $store.activeSheet) { sheet in
            switch sheet {
            case .confirm(let kind, let items):
                ConfirmActionSheet(kind: kind, items: items) {
                    Task { await store.performAction(kind: kind, items: items) }
                }
            case .result(let kind, let result):
                ResultLogSheet(kind: kind, result: result)
            }
        }
        .task {
            if store.report == nil {
                await store.scan()
            }
        }
    }

    private var sidebar: some View {
        List(SidebarSection.allCases, selection: $store.activeSection) { section in
            HStack {
                Label(section.rawValue, systemImage: section.symbol)
                Spacer()
                if store.report != nil {
                    Text(ByteFormat.string(store.bytes(for: section)))
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
            }
            .tag(section)
        }
        .listStyle(.sidebar)
        .safeAreaInset(edge: .bottom) {
            VStack(alignment: .leading, spacing: 4) {
                Divider()
                HStack {
                    if store.isBusy {
                        ProgressView()
                            .controlSize(.small)
                    }
                    Text(store.statusMessage)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
            }
        }
    }

    private var detail: some View {
        VStack(spacing: 0) {
            if let disk = store.report?.disk {
                DiskGaugeView(disk: disk)
                    .padding([.horizontal, .top], 16)
                    .padding(.bottom, 8)
            }

            if store.needsFullDiskAccess && !store.dismissedFDABanner {
                HStack(spacing: 10) {
                    Image(systemName: "lock.shield.fill")
                    Text("Grant Full Disk Access so mac-opt can accurately inspect Trash and protected caches.")
                        .font(.callout)
                    Spacer()
                    Button("Open Settings") {
                        store.openFullDiskAccessSettings()
                    }
                    .buttonStyle(.borderedProminent)
                    .controlSize(.small)
                    Button("Dismiss") {
                        store.dismissedFDABanner = true
                    }
                    .controlSize(.small)
                }
                .foregroundStyle(.orange)
                .padding(10)
                .background(Color.orange.opacity(0.12), in: RoundedRectangle(cornerRadius: 8))
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
            }

            if let error = store.errorMessage {
                HStack(spacing: 8) {
                    Image(systemName: "exclamationmark.octagon.fill")
                    Text(error)
                        .font(.callout)
                    Spacer()
                    Button("Retry") {
                        Task { await store.scan() }
                    }
                }
                .foregroundStyle(.red)
                .padding(10)
                .background(Color.red.opacity(0.1), in: RoundedRectangle(cornerRadius: 8))
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
            }

            itemList

            Divider()
            actionBar
        }
        .navigationTitle(store.activeSection.rawValue)
    }

    @ViewBuilder
    private var itemList: some View {
        if store.isBusy && store.report == nil {
            ContentUnavailableView {
                ProgressView()
                    .controlSize(.large)
                Text("Scanning macOS Storage…")
            } description: {
                Text("Checking caches, Xcode simulators, Docker, Chrome profiles, node_modules, and large files.")
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if store.filteredItems.isEmpty {
            ContentUnavailableView(
                "No Items Found",
                systemImage: "sparkles",
                description: Text(store.searchText.isEmpty ? "Nothing reclaimable in this category." : "No items match your filter.")
            )
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            List(store.filteredItems) { item in
                ItemRowView(
                    item: item,
                    isSelected: store.selectedIDs.contains(item.id),
                    onToggle: { store.toggleSelection(item.id) }
                )
            }
            .listStyle(.inset(alternatesRowBackgrounds: true))
        }
    }

    private var actionBar: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text("\(store.selectedItems.count) selected")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Text(ByteFormat.string(store.selectedBytes))
                    .font(.callout.monospacedDigit().weight(.semibold))
                    .foregroundStyle(store.selectedBytes > 0 ? .green : .secondary)
            }

            Button("Select Safe") {
                store.selectSafe()
            }
            .disabled(store.isBusy || store.allItems.isEmpty)

            Button("Clear") {
                store.deselectAll()
            }
            .disabled(store.isBusy || store.selectedIDs.isEmpty)

            Spacer()

            if !store.selectedCompressibleItems.isEmpty {
                Button {
                    store.requestCompress()
                } label: {
                    Label("Gzip (\(store.selectedCompressibleItems.count))", systemImage: "doc.zipper")
                }
                .disabled(store.isBusy)
            }

            Button {
                store.requestDryRun()
            } label: {
                Label("Dry Run", systemImage: "eye")
            }
            .disabled(store.isBusy || store.selectedItems.isEmpty)

            Button {
                store.requestClean()
            } label: {
                Label("Clean Selected", systemImage: "trash")
            }
            .buttonStyle(.borderedProminent)
            .tint(.red)
            .disabled(store.isBusy || store.selectedItems.isEmpty)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
        .background(.bar)
    }
}
