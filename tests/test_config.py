import pytest

from watcher.config import ConfigError, load_config


def write(tmp_path, text):
    path = tmp_path / "config.json"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_movies_and_region(tmp_path):
    path = write(tmp_path, '{"region": "GB", "movies": [{"title": "Dune"}]}')

    config = load_config(path)

    assert config["region"] == "GB"
    assert config["movies"][0]["title"] == "Dune"


def test_region_defaults_to_us(tmp_path):
    config = load_config(write(tmp_path, '{"movies": [{"title": "Dune"}]}'))

    assert config["region"] == "US"


def test_confirm_runs_defaults_to_two_so_churn_is_filtered(tmp_path):
    config = load_config(write(tmp_path, '{"movies": [{"title": "Dune"}]}'))

    assert config["confirm_runs"] == 2


def test_bare_string_movie_entries_are_accepted(tmp_path):
    """Hand-edited watchlists shouldn't require object syntax."""
    config = load_config(write(tmp_path, '{"movies": ["Dune", {"title": "Heat"}]}'))

    assert [m["title"] for m in config["movies"]] == ["Dune", "Heat"]


def test_year_is_preserved_for_disambiguation(tmp_path):
    config = load_config(
        write(tmp_path, '{"movies": [{"title": "Dune", "year": 1984}]}')
    )

    assert config["movies"][0]["year"] == 1984


def test_malformed_json_reports_the_file_not_a_traceback(tmp_path):
    path = write(tmp_path, "{not json")

    with pytest.raises(ConfigError) as exc:
        load_config(path)

    assert "config.json" in str(exc.value)


def test_missing_file_raises_config_error(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "absent.json")


def test_empty_watchlist_is_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '{"movies": []}'))


def test_movie_without_a_title_is_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '{"movies": [{"year": 1984}]}'))


def test_region_must_be_a_two_letter_code(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '{"region": "USA", "movies": ["Dune"]}'))


def test_region_is_normalized_to_uppercase(tmp_path):
    config = load_config(write(tmp_path, '{"region": "gb", "movies": ["Dune"]}'))

    assert config["region"] == "GB"


def test_unknown_category_is_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '{"movies": ["Dune"], "categories": ["dvd"]}'))


def test_categories_can_narrow_what_is_watched(tmp_path):
    config = load_config(
        write(tmp_path, '{"movies": ["Dune"], "categories": ["flatrate", "free"]}')
    )

    assert config["categories"] == ["flatrate", "free"]
