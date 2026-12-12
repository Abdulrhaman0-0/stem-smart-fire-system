"""Hardware-free tests of ONNX worker and fusion interface."""
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fusion import Fusion, read_vision
from vision.onnx_worker import FireTracker, publish


class ONNXFusionTests(unittest.TestCase):
    def test_confirmation_and_recovery(self):
        tracker = FireTracker()
        self.assertEqual(tracker.update(True), "STATUS")
        self.assertFalse(tracker.active)
        self.assertEqual(tracker.update(True), "FIRE_DETECTED")
        self.assertTrue(tracker.active)
        self.assertEqual(tracker.update(False), "STATUS")
        self.assertEqual(tracker.update(False), "STATUS")
        self.assertEqual(tracker.update(False), "FIRE_CLEARED")
        self.assertFalse(tracker.active)

    def test_status_and_shutdown(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"status.json"
            publish(path, "STATUS", fire_active=True, fire_confidence=.8,
                    smoke_confidence=.1, capture_monotonic_s=time.monotonic())
            v = read_vision(path)
            self.assertIsNotNone(v)
            self.assertTrue(v["active"])
            r = Fusion().update(dict(sensor_ai_state="FIRE", flame_detected=0,
                     sharp_ai_status="out_of_range", sensor_ai_model="fallback"),v)
            self.assertEqual(r["fusion_state"],"FIRE")
            publish(path, "STOPPED")
            self.assertIsNone(read_vision(path))

    def test_stale_capture_with_fresh_publish(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"status.json"
            publish(path,"STATUS",fire_active=False,fire_confidence=0,
                    smoke_confidence=0,capture_monotonic_s=time.monotonic()-7)
            self.assertIsNone(read_vision(path))


if __name__ == "__main__":
    unittest.main()
