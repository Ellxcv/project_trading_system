import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mt5_market_engine.config import load_settings


class ConfigTests(unittest.TestCase):
    def test_loads_toml_and_environment_credentials(self) -> None:
        content = b"""[mt5]\nterminal_path="C:/MT5/terminal64.exe"\n[market]\nsymbol="TEST"\ntimeframes=["M1"]\ntick_window_seconds=30\nhistory_days=5\nhistory_limit=10\n[market.candle_counts]\nM1=25\n[storage]\nroot="var"\n"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            with patch.dict(os.environ, {"MT5_LOGIN": "12345", "MT5_SERVER": "Demo"}, clear=True):
                settings = load_settings(path)
        self.assertEqual(settings.market.symbol, "TEST")
        self.assertEqual(settings.market.candle_counts["M1"], 25)
        self.assertEqual(settings.credentials.login, 12345)
        self.assertEqual(settings.credentials.server, "Demo")
        self.assertEqual(settings.credentials.terminal_path, "C:/MT5/terminal64.exe")

    def test_environment_terminal_path_overrides_config(self) -> None:
        content = b"""[mt5]\nterminal_path="C:/config/terminal64.exe"\n[market]\ntimeframes=["M1"]\n[market.candle_counts]\nM1=25\n"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            with patch.dict(os.environ, {"MT5_TERMINAL_PATH": "C:/env/terminal64.exe"}, clear=True):
                settings = load_settings(path)
        self.assertEqual(settings.credentials.terminal_path, "C:/env/terminal64.exe")


if __name__ == "__main__":
    unittest.main()
