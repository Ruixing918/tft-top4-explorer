"""Read local credentials without printing or embedding them in source code."""

import os
from pathlib import Path


def get_api_key(env_file: Path = Path(".env")) -> str:
    """Prefer RIOT_API_KEY in the environment, otherwise read the local .env file."""
    key = os.environ.get("RIOT_API_KEY", "").strip()
    if key:
        return key
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.strip().partition("=")
            if separator and name.strip() == "RIOT_API_KEY":
                key = value.strip().strip("\"'")
                if key:
                    return key
    raise ValueError(
        "RIOT_API_KEY is missing. Add your development key to .env, "
        "or set the RIOT_API_KEY environment variable."
    )
