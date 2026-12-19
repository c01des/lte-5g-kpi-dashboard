import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kpidash import data, kpi  # noqa: E402


@pytest.fixture(scope="session")
def sample():
    return data.generate(days=14, start="2026-01-05", seed=2026)


@pytest.fixture(scope="session")
def cfg():
    return kpi.load_config()
