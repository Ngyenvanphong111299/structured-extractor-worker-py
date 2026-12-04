import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> None:
    from structured_extractor.config import clear_settings_cache

    clear_settings_cache()
    yield
    clear_settings_cache()
