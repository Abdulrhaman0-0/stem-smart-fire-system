"""Independent output tests. Never attach a pump/load during relay tests."""
import argparse
import signal
from time import sleep

from gpiozero import OutputDevice
import config


def stop(_signum, _frame):
    raise KeyboardInterrupt


def pulse(name, pin, active_high, duration):
    print(f"{name}: BCM{pin}, active-{'HIGH' if active_high else 'LOW'}", flush=True)
    with OutputDevice(pin, active_high=active_high, initial_value=False) as device:
        try:
            print(f"{name}: OFF", flush=True)
            sleep(1)
            print(f"{name}: ON for {duration:.1f}s", flush=True)
            device.on()
            sleep(duration)
        finally:
            device.off()
            print(f"{name}: OFF", flush=True)
        sleep(0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["leds", "green", "yellow", "red", "blue", "buzzer", "relay"])
    parser.add_argument("--active", choices=["high", "low"])
    parser.add_argument("--confirm-load-disconnected", action="store_true")
    args = parser.parse_args()
    if args.target in ("buzzer", "relay") and args.active is None:
        parser.error("Specify the module's verified trigger polarity with --active high or low.")
    if args.target == "relay" and not args.confirm_load_disconnected:
        parser.error("Disconnect the pump/load and pass --confirm-load-disconnected.")
    signal.signal(signal.SIGTERM, stop)
    leds = {"green": config.GREEN_LED_BCM, "yellow": config.YELLOW_LED_BCM,
            "red": config.RED_LED_BCM, "blue": config.BLUE_LED_BCM}
    try:
        if args.target == "leds":
            for name, pin in leds.items():
                pulse(name, pin, True, 2)
        elif args.target in leds:
            pulse(args.target, leds[args.target], True, 2)
        else:
            pin = config.BUZZER_BCM if args.target == "buzzer" else config.RELAY_BCM
            pulse(args.target, pin, args.active == "high", 1)
    except KeyboardInterrupt:
        print("Stopped. Verify the modules are OFF.", flush=True)
    else:
        print("Test complete. Verify the modules are OFF.", flush=True)


if __name__ == "__main__":
    main()
