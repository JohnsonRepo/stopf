"""
run_trace.py
Spur der Ablauf-Schritte, um nach einem Absturz zu sehen, wo er passiert ist.

Jeder Schrittwechsel landet sofort auf der SD-Karte (durable_log). Beim nächsten
Start wertet begin() die Spur aus: Endet sie mitten im Lauf, ist der Pi (oder das
Backend) dort ausgefallen.

Genauigkeit: Der Broadcaster fragt den Nano alle 200 ms. Fällt der Pi genau beim
Schrittwechsel aus, steht noch der vorige Schritt in der Spur. Die Meldung nennt
deshalb auch den nächsten.
"""
from __future__ import annotations

import time
from typing import Optional

from .durable_log import DurableLog
from .schemas import MachineStatus

BOOT_ID_FILE = "/proc/sys/kernel/random/boot_id"

BUSY_STATES = ("stuffing", "homing", "step")

_MODE_NAMES = {"stuffing": "Automatik", "homing": "Referenzfahrt", "step": "Einzelschritt"}

# Gespiegelt aus der Nano-Firmware (STEP_* / HOME_* / TEST_* in main.cpp)
_STEP_NAMES = {
    1: "Trommel weiterdrehen",
    2: "Servo auf Laden",
    3: "Servo auf Home",
    4: "Knock",
    5: "Presse vor",
    6: "Presse zurück",
    7: "Pusher vor",
    8: "Pusher zurück",
    9: "Auswurf vor",
    10: "Auswurf zurück",
    11: "Pause",
    101: "Trommel suchen",
    102: "Pusher zurück",
    103: "Servo auf Home",
    104: "Presse zurück",
    201: "Sensormarke messen",
    202: "Trommel weiterdrehen",
    203: "Hülse nachfallen lassen",
    204: "Trommel verstellen",
    205: "Referenz suchen",
}


def _mode_label(state: Optional[str], step: int) -> str:
    return "Hülsentest" if step > 200 else _MODE_NAMES.get(state, "Ablauf")


def step_label(step: int) -> str:
    name = _STEP_NAMES.get(step)
    return f"Schritt {step} ({name})" if name else f"Schritt {step}"


def _next_step(state: Optional[str], step: int) -> Optional[int]:
    if state == "stuffing":
        return 1 if step == 11 else step + 1
    if state == "homing" and step < 104:
        return step + 1
    return None


def _boot_id() -> str:
    try:
        with open(BOOT_ID_FILE, encoding="ascii") as f:
            return f.read().strip()[:8]
    except OSError:
        return ""


class RunTrace:
    def __init__(self) -> None:
        self._log: Optional[DurableLog] = None
        self._boot = ""
        self._key: tuple = ()
        self._last_step: Optional[int] = None   # gesetzt = Lauf aktiv

    # -------- Start / Ende --------

    def begin(self, path: str) -> Optional[tuple[str, str]]:
        """Spur öffnen. Liefert (level, Meldung), wenn der letzte Lauf des
        Backends nicht sauber endete, sonst None."""
        self._log = DurableLog(path)
        self._boot = _boot_id()
        report = self._evaluate(self._log.read())
        self._write({"ev": "start"})
        return report

    def end(self, why: str) -> None:
        """Gewolltes Ende (Herunterfahren, Neustart des Dienstes)."""
        self._write({"ev": "end", "why": why})

    @property
    def active_step(self) -> Optional[int]:
        return self._last_step

    # -------- Laufende Aufzeichnung --------

    def change(self, s: MachineStatus) -> Optional[dict]:
        """Eintrag, falls sich der Schritt geändert hat — sonst None."""
        if s.connected and (s.error or "").startswith(("bad_status:", "parse:")):
            return None                       # eine verstümmelte Zeile beendet keinen Lauf
        if not s.connected:
            key: tuple = ("lost",)
        elif s.state in BUSY_STATES:
            key = ("step", s.state, s.step)
        else:
            key = ("idle", s.state)
        if key == self._key:
            return None
        self._key = key

        if key[0] == "step":
            self._last_step = s.step
            return {"ev": "step", "state": s.state, "step": s.step}
        if self._last_step is None:
            return None                       # Leerlauf ist uninteressant
        if key[0] == "lost":
            return {"ev": "lost"}
        self._last_step = None
        return {"ev": "idle", "state": s.state, "error": s.error}

    def write(self, record: dict) -> None:
        """Blockiert bis der Eintrag auf der Karte ist → im Executor aufrufen."""
        self._write(record)

    def _write(self, record: dict) -> None:
        if self._log:
            self._log.append({"ts": round(time.time(), 3), "boot": self._boot, **record})

    # -------- Auswertung --------

    def _evaluate(self, records: list[dict]) -> Optional[tuple[str, str]]:
        if not records:
            return None
        trail: list[dict] = []    # Schritte des offenen Laufs
        lost = ended = False
        for r in records:
            ev = r.get("ev")
            if ev == "step":
                trail.append(r)
                lost = ended = False
            elif ev == "lost":
                lost = True
            elif ev == "idle":
                trail, lost = [], False
            elif ev == "end":
                trail, lost, ended = [], False, True
            elif ev == "start":
                trail, lost, ended = [], False, False
        if ended:
            return None

        same_boot = bool(self._boot) and records[-1].get("boot") == self._boot
        if not trail:
            if same_boot:
                return "warn", "Backend unerwartet neu gestartet (kein Ablauf aktiv)"
            return "info", "Pi wurde ohne Herunterfahren ausgeschaltet (kein Ablauf aktiv)"

        last = trail[-1]
        when = time.strftime("%d.%m. %H:%M:%S", time.localtime(last.get("ts", 0)))
        head = "Backend mitten im Lauf ausgefallen" if same_boot \
            else "Pi mitten im Lauf abgestürzt oder stromlos"
        msg = (f"{head}: {_mode_label(last.get('state'), last.get('step', 0))}, zuletzt "
               f"{step_label(last.get('step', 0))}, begonnen {when}.")
        following = _next_step(last.get("state"), last.get("step", 0))
        if following:
            msg += f" Möglich ist auch der Wechsel zu {step_label(following)}."
        before = [step_label(r.get("step", 0)) for r in trail[-3:-1]]
        if before:
            msg += " Davor: " + ", ".join(before) + "."
        if lost:
            msg += " Die Verbindung zum Nano riss schon vorher ab."
        return "error", msg


run_trace = RunTrace()
