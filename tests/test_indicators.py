import unittest
from indicators import Indicators, indicator_values
import config


def row(state, **extra):
    return dict(fusion_state=state, sensor_ai_state="NORMAL",
                flame_detected=0, vision_age_s=.2, **extra)


class FakeDevice:
    def __init__(self, pin, active_high, initial_value):
        self.pin, self.active_high, self.value = pin, active_high, initial_value
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        self.off()
    def on(self):
        self.value = True
    def off(self):
        self.value = False


class IndicatorTests(unittest.TestCase):
    def test_all_states(self):
        for state in ("NORMAL","WARNING","FIRE","FAULT","WARMUP"):
            values=indicator_values(row(state))
            for lamp in ("NORMAL","WARNING","FIRE","FAULT"):
                self.assertEqual(values[lamp],lamp==("FAULT" if state=="WARMUP" else state))
            self.assertEqual(values["BUZZER"],state=="FIRE")

    def test_fallback_does_not_light_fault(self):
        self.assertFalse(indicator_values(row("NORMAL",fusion_degraded=True))["FAULT"])

    def test_retained_fire_with_fault(self):
        r=row("FIRE")
        r["vision_age_s"]=None
        values=indicator_values(r)
        self.assertTrue(values["FAULT"] and values["FIRE"] and values["BUZZER"])

    def test_gpio_mapping_cleanup_and_no_relay(self):
        with Indicators("low",factory=FakeDevice) as outputs:
            devices=outputs.devices
            self.assertTrue(devices["FAULT"].value)
            outputs.update(row("FIRE"))
            self.assertTrue(devices["FIRE"].value)
            self.assertTrue(devices["BUZZER"].value)
            self.assertFalse(devices["BUZZER"].active_high)
            self.assertNotIn(config.RELAY_BCM,[x.pin for x in devices.values()])
        self.assertFalse(any(x.value for x in devices.values()))

    def test_buzzer_opt_in(self):
        with Indicators(factory=FakeDevice) as outputs:
            self.assertNotIn("BUZZER",outputs.devices)


if __name__=="__main__":
    unittest.main()
