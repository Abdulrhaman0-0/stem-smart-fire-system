"""Optional Firebase Realtime Database telemetry with a durable SQLite outbox.

Cloud uploads run on a background thread. Sensor acquisition, fusion and
local outputs do not wait for Firebase. If the network is unavailable, rows
remain in the local SQLite outbox and are retried later.
"""
import json
import logging
import math
import os
import re
import sqlite3
import threading
import time
from pathlib import Path


def load_env_file(path=Path(".env")):
    """Load simple KEY=VALUE settings without overriding the process env."""
    path = Path(path)
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _safe_value(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): _safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_value(v) for v in value]
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return _safe_value(item())
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def sanitize_payload(row):
    """Convert one collector row into finite JSON-compatible values."""
    return {str(key): _safe_value(value) for key, value in row.items()}


def make_record_key(payload, now_ms=None):
    stamp = re.sub(r"[^0-9A-Za-z_-]", "", str(payload.get("timestamp_utc", "")))
    if not stamp:
        stamp = str(now_ms if now_ms is not None else int(time.time() * 1000))
    episode = re.sub(r"[^0-9A-Za-z_-]", "_", str(payload.get("episode_id", "no-episode")))[:36]
    sample = payload.get("sample_index", 0)
    try:
        sample = str(max(0, int(sample)))
    except (TypeError, ValueError):
        sample = "0"
    return f"{stamp[:24]}_{episode}_{sample}"


def build_firebase_updates(device_id, record_key, payload, previous_state):
    """Build one idempotent multi-location RTDB update."""
    root = f"devices/{device_id}"
    updates = {
        f"{root}/latest": payload,
        f"{root}/readings/{record_key}": payload,
    }
    state = payload.get("fusion_state")
    if state and state != previous_state:
        updates[f"{root}/events/{record_key}"] = {
            "type": "STATE_CHANGED",
            "previous_state": previous_state,
            "state": state,
            "reason": payload.get("fusion_reason"),
            "timestamp_utc": payload.get("timestamp_utc"),
            "episode_id": payload.get("episode_id"),
            "sample_index": payload.get("sample_index"),
        }
    return updates, state


class FirebaseSync:
    def __init__(self, outbox_path=Path("data/cloud_outbox.sqlite3"),
                 env_path=Path(".env")):
        self.outbox_path = Path(outbox_path)
        self.env_path = Path(env_path)
        self.device_id = None
        self._main_db = None
        self._db_lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._worker = None
        self._root = None
        self._app = None
        self._firebase_admin = None

    def __enter__(self):
        load_env_file(self.env_path)
        database_url = os.environ.get("FIREBASE_DATABASE_URL", "").strip()
        credential_value = os.environ.get("FIREBASE_CREDENTIALS", "").strip()
        self.device_id = os.environ.get("SMARTFIRE_DEVICE_ID", "raspberry-pi-5").strip()
        self.device_id = re.sub(r"[^A-Za-z0-9_-]", "_", self.device_id)
        if not self.device_id:
            self.device_id = "raspberry-pi-5"
        if not database_url or not credential_value:
            raise RuntimeError(
                "Firebase is not configured. Set FIREBASE_DATABASE_URL and "
                "FIREBASE_CREDENTIALS in .env."
            )
        credential_path = Path(credential_value).expanduser()
        if not credential_path.is_absolute():
            credential_path = Path.cwd() / credential_path
        if not credential_path.is_file():
            raise RuntimeError(f"Firebase service-account file not found: {credential_path}")

        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        self._main_db = sqlite3.connect(self.outbox_path, timeout=5)
        self._initialize_outbox(self._main_db)

        try:
            import firebase_admin
            from firebase_admin import credentials, db
            self._firebase_admin = firebase_admin
            app_name = f"smartfire_{self.device_id}"
            try:
                self._app = firebase_admin.get_app(app_name)
            except ValueError:
                self._app = firebase_admin.initialize_app(
                    credentials.Certificate(str(credential_path)),
                    {"databaseURL": database_url},
                    name=app_name,
                )
            self._root = db.reference("/", app=self._app)
        except Exception:
            self._main_db.close()
            self._main_db = None
            raise

        self._worker = threading.Thread(
            target=self._upload_loop,
            name="firebase-telemetry-uploader",
            daemon=True,
        )
        self._worker.start()
        return self

    @staticmethod
    def _initialize_outbox(connection):
        connection.execute("""
            CREATE TABLE IF NOT EXISTS outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT NOT NULL UNIQUE,
                payload_json TEXT NOT NULL,
                created_at REAL NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.commit()

    def publish(self, row):
        if self._main_db is None or self._worker is None:
            raise RuntimeError("FirebaseSync must be entered before publish()")
        payload = sanitize_payload(row)
        record_key = make_record_key(payload)
        encoded = json.dumps(payload, allow_nan=False, separators=(",", ":"))
        with self._db_lock:
            self._main_db.execute(
                "INSERT OR IGNORE INTO outbox(record_key,payload_json,created_at) "
                "VALUES(?,?,?)",
                (record_key, encoded, time.time()),
            )
            self._main_db.commit()
        self._wake.set()
        return record_key

    def pending_count(self):
        if self._main_db is None:
            return 0
        with self._db_lock:
            row = self._main_db.execute("SELECT COUNT(*) FROM outbox").fetchone()
        return int(row[0])

    def _upload_loop(self):
        connection = sqlite3.connect(self.outbox_path, timeout=5)
        try:
            while not self._stop.is_set():
                item = connection.execute(
                    "SELECT id,record_key,payload_json,attempts FROM outbox "
                    "ORDER BY id LIMIT 1"
                ).fetchone()
                if item is None:
                    self._wake.wait(1.0)
                    self._wake.clear()
                    continue

                row_id, record_key, encoded, attempts = item
                try:
                    payload = json.loads(encoded)
                    previous_row = connection.execute(
                        "SELECT value FROM metadata WHERE key='last_fusion_state'"
                    ).fetchone()
                    previous_state = previous_row[0] if previous_row else None
                    updates, state = build_firebase_updates(
                        self.device_id, record_key, payload, previous_state
                    )
                    self._root.update(updates)

                    connection.execute("BEGIN IMMEDIATE")
                    connection.execute("DELETE FROM outbox WHERE id=?", (row_id,))
                    if state:
                        connection.execute(
                            "INSERT OR REPLACE INTO metadata(key,value) "
                            "VALUES('last_fusion_state',?)",
                            (str(state),),
                        )
                    connection.commit()
                except Exception as exc:
                    connection.rollback()
                    connection.execute(
                        "UPDATE outbox SET attempts=attempts+1 WHERE id=?",
                        (row_id,),
                    )
                    connection.commit()
                    logging.warning(
                        "Firebase upload failed; row retained for retry (%s)",
                        type(exc).__name__,
                    )
                    self._wake.wait(min(30.0, 2.0 ** min(int(attempts) + 1, 5)))
                    self._wake.clear()
        finally:
            connection.close()

    def __exit__(self, *exc):
        self._stop.set()
        self._wake.set()
        worker_stopped = True
        if self._worker is not None:
            self._worker.join(timeout=2.0)
            worker_stopped = not self._worker.is_alive()
            if not worker_stopped:
                logging.warning(
                    "Firebase uploader is still blocked; pending rows remain on disk."
                )
        if self._main_db is not None:
            self._main_db.close()
            self._main_db = None
        if worker_stopped and self._app is not None and self._firebase_admin is not None:
            try:
                self._firebase_admin.delete_app(self._app)
            except Exception:
                pass
