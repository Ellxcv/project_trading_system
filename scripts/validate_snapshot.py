import sys

from mt5_market_engine.cli import main

path = sys.argv[1] if len(sys.argv) > 1 else "data/snapshots/latest.json"
raise SystemExit(main(["validate", path]))

