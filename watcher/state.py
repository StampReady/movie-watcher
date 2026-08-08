"""Per-movie availability state and the flap-tolerant change detector.

TMDB's provider data churns: an entry can vanish and reappear within a day.
Alerting on the first sighting therefore produces false alarms, so a provider
must be seen on `confirm_runs` *consecutive* runs before it is reported.
"""

from .providers import CATEGORIES


def empty_movie_state():
    return {
        "notified": {category: [] for category in CATEGORIES},
        "pending": {category: {} for category in CATEGORIES},
    }


def update_movie_state(state, current, confirm_runs=1):
    """Fold this run's providers into `state`.

    Returns `(new_state, alerts)` where alerts is {category: set(provider)}
    containing only providers confirmed newly-available this run. Categories
    with nothing to report are omitted so an empty dict means "send nothing".
    """
    confirm_runs = max(1, int(confirm_runs))
    notified = dict(state.get("notified") or {})
    pending = dict(state.get("pending") or {})

    new_notified = {}
    new_pending = {}
    alerts = {}

    for category in CATEGORIES:
        seen_now = set(current.get(category) or ())
        already_reported = set(notified.get(category) or ())
        counts = dict(pending.get(category) or {})

        # Drop anything that vanished. Removing it from `notified` is what lets a
        # genuine re-release alert again later; the confirmation window below is
        # what stops short-lived churn from abusing that.
        confirmed = already_reported & seen_now

        candidates = seen_now - confirmed
        # A provider absent this run loses its streak entirely — two
        # non-consecutive sightings must never add up to a confirmation.
        next_counts = {}
        newly_confirmed = set()
        for provider in candidates:
            streak = counts.get(provider, 0) + 1
            if streak >= confirm_runs:
                newly_confirmed.add(provider)
            else:
                next_counts[provider] = streak

        new_notified[category] = sorted(confirmed | newly_confirmed)
        new_pending[category] = next_counts
        if newly_confirmed:
            alerts[category] = newly_confirmed

    return {"notified": new_notified, "pending": new_pending}, alerts
