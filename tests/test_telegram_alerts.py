import unittest

from telegram_alerts import build_message


class TelegramAlertTests(unittest.TestCase):
    def test_initial_normal_does_not_send(self):
        self.assertIsNone(build_message(
            {"fusion_state": "NORMAL"}, "pi-1", None
        ))

    def test_warning_and_fire_transitions_send(self):
        warning = build_message(
            {"fusion_state": "WARNING", "fusion_reason": "Smoke advisory"},
            "pi-1", "NORMAL"
        )
        self.assertIn("WARNING", warning)
        self.assertIn("pi-1", warning)
        fire = build_message(
            {"fusion_state": "FIRE", "fusion_reason": "Flame detected"},
            "pi-1", "WARNING"
        )
        self.assertIn("FIRE DETECTED", fire)

    def test_repeated_state_does_not_send(self):
        self.assertIsNone(build_message(
            {"fusion_state": "FIRE"}, "pi-1", "FIRE"
        ))

    def test_recovery_only_after_alert(self):
        self.assertIsNone(build_message(
            {"fusion_state": "NORMAL"}, "pi-1", "NORMAL"
        ))
        recovery = build_message(
            {"fusion_state": "NORMAL"}, "pi-1", "FIRE"
        )
        self.assertIn("RECOVERED", recovery)

    def test_fault_is_reported(self):
        message = build_message(
            {"fusion_state": "FAULT"}, "pi-1", "NORMAL"
        )
        self.assertIn("SYSTEM FAULT", message)

    def test_message_contains_sensor_snapshot(self):
        message = build_message({
            "fusion_state": "FIRE",
            "timestamp_utc": "2026-12-15T18:00:00Z",
            "temperature_c": 23.4,
            "humidity_pct": 51.2,
            "mq2_estimated_ao_v": 0.8,
            "flame_detected": 1,
            "vision_fire_confidence": 0.91,
            "fusion_degraded": True,
        }, "pi-1", "NORMAL")
        self.assertIn("23.4 °C", message)
        self.assertIn("DETECTED", message)
        self.assertIn("DEGRADED", message)


if __name__ == "__main__":
    unittest.main()
