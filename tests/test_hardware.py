#!/usr/bin/env python3
"""Run each Raspberry Pi hardware diagnostic independently.

Usage: python -m tests.test_hardware [i2c|bme280|ads1115|mq2|flame|sharp|camera]
Ctrl-C to exit continuous diagnostics. No outputs or actuators are driven.
"""
import argparse
import shutil
import subprocess
import time

import config


def i2c_bus():
    import board
    return board.I2C()


def test_i2c():
    bus = i2c_bus()
    while not bus.try_lock():
        time.sleep(0.05)
    try:
        addresses = bus.scan()
    finally:
        bus.unlock()
    print("I2C addresses:", ", ".join(hex(x) for x in addresses) or "(none)")
    print("Expect ADS1115 at 0x48; BME280 often 0x76 or 0x77.")


def test_bme280():
    import adafruit_bme280.basic as bme280
    bus = i2c_bus()
    device = None
    for addr in (0x76, 0x77):
        try:
            device = bme280.Adafruit_BME280_I2C(bus, address=addr)
            print(f"BME280 found at {hex(addr)}")
            break
        except (ValueError, OSError, RuntimeError):
            pass
    if device is None:
        raise RuntimeError("BME280 not detected at 0x76/0x77. Verify module is BME280 (not BMP280), I2C wiring and supply.")
    while True:
        print(f"T={device.temperature:.2f} C  RH={device.relative_humidity:.1f}%  P={device.pressure:.1f} hPa")
        time.sleep(1)


def adc_channel(index):
    import adafruit_ads1x15.ads1115 as ADS
    from adafruit_ads1x15.analog_in import AnalogIn
    if index not in (0, 1, 2, 3):
        raise ValueError("ADS channel must be 0..3")
    adc = ADS.ADS1115(i2c_bus(), address=config.ADS_ADDRESS)
    adc.gain = config.ADS_GAIN
    return AnalogIn(adc, (ADS.P0, ADS.P1, ADS.P2, ADS.P3)[index])


def stream_voltage(title, index):
    channel = adc_channel(index)
    print(f"{title}: ADS A{index} (ADC PIN voltage, not original 5 V sensor voltage)")
    while True:
        print(f"{title}: {channel.voltage:.3f} V  raw={channel.value}")
        time.sleep(0.5)


def test_flame():
    from gpiozero import DigitalInputDevice
    print(f"Reading flame module D0 on GPIO{config.FLAME_BCM}. Value polarity depends on module.")
    with DigitalInputDevice(config.FLAME_BCM, pull_up=False) as inp:
        while True:
            print(f"Flame digital level: {int(inp.value)} (calibrate active-low/high)")
            time.sleep(0.25)


def test_sharp():
    print("WARNING: Sharp GP2Y1014AU0F needs precisely timed LED drive and sampled analog voltage.")
    print("ADS1115 cannot guarantee the required 280 us sample timing.")
    print("This is ONLY an ADC voltage/wiring diagnostic; do NOT treat readings as dust or PM2.5.")
    stream_voltage("SHARP_UNCALIBRATED", config.SHARP_CHANNEL)


def test_camera():
    command = shutil.which("rpicam-still") or shutil.which("libcamera-still")
    if not command:
        raise RuntimeError("Camera command missing. Check Raspberry Pi OS camera packages.")
    subprocess.run([command, "--nopreview", "-t", "1500", "-o", "/tmp/smartfire-camera-test.jpg"], check=True)
    print("Camera image saved: /tmp/smartfire-camera-test.jpg")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("test", choices=["i2c", "bme280", "ads1115", "mq2", "flame", "sharp", "camera"])
    args = p.parse_args()
    try:
        if args.test == "i2c":
            test_i2c()
        elif args.test == "bme280":
            test_bme280()
        elif args.test == "ads1115":
            test_i2c()
            stream_voltage("ADS_A0", 0)
        elif args.test == "mq2":
            print("MQ-2: warm up sensor first. ADC voltage is NOT calibrated gas ppm.")
            stream_voltage("MQ2_UNCALIBRATED", config.MQ2_CHANNEL)
        elif args.test == "flame":
            test_flame()
        elif args.test == "sharp":
            test_sharp()
        else:
            test_camera()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
