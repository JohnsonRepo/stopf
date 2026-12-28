// =====================================================
// config.h
// Konstanten, die NICHT zur Laufzeit veränderbar sind.
// Alle live-tunbaren Werte stehen in params.h (EEPROM).
// =====================================================
#pragma once

// --- Build-Portabilität (PlatformIO vs. Arduino IDE) ---
#ifndef SERIAL_BAUD
#define SERIAL_BAUD 115200
#endif
#ifndef FIRMWARE_VERSION
#define FIRMWARE_VERSION "0.4.3"   // v0.4.3: Hülsentest (nur Trommel + Hülsenvorschub)
                                   // v0.4.2: Pause zwischen Presse vor und zurück (Stromspitze am L298N),
                                   //         Drehrichtung der Trommel umgekehrt
                                   // v0.4.1: Knock-Magnete nacheinander statt gleichzeitig (Spannungseinbruch)
                                   // v0.4.0: Auswurf-Schritte 9/10 (Kippe vom Stutzen zurück in
                                   //         die Trommel drücken) + Safety-Timeout Presse-Rückfahrt
                                   // v0.3.3: Stepper im Leerlauf stromlos (Halteström/Wärme sparen)
                                   // v0.3.2: press_fwd_timeout_ms bis 15000 ms
                                   // v0.3.1: Solenoid Dauer-ON deaktiviert (Magnet-Schutz)
                                   // v0.3:   EEPROM-Params, kooperative State-Machine, Background-Hopper
#endif

// --- Sicherheit / Limits ---
// Watchdog greift nur im Mode IDLE; bei laufender Sequenz "füttert" sich der
// Nano selbst. Sonst würde stuff/home nach 5 s gekillt.
constexpr unsigned long WATCHDOG_TIMEOUT_MS = 5000;

// Solenoid-Hardlimit: Heschen HS-0530B ist NICHT für Dauer-ON ausgelegt.
constexpr unsigned long SOLENOID_PULSE_MAX_MS = 1000;

// Mindestpause zwischen Magnet 1 und 2 beim Knock, damit der Strom des einen
// abgeklungen ist, bevor der andere anzieht (gilt auch bei kleinem knock_off_ms).
constexpr unsigned long KNOCK_MIN_PAUSE_MS = 20;

// Manueller Hopper-Test (run-Befehl) — Background-Cycle ist davon unabhängig.
constexpr unsigned long HOPPER_RUN_MAX_MS = 4000;

// Sicherheits-Reserve für die zeitgesteuerte Presse-Rückfahrt: läuft der Motor
// länger als press_rev_ms + diese Reserve, wird hart gestoppt und ein Fehler
// gesetzt (statt endlos gegen den Anschlag zu drücken).
constexpr unsigned long PRESS_REV_SAFETY_MARGIN_MS = 2000;

// Pause zwischen Presse vor (Schritt 5) und zurück (Schritt 6): der Motor läuft
// erst aus. Direktes Umpolen im Lauf belastet den L298N mit einer Stromspitze.
// Zählt nicht zu press_rev_ms.
constexpr unsigned long PRESS_REVERSE_PAUSE_MS = 300;

// --- Schrittmotor (Hardware-Limits, nicht Aufgabe) ---
constexpr int   STEPPER_STEPS_PER_REV = 200;
constexpr float STEPPER_MAX_SPEED     = 800.0f;
constexpr float STEPPER_ACCEL         = 1500.0f;
constexpr float STEPPER_HOME_SPEED    = 300.0f;   // langsamer beim Referenzieren
// Drehrichtung der Trommel umkehren (Automatik, Referenzfahrt, Handbetrieb).
// Nicht zusätzlich eine Motorspule umpolen, sonst hebt sich beides auf.
constexpr bool  STEPPER_DIR_INVERTED  = true;

// --- Hülsentest ---
constexpr uint8_t  TEST_POSITIONS_MAX   = 50;
constexpr uint8_t  TEST_REF_REPEATS     = 5;    // Referenz so oft neu suchen
constexpr uint16_t TEST_SEEK_MAX_STEPS  = 800;  // wie bei der Referenzfahrt
// So viele Schritte muss die Lichtschranke frei sein, bevor eine neue Marke
// zählt (Flattern an der Kante).
constexpr uint8_t  TEST_DEBOUNCE_STEPS  = 3;

// --- Sensor-Logik ---
// NPN-Initiatoren ziehen bei Detektion nach LOW.
constexpr bool INIT_TRIGGERED_LEVEL = LOW;
// Gabellichtschranke an der Trommel: Flagge blockt Licht → DO HIGH.
constexpr bool MAGAZIN_TRIGGERED_LEVEL = HIGH;

// --- Servo ---
// Bewegungs-"Reisezeit": Servo bekommt write(), wir warten kooperativ,
// bis er angekommen ist. Hardware-Eigenschaft, kein Tuning-Parameter.
constexpr unsigned long SERVO_MOVE_DELAY_MS = 500;
