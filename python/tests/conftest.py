import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from gesture_os import HandModel

@pytest.fixture(scope="session")
def model():
    return HandModel()
