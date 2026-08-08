"""Load and validate the user-edited watchlist.

config.json lives in a public fork, so it deliberately holds no secrets and no
recipient address — those come from repository Secrets via the environment.
"""

import json
from pathlib import Path

from .providers import CATEGORIES


class ConfigError(Exception):
    """The watchlist is missing or malformed; the run cannot proceed."""


def load_config(path):
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{path.name} not found at {path}") from None
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path.name} is not valid JSON: {exc}") from None

    if not isinstance(raw, dict):
        raise ConfigError(f"{path.name} must contain a JSON object")

    region = str(raw.get("region") or "US").strip().upper()
    if len(region) != 2 or not region.isalpha():
        raise ConfigError(
            f"region must be a 2-letter country code such as US or GB, got {region!r}"
        )

    categories = raw.get("categories") or list(CATEGORIES)
    if not isinstance(categories, list) or not categories:
        raise ConfigError("categories must be a non-empty list if provided")
    unknown = [c for c in categories if c not in CATEGORIES]
    if unknown:
        raise ConfigError(
            f"unknown categories {unknown}; valid options are {list(CATEGORIES)}"
        )

    movies = _normalize_movies(raw.get("movies"))

    try:
        confirm_runs = int(raw.get("confirm_runs", 2))
    except (TypeError, ValueError):
        raise ConfigError("confirm_runs must be a whole number") from None
    if confirm_runs < 1:
        raise ConfigError("confirm_runs must be at least 1")

    return {
        "region": region,
        "categories": categories,
        "confirm_runs": confirm_runs,
        "movies": movies,
    }


def _normalize_movies(movies):
    if not isinstance(movies, list) or not movies:
        raise ConfigError("movies must be a non-empty list")

    normalized = []
    for index, entry in enumerate(movies):
        # A bare string is the shape people reach for when hand-editing.
        if isinstance(entry, str):
            entry = {"title": entry}
        if not isinstance(entry, dict):
            raise ConfigError(f"movies[{index}] must be a title or an object")

        title = str(entry.get("title") or "").strip()
        if not title:
            raise ConfigError(f"movies[{index}] is missing a title")

        movie = {"title": title}
        if entry.get("year") not in (None, ""):
            try:
                movie["year"] = int(entry["year"])
            except (TypeError, ValueError):
                raise ConfigError(
                    f"movies[{index}] has a non-numeric year {entry['year']!r}"
                ) from None
        normalized.append(movie)

    return normalized
