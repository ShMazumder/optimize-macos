import SwiftUI

@main
struct MacOptApp: App {
    @State private var store = AppStore()

    var body: some Scene {
        WindowGroup("mac-opt") {
            ContentView(store: store)
                .frame(minWidth: 820, minHeight: 520)
        }
        .defaultSize(width: 1040, height: 680)
        .commands {
            CommandMenu("Actions") {
                Button("Rescan") {
                    Task { await store.scan() }
                }
                .keyboardShortcut("r", modifiers: .command)
                .disabled(store.isBusy)

                Divider()

                Button("Select Safe Items") {
                    store.selectSafe()
                }
                .keyboardShortcut("a", modifiers: [.command, .shift])
                .disabled(store.isBusy)

                Button("Deselect All") {
                    store.deselectAll()
                }
                .disabled(store.isBusy)

                Divider()

                Button("Dry Run Preview") {
                    store.requestDryRun()
                }
                .keyboardShortcut("d", modifiers: .command)
                .disabled(store.isBusy || store.selectedItems.isEmpty)

                Button("Gzip Compress Selected") {
                    store.requestCompress()
                }
                .keyboardShortcut("g", modifiers: [.command, .shift])
                .disabled(store.isBusy || store.selectedCompressibleItems.isEmpty)

                Button("Clean Selected…") {
                    store.requestClean()
                }
                .keyboardShortcut(.delete, modifiers: .command)
                .disabled(store.isBusy || store.selectedItems.isEmpty)
            }
        }
    }
}
