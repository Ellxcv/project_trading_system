import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mt5_market_engine.config import StructureSettings, load_settings
from mt5_market_engine.exceptions import ConfigurationError


class ConfigTests(unittest.TestCase):
    def test_default_pivot_windows_match_approved_timeframe_settings(self) -> None:
        settings = StructureSettings()
        expected = {
            "M1": (10, 10),
            "M5": (6, 6),
            "M15": (3, 3),
            "H1": (5, 5),
            "H4": (3, 3),
        }
        for timeframe, values in expected.items():
            pivot = settings.pivot_for(timeframe)
            self.assertEqual((pivot.left_bars, pivot.right_bars), values)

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

    def test_loads_chatgpt_handoff_settings(self) -> None:
        content = b"""[market]
timeframes=["M1"]
[market.candle_counts]
M1=25
[chatgpt_handoff]
heartbeat_minutes=15
payload_mode="focused"
include_recent_pivots=7
browser_channel="chrome"
browser_profile_dir=".runtime/test-profile"
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            settings = load_settings(path)
        self.assertEqual(settings.chatgpt_handoff.heartbeat_minutes, 15)
        self.assertEqual(settings.chatgpt_handoff.include_recent_pivots, 7)
        self.assertEqual(settings.chatgpt_handoff.maximum_prompt_characters, 60000)
        self.assertEqual(settings.chatgpt_handoff.browser_channel, "chrome")
        self.assertEqual(
            settings.chatgpt_handoff.browser_profile_dir,
            Path(".runtime/test-profile"),
        )

    def test_rejects_untrusted_chatgpt_hostname(self) -> None:
        content = b"""[market]
timeframes=["M1"]
[market.candle_counts]
M1=25
[chatgpt_handoff]
chatgpt_url="https://chatgpt.com.example.invalid/"
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            with self.assertRaises(ConfigurationError):
                load_settings(path)

    def test_rejects_unknown_browser_channel(self) -> None:
        content = b"""[market]
timeframes=["M1"]
[market.candle_counts]
M1=25
[chatgpt_handoff]
browser_channel="unknown-browser"
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_bytes(content)
            with self.assertRaises(ConfigurationError):
                load_settings(path)


if __name__ == "__main__":
    unittest.main()
