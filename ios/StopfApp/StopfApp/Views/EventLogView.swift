//
//  EventLogView.swift
//  Zeigt das Ereignis-Protokoll des Backends (Zustandswechsel, Fehler,
//  Nano-Abbrüche, Abstürze, System-Aktionen) und die auf dem iPhone gemerkten
//  Verbindungsabrisse — zum Nachvollziehen sporadischer Fehler.
//

import SwiftUI

struct EventLogView: View {
    @Environment(AppState.self) private var app

    @State private var events: [EventItem] = []
    @State private var loading = false
    @State private var loadError: String?

    private var drops: [RunDrop] { app.statusStream.runDrops }

    var body: some View {
        List {
            if let loadError {
                Label(loadError, systemImage: "exclamationmark.triangle.fill")
                    .foregroundStyle(.red).font(.callout)
            }
            if events.isEmpty && drops.isEmpty && !loading && loadError == nil {
                ContentUnavailableView("Keine Ereignisse",
                                       systemImage: "checkmark.seal",
                                       description: Text("Es ist nichts protokolliert."))
            }
            if !drops.isEmpty {
                Section {
                    ForEach(drops) { d in
                        row(level: "warn", message: d.message, date: d.date)
                    }
                } header: {
                    Text("Vom iPhone gemerkt")
                } footer: {
                    Text("Kann auch ein WLAN-Abbruch sein. Bei einem Absturz steht dazu ein Eintrag vom Pi.")
                }
            }
            if !events.isEmpty {
                Section("Vom Pi") {
                    ForEach(events) { e in
                        row(level: e.level, message: e.message, date: e.date)
                    }
                }
            }
        }
        .navigationTitle("Fehlerprotokoll")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    Task { await load() }
                } label: {
                    Image(systemName: "arrow.clockwise")
                }
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button(role: .destructive) {
                    Task {
                        app.statusStream.clearRunDrops()
                        try? await app.api.clearEvents()
                        await load()
                    }
                } label: {
                    Image(systemName: "trash")
                }
                .disabled(events.isEmpty && drops.isEmpty)
            }
        }
        .task { await load() }
        .refreshable { await load() }
        .overlay {
            if loading && events.isEmpty && drops.isEmpty {
                ProgressView()
            }
        }
    }

    private func row(level: String, message: String, date: Date) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: icon(level))
                .foregroundStyle(color(level))
                .font(.body)
                .frame(width: 20)
            VStack(alignment: .leading, spacing: 2) {
                Text(message)
                    .font(.callout)
                Text(date, format: .dateTime.day().month().hour().minute().second())
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .monospacedDigit()
            }
        }
        .padding(.vertical, 2)
    }

    private func load() async {
        loading = true
        loadError = nil
        do {
            events = try await app.api.events()
        } catch {
            loadError = error.localizedDescription
        }
        loading = false
    }

    private func icon(_ level: String) -> String {
        switch level {
        case "error": return "xmark.octagon.fill"
        case "warn":  return "exclamationmark.triangle.fill"
        default:       return "info.circle"
        }
    }

    private func color(_ level: String) -> Color {
        switch level {
        case "error": return .red
        case "warn":  return .orange
        default:       return .secondary
        }
    }
}

#Preview {
    NavigationStack { EventLogView() }
        .environment(AppState())
}
