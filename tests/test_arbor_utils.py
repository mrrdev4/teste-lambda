import pytest

from arbor_utils import extract_arbor_info


def test_extract_arbor_info():
    info = extract_arbor_info("H|x\nD|1\nD|2\n", "f.txt", "W")
    assert info == {"token": "f.txt", "when": "W", "rows": 2}


def test_extract_arbor_info_without_body_raises():
    with pytest.raises(ValueError):
        extract_arbor_info("H|x\n", "f.txt", "W")
