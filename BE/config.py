import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"

DEFAULTS = {
    "OBD_PORT": "/dev/ttyUSB0" if os.name == "posix" else "COM3",
    "UPDATE_INTERVAL": 0.5,
    "SHOW_PRINTS": False,
    "LED_CONFIG": "motore",
    "RETENTION_DAYS": 30,
}
VALID_LED_CONFIG = {"acc", "gyr", "motore", "temp"}


def validate_config(data):
    """Returns a clean config dict with defaults, range checks and no unknown keys."""
    clean = dict(DEFAULTS)
    if not isinstance(data, dict):
        return clean

    port = data.get("OBD_PORT")
    if isinstance(port, str) and port.strip():
        clean["OBD_PORT"] = port.strip()

    interval = data.get("UPDATE_INTERVAL")
    if isinstance(interval, (int, float)) and not isinstance(interval, bool):
        clean["UPDATE_INTERVAL"] = min(10.0, max(0.05, float(interval)))

    show_prints = data.get("SHOW_PRINTS")
    if isinstance(show_prints, bool):
        clean["SHOW_PRINTS"] = show_prints

    led_config = data.get("LED_CONFIG")
    if isinstance(led_config, str) and led_config in VALID_LED_CONFIG:
        clean["LED_CONFIG"] = led_config

    retention_days = data.get("RETENTION_DAYS")
    if isinstance(retention_days, int) and not isinstance(retention_days, bool):
        clean["RETENTION_DAYS"] = min(3650, max(1, retention_days))

    return clean


class Config:
    def __init__(self):
        self.reload()

    def reload(self):
        """Loads or reloads the configuration from config.json."""
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            config_data = {}

        self.data = validate_config(config_data)
        self.UPDATE_INTERVAL = self.data["UPDATE_INTERVAL"]
        self.SHOW_PRINTS = self.data["SHOW_PRINTS"]
        self.LED_CONFIG = self.data["LED_CONFIG"]
        self.OBD_PORT = self.data["OBD_PORT"]
        self.RETENTION_DAYS = self.data["RETENTION_DAYS"]

        # Check if running on Raspberry Pi
        self.IS_RASPBERRY_PI = False
        if os.name == "posix":
            try:
                with open("/proc/cpuinfo", "r", encoding="utf-8") as f:
                    if "Raspberry Pi" in f.read():
                        self.IS_RASPBERRY_PI = True
            except OSError:
                pass


# Singleton instance
config = Config()
