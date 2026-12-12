"""DHT22 via Linux IIO dht11 driver (GPIO4 overlay). No fabricated samples."""
from pathlib import Path


class KernelDHT:
    def __init__(self, root=Path("/sys/bus/iio/devices")):
        matches = []
        for path in Path(root).glob("iio:device*"):
            try:
                name = (path / "name").read_text().strip().lower()
            except OSError:
                continue
            if name.startswith("dht11") and all((path / f).is_file() for f in
                    ("in_temp_input", "in_humidityrelative_input")):
                matches.append(path)
        if len(matches) != 1:
            raise RuntimeError(f"Expected one DHT IIO device, found {len(matches)}. "
                               "Enable dtoverlay=dht11,gpiopin=4 and reboot.")
        self.path = matches[0]

    @property
    def temperature(self):
        return int((self.path / "in_temp_input").read_text().strip()) / 1000

    @property
    def humidity(self):
        return int((self.path / "in_humidityrelative_input").read_text().strip()) / 1000

    def exit(self):
        pass
