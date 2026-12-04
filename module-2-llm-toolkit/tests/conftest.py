from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sample_repo() -> Path:
    return ROOT / "sample_repo"
