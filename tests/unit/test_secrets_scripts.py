from __future__ import annotations

from scripts.with_secrets import main, to_env


def test_secret_names_map_to_settings_env() -> None:
    env = to_env(
        {"groq_api_key": "k1", "upstox_analytics_token": "t", "gemini_api_key": "", "sops": {}}
    )
    assert env == {"TRADEASSIST_GROQ_API_KEY": "k1", "TRADEASSIST_UPSTOX_ANALYTICS_TOKEN": "t"}


def test_runner_needs_a_command() -> None:
    assert main(["with_secrets.py"]) == 2
