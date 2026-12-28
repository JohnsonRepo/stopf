//
//  TubeTestResult.swift
//  Messwerte des Hülsentests (Nano-Firmware ab v0.4.3).
//
//  Die Lichtschranke zählt mit, bei welchem Motorschritt die Sensormarke der
//  Trommel vorbeikommt. Stimmt die Referenz, liegen die Marken immer im selben Raster.
//

import Foundation

struct TubeTestResult: Codable, Equatable {
    let running: Int
    let positions: Int
    let done: Int
    let refs: Int
    let marks: Int
    let missed: Int
    let spacing: Int
    let width: Int
    let devMin: Int
    let devMax: Int

    enum CodingKeys: String, CodingKey {
        case running, positions, done, refs, marks, missed, spacing, width
        case devMin = "dev_min"
        case devMax = "dev_max"
    }

    static let refRepeats = 5
    /// ±1 Schritt ist die Ablesegenauigkeit der Lichtschranke.
    static let tolerance = 1

    var isFinished: Bool { running == 0 && positions > 0 && done == positions && refs == Self.refRepeats }
    var worst: Int { max(-devMin, devMax) }

    enum Verdict { case good, bad, incomplete }

    var verdict: Verdict {
        guard isFinished else { return .incomplete }
        return missed == 0 && worst <= Self.tolerance ? .good : .bad
    }

    var summary: String {
        switch verdict {
        case .incomplete:
            return "Test nicht zu Ende gelaufen (\(done) von \(positions) Positionen)."
        case .good:
            return "Referenz stimmt: alle \(marks) Marken im Raster."
        case .bad where missed > 0:
            return "Die Lichtschranke hat \(missed)-mal nicht ausgelöst."
        case .bad:
            return "Referenz schwankt um bis zu \(worst) Schritte."
        }
    }
}
