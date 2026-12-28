"""
durable_log.py
Kleine JSON-Zeilen-Datei, die einen Stromausfall übersteht.

Jeder Eintrag wird sofort mit fsync auf die SD-Karte geschrieben. Bricht der
Strom mitten im Schreiben ab, ist höchstens die letzte Zeile kaputt — die wird
beim Lesen übersprungen. Ab max_bytes wandert die Datei nach *.1, die ältere
Hälfte verschwindet dabei.

Schreibfehler (Karte voll, read-only) dürfen die Maschine nie stören: sie werden
einmal gemeldet und sonst ignoriert.
"""
from __future__ import annotations

import json
import logging
import os
import threading

logger = logging.getLogger("uvicorn.error")


class DurableLog:
    def __init__(self, path: str, max_bytes: int = 256 * 1024):
        self.path = path
        self._old = path + ".1"
        self._max = max_bytes
        self._lock = threading.Lock()
        self._failed = False

    def append(self, record: dict) -> bool:
        data = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        with self._lock:
            try:
                self._append(data)
                self._failed = False
                return True
            except OSError as e:
                if not self._failed:
                    logger.error("Protokoll %s nicht schreibbar: %s", self.path, e)
                self._failed = True
                return False

    def _append(self, data: bytes) -> None:
        folder = os.path.dirname(self.path)
        os.makedirs(folder, exist_ok=True)
        new_entry = not os.path.exists(self.path)
        if not new_entry and os.path.getsize(self.path) + len(data) > self._max:
            os.replace(self.path, self._old)
            new_entry = True
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            size = os.fstat(fd).st_size
            # Abgerissene letzte Zeile vom Stromausfall? Dann neu ansetzen.
            if size and os.pread(fd, 1, size - 1) != b"\n":
                data = b"\n" + data
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        if new_entry:
            self._sync_folder(folder)

    @staticmethod
    def _sync_folder(folder: str) -> None:
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def read(self) -> list[dict]:
        """Alle lesbaren Einträge, älteste zuerst."""
        out: list[dict] = []
        with self._lock:
            for path in (self._old, self.path):
                try:
                    with open(path, "rb") as f:
                        lines = f.read().split(b"\n")
                except OSError:
                    continue
                for line in lines:
                    try:
                        rec = json.loads(line)
                    except ValueError:      # leer, abgerissen oder Nullbytes
                        continue
                    if isinstance(rec, dict):
                        out.append(rec)
        return out

    def clear(self) -> None:
        with self._lock:
            for path in (self._old, self.path):
                try:
                    os.remove(path)
                except OSError:
                    pass
