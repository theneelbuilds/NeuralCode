"""Settings: real environment variables first, then the env file in neural-code's home."""

import os

from .home import HOME

ENV_FILE = HOME / "env"

if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

BASE_URL = os.environ["BASE_URL"]
API_KEY = os.environ["API_KEY"]
MODEL = os.environ.get("MODEL", "nex-agi/nex-n2.5-pro:free") # Change this to a better model

# How much room the model has, and how we spend it.
CONTEXT_WINDOW = int(
    os.environ.get("CONTEXT_WINDOW") or os.environ.get("CONTENT_WINDOW") or 128_000
)  # CONTENT_WINDOW is a legacy alias
COMPACT_AT = 0.85 # compact once the prompt crosses this much of the window
COMPACT_TO = 0.35 # and cut back to this much, so it does not retrigger soon