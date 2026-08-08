"""Normalize TMDB's /watch/providers payload into comparable provider sets."""

# TMDB nests providers under per-country keys alongside non-provider keys such as
# "link", so the categories we care about are enumerated rather than inferred.
CATEGORIES = ("flatrate", "free", "ads", "rent", "buy")

# Human-facing labels; "flatrate" in particular is opaque to anyone but TMDB.
CATEGORY_LABELS = {
    "flatrate": "Streaming",
    "free": "Free",
    "ads": "Free with ads",
    "rent": "Rent",
    "buy": "Buy",
}


def parse_providers(payload, region):
    """Return {category: set(provider_name)} for one region.

    A region with no listings yields empty sets rather than raising, so a movie
    that is simply unavailable compares cleanly against a later run.
    """
    results = (payload or {}).get("results") or {}
    country = results.get(region.upper()) or {}

    return {
        category: {
            entry["provider_name"]
            for entry in country.get(category) or []
            if isinstance(entry, dict) and entry.get("provider_name")
        }
        for category in CATEGORIES
    }
