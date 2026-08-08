import pytest

from watcher.resolve import TitleNotFound, pick_match

DUNE_1984 = {"id": 841, "title": "Dune", "release_date": "1984-12-14"}
DUNE_2021 = {"id": 438631, "title": "Dune", "release_date": "2021-09-15"}
DUNE_PART_TWO = {"id": 693134, "title": "Dune: Part Two", "release_date": "2024-02-27"}


def test_single_result_is_selected():
    assert pick_match([DUNE_2021], "Dune")["id"] == 438631


def test_no_results_raises_rather_than_returning_none():
    with pytest.raises(TitleNotFound):
        pick_match([], "Nonexistent Movie")


def test_year_disambiguates_between_remakes():
    assert pick_match([DUNE_1984, DUNE_2021], "Dune", year=1984)["id"] == 841
    assert pick_match([DUNE_1984, DUNE_2021], "Dune", year=2021)["id"] == 438631


def test_exact_title_match_beats_earlier_partial_match():
    """TMDB relevance can rank a sequel above the film actually named."""
    results = [DUNE_PART_TWO, DUNE_2021]

    assert pick_match(results, "Dune")["id"] == 438631


def test_exact_match_is_case_and_whitespace_insensitive():
    assert pick_match([DUNE_2021], "  dune  ")["id"] == 438631


def test_falls_back_to_first_result_when_nothing_matches_exactly():
    assert pick_match([DUNE_PART_TWO], "Dune Part 2")["id"] == 693134


def test_requested_year_absent_from_results_raises():
    """Silently returning the wrong film is worse than reporting the miss."""
    with pytest.raises(TitleNotFound):
        pick_match([DUNE_1984, DUNE_2021], "Dune", year=1999)


def test_results_missing_release_date_do_not_crash_year_matching():
    unreleased = {"id": 999, "title": "Dune", "release_date": ""}

    assert pick_match([unreleased, DUNE_2021], "Dune", year=2021)["id"] == 438631


def test_exact_title_and_year_together_outrank_exact_title_alone():
    assert pick_match([DUNE_1984, DUNE_2021], "Dune", year=2021)["id"] == 438631
