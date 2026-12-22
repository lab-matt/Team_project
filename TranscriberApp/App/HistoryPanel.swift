import SwiftUI
import TranscriberCore

struct HistoryPanel: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Recent results")
                .font(.headline)
                .padding([.horizontal, .top], 14)
                .padding(.bottom, 8)
            if model.history.isEmpty {
                Text("Transcripts you make appear here. They are stored only on this Mac.")
                    .font(.callout)
                    .foregroundStyle(palette.muted)
                    .padding(14)
                Spacer()
            } else {
                List(model.history) { record in
                    HistoryRow(record: record, isSelected: model.record?.id == record.id)
                        .contentShape(Rectangle())
                        .onTapGesture { model.open(record) }
                        .contextMenu {
                            Button("Open") { model.open(record) }
                            Button("Remove", role: .destructive) { model.delete(record) }
                        }
                }
                .listStyle(.sidebar)
            }
            Divider()
            VStack(alignment: .leading, spacing: 6) {
                Text("SRT folder").font(.caption.bold())
                Text(model.srtFolder.path)
                    .font(.caption)
                    .foregroundStyle(palette.muted)
                    .lineLimit(2)
                    .truncationMode(.middle)
                    .textSelection(.enabled)
                Button("Choose SRT Folder…") { model.chooseSRTFolder() }
                    .controlSize(.small)
            }
            .padding(14)
        }
        .background(palette.panel)
    }
}

private struct HistoryRow: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let record: ResultRecord
    let isSelected: Bool

    private var created: String {
        let parsed = ISO8601DateFormatter().date(from: record.createdAt)
            ?? (try? Date(record.createdAt, strategy: .iso8601))
        return parsed?.formatted(date: .abbreviated, time: .shortened) ?? record.createdAt
    }

    var body: some View {
        HStack(alignment: .top) {
            VStack(alignment: .leading, spacing: 3) {
                Text(record.sourceName).font(.body.weight(isSelected ? .semibold : .regular)).lineLimit(1)
                Text("\(record.sourceType) · \(created)").font(.caption).foregroundStyle(palette.muted)
            }
            Spacer(minLength: 4)
            Button {
                model.delete(record)
            } label: {
                Image(systemName: "trash")
            }
            .buttonStyle(.borderless)
            .help("Remove this result and its saved files")
            .accessibilityLabel("Remove \(record.sourceName)")
        }
        .padding(.vertical, 3)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }
}
