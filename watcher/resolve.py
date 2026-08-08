"""Choose which TMDB search hit a configured title actually refers to."""


class TitleNotFound(Exception):
    """No search result could be matched with enough confidence to watch."""


def _year_of(result):
    date = (result or {}).get("release_date") or ""
    return date[:4]


def pick_match(results, title, year=None):
    """Pick the search result for `title`, optionally pinned to `year`.

    TMDB orders by its own relevance score, which ranks sequels above the film
    you named often enough to matter ("Dune" returning "Dune: Part Two" first),
    so an exact title match outranks TMDB's ordering.
    """
    results = list(results or [])
    if not results:
        raise TitleNotFound(f"No TMDB results for {title!r}")

    if year is not None:
        wanted = str(year)
        results = [r for r in results if _year_of(r) == wanted]
        if not results:
            # Guessing across years would silently watch the wrong film.
            raise TitleNotFound(f"No TMDB result for {title!r} released in {year}")

    target = title.strip().casefold()
    for result in results:
        if (result.get("title") or "").strip().casefold() == target:
            return result

    return results[0]
