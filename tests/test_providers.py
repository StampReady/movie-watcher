import pytest

from watcher.providers import CATEGORIES, parse_providers


def test_extracts_provider_names_for_requested_region():
    payload = {
        "id": 693134,
        "results": {
            "US": {
                "link": "https://www.themoviedb.org/movie/693134/watch",
                "flatrate": [{"provider_id": 8, "provider_name": "Netflix"}],
            }
        },
    }

    assert parse_providers(payload, "US")["flatrate"] == {"Netflix"}


def test_ignores_regions_other_than_the_one_requested():
    payload = {
        "results": {
            "GB": {"flatrate": [{"provider_name": "Sky Go"}]},
            "US": {"flatrate": [{"provider_name": "Netflix"}]},
        }
    }

    assert parse_providers(payload, "US")["flatrate"] == {"Netflix"}


def test_returns_empty_categories_when_region_absent():
    payload = {"results": {"GB": {"flatrate": [{"provider_name": "Sky Go"}]}}}

    result = parse_providers(payload, "US")

    assert result == {category: set() for category in CATEGORIES}


def test_captures_free_and_ad_supported_tiers():
    payload = {
        "results": {
            "US": {
                "free": [{"provider_name": "Tubi"}],
                "ads": [{"provider_name": "Pluto TV"}],
            }
        }
    }

    result = parse_providers(payload, "US")

    assert result["free"] == {"Tubi"}
    assert result["ads"] == {"Pluto TV"}


def test_link_key_is_not_treated_as_a_provider_category():
    payload = {"results": {"US": {"link": "https://example.com"}}}

    assert "link" not in parse_providers(payload, "US")


def test_region_lookup_is_case_insensitive():
    payload = {"results": {"US": {"buy": [{"provider_name": "Apple TV"}]}}}

    assert parse_providers(payload, "us")["buy"] == {"Apple TV"}


def test_provider_entries_missing_a_name_are_skipped():
    payload = {
        "results": {
            "US": {"rent": [{"provider_id": 2}, {"provider_name": "Amazon Video"}]}
        }
    }

    assert parse_providers(payload, "US")["rent"] == {"Amazon Video"}
