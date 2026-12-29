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
    /// Erlaubt sind ±0,4 mm am Trommelrand (1/400 Umdrehung, eine Marke je Umdrehung):
    /// 4 Schritte im 1/8-Schritt, im Vollschritt mindestens der eine Schritt Ablesegenauigkeit.
    var tolerance: Int { max(1, spacing / 400) }

    var isFinished: Bool { running == 0 && positions > 0 && done == positions && refs == Self.refRepeats }
    var worst: Int { max(-devMin, devMax) }

    /// Eine Umdrehung hat immer ein Vielfaches von 200 Schritten (200 im Vollschritt, 1600 im
    /// 1/8-Schritt). Sonst verliert der Motor in jeder Umdrehung gleich viele Schritte, und
    /// die Marken lägen trotzdem im selben Raster.
    var expectedSpacing: Int { max(200, (spacing + 100) / 200 * 200) }
    var spacingOff: Bool { abs(spacing - expectedSpacing) > tolerance }

    enum Verdict { case good, bad, incomplete }

    var verdict: Verdict {
        guard isFinished else { return .incomplete }
        return missed == 0 && worst <= tolerance && !spacingOff ? .good : .bad
    }

    var summary: String {
        switch verdict {
        case .incomplete:
            return "Test nicht zu Ende gelaufen (\(done) von \(positions) Positionen)."
        case .good:
            return "Referenz stimmt: alle \(marks) Marken im Raster."
        case .bad where missed > 0:
            return "Die Lichtschranke hat \(missed)-mal nicht ausgelöst."
        case .bad where worst <= tolerance:
            return "\(spacing) statt \(expectedSpacing) Schritte je Umdrehung: Der Motor verliert Schritte."
        case .bad:
            return "Referenz schwankt um bis zu \(worst) Schritte."
        }
    }
}
