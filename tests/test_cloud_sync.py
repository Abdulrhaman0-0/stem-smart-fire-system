import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from cloud_sync import (
    FirebaseSync,
    build_firebase_updates,
    make_record_key,
    sanitize_payload,
)


class CloudSyncTests(unittest.TestCase):
    def test_sanitizes_non_finite_values(self):
        result = sanitize_payload({
            "temperature_c": float("nan"),
            "score": float("inf"),
            "nested": {"ok": True, "value": 2.5},
        })
        self.assertIsNone(result["temperature_c"])
        self.assertIsNone(result["score"])
        self.assertTrue(result["nested"]["ok"])
        json.dumps(result, allow_nan=False)

    def test_record_key_is_firebase_safe_and_deterministic(self):
        payload = {
            "timestamp_utc": "2026-12-15T18:41:20.123+00:00",
            "episode_id": "abc/123.#$[]",
            "sample_index": 7,
        }
        key = make_record_key(payload)
        self.assertEqual(key, make_record_key(payload))
        for forbidden in (".", "#", "$", "[", "]", "/"):
            self.assertNotIn(forbidden, key)

    def test_updates_latest_and_history_and_only_state_changes(self):
        payload = {
            "fusion_state": "FIRE",
            "fusion_reason": "Camera and sensor AI agree",
            "timestamp_utc": "2026-12-15T18:41:20Z",
            "episode_id": "episode-1",
            "sample_index": 12,
        }
        updates, state = build_firebase_updates(
            "pi-1", "record-1", payload, "NORMAL"
        )
        self.assertEqual(state, "FIRE")
        self.assertEqual(updates["devices/pi-1/latest"], payload)
        self.assertEqual(updates["devices/pi-1/readings/record-1"], payload)
        self.assertEqual(
            updates["devices/pi-1/events/record-1"]["previous_state"], "NORMAL"
        )

        unchanged, state = build_firebase_updates(
            "pi-1", "record-2", payload, "FIRE"
        )
        self.assertNotIn("devices/pi-1/events/record-2", unchanged)

    def test_outbox_schema_can_be_initialized_without_firebase_sdk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.sqlite3"
            connection = sqlite3.connect(path)
            FirebaseSync._initialize_outbox(connection)
            connection.execute(
                "INSERT INTO outbox(record_key,payload_json,created_at) VALUES(?,?,?)",
                ("key-1", json.dumps({"fusion_state": "NORMAL"}), 1.0),
            )
            connection.commit()
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 1
            )
            connection.close()


if __name__ == "__main__":
    unittest.main()
