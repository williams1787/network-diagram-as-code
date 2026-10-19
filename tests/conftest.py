from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "contoso"


@pytest.fixture
def example_yaml():
    return EXAMPLE / "network.yaml"


@pytest.fixture
def example_lldp():
    return EXAMPLE / "lldp-neighbours.csv"


@pytest.fixture
def example_dir():
    return EXAMPLE
