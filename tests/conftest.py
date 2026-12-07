"""Synthetic, hand-checkable match data for offline tests, never research data."""

import pytest


@pytest.fixture
def ranked_match():
    """Eight distinct placements; repeated items and inactive traits are intentional."""
    return {
        "metadata": {"match_id": "NA1_TEST_ONLY"},
        "info": {
            "queue_id": 1100,
            "tft_set_number": 0,
            "game_version": "SYNTHETIC_TEST_VERSION",
            "participants": [
                {
                    "placement": placement,
                    "traits": [
                        {"name": "TEST_Active", "tier_current": 1},
                        {"name": "TEST_Inactive", "tier_current": 0},
                        {"name": "TEST_OmittedZero"},
                    ],
                    "units": [
                        {"character_id": "TEST_UnitA", "itemNames": ["TEST_Item", "TEST_Item"]},
                        {"character_id": "TEST_UnitB", "itemNames": ["TEST_Item"]},
                    ],
                }
                for placement in range(1, 9)
            ],
        },
    }
