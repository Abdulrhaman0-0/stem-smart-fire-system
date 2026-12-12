import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from fusion import Fusion, read_vision

def row(state="NORMAL", flame=0):
    return dict(sensor_ai_state=state, flame_detected=flame,
                sharp_ai_status="out_of_range", sensor_ai_model="fallback")

def vision(active=False, smoke=0):
    return dict(age=0.5, active=active, fire=0.9 if active else 0, smoke=smoke)

class FusionTests(unittest.TestCase):
    def test_flame_overrides_normal_ai(self):
        self.assertEqual(Fusion().update(row(flame=1),vision())["fusion_state"],"FIRE")
    def test_sensor_only_is_warning(self):
        self.assertEqual(Fusion().update(row("FIRE"),vision())["fusion_state"],"WARNING")
    def test_camera_only_is_warning(self):
        self.assertEqual(Fusion().update(row(),vision(True))["fusion_state"],"WARNING")
    def test_agreement(self):
        self.assertEqual(Fusion().update(row("FIRE"),vision(True))["fusion_state"],"FIRE")
    def test_smoke(self):
        self.assertEqual(Fusion().update(row(),vision(smoke=.8))["fusion_state"],"WARNING")
    def test_missing_vision(self):
        self.assertEqual(Fusion().update(row(),None)["fusion_state"],"FAULT")
    def test_fallback_normal_degraded(self):
        result=Fusion().update(row(),vision())
        self.assertEqual(result["fusion_state"],"NORMAL")
        self.assertTrue(result["fusion_degraded"])
    def test_recovery(self):
        f=Fusion()
        f.update(row(flame=1),vision())
        self.assertEqual(f.update(row(),None)["fusion_state"],"FIRE")
        for _ in range(2):
            self.assertEqual(f.update(row(),vision())["fusion_state"],"FIRE")
        self.assertEqual(f.update(row(),vision())["fusion_state"],"NORMAL")
    def test_stale(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"status.json"
            p.write_text(json.dumps(dict(monotonic_s=10,event="STATUS",
                fire_active=False,fire_confidence=0,smoke_confidence=0)))
            self.assertIsNotNone(read_vision(p,now=12))
            self.assertIsNone(read_vision(p,now=17))
            self.assertIsNone(read_vision(p,now=9))

if __name__=="__main__":
    unittest.main()
