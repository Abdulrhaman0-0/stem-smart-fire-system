"""Sensor acquisition, adaptive AI, fusion and optional supervised outputs.

Sharp voltages are asynchronous diagnostic statistics, not calibrated PM.
The pump relay is OFF unless explicitly enabled with a verified polarity.
Run with verified wiring and Pi 5 PWM overlay; never run another hardware
test concurrently. No automatic fire labels or inference.
"""
import argparse
import csv
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import math
import signal
import statistics
import subprocess
import time
import uuid

import config

FIELDS = [
    "timestamp_utc", "episode_id", "condition", "sample_index",
    "elapsed_s", "acquisition_ms", "temperature_c", "humidity_pct",
    "mq2_adc_v", "mq2_estimated_ao_v", "sharp_adc_mean_v",
    "sharp_adc_min_v", "sharp_adc_peak_v", "sharp_estimated_ao_mean_v",
    "sharp_estimated_ao_peak_v", "sharp_sample_count", "flame_raw",
    "flame_detected", "errors"
]


def write(path, value):
    path.write_text(str(value))


@contextmanager
def sharp_pwm():
    model = Path("/proc/device-tree/model").read_text()
    if "Raspberry Pi 5" not in model:
        raise RuntimeError("Pi 5 only")
    state = subprocess.check_output(["pinctrl", "get", "18"], text=True)
    if "PWM0_CHAN2" not in state:
        raise RuntimeError("GPIO18 not muxed to PWM0_CHAN2; verify overlay and reboot")
    chips = [p for p in Path("/sys/class/pwm").glob("pwmchip*")
             if "98000.pwm" in str((p / "device").resolve())]
    if len(chips) != 1:
        raise RuntimeError("RP1 PWM0 not found")
    chip = chips[0]
    channel = chip / "pwm2"
    if int((chip / "npwm").read_text()) < 3 or channel.exists():
        raise RuntimeError("PWM channel 2 unavailable or already exported")
    write(chip / "export", 2)
    try:
        for _ in range(50):
            if (channel / "enable").exists():
                break
            time.sleep(.02)
        write(channel / "enable", 0)
        write(channel / "duty_cycle", 0)
        write(channel / "period", 10000000)
        write(channel / "polarity", "normal")
        write(channel / "duty_cycle", 320000)
        write(channel / "enable", 1)
        yield
    finally:
        # Attempt every cleanup operation, even when one fails.
        failures = []
        for name, action in [
            ("duty", lambda: write(channel / "duty_cycle", 0)),
            ("disable", lambda: write(channel / "enable", 0)),
            ("pin low", lambda: subprocess.run(
                ["pinctrl", "set", "18", "op", "dl"], check=True)),
            ("unexport", lambda: write(chip / "unexport", 2)),
        ]:
            try:
                action()
            except Exception as exc:
                failures.append(f"{name}: {exc}")
        if failures:
            raise RuntimeError("PWM cleanup failed; disconnect Sharp power: "
                               + "; ".join(failures))


def finite(value, low, high):
    value = float(value)
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"Invalid reading {value}")
    return value


def read_sensors(dht, mq2, sharp, flame):
    row = {}
    errors = []
    try:
        t = finite(dht.temperature, -40, 80)
        h = finite(dht.humidity, 0, 100)
        row.update(temperature_c=t, humidity_pct=h)
    except Exception as exc:
        errors.append(f"DHT22: {exc}")
    try:
        v = finite(mq2.voltage, 0, 3.3)
        row.update(mq2_adc_v=round(v, 5),
                   mq2_estimated_ao_v=round(v / config.DIVIDER_RATIO, 5))
    except Exception as exc:
        errors.append(f"MQ2: {exc}")
    try:
        samples = [finite(sharp.voltage, 0, 3.3) for _ in range(64)]
        mean, peak = statistics.mean(samples), max(samples)
        row.update(sharp_adc_mean_v=round(mean, 5),
                   sharp_adc_min_v=round(min(samples), 5),
                   sharp_adc_peak_v=round(peak, 5),
                   sharp_estimated_ao_mean_v=round(mean / config.DIVIDER_RATIO, 5),
                   sharp_estimated_ao_peak_v=round(peak / config.DIVIDER_RATIO, 5),
                   sharp_sample_count=len(samples))
    except Exception as exc:
        errors.append(f"Sharp: {exc}")
    try:
        raw = int(flame.value)
        row.update(flame_raw=raw,
                   flame_detected=int(raw == int(config.FLAME_ACTIVE_HIGH)))
    except Exception as exc:
        errors.append(f"Flame: {exc}")
    row["errors"] = " | ".join(errors)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-wiring", action="store_true")
    p.add_argument("--duration", type=float, default=60,
                   help="Seconds; zero runs until Ctrl+C")
    p.add_argument("--condition", default="unlabeled",
                   help="Operator note only, not a ground-truth fire label")
    p.add_argument("--output", type=Path, default=Path("data"))
    p.add_argument("--sensor-ai", action="store_true")
    p.add_argument("--sensor-ai-v2", action="store_true")
    p.add_argument("--sensor-ai-adaptive", action="store_true")
    p.add_argument("--experimental-dust-proxy", action="store_true")
    p.add_argument("--model", type=Path)
    p.add_argument("--fusion", action="store_true")
    p.add_argument("--vision-status", type=Path, default=Path("data/vision_status.json"))
    p.add_argument("--dht-backend", choices=["adafruit", "kernel"], default="adafruit")
    p.add_argument("--indicators", action="store_true", help="Enable demo LEDs from fusion state")
    p.add_argument("--buzzer-active", choices=["high", "low"], help="Enable buzzer using verified module polarity")
    p.add_argument("--enable-pump", action="store_true",
                   help="Enable supervised pump relay control (OFF except fused FIRE)")
    p.add_argument("--pump-relay-active", choices=["high", "low"],
                   help="Required verified relay trigger polarity when --enable-pump is used")
    p.add_argument("--firebase-sync", action="store_true",
                   help="Queue telemetry to Firebase Realtime Database in the background")
    p.add_argument("--telegram-alerts", action="store_true",
                   help="Send deduplicated state-change alerts through Telegram")
    args = p.parse_args()
    if args.indicators and not args.fusion:
        p.error("--indicators requires --fusion")
    if args.buzzer_active and not args.indicators:
        p.error("--buzzer-active requires --indicators")
    if args.enable_pump and not args.fusion:
        p.error("--enable-pump requires --fusion")
    if args.enable_pump and args.pump_relay_active is None:
        p.error("--enable-pump requires the verified --pump-relay-active high|low")
    if args.pump_relay_active and not args.enable_pump:
        p.error("--pump-relay-active requires --enable-pump")
    if args.firebase_sync and not args.fusion:
        p.error("--firebase-sync requires --fusion")
    if args.telegram_alerts and not args.fusion:
        p.error("--telegram-alerts requires --fusion")
    if args.fusion and not args.sensor_ai_adaptive:
        p.error("--fusion requires --sensor-ai-adaptive")
    if sum((args.sensor_ai, args.sensor_ai_v2, args.sensor_ai_adaptive)) > 1:
        p.error("Select only one sensor AI version")
    if args.experimental_dust_proxy and not args.sensor_ai:
        p.error("--experimental-dust-proxy requires --sensor-ai")
    ai = None
    fields = list(FIELDS)
    if args.sensor_ai:
        from sensor_ai import SensorAI, AI_FIELDS
        ai = SensorAI(args.model or Path("ai/fire_model.joblib"), args.experimental_dust_proxy)
        fields.extend(AI_FIELDS)
    elif args.sensor_ai_v2:
        from sensor_ai_v2 import SensorAI, AI_FIELDS
        ai = SensorAI(args.model or Path("ai/fire_model_v2.joblib"))
        fields.extend(AI_FIELDS)
    elif args.sensor_ai_adaptive:
        from sensor_ai_adaptive import SensorAI, AI_FIELDS
        ai = SensorAI(args.model or Path("ai/fire_model_adaptive.joblib"))
        fields.extend(AI_FIELDS)
    decision = None
    if args.fusion:
        from fusion import Fusion, FIELDS as FUSION_FIELDS, read_vision
        decision = Fusion()
        fields.extend(FUSION_FIELDS)
    if not args.confirm_wiring:
        p.error("Verify Sharp LED driver, divider and PWM waveform before proceeding.")
    if not math.isfinite(args.duration) or args.duration < 0:
        p.error("Duration must be finite and nonnegative.")
    import board
    import adafruit_ads1x15.ads1115 as ADS
    from adafruit_ads1x15.analog_in import AnalogIn
    from gpiozero import DigitalInputDevice

    def stop(_sig, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    episode = uuid.uuid4().hex
    path = args.output / f"sensors_{episode}.csv"
    args.output.mkdir(parents=True, exist_ok=True)
    print(f"CSV: {path}", flush=True)
    print("Sharp: experimental asynchronous statistics only; no calibrated PM output.", flush=True)
    print("Pump relay: enabled only by explicit --enable-pump; otherwise OFF.", flush=True)

    with ExitStack() as stack:
        indicators = None
        if args.indicators:
            from indicators import Indicators
            indicators = stack.enter_context(Indicators(args.buzzer_active))
        i2c = board.I2C()
        stack.callback(i2c.deinit)
        adc = ADS.ADS1115(i2c, address=config.ADS_ADDRESS)
        adc.gain = config.ADS_GAIN
        adc.data_rate = 860
        mq2 = AnalogIn(adc, config.MQ2_CHANNEL)
        sharp = AnalogIn(adc, config.SHARP_CHANNEL)
        if args.dht_backend == "kernel":
            from dht_kernel import KernelDHT
            dht = KernelDHT()
        else:
            import adafruit_dht
            dht = adafruit_dht.DHT22(board.D4, use_pulseio=False)
        print(f"DHT22 backend: {args.dht_backend}", flush=True)
        stack.callback(dht.exit)
        flame = stack.enter_context(DigitalInputDevice(config.FLAME_BCM, pull_up=False))
        handle = stack.enter_context(path.open("x", newline="", encoding="utf-8"))
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        handle.flush()
        stack.enter_context(sharp_pwm())
        cloud_sync = None
        if args.firebase_sync:
            from cloud_sync import FirebaseSync
            cloud_sync = stack.enter_context(FirebaseSync())
            print(f"Firebase sync enabled for device {cloud_sync.device_id}; "
                  "uploads run in the background with a local retry outbox.", flush=True)
        telegram_alerts = None
        if args.telegram_alerts:
            from telegram_alerts import TelegramAlerts
            telegram_alerts = stack.enter_context(TelegramAlerts())
            print(f"Telegram alerts enabled for device {telegram_alerts.device_id}; "
                  "state changes are queued in the background.", flush=True)
        pump_relay = None
        if args.enable_pump:
            from pump_relay import PumpRelay
            pump_relay = stack.enter_context(PumpRelay(
                enabled=True, active_high=(args.pump_relay_active == "high")))
            print(f"Pump relay enabled on BCM{config.RELAY_BCM}; "
                  f"trigger=active-{args.pump_relay_active.upper()}; "
                  "pump runs only for fused FIRE.", flush=True)
        started = time.monotonic()
        index = 0
        while not args.duration or time.monotonic() - started < args.duration:
            cycle = time.monotonic()
            stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
            index += 1
            row = read_sensors(dht, mq2, sharp, flame)
            row.update(timestamp_utc=stamp, episode_id=episode,
                       condition=args.condition, sample_index=index,
                       elapsed_s=round(cycle - started, 3),
                       acquisition_ms=round((time.monotonic() - cycle) * 1000, 1))
            if ai is not None:
                row.update(ai.predict(row))
            if decision is not None:
                row.update(decision.update(row, read_vision(args.vision_status)))
                if indicators is not None:
                    indicators.update(row)
                if pump_relay is not None:
                    pump_relay.update(row)
            if cloud_sync is not None:
                try:
                    cloud_sync.publish(row)
                except Exception as exc:
                    print(f"Firebase local queue error: {type(exc).__name__}", flush=True)
            if telegram_alerts is not None:
                try:
                    telegram_alerts.publish(row)
                except Exception as exc:
                    print(f"Telegram local queue error: {type(exc).__name__}", flush=True)
            writer.writerow(row)
            handle.flush()
            print(f"#{index} T={row.get('temperature_c', 'NA')} C "
                  f"RH={row.get('humidity_pct', 'NA')}% "
                  f"MQ2_AO={row.get('mq2_estimated_ao_v', 'NA')} V "
                  f"SHARP_MEAN_ADC={row.get('sharp_adc_mean_v', 'NA')} V "
                  f"SHARP_PEAK_ADC={row.get('sharp_adc_peak_v', 'NA')} V "
                  f"FLAME={row.get('flame_detected', 'NA')} "
                  f"| {row['errors'] or 'OK'}", flush=True)
            if ai is not None:
                print(f"  AI={row['sensor_ai_state']} candidate={row['sensor_ai_candidate']} "
                      f"score={row['sensor_ai_score']} samples={row['sensor_ai_samples']} "
                      f"OOD={row['sensor_ai_out_of_range']} "
                      f"MODEL={row.get('sensor_ai_model', '-')} SHARP={row.get('sharp_ai_status', '-')} "
                      f"| UNVALIDATED INPUT", flush=True)
            if decision is not None:
                print(f"  FUSION={row['fusion_state']} DEGRADED={row['fusion_degraded']} "
                      f"VISION_FIRE={row['vision_fire_active']} "
                      f"SMOKE={row['vision_smoke_confidence']} "
                      f"| {row['fusion_reason']}", flush=True)
            time.sleep(max(0, 2.1 - (time.monotonic() - cycle)))
    print(f"Saved {index} rows to {path}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. CSV rows already flushed.", flush=True)
