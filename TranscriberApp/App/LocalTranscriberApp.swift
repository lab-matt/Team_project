import SwiftUI

@main
struct LocalTranscriberApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup("Local Transcriber") {
            ContentView()
                .environment(model)
                .frame(minWidth: 760, minHeight: 560)
        }
        .defaultSize(width: 1180, height: 780)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("Import File…") { model.chooseFile() }
                    .keyboardShortcut("o")
                    .disabled(model.isBusy)
            }
            CommandGroup(after: .saveItem) {
                Button("Save Transcript and Speakers") { model.saveEdits() }
                    .keyboardShortcut("s")
                    .disabled(model.record == nil)
                Button("Export Text…") { model.export() }
                    .keyboardShortcut("e")
                    .disabled(model.record == nil)
            }
        }
    }
}
