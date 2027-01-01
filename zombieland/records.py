"""The longest survival times of each map, kept in a JSON file."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np

from zombieland import config

# Map key -> entries like {"time": 83.4, "date": "2027-01-31"}, longest time first.
Records = dict[str, list[dict]]


def map_key(map_name: str, tiles: np.ndarray) -> str:
    """Identify a map by file name and contents, so an edited map starts a new table."""
    digest = hashlib.sha256(f"{tiles.shape}".encode() + tiles.tobytes()).hexdigest()
    return f"{map_name}:{digest[:16]}"


def load_records(path: Path) -> Records:
    """Read all tables. A corrupt file is renamed to *.bak and counts as empty."""
    try:
        text = path.read_bytes()
    except FileNotFoundError:
        return {}
    try:
        records = json.loads(text)
        if _is_valid(records):
            return records
    except (ValueError, RecursionError):
        pass
    os.replace(path, f"{path}.bak")
    return {}


def add_record(path: Path, key: str, time: float, date: str) -> tuple[list[dict], int | None]:
    """Save a result if it is good enough. Returns the map's table and the place, from 0."""
    records = load_records(path)
    entries = records.setdefault(key, [])
    place = sum(entry["time"] >= time for entry in entries)
    if place >= config.RECORDS_PER_MAP:
        return entries, None
    entries.insert(place, {"time": time, "date": date})
    del entries[config.RECORDS_PER_MAP :]
    temporary = Path(f"{path}.tmp")
    temporary.write_text(json.dumps(records, indent=1), encoding="utf-8")
    os.replace(temporary, path)
    return entries, place


def _is_valid(records: object) -> bool:
    """Does the parsed JSON have the structure of Records?"""
    return isinstance(records, dict) and all(
        isinstance(entries, list)
        and all(
            isinstance(entry, dict)
            and isinstance(entry.get("time"), (int, float))
            and isinstance(entry.get("date"), str)
            for entry in entries
        )
        for entries in records.values()
    )
