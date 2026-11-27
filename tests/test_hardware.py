"""Independent diagnostics, not a calibrated fire detector."""
import argparse
import time
import config

def adc():
    import board
    import adafruit_ads1x15.ads1115 as ADS
    from adafruit_ads1x15.analog_in import AnalogIn
    dev = ADS.ADS1115(board.I2C(), address=config.ADS_ADDRESS)
    dev.gain = config.ADS_GAIN
    dev.data_rate = 860
    return AnalogIn(dev, ADS.P0), AnalogIn(dev, ADS.P1)

def dht():
    import board
    import adafruit_dht
    return adafruit_dht.DHT22(board.D4, use_pulseio=False)

def read_dht(dev):
    try:
        return f"T={dev.temperature:.1f} C RH={dev.humidity:.1f}%"
    except RuntimeError as e:
        return f"DHT RETRY: {e}"

def sharp_raw(channel):
    # With LED disabled this is an electrical diagnostic only.
    return f"SHARP_LED_OFF_ADC={channel.voltage:.3f} V (not dust)"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("test", choices=["i2c","ads1115","dht22","mq2","flame","sharp","all","camera"])
    args = p.parse_args()
    t = args.test
    if t == "i2c":
        import board
        bus = board.I2C()
        while not bus.try_lock():
            time.sleep(.05)
        try:
            print([hex(x) for x in bus.scan()])
        finally:
            bus.unlock()
        return
    if t == "camera":
        import subprocess
        subprocess.run(["fswebcam","-d","/dev/video0","-r","640x480","--no-banner","/tmp/smartfire-camera.jpg"],check=True)
        return
    if t == "sharp":
        _, ch = adc()
        while True:
            print(sharp_raw(ch), flush=True)
            time.sleep(1)
    sensor = flame = None
    try:
        if t in ("dht22","all"):
            sensor = dht()
        if t in ("mq2","ads1115","all"):
            a0,a1 = adc()
        if t in ("flame","all"):
            from gpiozero import DigitalInputDevice
            flame = DigitalInputDevice(config.FLAME_BCM, pull_up=False)
        while True:
            parts = []
            if sensor is not None:
                parts.append(read_dht(sensor))
            if t in ("mq2","all"):
                v = a0.voltage
                parts.append(f"MQ2_ADC={v:.3f} V estimated_AO={v/config.DIVIDER_RATIO:.3f} V (uncalibrated)")
            if t == "ads1115":
                parts.append(f"A0={a0.voltage:.3f} V A1={a1.voltage:.3f} V")
            if flame is not None:
                parts.append(f"FLAME_DO={int(flame.value)} (verify polarity)")
            if t == "all":
                parts.append(sharp_raw(a1))
            print(" | ".join(parts), flush=True)
            time.sleep(2.5 if sensor is not None else 1)
    finally:
        if sensor is not None:
            sensor.exit()
        if flame is not None:
            flame.close()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
