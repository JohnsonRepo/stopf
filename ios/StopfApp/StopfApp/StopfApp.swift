//
//  StopfApp.swift
//  App-Entry. Erzeugt den AppState und injiziert ihn in die View-Hierarchie.
//

import SwiftUI

@main
struct StopfApp: App {
    @State private var appState = AppState()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(appState)
                .onAppear {
                    appState.connect()
                    appState.discovery.start()
                }
                .onChange(of: scenePhase) { _, phase in
                    appState.statusStream.setForeground(phase != .background)
                }
        }
    }
}
