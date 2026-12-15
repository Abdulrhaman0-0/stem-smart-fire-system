"""Optional asynchronous Telegram state-change notifications."""
import json
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

from cloud_sync import load_env_file, make_record_key

ALERT_STATES = {"WARNING", "FIRE", "FAULT"}


def _display(value, suffix=""):
    if value is None:
        return "N/A"
    try:
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            return "N/A"
        return f"{number:.1f}{suffix}"
    except (TypeError, ValueError):
        return "N/A"


def build_message(row, device_id, previous_state):
    """Return a message only for a meaningful state transition."""
    state = str(row.get("fusion_state") or "").upper()
    if not state or state == previous_state:
        return None
    if state == "NORMAL":
        if previous_state not in ALERT_STATES:
            return None
        heading = "🟢 SYSTEM RECOVERED — NORMAL"
    elif state == "WARNING":
        heading = "🟡 SMARTFIRE WARNING"
    elif state == "FIRE":
        heading = "🔥 FIRE DETECTED"
    elif state == "FAULT":
        heading = "⚠️ SMARTFIRE SYSTEM FAULT"
    else:
        return None

    lines = [
        heading,
        f"Device: {device_id}",
        f"Time: {row.get('timestamp_utc') or 'Unknown'}",
        f"Reason: {row.get('fusion_reason') or 'No reason reported'}",
        f"Temperature: {_display(row.get('temperature_c'), ' °C')}",
        f"Humidity: {_display(row.get('humidity_pct'), ' %')}",
        f"MQ-2 estimated AO: {_display(row.get('mq2_estimated_ao_v'), ' V')}",
        f"Flame sensor: {'DETECTED' if row.get('flame_detected') == 1 else 'CLEAR' if row.get('flame_detected') == 0 else 'UNKNOWN'}",
    ]
    if row.get("vision_fire_confidence") is not None:
        lines.append(f"Vision confidence: {_display(row.get('vision_fire_confidence'))}")
    if row.get("fusion_degraded"):
        lines.append("Input status: DEGRADED — verify the local system.")
    lines.append("Educational prototype notification; verify the physical system.")
    return "\n".join(lines)


class TelegramAlerts:
    def __init__(self, outbox_path=Path("data/telegram_outbox.sqlite3"),
                 env_path=Path(".env"), sender=None):
        self.outbox_path = Path(outbox_path)
        self.env_path = Path(env_path)
        self.sender = sender
        self.device_id = "raspberry-pi-5"
        self.token = None
        self.chat_id = None
        self._db = None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._worker = None
        self._last_state = None

    def __enter__(self):
        load_env_file(self.env_path)
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        self.device_id = os.environ.get("SMARTFIRE_DEVICE_ID", self.device_id).strip()
        if not self.token or not self.chat_id:
            raise RuntimeError(
                "Telegram is not configured. Set TELEGRAM_BOT_TOKEN and "
                "TELEGRAM_CHAT_ID in .env."
            )

        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.outbox_path, timeout=5)
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_key TEXT NOT NULL UNIQUE,
                message TEXT NOT NULL,
                created_at REAL NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0
            )
        """)
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        state_row = self._db.execute(
            "SELECT value FROM metadata WHERE key='last_fusion_state'"
        ).fetchone()
        self._last_state = state_row[0] if state_row else None
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.commit()
        self._worker = threading.Thread(
            target=self._send_loop,
            name="telegram-alert-sender",
            daemon=True,
        )
        self._worker.start()
        return self

    def publish(self, row):
        if self._db is None or self._worker is None:
            raise RuntimeError("TelegramAlerts must be entered before publish()")
        state = str(row.get("fusion_state") or "").upper()
        if not state:
            return None
        with self._lock:
            if state == self._last_state:
                return None
            message = build_message(row, self.device_id, self._last_state)
            if message:
                event_key = make_record_key(row)
                self._db.execute(
                    "INSERT OR IGNORE INTO outbox(event_key,message,created_at) "
                    "VALUES(?,?,?)",
                    (event_key, message, time.time()),
                )
            self._db.execute(
                "INSERT OR REPLACE INTO metadata(key,value) "
                "VALUES('last_fusion_state',?)",
                (state,),
            )
            self._db.commit()
            self._last_state = state
        if message:
            self._wake.set()
        return message

    def pending_count(self):
        if self._db is None:
            return 0
        with self._lock:
            row = self._db.execute("SELECT COUNT(*) FROM outbox").fetchone()
        return int(row[0])

    def _send(self, message):
        if self.sender is not None:
            self.sender(message)
            return
        body = json.dumps({
            "chat_id": self.chat_id,
            "text": message,
            "disable_web_page_preview": True,
        }).encode("utf-8")
        request = Request(
            f"https://api.telegram.org/bot{self.token}/sendMessage",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not result.get("ok"):
            raise RuntimeError("Telegram API rejected the message")

    def _send_loop(self):
        connection = sqlite3.connect(self.outbox_path, timeout=5)
        try:
            while not self._stop.is_set():
                item = connection.execute(
                    "SELECT id,message,attempts FROM outbox ORDER BY id LIMIT 1"
                ).fetchone()
                if item is None:
                    self._wake.wait(1.0)
                    self._wake.clear()
                    continue
                row_id, message, attempts = item
                try:
                    self._send(message)
                    connection.execute("DELETE FROM outbox WHERE id=?", (row_id,))
                    connection.commit()
                except Exception as exc:
                    connection.rollback()
                    connection.execute(
                        "UPDATE outbox SET attempts=attempts+1 WHERE id=?",
                        (row_id,),
                    )
                    connection.commit()
                    logging.warning(
                        "Telegram notification failed; queued for retry (%s)",
                        type(exc).__name__,
                    )
                    self._wake.wait(min(30.0, 2.0 ** min(int(attempts) + 1, 5)))
                    self._wake.clear()
        finally:
            connection.close()

    def __exit__(self, *exc):
        self._stop.set()
        self._wake.set()
        if self._worker is not None:
            self._worker.join(timeout=2.0)
            if self._worker.is_alive():
                logging.warning("Telegram sender is still blocked; queued messages remain on disk.")
        if self._db is not None:
            self._db.close()
            self._db = None
