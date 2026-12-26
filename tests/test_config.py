import json

import pytest

from racer.config import load_components


def test_default_config():
    detector, controller = load_components()
    assert detector.config.bands == 10
    assert controller.config.max_throttle == 0.25


def test_load_config(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"control": {"max_throttle": 0.1}}))
    _, controller = load_components(path)
    assert controller.config.max_throttle == 0.1


def test_unknown_section(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"unknown": {}}')
    with pytest.raises(ValueError):
        load_components(path)

