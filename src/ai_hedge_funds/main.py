from __future__ import annotations

from ai_hedge_funds.config import Settings


def main() -> None:
    settings = Settings.from_env()
    print("AI Hedge Funds")
    print(f"Environment: {settings.app_env}")
    print(f"Log level: {settings.log_level}")
    print(f"Data dir: {settings.data_dir}")


if __name__ == "__main__":
    main()
