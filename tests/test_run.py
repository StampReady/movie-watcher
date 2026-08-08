import pytest

from watcher.run import run
from watcher.tmdb import TMDBError


class FakeClient:
    """Stands in for TMDB with scripted search hits and provider payloads."""

    def __init__(self, search=None, providers=None):
        self.search_results = search or {}
        self.provider_payloads = providers or {}
        self.searches = []

    def search_movie(self, title, year=None):
        self.searches.append(title)
        result = self.search_results.get(title, [])
        if isinstance(result, Exception):
            raise result
        return result

    def watch_providers(self, movie_id):
        payload = self.provider_payloads.get(movie_id, {"results": {}})
        if isinstance(payload, Exception):
            raise payload
        return payload


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def describe(self):
        return "fake"

    def send(self, report):
        self.sent.append(report)


def config(confirm_runs=1, movies=None):
    from watcher.providers import CATEGORIES

    return {
        "region": "US",
        "categories": list(CATEGORIES),
        "confirm_runs": confirm_runs,
        "movies": movies or [{"title": "Dune"}],
    }


def providers_for(movie_id, **categories):
    return {
        movie_id: {
            "results": {
                "US": {
                    key: [{"provider_name": n} for n in names]
                    for key, names in categories.items()
                }
            }
        }
    }


DUNE_HIT = {"Dune": [{"id": 1, "title": "Dune", "release_date": "2021-09-15"}]}


def test_newly_available_movie_sends_exactly_one_email():
    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Netflix"]))
    notifier = FakeNotifier()

    run(config(), {}, client, notifier)

    assert len(notifier.sent) == 1
    assert "Dune" in notifier.sent[0].subject


def test_second_identical_run_sends_nothing_the_spec_success_condition():
    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Netflix"]))
    notifier = FakeNotifier()

    state = run(config(), {}, client, notifier)
    run(config(), state, client, notifier)

    assert len(notifier.sent) == 1


def test_one_email_summarizes_all_changed_movies():
    client = FakeClient(
        {
            "Dune": [{"id": 1, "title": "Dune"}],
            "Heat": [{"id": 2, "title": "Heat"}],
        },
        {**providers_for(1, flatrate=["Netflix"]), **providers_for(2, rent=["Apple TV"])},
    )
    notifier = FakeNotifier()

    run(config(movies=[{"title": "Dune"}, {"title": "Heat"}]), {}, client, notifier)

    assert len(notifier.sent) == 1
    assert "Dune" in notifier.sent[0].body
    assert "Heat" in notifier.sent[0].body


def test_resolved_id_is_cached_so_later_runs_skip_the_search():
    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Netflix"]))
    notifier = FakeNotifier()

    state = run(config(), {}, client, notifier)
    run(config(), state, client, notifier)

    assert client.searches == ["Dune"]


def test_unknown_title_warns_without_aborting_the_other_movies():
    client = FakeClient(
        {"Dune": [{"id": 1, "title": "Dune"}], "Nope": []},
        providers_for(1, flatrate=["Netflix"]),
    )
    notifier = FakeNotifier()

    run(config(movies=[{"title": "Nope"}, {"title": "Dune"}]), {}, client, notifier)

    assert len(notifier.sent) == 1
    body = notifier.sent[0].body
    assert "Nope" in body
    assert "Netflix" in body


def test_provider_lookup_failure_warns_and_preserves_prior_state():
    """A TMDB blip must not wipe history and re-alert everything next run."""
    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Netflix"]))
    notifier = FakeNotifier()
    state = run(config(), {}, client, notifier)

    broken = FakeClient(DUNE_HIT, {1: TMDBError("boom")})
    state = run(config(), state, broken, notifier)

    assert state["movies"]["1"]["notified"]["flatrate"] == ["Netflix"]


def test_unconfirmed_provider_is_withheld_until_it_repeats():
    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Max"]))
    notifier = FakeNotifier()

    state = run(config(confirm_runs=2), {}, client, notifier)
    assert notifier.sent == []

    run(config(confirm_runs=2), state, client, notifier)
    assert len(notifier.sent) == 1


def test_categories_not_watched_do_not_trigger_alerts():
    client = FakeClient(DUNE_HIT, providers_for(1, buy=["Apple TV"]))
    notifier = FakeNotifier()
    narrowed = {**config(), "categories": ["flatrate"]}

    run(narrowed, {}, client, notifier)

    assert notifier.sent == []


def test_movie_removed_from_config_is_dropped_from_state():
    client = FakeClient(
        {"Dune": [{"id": 1, "title": "Dune"}], "Heat": [{"id": 2, "title": "Heat"}]},
        {**providers_for(1, flatrate=["Netflix"]), **providers_for(2, rent=["Apple TV"])},
    )
    notifier = FakeNotifier()

    state = run(config(movies=[{"title": "Dune"}, {"title": "Heat"}]), {}, client, notifier)
    state = run(config(movies=[{"title": "Dune"}]), state, client, notifier)

    assert "2" not in state["movies"]


def test_rejected_api_key_aborts_instead_of_emailing_warnings():
    """The kill switch: a bad key must never degrade into a 'warnings' email."""
    from watcher.tmdb import TMDBAuthError

    client = FakeClient({"Dune": TMDBAuthError("401")})
    notifier = FakeNotifier()

    with pytest.raises(TMDBAuthError):
        run(config(), {}, client, notifier)

    assert notifier.sent == []


def test_rejected_api_key_during_provider_fetch_also_aborts():
    from watcher.tmdb import TMDBAuthError

    client = FakeClient(DUNE_HIT, {1: TMDBAuthError("401")})
    notifier = FakeNotifier()

    with pytest.raises(TMDBAuthError):
        run(config(), {}, client, notifier)

    assert notifier.sent == []


def test_notifier_failure_propagates_so_state_is_not_saved_as_delivered():
    class BrokenNotifier(FakeNotifier):
        def send(self, report):
            raise RuntimeError("delivery failed")

    client = FakeClient(DUNE_HIT, providers_for(1, flatrate=["Netflix"]))

    with pytest.raises(RuntimeError):
        run(config(), {}, client, BrokenNotifier())
