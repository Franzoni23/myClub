import pytest

from myclub.clube import Clube


@pytest.fixture
def clube(tmp_path):
    return Clube.em_pasta(tmp_path)
