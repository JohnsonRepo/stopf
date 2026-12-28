//
//  StatusStream.swift
//  WebSocket-Client für /ws/status mit Auto-Reconnect.
//
//  Pusht ~5 Hz MachineStatus. Bei Verbindungsabbruch wird mit Backoff
//  neu verbunden. Läuft solange start(url:) aktiv ist; stop() beendet sauber.
//

import Foundation
import Observation

@Observable
@MainActor
final class StatusStream {
    /// Letzter empfangener Status. Solange nichts kam: disconnected.
    private(set) var status: MachineStatus = .disconnected
    /// True sobald mindestens ein Frame über die aktuelle Verbindung kam.
    private(set) var live: Bool = false
    /// Abrisse mitten im Lauf, neueste zuerst (übersteht App-Neustarts).
    private(set) var runDrops: [RunDrop] = RunDrop.load()

    private var task: URLSessionWebSocketTask?
    private var session: URLSession?
    private var currentURL: URL?
    private var reconnectAttempt = 0
    private var running = false
    private var receiveLoop: Task<Void, Never>?
    private var watchdog: Task<Void, Never>?
    private var lastFrameAt = Date.now

    /// Der Pi sendet ~5×/s, beim Neuverbinden des Nano auch mal ~5 s lang nichts.
    /// Bleibt es länger still, ist er weg: bei Stromausfall meldet er sich nicht ab,
    /// und URLSession bemerkt das von selbst erst sehr spät.
    private static let silenceLimit: TimeInterval = 8

    /// Letzter Status eines laufenden Ablaufs; nil im Leerlauf.
    private var lastRun: RunDrop?
    /// Gerade gemerkter Abriss, bis der nächste Status zeigt, ob der Lauf weiterging.
    private var openDrop: RunDrop?
    private var foreground = true
    /// Nur Abrisse zählen, die nicht vom Sperren/Wechseln der App kommen.
    private var trackable = false

    /// Startet (oder wechselt) den Stream auf die gegebene Basis-URL (http://host:port).
    func start(baseURL: URL) {
        let wsURL = Self.websocketURL(from: baseURL)
        // Gleiche URL + läuft schon → nichts tun.
        if running, currentURL == wsURL { return }
        stop()
        currentURL = wsURL
        running = true
        reconnectAttempt = 0
        connect()
    }

    func stop() {
        running = false
        receiveLoop?.cancel()
        receiveLoop = nil
        watchdog?.cancel()
        watchdog = nil
        task?.cancel(with: .goingAway, reason: nil)
        task = nil
        session?.invalidateAndCancel()
        session = nil
        live = false
        lastRun = nil
        openDrop = nil
    }

    /// Im Hintergrund trennt iOS die Verbindung selbst — das ist kein Absturz.
    func setForeground(_ active: Bool) {
        foreground = active
        if !active { trackable = false }
    }

    func clearRunDrops() {
        runDrops = []
        openDrop = nil
        RunDrop.save(runDrops)
    }

    // MARK: - Internal

    private func connect() {
        guard running, let url = currentURL else { return }
        let cfg = URLSessionConfiguration.default
        cfg.timeoutIntervalForRequest = 10
        let session = URLSession(configuration: cfg)
        self.session = session
        let task = session.webSocketTask(with: url)
        self.task = task
        task.resume()
        live = false
        startReceiveLoop()
        startWatchdog()
    }

    private func startWatchdog() {
        watchdog?.cancel()
        watchdog = Task { @MainActor [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(1))
                guard let self, !Task.isCancelled else { return }
                if self.live, Date.now.timeIntervalSince(self.lastFrameAt) > Self.silenceLimit {
                    self.scheduleReconnect()
                    return
                }
            }
        }
    }

    private func startReceiveLoop() {
        receiveLoop?.cancel()
        receiveLoop = Task { @MainActor [weak self] in
            while true {
                guard let self, self.running, let task = self.task else { break }
                do {
                    let message = try await task.receive()
                    self.handle(message)
                } catch {
                    // Verbindung weg → Backoff + reconnect (außer sie ist schon ersetzt)
                    if self.task === task { self.scheduleReconnect() }
                    break
                }
            }
        }
    }

    private func handle(_ message: URLSessionWebSocketTask.Message) {
        switch message {
        case .string(let text):
            decodeAndPublish(Data(text.utf8))
        case .data(let data):
            decodeAndPublish(data)
        @unknown default:
            break
        }
    }

    private func decodeAndPublish(_ data: Data) {
        // Ping-Antwort {"_kind":"pong"} ignorieren.
        if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           obj["_kind"] as? String == "pong" {
            return
        }
        guard let s = try? JSONDecoder().decode(MachineStatus.self, from: data) else { return }
        status = s
        live = true
        reconnectAttempt = 0
        lastFrameAt = .now
        trackRun(s)
    }

    // MARK: - Abriss mitten im Lauf

    private func trackRun(_ s: MachineStatus) {
        trackable = foreground
        // Lauf geht nach dem Neuverbinden weiter → war nur ein WLAN-Aussetzer.
        if let drop = openDrop {
            openDrop = nil
            if s.state.isBusy {
                runDrops.removeAll { $0 == drop }
                RunDrop.save(runDrops)
            }
        }
        if s.state.isBusy {
            lastRun = RunDrop(date: .now, state: s.state, step: s.step)
        } else if s.connected, !(s.error ?? "").hasPrefix("bad_status:") {
            lastRun = nil   // regulär beendet; ein weggebrochener Nano zählt noch zum Lauf
        }
    }

    private func noteDrop() {
        guard live, trackable, let run = lastRun else { return }
        lastRun = nil
        openDrop = run
        runDrops = Array(([run] + runDrops).prefix(RunDrop.maxCount))
        RunDrop.save(runDrops)
    }

    private func scheduleReconnect() {
        guard running else { return }
        noteDrop()
        live = false
        task = nil
        session?.invalidateAndCancel()
        session = nil
        reconnectAttempt += 1
        // Backoff: 0.5s, 1s, 2s, … max 5s
        let delay = min(0.5 * pow(2.0, Double(reconnectAttempt - 1)), 5.0)
        Task { @MainActor [weak self] in
            try? await Task.sleep(for: .seconds(delay))
            guard let self, self.running else { return }
            self.connect()
        }
    }

    private static func websocketURL(from baseURL: URL) -> URL {
        var comps = URLComponents(url: baseURL, resolvingAgainstBaseURL: false)!
        comps.scheme = (comps.scheme == "https") ? "wss" : "ws"
        comps.path = "/ws/status"
        return comps.url!
    }
}
