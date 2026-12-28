"""
event_log.py
Protokoll für Ereignisse (Zustandswechsel, Fehler, Nano-Verbindungsabbrüche,
System-Aktionen, Abstürze).

Zweck: Fehler im Nachhinein nachvollziehen, ohne SSH/journalctl. Abrufbar per
GET /events, sichtbar in der App.

Nach open() liegt das Protokoll zusätzlich auf der SD-Karte und übersteht
Neustart und Stromausfall. journald reicht dafür nicht: Raspberry Pi OS hält es
nur im RAM. Ist die Karte nicht beschreibbar, bleibt es beim Speicher im RAM.
"""
from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import asdict, dataclass
from typing import Optional

from .durable_log import DurableLog

logger = logging.getLogger("uvicorn.error")


@dataclass
class Event:
    ts: float      # Unix-Zeit (Sekunden)
    level: str     # "info" | "warn" | "error"
    message: str


class EventLog:
    def __init__(self, maxlen: int = 200):
        self._events: deque[Event] = deque(maxlen=maxlen)
        self._file: Optional[DurableLog] = None

    def open(self, path: str) -> None:
        """Gespeicherte Ereignisse laden und ab jetzt mitschreiben."""
        self._file = DurableLog(path)
        for r in self._file.read():
            try:
                self._events.append(Event(ts=float(r["ts"]), level=str(r["level"]),
                                          message=str(r["message"])))
            except (KeyError, TypeError, ValueError):
                continue

    def add(self, level: str, message: str) -> None:
        event = Event(ts=time.time(), level=level, message=message)
        self._events.append(event)
        if self._file:
            self._file.append(asdict(event))
        # Zusätzlich ins journald (für journalctl -f).
        if level == "error":
            logger.error("EVENT %s", message)
        elif level == "warn":
            logger.warning("EVENT %s", message)
        else:
            logger.info("EVENT %s", message)

    def info(self, m: str) -> None:  self.add("info", m)
    def warn(self, m: str) -> None:  self.add("warn", m)
    def error(self, m: str) -> None: self.add("error", m)

    def list(self) -> list[dict]:
        """Neueste zuerst."""
        return [asdict(e) for e in reversed(self._events)]

    def clear(self) -> None:
        self._events.clear()
        if self._file:
            self._file.clear()


event_log = EventLog()
