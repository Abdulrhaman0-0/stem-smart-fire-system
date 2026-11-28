"""Experimental Sharp optical response using Pi 5 hardware PWM.
Run with sudo .venv/bin/python -m tests.test_sharp_led --confirm-wiring
Not a datasheet-timed ADC measurement; never use as calibrated PM or fire alarm.
"""
import argparse
from pathlib import Path
import signal
import statistics
import subprocess
import time
from tests.test_hardware import adc

def write(path, value):
    path.write_text(str(value))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-wiring", action="store_true")
    args = parser.parse_args()
    if not args.confirm_wiring:
        parser.error("Verify 150 ohm, 220 uF, NPN, base pull-down, common ground and ADC divider first.")
    model = Path("/proc/device-tree/model").read_text()
    if "Raspberry Pi 5" not in model:
        raise RuntimeError("Pi 5 only")
    chips = [p for p in Path("/sys/class/pwm").glob("pwmchip*")
             if "98000.pwm" in str((p / "device").resolve())]
    if len(chips) != 1:
        raise RuntimeError("RP1 PWM0 not found. Enable dtoverlay=pwm,pin=18,func=2 in boot config, reboot and inspect /sys/class/pwm.")
    chip = chips[0]
    if int((chip / "npwm").read_text()) < 3:
        raise RuntimeError("PWM channel 2 unavailable")
    channel = chip / "pwm2"
    if channel.exists():
        raise RuntimeError("PWM channel 2 already exported; refusing to change an existing output")
    _, analog = adc()
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    exported = False
    try:
        subprocess.run(["pinctrl", "get", "18"], check=True)
        state = subprocess.check_output(["pinctrl", "get", "18"], text=True)
        if "PWM0_CHAN2" not in state:
            raise RuntimeError("GPIO18 not muxed to PWM0_CHAN2; verify overlay and reboot")
        write(chip / "export", 2)
        exported = True
        for _ in range(50):
            if (channel / "enable").exists():
                break
            time.sleep(.02)
        write(channel / "enable", 0)
        write(channel / "duty_cycle", 0)
        write(channel / "period", 10000000)
        write(channel / "polarity", "normal")
        print("LED OFF baseline:", flush=True)
        for _ in range(3):
            print(f"OFF_ADC={analog.voltage:.4f} V", flush=True)
            time.sleep(.3)
        write(channel / "duty_cycle", 320000)
        write(channel / "enable", 1)
        print("LED pulsed: 100 Hz, 320 us nominal. Asynchronous ADC diagnostic ONLY.", flush=True)
        end = time.monotonic() + 30
        while time.monotonic() < end:
            samples = [analog.voltage for _ in range(64)]
            print(f"SHARP_PULSE_ADC mean={statistics.mean(samples):.4f} V min={min(samples):.4f} V max={max(samples):.4f} V", flush=True)
            time.sleep(.5)
    finally:
        if exported:
            try:
                write(channel / "duty_cycle", 0)
                write(channel / "enable", 0)
            finally:
                subprocess.run(["pinctrl", "set", "18", "op", "dl"], check=False)
                write(chip / "unexport", 2)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
