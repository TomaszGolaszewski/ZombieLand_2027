import json

import numpy as np
import pytest

from zombieland import config
from zombieland.records import add_record, load_records, map_key
from zombieland.ui import format_time


def test_records_are_sorted_limited_and_separate(records_file):
    for time in range(config.RECORDS_PER_MAP):
        add_record(records_file, "a", time * 10.0, "2027-01-01")
    entries, place = add_record(records_file, "a", 45.0, "2027-01-02")
    assert place == 5
    assert [entry["time"] for entry in entries] == [90, 80, 70, 60, 50, 45, 40, 30, 20, 10]
    assert add_record(records_file, "a", 10.0, "2027-01-03") == (entries, None)
    assert add_record(records_file, "b", 1.0, "2027-01-03")[1] == 0
    assert load_records(records_file)["a"] == entries
    assert list(records_file.parent.iterdir()) == [records_file]


@pytest.mark.parametrize(
    "text", ["{", "[]", '{"a": 1}', '{"a": [{"time": "x", "date": "y"}]}', "\x00\xff"]
)
def test_a_corrupt_file_is_set_aside(records_file, text):
    records_file.write_bytes(text.encode("latin-1"))
    assert load_records(records_file) == {}
    assert not records_file.exists()
    backup = records_file.with_name("records.json.bak")
    assert backup.read_bytes() == text.encode("latin-1")
    add_record(records_file, "a", 5.0, "2027-01-01")
    assert json.loads(records_file.read_text()) == {"a": [{"time": 5.0, "date": "2027-01-01"}]}


def test_an_edited_map_has_a_new_key():
    tiles = np.zeros((2, 3), dtype=np.uint8)
    keys = {map_key("a", tiles), map_key("b", tiles), map_key("a", tiles.T), map_key("a", tiles + 3)}
    assert len(keys) == 4
    assert map_key("a", tiles) == map_key("a", tiles.copy())


def test_format_time():
    times = [0, 0.3, 59.99, 60, 725.3]
    assert [format_time(time) for time in times] == ["0:00.0", "0:00.3", "0:59.9", "1:00.0", "12:05.3"]
