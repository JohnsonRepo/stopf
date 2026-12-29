// =====================================================
// main.cpp
// Stopfmaschine - Arduino Nano Firmware v0.3.0
//
// Architektur:
//   - Live-tunbare Parameter im EEPROM (params.h/cpp)
//   - Kooperative State-Machine (home / stuff / step / idle / error)
//   - Background-Hopper-Cycle parallel zur Hauptsequenz
//   - Alle Sequenz-Befehle non-blocking — `stop` greift sofort
//
// Befehle (115200 Baud):
//   help                     - Liste
//   ping                     - "pong"
//   status                   - state + sensoren + aktoren als key=value
//   params                   - alle EEPROM-Parameter
//   get <key>                - einzelner Parameter
//   set <key> <value>        - Parameter setzen (validiert + persistiert)
//   home                     - Referenzfahrt (Trommel → Lichtschranke, Pusher → A2)
//   stuff                    - Vollsequenz, läuft endlos bis `stop`
//   step <n>                 - Einzelschritt (1..11 = Stuff-Steps)
//   stop                     - Notaus, alles aus, Mode → IDLE
//
//   --- Manual (nur erlaubt wenn state=idle) ---
//   stepper <steps>          - relative Stepper-Bewegung
//   press fwd|rev|stop       - DC-Motor Presse (PWM aus params.press_pwm)
//   pusher fwd|rev|stop      - DC-Motor Pusher (PWM aus params.pusher_pwm)
//   servo <0..180>           - Hülsen-Schieber-Servo
//   solenoid 1|2 off|pulse <ms>   (Dauer-ON deaktiviert — Magnet-Schutz)
//   hopper on|off|test <ms>  - on = Background-Cycle, test = einmaliger Run
//   test <pos> [ms]          - Hülsentest: nur Trommel + Hülsenvorschub (Schritt 201..205)
//   test                     - Messwerte des Hülsentests
//   knock [<cycles>]         - läuft als Step (kann via stop abgebrochen werden)
// =====================================================

#include <Arduino.h>
#include <AccelStepper.h>
#include <Servo.h>
#include "pins.h"
#include "config.h"
#include "params.h"

// --- Hardware ---
AccelStepper stepper(AccelStepper::DRIVER, PIN_STEPPER_STEP, PIN_STEPPER_DIR);
Servo        tubeServo;

// --- Watchdog ---
unsigned long lastCommandMs = 0;
bool          watchdogTripped = false;

// --- State-Machine ---
enum Mode : uint8_t {
    MODE_IDLE     = 0,
    MODE_HOMING   = 1,
    MODE_STUFFING = 2,
    MODE_STEP     = 3,
    MODE_ERROR    = 4,
    MODE_TEST     = 5
};

// Stuff steps 1..11, Home steps 101..104
constexpr uint8_t STEP_DRUM       = 1;
constexpr uint8_t STEP_SERVO_LOAD = 2;
constexpr uint8_t STEP_SERVO_HOME = 3;
constexpr uint8_t STEP_KNOCK      = 4;
constexpr uint8_t STEP_PRESS_FWD  = 5;
constexpr uint8_t STEP_PRESS_REV  = 6;
constexpr uint8_t STEP_PUSH_FWD   = 7;
constexpr uint8_t STEP_PUSH_REV   = 8;
constexpr uint8_t STEP_EJECT_FWD  = 9;   // Kippe vom Stutzen drücken (zeitgesteuert)
constexpr uint8_t STEP_EJECT_REV  = 10;  // wieder zurück bis A2
constexpr uint8_t STEP_DELAY      = 11;
constexpr uint8_t STUFF_STEP_MIN  = 1;
constexpr uint8_t STUFF_STEP_MAX  = 11;

constexpr uint8_t HOME_DRUM      = 101;
constexpr uint8_t HOME_PUSH_REV  = 102;
constexpr uint8_t HOME_SERVO     = 103;
constexpr uint8_t HOME_PRESS_REV = 104;
constexpr uint8_t HOME_DONE      = 105;

// Hülsentest: nur Trommel und Hülsenvorschub, kein anderer Antrieb.
constexpr uint8_t TEST_MEASURE   = 201;  // Abstand + Breite der Sensormarke messen
constexpr uint8_t TEST_ADVANCE   = 202;  // Trommel eine Position weiter (wie STEP_DRUM)
constexpr uint8_t TEST_FEED      = 203;  // Vorschub läuft, Hülse fällt nach
constexpr uint8_t TEST_OFFSET    = 204;  // Trommel verstellen ...
constexpr uint8_t TEST_REF       = 205;  // ... und Referenz neu suchen

Mode          currentMode    = MODE_IDLE;
uint8_t       currentStep    = 0;
unsigned long stepStartedMs  = 0;
char          errorMsg[24]   = "";

// STEP_PRESS_REV: true, solange die Pause vor dem Umpolen läuft (Motor aus)
bool          pressRevPausing = false;

// Knock-Sub-State (innerhalb STEP_KNOCK)
uint8_t       knockCounter      = 0;
// Die Magnete ziehen bewusst NACHEINANDER an: gleichzeitig brach die Versorgung
// ein und der Pi stürzte ab.
enum KnockPhase : uint8_t { KNOCK_SOL1, KNOCK_PAUSE1, KNOCK_SOL2, KNOCK_PAUSE2 };
KnockPhase    knockPhase        = KNOCK_SOL1;
unsigned long knockPhaseStartMs = 0;
uint8_t       knockTargetCycles = 0;  // für Manual-Knock mit eigener Cycle-Zahl

// Hopper-Background
bool          hopperEnabled      = false;
unsigned long hopperCycleStartMs = 0;
unsigned long hopperManualUntil  = 0;  // für `hopper test <ms>` (Manual)

// Hülsentest: Vorgabe + Messwerte (bleiben bis zum nächsten Test abrufbar)
struct TubeTest {
    uint8_t  positions;     // Vorgabe
    uint16_t feedMs;
    uint8_t  done;          // geschaffte Positionen
    uint8_t  refs;          // geschaffte Referenz-Wiederholungen
    uint16_t marks;         // Sensormarken gesehen
    uint16_t missed;        // Marken, die hätten kommen müssen
    uint16_t spacing;       // Schritte von Marke zu Marke
    uint16_t width;         // Schritte, die eine Marke die Lichtschranke sperrt
    int16_t  devMin;        // Abweichung vom Raster, in Schritten
    int16_t  devMax;
    long     firstMark;
    long     lastIndex;     // laufende Nummer der letzten Marke
};
TubeTest test = {};

// Suche nach der Sensormarke (Referenzfahrt + Hülsentest)
long     drumLastPos    = 0;
uint8_t  drumClearSteps = 0;      // Schritte, die der Sensor schon frei ist
bool     drumParking    = false;  // Kante gefunden, Trommel läuft bis zur Mulde aus

// =====================================================
// Hardware-Helpers
// =====================================================

static void allMotorsOff() {
    digitalWrite(PIN_STEPPER_EN, HIGH);
    digitalWrite(PIN_PRESS_IN1, LOW);
    digitalWrite(PIN_PRESS_IN2, LOW);
    digitalWrite(PIN_PUSHER_IN3, LOW);
    digitalWrite(PIN_PUSHER_IN4, LOW);
    analogWrite(PIN_PRESS_ENA, 0);
    analogWrite(PIN_PUSHER_ENB, 0);
    digitalWrite(PIN_SOLENOID_1, LOW);
    digitalWrite(PIN_SOLENOID_2, LOW);
    digitalWrite(PIN_HOPPER_MOTOR, LOW);
}

static void enableStepper() { digitalWrite(PIN_STEPPER_EN, LOW); }

static void pressDrive(const char* dir) {
    if (strcmp(dir, "fwd") == 0) {
        digitalWrite(PIN_PRESS_IN1, HIGH);
        digitalWrite(PIN_PRESS_IN2, LOW);
        analogWrite(PIN_PRESS_ENA, params.press_pwm);
    } else if (strcmp(dir, "rev") == 0) {
        digitalWrite(PIN_PRESS_IN1, LOW);
        digitalWrite(PIN_PRESS_IN2, HIGH);
        analogWrite(PIN_PRESS_ENA, params.press_pwm);
    } else {
        digitalWrite(PIN_PRESS_IN1, LOW);
        digitalWrite(PIN_PRESS_IN2, LOW);
        analogWrite(PIN_PRESS_ENA, 0);
    }
}

static void pusherDrive(const char* dir) {
    if (strcmp(dir, "fwd") == 0) {
        digitalWrite(PIN_PUSHER_IN3, HIGH);
        digitalWrite(PIN_PUSHER_IN4, LOW);
        analogWrite(PIN_PUSHER_ENB, params.pusher_pwm);
    } else if (strcmp(dir, "rev") == 0) {
        digitalWrite(PIN_PUSHER_IN3, LOW);
        digitalWrite(PIN_PUSHER_IN4, HIGH);
        analogWrite(PIN_PUSHER_ENB, params.pusher_pwm);
    } else {
        digitalWrite(PIN_PUSHER_IN3, LOW);
        digitalWrite(PIN_PUSHER_IN4, LOW);
        analogWrite(PIN_PUSHER_ENB, 0);
    }
}

// =====================================================
// Sensormarke der Trommel
// =====================================================

enum DrumMark : uint8_t { MARK_NONE, MARK_REACHED, MARK_LEFT };

// Tempo der Trommel: Höchstdrehzahl linear, Beschleunigung quadratisch. So ändert sich
// die Dauer jeder Fahrt im Verhältnis (50 % = doppelt so lang), der Bremsweg bleibt gleich.
// Von Mulde zu Mulde erreicht der Motor die Höchstdrehzahl gar nicht. Über 100 % wird nur
// kräftiger beschleunigt, STEPPER_MAX_SPEED bleibt die Obergrenze.
static void drumTempo(float speed, uint8_t pct) {
    float f = pct / 100.0f;
    stepper.setMaxSpeed(min(speed * f, STEPPER_MAX_SPEED));
    stepper.setAcceleration(STEPPER_ACCEL * f * f);
}

// Marke suchen: höchstens so schnell wie bei 100 %, damit die Referenz genau bleibt.
static uint8_t drumSeekPct() { return min(paramsDrum.drum_speed_pct, (uint8_t)100); }
static void    drumTempoSeek()   { drumTempo(STEPPER_HOME_SPEED, drumSeekPct()); }
static void    drumTempoNormal() { drumTempo(STEPPER_MAX_SPEED, paramsDrum.drum_speed_pct); }

// Bei kleinem Tempo dauert die Suche länger, das Zeitlimit wächst mit.
static unsigned long drumSeekTimeoutMs() {
    return params.home_drum_timeout_ms * 100UL / drumSeekPct();
}

static void drumSeek() {
    drumLastPos    = stepper.currentPosition();
    drumClearSteps = 0;
    drumParking    = false;
    drumTempoSeek();
}

// Eine Störspitze auf der Leitung zählt nicht: alle Abfragen müssen "gesperrt" melden.
static bool drumSensorBlocked() {
    for (uint8_t i = 0; i < 3; i++) {
        if (digitalRead(PIN_MAGAZIN_SENSOR) != MAGAZIN_TRIGGERED_LEVEL) return false;
        delayMicroseconds(20);
    }
    return true;
}

// Wertet nach jedem Schritt die Lichtschranke aus. MARK_REACHED kommt nur an der
// vorderen Kante, nachdem der Sensor DRUM_CLEAR_STEPS lang frei war. Steht die
// Trommel beim Start in der Marke, zählt also erst die nächste Umdrehung.
static DrumMark drumMark() {
    long pos = stepper.currentPosition();
    if (pos == drumLastPos) return MARK_NONE;
    drumLastPos = pos;

    if (!drumSensorBlocked()) {
        if (drumClearSteps >= DRUM_CLEAR_STEPS) return MARK_NONE;
        drumClearSteps++;
        return drumClearSteps == DRUM_CLEAR_STEPS ? MARK_LEFT : MARK_NONE;
    }
    bool fresh = drumClearSteps >= DRUM_CLEAR_STEPS;
    drumClearSteps = 0;
    return fresh ? MARK_REACHED : MARK_NONE;
}

// Direkt an der Kante aufrufen: läuft sanft aus und hält mit einer Mulde an der
// eingestellten Stelle. Nur vorwärts, sonst drückt es Hülsen gegen die Platte.
static void drumParkAtPocket() {
    drumParking = true;
    stepper.move(DRUM_PARK_STEPS + (long)paramsExtra.home_drum_offset);
}

static void drumHalt() {
    stepper.setCurrentPosition(stepper.currentPosition());   // sofort stehen, Zählung behalten
    drumTempoNormal();
}

// =====================================================
// State-Machine
// =====================================================

static void setError(const char* msg) {
    strncpy(errorMsg, msg, sizeof(errorMsg) - 1);
    errorMsg[sizeof(errorMsg) - 1] = '\0';
    currentMode = MODE_ERROR;
    allMotorsOff();
    hopperEnabled = false;
    Serial.print(F("err sequence:")); Serial.println(errorMsg);
}

static void clearError() { errorMsg[0] = '\0'; }

static void enterStep(uint8_t step);

static void advanceStep() {
    if (currentMode == MODE_STEP) {
        // Einzelschritt fertig → zurück zu IDLE
        currentMode = MODE_IDLE;
        currentStep = 0;
        return;
    }
    if (currentMode == MODE_STUFFING) {
        uint8_t next = currentStep + 1;
        if (next > STUFF_STEP_MAX) next = STUFF_STEP_MIN;
        enterStep(next);
        return;
    }
    if (currentMode == MODE_HOMING) {
        switch (currentStep) {
            case HOME_DRUM:      enterStep(HOME_PUSH_REV);  break;
            case HOME_PUSH_REV:  enterStep(HOME_SERVO);     break;
            case HOME_SERVO:     enterStep(HOME_PRESS_REV); break;
            case HOME_PRESS_REV:
                currentMode = MODE_IDLE;
                currentStep = 0;
                Serial.println(F("ok home_done"));
                break;
        }
    }
}

static void setKnockPhase(KnockPhase phase) {
    knockPhase        = phase;
    knockPhaseStartMs = millis();
    // Erst aus-, dann einschalten → nie beide Magnete zugleich an.
    if (phase != KNOCK_SOL1) digitalWrite(PIN_SOLENOID_1, LOW);
    if (phase != KNOCK_SOL2) digitalWrite(PIN_SOLENOID_2, LOW);
    if (phase == KNOCK_SOL1) digitalWrite(PIN_SOLENOID_1, HIGH);
    if (phase == KNOCK_SOL2) digitalWrite(PIN_SOLENOID_2, HIGH);
}

static void enterStep(uint8_t step) {
    currentStep   = step;
    stepStartedMs = millis();
    pressRevPausing = (step == STEP_PRESS_REV);

    switch (step) {
        // ----- Stuff steps -----
        case STEP_DRUM:
            enableStepper();
            drumTempoNormal();
            stepper.move(params.drum_steps_per_pos);
            break;

        case STEP_SERVO_LOAD:
            tubeServo.write(params.servo_load);
            break;

        case STEP_SERVO_HOME:
            tubeServo.write(params.servo_home);
            break;

        case STEP_KNOCK:
            knockCounter      = 0;
            knockTargetCycles = (knockTargetCycles > 0) ? knockTargetCycles : params.knock_cycles;
            setKnockPhase(KNOCK_SOL1);
            break;

        case STEP_PRESS_FWD:
            pressDrive("fwd");
            break;

        case STEP_PRESS_REV:
            // Erst auslaufen lassen — tickStep() startet die Rückfahrt nach der Pause.
            pressDrive("stop");
            break;

        case STEP_PUSH_FWD:
            pusherDrive("fwd");
            break;

        case STEP_PUSH_REV:
            pusherDrive("rev");
            break;

        case STEP_EJECT_FWD:
            // Pusher ist komplett hinten (aus der Kippe raus). Jetzt ein kurzer
            // Vorstoß gegen die gestopfte Zigarette: drückt sie vom Füllstutzen
            // ab und zurück in die Trommel.
            pusherDrive("fwd");
            break;

        case STEP_EJECT_REV:
            pusherDrive("rev");
            break;

        case STEP_DELAY:
            // nichts zu starten, nur warten
            break;

        // ----- Home steps -----
        case HOME_DRUM:
            enableStepper();
            drumSeek();
            // große Distanz in eine Richtung — wir stoppen über den Sensor
            stepper.move(DRUM_SEEK_MAX_STEPS);
            break;

        case HOME_PUSH_REV:
            pusherDrive("rev");
            break;

        case HOME_SERVO:
            tubeServo.write(params.servo_home);
            break;

        case HOME_PRESS_REV:
            pressDrive("rev");
            break;
    }
}

// Ein Schlag = Magnet 1, Pause, Magnet 2, Pause. knock_off_ms teilt sich auf
// beide Pausen auf.
static void tickKnock() {
    bool          magnetOn = (knockPhase == KNOCK_SOL1 || knockPhase == KNOCK_SOL2);
    unsigned long pauseMs  = params.knock_off_ms / 2;
    if (pauseMs < KNOCK_MIN_PAUSE_MS) pauseMs = KNOCK_MIN_PAUSE_MS;
    if (millis() - knockPhaseStartMs < (magnetOn ? params.knock_on_ms : pauseMs)) return;

    if (knockPhase != KNOCK_PAUSE2) {
        setKnockPhase((KnockPhase)(knockPhase + 1));
        return;
    }
    knockCounter++;
    if (knockCounter >= knockTargetCycles) {
        knockTargetCycles = 0;  // reset für nächstes Mal
        advanceStep();
        return;
    }
    setKnockPhase(KNOCK_SOL1);
}

static void tickStep() {
    unsigned long now = millis();

    switch (currentStep) {
        case STEP_DRUM:
            if (stepper.distanceToGo() == 0) advanceStep();
            break;

        case STEP_SERVO_LOAD:
        case STEP_SERVO_HOME:
        case HOME_SERVO:
            if (now - stepStartedMs >= SERVO_MOVE_DELAY_MS) advanceStep();
            break;

        case STEP_KNOCK:
            tickKnock();
            break;

        case STEP_PRESS_FWD:
            if (digitalRead(PIN_INIT_PRESS) == INIT_TRIGGERED_LEVEL) {
                pressDrive("stop");
                advanceStep();
            } else if (now - stepStartedMs > params.press_fwd_timeout_ms) {
                pressDrive("stop");
                setError("press_fwd_timeout");
            }
            break;

        case STEP_PRESS_REV:
        case HOME_PRESS_REV: {
            if (pressRevPausing) {
                if (now - stepStartedMs < PRESS_REVERSE_PAUSE_MS) break;
                pressRevPausing = false;
                stepStartedMs   = now;   // press_rev_ms zählt ab Motorstart
                pressDrive("rev");
                break;
            }
            unsigned long elapsed = now - stepStartedMs;
            // Sicherheits-Cap ZUERST: die zeitgesteuerte Rückfahrt darf nie länger
            // laufen als press_rev_ms + Reserve. Greift nur, wenn der normale Stopp
            // ausbleibt (verklemmter State / Fehlkonfig) → Motor aus + Fehler
            // (landet im Ereignis-Protokoll).
            if (elapsed > (unsigned long)params.press_rev_ms + PRESS_REV_SAFETY_MARGIN_MS) {
                pressDrive("stop");
                setError("press_rev_safety");
            } else if (elapsed >= params.press_rev_ms) {
                pressDrive("stop");
                advanceStep();
            }
            break;
        }

        case STEP_PUSH_FWD:
            if (digitalRead(PIN_INIT_PUSH_FRONT) == INIT_TRIGGERED_LEVEL) {
                pusherDrive("stop");
                advanceStep();
            } else if (now - stepStartedMs > params.pusher_fwd_timeout_ms) {
                pusherDrive("stop");
                setError("pusher_fwd_timeout");
            }
            break;

        case STEP_PUSH_REV:
        case STEP_EJECT_REV:
        case HOME_PUSH_REV:
            if (digitalRead(PIN_INIT_PUSH_REAR) == INIT_TRIGGERED_LEVEL) {
                pusherDrive("stop");
                advanceStep();
            } else if (now - stepStartedMs > params.pusher_rev_timeout_ms) {
                pusherDrive("stop");
                setError("pusher_rev_timeout");
            }
            break;

        case STEP_EJECT_FWD:
            // Der Vorstoß darf den Front-Sensor nie erreichen — sonst wäre der
            // Pusher wieder komplett im Stutzen (eject_fwd_ms zu lang eingestellt).
            if (digitalRead(PIN_INIT_PUSH_FRONT) == INIT_TRIGGERED_LEVEL) {
                pusherDrive("stop");
                setError("eject_overtravel");
            } else if (now - stepStartedMs >= params.eject_fwd_ms) {
                pusherDrive("stop");
                advanceStep();
            }
            break;

        case STEP_DELAY:
            if (now - stepStartedMs >= params.step_delay_ms) advanceStep();
            break;

        case HOME_DRUM:
            if (drumParking) {
                if (stepper.distanceToGo() != 0) break;
                stepper.setCurrentPosition(0);
                drumTempoNormal();
                advanceStep();
            } else if (drumMark() == MARK_REACHED) {
                drumParkAtPocket();
            } else if (now - stepStartedMs > drumSeekTimeoutMs() || stepper.distanceToGo() == 0) {
                drumHalt();
                setError("home_drum_timeout");
            }
            break;
    }
}

static void tickTest();

static void tickStateMachine() {
    if (currentMode == MODE_IDLE || currentMode == MODE_ERROR) return;
    if (currentMode == MODE_TEST) tickTest(); else tickStep();
    // Self-Heartbeat: solange wir arbeiten, frischen Watchdog auf.
    lastCommandMs = millis();
}

// =====================================================
// Hülsentest
// =====================================================

static void enterTest(uint8_t step) {
    currentStep   = step;
    stepStartedMs = millis();

    switch (step) {
        case TEST_MEASURE:
            drumSeek();
            stepper.move(DRUM_SEEK_MAX_STEPS * 2);   // zwei Marken weit
            break;
        case TEST_REF:
            drumTempoSeek();     // Marken zählen durchgehend weiter
            stepper.move(DRUM_SEEK_MAX_STEPS);
            break;
        case TEST_ADVANCE:
            drumTempoNormal();
            stepper.move(params.drum_steps_per_pos);
            break;
        case TEST_FEED:
            if (test.feedMs > 0) hopperManualUntil = millis() + test.feedMs;
            break;
        case TEST_OFFSET:
            // Jedes Mal aus einer anderen Stellung starten.
            drumTempoNormal();
            stepper.move(test.width + (long)test.spacing * (test.refs + 1) / (TEST_REF_REPEATS + 2));
            break;
    }
}

// Zählt und vermisst die Marken. true = neue Marke erreicht.
static bool testSeesMark() {
    DrumMark mark = drumMark();
    long     pos  = stepper.currentPosition();
    if (mark == MARK_LEFT && test.marks == 1) {
        test.width = (uint16_t)(pos - test.firstMark - DRUM_CLEAR_STEPS + 1);
    }
    if (mark != MARK_REACHED) return false;
    test.marks++;

    if (test.marks == 1) {
        test.firstMark = pos;
    } else if (test.marks == 2) {
        test.spacing   = (uint16_t)(pos - test.firstMark);
        test.lastIndex = 1;
    } else {
        long dist  = pos - test.firstMark;
        long index = (dist + test.spacing / 2) / test.spacing;
        int  dev   = (int)(dist - index * test.spacing);
        if (dev < test.devMin) test.devMin = dev;
        if (dev > test.devMax) test.devMax = dev;
        if (index > test.lastIndex + 1) test.missed += (uint16_t)(index - test.lastIndex - 1);
        test.lastIndex = index;
    }
    return true;
}

static void tickTest() {
    unsigned long now  = millis();
    bool          mark = testSeesMark();

    switch (currentStep) {
        case TEST_MEASURE:
        case TEST_REF:
            if (drumParking) {
                if (stepper.distanceToGo() != 0) break;
                drumParking = false;
                if (currentStep == TEST_MEASURE) { enterTest(TEST_ADVANCE); break; }
                drumTempoNormal();
                currentMode = MODE_IDLE;                // fertig
                currentStep = 0;
            } else if (mark && currentStep == TEST_MEASURE) {
                stepStartedMs = now;                    // erste Marke, weiter zur zweiten
                if (test.marks == 2) drumParkAtPocket();
            } else if (mark) {
                test.refs++;
                if (test.refs < TEST_REF_REPEATS) enterTest(TEST_OFFSET); else drumParkAtPocket();
            } else if (now - stepStartedMs > drumSeekTimeoutMs() || stepper.distanceToGo() == 0) {
                drumHalt();
                setError("test_no_mark");
            }
            break;

        case TEST_ADVANCE:
            if (stepper.distanceToGo() == 0) enterTest(TEST_FEED);
            break;

        case TEST_FEED:
            // Vorschubzeit + kurze Pause zum Hinschauen
            if (now - stepStartedMs < (unsigned long)test.feedMs + params.step_delay_ms) break;
            test.done++;
            enterTest(test.done < test.positions ? TEST_ADVANCE : TEST_OFFSET);
            break;

        case TEST_OFFSET:
            if (stepper.distanceToGo() == 0) enterTest(TEST_REF);
            break;
    }
}

static void printTest() {
    Serial.print(F("ok test running="));  Serial.print(currentMode == MODE_TEST ? 1 : 0);
    Serial.print(F(" positions="));       Serial.print(test.positions);
    Serial.print(F(" done="));            Serial.print(test.done);
    Serial.print(F(" refs="));            Serial.print(test.refs);
    Serial.print(F(" marks="));           Serial.print(test.marks);
    Serial.print(F(" missed="));          Serial.print(test.missed);
    Serial.print(F(" spacing="));         Serial.print(test.spacing);
    Serial.print(F(" width="));           Serial.print(test.width);
    Serial.print(F(" dev_min="));         Serial.print(test.devMin);
    Serial.print(F(" dev_max="));         Serial.println(test.devMax);
}

// =====================================================
// Background-Hopper-Cycle
// =====================================================

static void tickHopper() {
    unsigned long now = millis();

    // Manueller Einmal-Run hat Vorrang
    if (hopperManualUntil > 0) {
        if ((long)(now - hopperManualUntil) >= 0) {
            digitalWrite(PIN_HOPPER_MOTOR, LOW);
            hopperManualUntil = 0;
        } else {
            digitalWrite(PIN_HOPPER_MOTOR, HIGH);
        }
        return;
    }

    if (!hopperEnabled) {
        digitalWrite(PIN_HOPPER_MOTOR, LOW);
        return;
    }

    unsigned long period = (unsigned long)params.hopper_on_ms + (unsigned long)params.hopper_off_ms;
    if (period == 0) { digitalWrite(PIN_HOPPER_MOTOR, LOW); return; }
    unsigned long t = (now - hopperCycleStartMs) % period;
    bool shouldRun = (t >= params.hopper_off_ms);   // off-Phase zuerst, dann on
    digitalWrite(PIN_HOPPER_MOTOR, shouldRun ? HIGH : LOW);
}

// =====================================================
// Befehle starten
// =====================================================

static void startHome() {
    if (currentMode != MODE_IDLE && currentMode != MODE_ERROR) {
        Serial.println(F("err busy"));
        return;
    }
    clearError();
    currentMode = MODE_HOMING;
    hopperEnabled = false;
    enterStep(HOME_DRUM);
    Serial.println(F("ok homing"));
}

static void startStuff() {
    if (currentMode != MODE_IDLE && currentMode != MODE_ERROR) {
        Serial.println(F("err busy"));
        return;
    }
    clearError();
    currentMode = MODE_STUFFING;
    hopperEnabled = true;
    hopperCycleStartMs = millis();
    enterStep(STEP_DRUM);
    Serial.println(F("ok stuffing"));
}

static void startStep(uint8_t n) {
    if (currentMode != MODE_IDLE && currentMode != MODE_ERROR) {
        Serial.println(F("err busy"));
        return;
    }
    if (n < STUFF_STEP_MIN || n > STUFF_STEP_MAX) {
        Serial.print(F("err step_range:1..")); Serial.println(STUFF_STEP_MAX);
        return;
    }
    clearError();
    currentMode = MODE_STEP;
    enterStep(n);
    Serial.print(F("ok step=")); Serial.println(n);
}

static void startTest(uint8_t positions, uint16_t feedMs) {
    if (currentMode != MODE_IDLE && currentMode != MODE_ERROR) {
        Serial.println(F("err busy"));
        return;
    }
    clearError();
    test = {};
    test.positions = positions;
    test.feedMs    = feedMs;
    currentMode    = MODE_TEST;
    hopperEnabled  = false;
    enableStepper();
    enterTest(TEST_MEASURE);
    Serial.print(F("ok test ")); Serial.println(positions);
}

static void doStop() {
    allMotorsOff();
    drumHalt();   // sonst startet die nächste Fahrt mit dem Rest-Tempo der abgebrochenen
    knockTargetCycles = 0;
    hopperEnabled = false;
    hopperManualUntil = 0;
    currentMode = MODE_IDLE;
    currentStep = 0;
    clearError();
    Serial.println(F("ok stop"));
}

// =====================================================
// Status / Help
// =====================================================

static const char* modeName(Mode m) {
    switch (m) {
        case MODE_IDLE:     return "idle";
        case MODE_HOMING:   return "homing";
        case MODE_STUFFING: return "stuffing";
        case MODE_STEP:     return "step";
        case MODE_TEST:     return "step";   // Schritt 201..205, für App/Backend ein Einzelschritt
        case MODE_ERROR:    return "error";
    }
    return "?";
}

static void printStatus() {
    bool press     = (digitalRead(PIN_INIT_PRESS)      == INIT_TRIGGERED_LEVEL);
    bool pushFront = (digitalRead(PIN_INIT_PUSH_FRONT) == INIT_TRIGGERED_LEVEL);
    bool pushRear  = (digitalRead(PIN_INIT_PUSH_REAR)  == INIT_TRIGGERED_LEVEL);
    bool magazin   = (digitalRead(PIN_MAGAZIN_SENSOR)  == MAGAZIN_TRIGGERED_LEVEL);

    Serial.print(F("status state="));    Serial.print(modeName(currentMode));
    Serial.print(F(" step="));            Serial.print(currentStep);
    Serial.print(F(" error="));           Serial.print(errorMsg[0] ? errorMsg : "");
    Serial.print(F(" press="));           Serial.print(press);
    Serial.print(F(" push_front="));      Serial.print(pushFront);
    Serial.print(F(" push_rear="));       Serial.print(pushRear);
    Serial.print(F(" magazin="));         Serial.print(magazin);
    Serial.print(F(" sol1="));            Serial.print(digitalRead(PIN_SOLENOID_1));
    Serial.print(F(" sol2="));            Serial.print(digitalRead(PIN_SOLENOID_2));
    Serial.print(F(" hopper="));          Serial.print(digitalRead(PIN_HOPPER_MOTOR));
    Serial.print(F(" hopper_enabled="));  Serial.print(hopperEnabled ? 1 : 0);
    Serial.print(F(" stepper_pos="));     Serial.println(stepper.currentPosition());
}

static void printHelp() {
    Serial.println(F("=== Stopfmaschine v0.3 ==="));
    Serial.println(F("ping | status | help"));
    Serial.println(F("params | get <k> | set <k> <v>"));
    Serial.println(F("home | stuff | step <1..11> | stop"));
    Serial.println(F("stepper <steps>"));
    Serial.println(F("press fwd|rev|stop  (PWM aus params.press_pwm)"));
    Serial.println(F("pusher fwd|rev|stop (PWM aus params.pusher_pwm)"));
    Serial.println(F("servo <0..180>"));
    Serial.println(F("solenoid 1|2 off|pulse <ms>   (Dauer-ON deaktiviert)"));
    Serial.println(F("hopper on|off|test <ms>   (on = 10s/20s Cycle)"));
    Serial.println(F("knock [<cycles>]"));
    Serial.println(F("test <pos> [ms] | test    (Huelsentest | Ergebnis)"));
    Serial.println(F("========================="));
}

// =====================================================
// Manual-Befehle (nur im IDLE-Mode)
// =====================================================

static bool requireIdle() {
    if (currentMode == MODE_IDLE) return true;
    Serial.print(F("err busy mode=")); Serial.println(modeName(currentMode));
    return false;
}

static void cmdSolenoid(uint8_t pin, const String& action) {
    const char* name = (pin == PIN_SOLENOID_1) ? "sol1" : "sol2";
    if (action == "on") {
        // Dauer-ON ist DEAKTIVIERT. Die Heschen-Magnete sind nicht für
        // Dauerbetrieb ausgelegt (hat schon eine Sicherung gekostet). Es gibt
        // nur noch pulse/off — so kann kein Pfad (App, API, Serial) einen
        // Magneten dauerhaft halten. Pin sicherheitshalber auf LOW.
        digitalWrite(pin, LOW);
        Serial.print(F("err on_disabled ")); Serial.println(name);
    } else if (action == "off") {
        digitalWrite(pin, LOW);
        Serial.print(F("ok ")); Serial.print(name); Serial.println(F(" off"));
    } else if (action.startsWith("pulse ")) {
        unsigned long ms = action.substring(6).toInt();
        if (ms == 0 || ms > SOLENOID_PULSE_MAX_MS) {
            Serial.print(F("err pulse_ms:1..")); Serial.println(SOLENOID_PULSE_MAX_MS);
            return;
        }
        digitalWrite(pin, HIGH);
        delay(ms);   // Manual-Pulse darf blocken, ist <1 s
        digitalWrite(pin, LOW);
        Serial.print(F("ok ")); Serial.print(name);
        Serial.print(F(" pulse ")); Serial.println(ms);
    } else {
        Serial.print(F("err sol_action:")); Serial.println(action);
    }
}

static void cmdHopper(const String& action) {
    if (action == "on") {
        hopperEnabled = true;
        hopperCycleStartMs = millis();
        Serial.println(F("ok hopper=cyclic"));
    } else if (action == "off") {
        hopperEnabled = false;
        hopperManualUntil = 0;
        digitalWrite(PIN_HOPPER_MOTOR, LOW);
        Serial.println(F("ok hopper=off"));
    } else if (action.startsWith("test ")) {
        unsigned long ms = action.substring(5).toInt();
        if (ms == 0 || ms > HOPPER_RUN_MAX_MS) {
            Serial.print(F("err hopper_test_ms:1..")); Serial.println(HOPPER_RUN_MAX_MS);
            return;
        }
        hopperManualUntil = millis() + ms;
        Serial.print(F("ok hopper test ")); Serial.println(ms);
    } else {
        Serial.print(F("err hopper_action:")); Serial.println(action);
    }
}

// =====================================================
// Befehls-Parser
// =====================================================

static void handleCommand(String cmd) {
    cmd.trim();
    if (cmd.length() == 0) return;

    lastCommandMs = millis();
    watchdogTripped = false;

    // --- Immer erlaubt ---
    if (cmd == "ping")    { Serial.println(F("pong")); return; }
    if (cmd == "help")    { printHelp(); return; }
    if (cmd == "status")  { printStatus(); return; }
    if (cmd == "stop")    { doStop(); return; }
    if (cmd == "params")  { paramsPrintAll(); return; }
    if (cmd == "test")    { printTest(); return; }

    if (cmd.startsWith("get ")) {
        String k = cmd.substring(4); k.trim();
        long v;
        if (paramsGetByName(k, v)) {
            Serial.print(F("ok ")); Serial.print(k); Serial.print('='); Serial.println(v);
        } else {
            Serial.print(F("err unknown:")); Serial.println(k);
        }
        return;
    }
    if (cmd.startsWith("set ")) {
        String rest = cmd.substring(4); rest.trim();
        int sp = rest.indexOf(' ');
        if (sp < 0) { Serial.println(F("err usage:set <key> <value>")); return; }
        String k = rest.substring(0, sp);
        long v   = rest.substring(sp + 1).toInt();
        const char* err = "";
        if (paramsSetByName(k, v, err)) {
            Serial.print(F("ok ")); Serial.print(k); Serial.print('='); Serial.println(v);
        } else {
            Serial.print(F("err ")); Serial.print(err);
            Serial.print(':'); Serial.println(k);
        }
        return;
    }

    if (cmd == "home")  { startHome();  return; }
    if (cmd == "stuff") { startStuff(); return; }
    if (cmd.startsWith("step ")) {
        startStep((uint8_t)cmd.substring(5).toInt());
        return;
    }

    if (cmd.startsWith("test ")) {
        // test <positionen> [vorschub_ms]
        String a = cmd.substring(5); a.trim();
        int  sp   = a.indexOf(' ');
        long n    = (sp < 0 ? a : a.substring(0, sp)).toInt();
        long feed = sp < 0 ? 0 : a.substring(sp + 1).toInt();
        if (n < 1 || n > TEST_POSITIONS_MAX || feed < 0 || feed > (long)HOPPER_RUN_MAX_MS) {
            Serial.println(F("err test_range"));
            return;
        }
        startTest((uint8_t)n, (uint16_t)feed);
        return;
    }

    // --- Manual: nur im IDLE ---
    if (cmd.startsWith("stepper ")) {
        if (!requireIdle()) return;
        long steps = cmd.substring(8).toInt();
        enableStepper();
        drumTempoNormal();
        stepper.move(steps);
        Serial.print(F("ok stepper ")); Serial.println(steps);
        return;
    }
    if (cmd.startsWith("press ")) {
        if (!requireIdle()) return;
        String d = cmd.substring(6); d.trim();
        pressDrive(d.c_str());
        Serial.print(F("ok press ")); Serial.println(d);
        return;
    }
    if (cmd.startsWith("pusher ")) {
        if (!requireIdle()) return;
        String d = cmd.substring(7); d.trim();
        pusherDrive(d.c_str());
        Serial.print(F("ok pusher ")); Serial.println(d);
        return;
    }
    if (cmd.startsWith("servo ")) {
        if (!requireIdle()) return;
        int angle = constrain(cmd.substring(6).toInt(), 0, 180);
        tubeServo.write(angle);
        Serial.print(F("ok servo ")); Serial.println(angle);
        return;
    }
    if (cmd.startsWith("solenoid 1 ")) {
        if (!requireIdle()) return;
        cmdSolenoid(PIN_SOLENOID_1, cmd.substring(11));
        return;
    }
    if (cmd.startsWith("solenoid 2 ")) {
        if (!requireIdle()) return;
        cmdSolenoid(PIN_SOLENOID_2, cmd.substring(11));
        return;
    }
    if (cmd.startsWith("hopper ")) {
        // hopper darf auch in stuffing manipuliert werden? Nein, Konsistenz.
        // Außer "off" als Sicherheit:
        String action = cmd.substring(7); action.trim();
        if (action == "off") { cmdHopper(action); return; }
        if (!requireIdle()) return;
        cmdHopper(action);
        return;
    }
    if (cmd == "knock") {
        if (!requireIdle()) return;
        knockTargetCycles = 0;  // → nimmt params.knock_cycles
        clearError();
        currentMode = MODE_STEP;
        enterStep(STEP_KNOCK);
        Serial.println(F("ok knock"));
        return;
    }
    if (cmd.startsWith("knock ")) {
        if (!requireIdle()) return;
        uint8_t n = (uint8_t)cmd.substring(6).toInt();
        if (n == 0) n = params.knock_cycles;
        knockTargetCycles = n;
        clearError();
        currentMode = MODE_STEP;
        enterStep(STEP_KNOCK);
        Serial.print(F("ok knock ")); Serial.println(n);
        return;
    }

    Serial.print(F("err unknown_command:")); Serial.println(cmd);
}

// =====================================================
// Setup / Loop
// =====================================================

void setup() {
    Serial.begin(SERIAL_BAUD);
    while (!Serial && millis() < 2000) {}

    paramsBegin();   // lädt aus EEPROM oder schreibt Defaults

    pinMode(PIN_STEPPER_EN, OUTPUT);
    pinMode(PIN_PRESS_IN1, OUTPUT);
    pinMode(PIN_PRESS_IN2, OUTPUT);
    pinMode(PIN_PUSHER_IN3, OUTPUT);
    pinMode(PIN_PUSHER_IN4, OUTPUT);
    pinMode(PIN_PRESS_ENA, OUTPUT);
    pinMode(PIN_PUSHER_ENB, OUTPUT);
    pinMode(PIN_SOLENOID_1, OUTPUT);
    pinMode(PIN_SOLENOID_2, OUTPUT);
    pinMode(PIN_HOPPER_MOTOR, OUTPUT);
    digitalWrite(PIN_SOLENOID_1, LOW);
    digitalWrite(PIN_SOLENOID_2, LOW);
    digitalWrite(PIN_HOPPER_MOTOR, LOW);

    pinMode(PIN_INIT_PRESS, INPUT);
    pinMode(PIN_INIT_PUSH_FRONT, INPUT);
    pinMode(PIN_INIT_PUSH_REAR, INPUT);
    pinMode(PIN_MAGAZIN_SENSOR, INPUT_PULLUP);

    drumTempoNormal();
    stepper.setPinsInverted(STEPPER_DIR_INVERTED, false, false);   // Richtung, Step, Enable

    tubeServo.attach(PIN_SERVO);
    tubeServo.write(params.servo_home);

    allMotorsOff();
    lastCommandMs = millis();

    Serial.println();
    Serial.print(F("ready firmware="));
    Serial.println(FIRMWARE_VERSION);
    Serial.println(F("type 'help' for commands"));
}

void loop() {
    // 1) Serial einlesen
    static String buffer;
    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n' || c == '\r') {
            if (buffer.length() > 0) {
                handleCommand(buffer);
                buffer = "";
            }
        } else {
            buffer += c;
            if (buffer.length() > 64) buffer = "";
        }
    }

    // 2) Stepper non-blocking ticken
    stepper.run();

    // 2b) Halteström sparen: Treiber im Leerlauf stromlos schalten.
    // Nur im IDLE UND wenn keine Bewegung mehr aussteht — während einer
    // Sequenz (home/stuff/step) bleibt der Treiber bestromt, damit die
    // open-loop Trommelposition erhalten bleibt. Vor jeder Bewegung wird per
    // enableStepper() wieder aktiviert.
    if (currentMode == MODE_IDLE && stepper.distanceToGo() == 0) {
        digitalWrite(PIN_STEPPER_EN, HIGH);   // EN HIGH = Treiber/Strom aus
    }

    // 3) State-Machine (home/stuff/step) ticken
    tickStateMachine();

    // 4) Hopper-Background
    tickHopper();

    // 5) Watchdog — greift nur im IDLE
    if (!watchdogTripped &&
        currentMode == MODE_IDLE &&
        (millis() - lastCommandMs > WATCHDOG_TIMEOUT_MS) &&
        lastCommandMs > 0) {
        allMotorsOff();
        hopperEnabled = false;
        Serial.println(F("warn watchdog_timeout"));
        watchdogTripped = true;
    }
}
