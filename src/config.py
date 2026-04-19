from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]


def get_data_path() -> Path:
    env_value = os.getenv("GMAO_DATA_PATH")
    if env_value:
        return Path(env_value)
    return BASE_DIR / "data" / "gmao_data.csv"


def get_alert_output_dir() -> Path:
    env_value = os.getenv("GMAO_ALERTS_DIR")
    if env_value:
        return Path(env_value)
    return BASE_DIR / "outputs" / "alerts"


RECENT_WINDOW_DAYS = 7
BASELINE_WINDOW_DAYS = 30

# Rule thresholds for drift detection.
MTBF_DROP_THRESHOLD = 0.20
MTTR_RISE_THRESHOLD = 0.30
INTERVENTION_RISE_THRESHOLD = 0.40
AVAILABILITY_WARNING_THRESHOLD = 90.0
AVAILABILITY_CRITICAL_THRESHOLD = 85.0
