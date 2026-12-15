"""Fail-safe demonstration pump relay controller.

The relay is OFF unless explicitly enabled. It is ON only while the fused
system state is FIRE. This is a supervised school prototype, not a certified
fire-suppression controller.
"""
from contextlib import ExitStack

import config


def pump_requested(row):
    """Return True only for an explicit fused FIRE state."""
    return row.get("fusion_state") == "FIRE"


class PumpRelay:
    def __init__(self, enabled=False, active_high=None, factory=None):
        if active_high not in (None, True, False):
            raise ValueError("active_high must be True, False, or None")
        if enabled and active_high is None:
            raise ValueError("Relay polarity must be explicitly verified")
        self.enabled = bool(enabled)
        self.active_high = active_high
        self.factory = factory
        self.stack = ExitStack()
        self.device = None

    def __enter__(self):
        if not self.enabled:
            return self
        if self.factory is None:
            from gpiozero import OutputDevice
            self.factory = OutputDevice
        try:
            self.device = self.stack.enter_context(
                self.factory(
                    config.RELAY_BCM,
                    active_high=self.active_high,
                    initial_value=False,
                )
            )
            self.device.off()
        except BaseException:
            self.stack.close()
            raise
        return self

    def update(self, row):
        if self.device is None:
            return
        if pump_requested(row):
            self.device.on()
        else:
            self.device.off()

    def __exit__(self, *exc):
        try:
            if self.device is not None:
                self.device.off()
        finally:
            self.stack.close()
