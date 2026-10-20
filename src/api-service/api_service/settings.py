"""Configuration, all from environment variables (compose loads .env; nothing here is secret).

DATA_DIR         root of the shared data folder: /data in the container, ./data on a laptop
COMPILER_TIMEOUT seconds one `compiler pipeline` run may take before it is killed (default 120)
"""

import os
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", "./data"))


def outputs_dir() -> Path:
    return data_dir() / "outputs"


def compiler_timeout() -> float:
    return float(os.environ.get("COMPILER_TIMEOUT", "120"))
