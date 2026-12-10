import json
import math
from collections import Counter
from pathlib import Path

import pytest


FULL_DATA = Path("data/events.jsonl")
SAMPLE_DATA = Path("tests/fixtures/mls_sample.jsonl")


@pytest.fixture(scope="module")
def events():
    # Use the complete dataset locally and the
    # committed sample in GitHub Actions.
    path = FULL_DATA if FULL_DATA.exists() else SAMPLE_DATA

    assert path.exists(), f"Missing test dataset: {path}"

    with path.open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def test_dataset_not_empty(events):
    assert len(events) > 0


def test_required_fields(events):
    required = {
        "event_id",
        "player_id",
        "team_id",
        "game_id",
        "minutes",
        "xg",
        "shots",
        "passes",
    }

    for event in events:
        missing = required - event.keys()
        assert not missing, f"Missing fields: {missing}"

        for field in required - {"minutes", "xg", "shots", "passes"}:
            assert event[field] not in (None, ""), (
                f"Invalid {field}: {event}"
            )


def test_unique_event_ids(events):
    ids = [event["event_id"] for event in events]

    duplicates = [
        key
        for key, count in Counter(ids).items()
        if count > 1
    ]

    assert not duplicates, f"Duplicate IDs: {duplicates[:5]}"



def test_valid_player_minutes(events):
    for event in events:
        minutes = float(event["minutes"])

        assert math.isfinite(minutes), (
            f"Non-finite minutes for {event['event_id']}"
        )

        assert minutes >= 0, (
            f"Negative minutes for {event['event_id']}"
        )



def test_nonnegative_football_statistics(events):
    for event in events:
        for field in ["xg", "shots", "passes"]:
            value = float(event[field])

            assert math.isfinite(value)
            assert value >= 0, (
                f"Invalid {field} for {event['event_id']}"
            )
