import unittest

import config
from pump_relay import PumpRelay, pump_requested


class FakeDevice:
    def __init__(self, pin, active_high, initial_value):
        self.pin = pin
        self.active_high = active_high
        self.value = initial_value

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.off()

    def on(self):
        self.value = True

    def off(self):
        self.value = False


class PumpRelayTests(unittest.TestCase):
    def test_only_fire_requests_pump(self):
        self.assertTrue(pump_requested({"fusion_state": "FIRE"}))
        for state in ("NORMAL", "WARNING", "FAULT", "WARMUP", None, "UNKNOWN"):
            self.assertFalse(pump_requested({"fusion_state": state}))

    def test_disabled_by_default_and_never_opens_gpio(self):
        calls = []
        with PumpRelay(factory=lambda *a, **kw: calls.append((a, kw))) as relay:
            relay.update({"fusion_state": "FIRE"})
        self.assertEqual(calls, [])

    def test_enabled_requires_explicit_polarity(self):
        with self.assertRaisesRegex(ValueError, "polarity"):
            PumpRelay(enabled=True)

    def test_fire_only_and_cleanup(self):
        with PumpRelay(enabled=True, active_high=True, factory=FakeDevice) as relay:
            device = relay.device
            self.assertEqual(device.pin, config.RELAY_BCM)
            self.assertTrue(device.active_high)
            self.assertFalse(device.value)

            for state in ("NORMAL", "WARNING", "FAULT", "WARMUP"):
                relay.update({"fusion_state": state})
                self.assertFalse(device.value)

            relay.update({"fusion_state": "FIRE"})
            self.assertTrue(device.value)

            relay.update({"fusion_state": "NORMAL"})
            self.assertFalse(device.value)

            relay.update({"fusion_state": "FIRE"})
            self.assertTrue(device.value)

        self.assertFalse(device.value)

    def test_active_low_is_passed_through(self):
        with PumpRelay(enabled=True, active_high=False, factory=FakeDevice) as relay:
            self.assertFalse(relay.device.active_high)


if __name__ == "__main__":
    unittest.main()
