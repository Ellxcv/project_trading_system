from mt5_market_engine.cli import main

raise SystemExit(
    main(
        [
            "replay",
            "--config",
            "config/active.toml",
            "--snapshot",
            "data/snapshots/latest.json",
            "--bars",
            "50",
        ]
    )
)
