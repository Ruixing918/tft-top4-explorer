"""Check boundaries, counting semantics, and rejection of incomplete match data."""

import pytest

from tft_explorer.models import DataQualityError, parse_ranked_match


def test_fourth_counts_as_top_four_but_fifth_does_not(ranked_match):
    records = parse_ranked_match(ranked_match)
    assert len(records) == 8
    assert records[3].top_four is True
    assert records[4].top_four is False
    assert sum(record.top_four for record in records) == 4


def test_repeated_equipment_counts_once_per_final_board(ranked_match):
    records = parse_ranked_match(ranked_match)
    assert records[0].items == frozenset({"TEST_Item"})
    # The three item copies must not turn eight player observations into 24.
    assert sum("TEST_Item" in record.items for record in records) == 8


def test_inactive_and_omitted_zero_traits_are_excluded(ranked_match):
    assert parse_ranked_match(ranked_match)[0].active_traits == frozenset({"TEST_Active"})


@pytest.mark.parametrize("field", ["traits", "units"])
def test_missing_board_data_is_rejected_instead_of_counted_as_absence(ranked_match, field):
    del ranked_match["info"]["participants"][0][field]
    with pytest.raises(DataQualityError, match="Missing or empty"):
        parse_ranked_match(ranked_match)


def test_duplicate_placement_invalidates_the_match(ranked_match):
    ranked_match["info"]["participants"][7]["placement"] = 4
    with pytest.raises(DataQualityError, match="exactly once"):
        parse_ranked_match(ranked_match)


@pytest.mark.parametrize("placement", [0, 9, True, "4"])
def test_invalid_rank_is_not_silently_coerced(ranked_match, placement):
    ranked_match["info"]["participants"][0]["placement"] = placement
    with pytest.raises(DataQualityError, match="integer"):
        parse_ranked_match(ranked_match)


def test_non_ranked_queue_cannot_pollute_ranked_statistics(ranked_match):
    ranked_match["info"]["queue_id"] = 1160
    with pytest.raises(DataQualityError, match="standard-ranked"):
        parse_ranked_match(ranked_match)


def test_numeric_only_equipment_is_not_treated_as_no_equipment(ranked_match):
    unit = ranked_match["info"]["participants"][0]["units"][0]
    unit.pop("itemNames")
    unit["items"] = [123]
    with pytest.raises(DataQualityError, match="mapping"):
        parse_ranked_match(ranked_match)
