//
//  RunDrop.swift
//  Verbindungsabriss mitten im Lauf, auf dem iPhone gemerkt.
//
//  Zweite Spur neben dem Protokoll des Pi: hilft auch dann, wenn der Pi nach
//  einem Absturz nicht mehr startet oder die SD-Karte beschädigt ist.
//

import Foundation

struct RunDrop: Codable, Identifiable, Equatable {
    /// Zeitpunkt des letzten Status im Lauf (nicht der des bemerkten Abrisses).
    let date: Date
    let state: MachineState
    let step: Int

    var id: Date { date }

    var message: String {
        "Verbindung mitten im Lauf abgerissen: \(state.displayName), zuletzt Schritt \(step) – \(StuffStep.name(step))"
    }

    // MARK: - Speicher (UserDefaults)

    private static let key = "stopf.runDrops"
    static let maxCount = 20

    static func load() -> [RunDrop] {
        guard let data = UserDefaults.standard.data(forKey: key) else { return [] }
        return (try? JSONDecoder().decode([RunDrop].self, from: data)) ?? []
    }

    static func save(_ drops: [RunDrop]) {
        UserDefaults.standard.set(try? JSONEncoder().encode(drops), forKey: key)
    }
}
