"""Shared paths for the kit's tests."""

from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def kit():
    return KIT
