//
//  TubeTestSection.swift
//  Hülsentest: dreht nur die Trommel und lässt den Hülsenvorschub laufen.
//  Presse, Pusher, Servo und Magnete bleiben aus.
//

import SwiftUI

struct TubeTestSection: View {
    @Environment(AppState.self) private var app

    @State private var positions = 10
    @State private var feedMs: Double = 1500
    @State private var result: TubeTestResult?
    @State private var watching = false
    @State private var errorText: String?

    /// Auch direkt nach einem Fehler, z. B. wenn der Sensor nachgestellt wurde.
    private var canStart: Bool { app.isLive && !app.status.state.isBusy }

    var body: some View {
        GroupBox {
            VStack(alignment: .leading, spacing: 12) {
                Text("Nur Trommel und Hülsenvorschub laufen. Schau zu, ob an jeder Position eine Hülse sauber in den Schacht fällt. Die Referenz prüft der Test selbst.")
                    .font(.caption).foregroundStyle(.secondary)

                Stepper(value: $positions, in: 1...50) {
                    HStack {
                        Text("Positionen")
                        Spacer()
                        Text("\(positions)").monospacedDigit().foregroundStyle(.secondary)
                    }
                }
                .disabled(watching)
                HStack {
                    Text("Vorschub")
                    Slider(value: $feedMs, in: 0...4000, step: 100)
                    Text("\(Int(feedMs)) ms")
                        .monospacedDigit().font(.caption).foregroundStyle(.secondary)
                        .frame(width: 64, alignment: .trailing)
                }
                .disabled(watching)

                if watching {
                    ActionButton(title: "Stop", systemImage: "stop", tint: .gray, disabled: !app.isLive) {
                        app.fire { try await $0.stop() }
                    }
                } else {
                    ActionButton(title: "Hülsentest starten", systemImage: "testtube.2",
                                 tint: .brown, disabled: !canStart) {
                        Task { await run() }
                    }
                }

                if let errorText {
                    Label(errorText, systemImage: "exclamationmark.triangle.fill")
                        .font(.callout).foregroundStyle(.red)
                }
                if let result { resultView(result) }
            }
        } label: {
            Label("Hülsentest", systemImage: "testtube.2")
        }
    }

    @ViewBuilder
    private func resultView(_ r: TubeTestResult) -> some View {
        Divider()
        if watching {
            HStack(spacing: 10) {
                ProgressView()
                Text(app.status.step > 200 ? StuffStep.name(app.status.step) : "Test läuft")
                    .font(.callout)
            }
        } else {
            Label(r.summary, systemImage: r.verdict == .good ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                .font(.callout.weight(.semibold))
                .foregroundStyle(r.verdict == .good ? .green : .orange)
        }
        value("Positionen", "\(r.done) von \(r.positions)")
        value("Referenz wiederholt", "\(r.refs) von \(TubeTestResult.refRepeats)")
        if r.spacing > 0 {
            value("Marke zu Marke", "\(r.spacing) Schritte")
            value("Breite der Marke", "\(r.width) Schritte")
            value("Abweichung", "\(r.devMin) bis \(r.devMax) Schritte")
            value("Marken verpasst", "\(r.missed)")
        }
    }

    private func value(_ name: String, _ text: String) -> some View {
        HStack {
            Text(name)
            Spacer()
            Text(text).monospacedDigit().foregroundStyle(.secondary)
        }
        .font(.callout)
    }

    /// Startet den Test und liest die Messwerte mit, bis er fertig ist.
    private func run() async {
        errorText = nil
        result = nil
        watching = true
        defer { watching = false }
        let api = app.api
        do {
            _ = try await api.tubeTest()   // alte Firmware? Dann gar nicht erst starten.
            let start = try await api.startTubeTest(positions: positions, feedMs: Int(feedMs))
            guard start.ok else { errorText = start.reply; return }
            repeat {
                // Selten abfragen: jede Antwort hält den Nano kurz vom Schrittmotor ab.
                try await Task.sleep(for: .seconds(1))
                result = try await api.tubeTest()
            } while result?.running == 1
            if app.status.error == "test_no_mark" {
                errorText = "Die Lichtschranke hat keine Marke gefunden. Sensor (A5) und Marke an der Trommel prüfen."
            }
        } catch APIError.http(let code) where code == 404 || code == 409 {
            errorText = "Der Hülsentest braucht das neue Backend und Nano-Firmware 0.4.3."
        } catch is CancellationError {
            return
        } catch {
            errorText = error.localizedDescription
        }
    }
}
