"""One watch cycle: resolve, fetch, diff, notify, return the new state."""

import logging

from .providers import parse_providers
from .report import build_report
from .resolve import TitleNotFound, pick_match
from .state import empty_movie_state, update_movie_state
from .tmdb import TMDBAuthError, TMDBError

log = logging.getLogger(__name__)


def run(config, state, client, notifier):
    """Execute a cycle and return the state to persist.

    State is only worth saving after a successful send, so delivery failures
    propagate to the caller rather than being swallowed here.
    """
    previous = (state or {}).get("movies") or {}
    movies = {}
    changes = []
    warnings = []

    for entry in config["movies"]:
        title = entry["title"]
        try:
            movie_id, resolved_title = _resolve(client, entry, previous)
        except TitleNotFound as exc:
            warnings.append(f"{title}: {exc}")
            continue
        # A rejected key is not a per-title problem: degrading it to a warning
        # would send an all-warnings message instead of failing the run.
        except TMDBAuthError:
            raise
        except TMDBError as exc:
            warnings.append(f"{title}: {exc}")
            _carry_forward(previous, movies, title)
            continue

        key = str(movie_id)
        movie_state = previous.get(key) or empty_movie_state()
        movie_state.setdefault("title", resolved_title)

        try:
            payload = client.watch_providers(movie_id)
        except TMDBAuthError:
            raise
        except TMDBError as exc:
            # Preserve history: treating a fetch failure as "nothing available"
            # would drop every provider and re-alert them all next run.
            warnings.append(f"{title}: {exc}")
            movies[key] = movie_state
            continue

        current = parse_providers(payload, config["region"])
        watched = {c: current[c] for c in config["categories"]}

        new_state, alerts = update_movie_state(
            movie_state, watched, config["confirm_runs"]
        )
        new_state["title"] = resolved_title
        new_state["tmdb_id"] = movie_id
        # Keyed by the configured title so the next run reuses this id
        # instead of spending a search call on it.
        new_state["query"] = title
        movies[key] = new_state

        if alerts:
            changes.append(
                {
                    "title": resolved_title,
                    "link": _link(payload, config["region"]),
                    "alerts": alerts,
                }
            )

    report = build_report(changes, config["region"], warnings)
    if report is not None:
        notifier.send(report)
        log.info("Sent %s via %s", report.subject, notifier.describe())
    else:
        log.info("No changes to report")

    return {"movies": movies}


def _resolve(client, entry, previous):
    """Return (tmdb_id, title), reusing a cached id when one exists."""
    title = entry["title"]
    for key, cached in previous.items():
        if cached.get("query") == title:
            return int(key), cached.get("title") or title

    results = client.search_movie(title, entry.get("year"))
    match = pick_match(results, title, entry.get("year"))
    return int(match["id"]), match.get("title") or title


def _carry_forward(previous, movies, title):
    for key, cached in previous.items():
        if cached.get("query") == title:
            movies[key] = cached


def _link(payload, region):
    country = ((payload or {}).get("results") or {}).get(region.upper()) or {}
    return country.get("link") or ""
