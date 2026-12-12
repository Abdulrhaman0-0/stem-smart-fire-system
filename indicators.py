"""Demo indicators only. Relay and pump are never initialized here."""
from contextlib import ExitStack
import config

LED_STATES = ("NORMAL", "WARNING", "FIRE", "FAULT")


def indicator_values(row):
    state = row.get("fusion_state", "FAULT")
    if state not in (*LED_STATES, "WARMUP"):
        state = "FAULT"
    # Keep a retained hazard visible even when a required source is lost.
    core_fault = (row.get("sensor_ai_state") == "FAULT" or
                  row.get("flame_detected") not in (0, 1) or
                  row.get("vision_age_s") is None)
    return {**{s: state == s for s in LED_STATES},
            "FAULT": state in ("FAULT", "WARMUP") or core_fault,
            "BUZZER": state == "FIRE"}


class Indicators:
    def __init__(self, buzzer_active=None, factory=None):
        if buzzer_active not in (None, "high", "low"):
            raise ValueError("Specify verified buzzer polarity")
        self.buzzer_active = buzzer_active
        self.factory = factory
        self.stack = ExitStack()
        self.devices = {}

    def __enter__(self):
        if self.factory is None:
            from gpiozero import OutputDevice
            self.factory = OutputDevice
        try:
            for state, pin in config.STATUS_LED_BCM.items():
                self.devices[state] = self.stack.enter_context(
                    self.factory(pin, active_high=True, initial_value=False))
            if self.buzzer_active is not None:
                self.devices["BUZZER"] = self.stack.enter_context(
                    self.factory(config.BUZZER_BCM,
                                 active_high=self.buzzer_active == "high",
                                 initial_value=False))
            self.update({"fusion_state": "WARMUP"})
        except BaseException:
            self.stack.close()
            raise
        return self

    def update(self, row):
        values = indicator_values(row)
        # Switch inactive outputs off first, then enable the requested ones.
        for desired in (False, True):
            for name, device in self.devices.items():
                if values[name] == desired:
                    (device.on if desired else device.off)()

    def __exit__(self, *exc):
        try:
            for device in self.devices.values():
                device.off()
        finally:
            self.stack.close()
