from watcher.state import empty_movie_state, update_movie_state


def current(**categories):
    """Build a parsed-providers mapping, defaulting unlisted categories to empty."""
    from watcher.providers import CATEGORIES

    return {c: set(categories.get(c, ())) for c in CATEGORIES}


def test_first_sighting_alerts_immediately_when_no_confirmation_required():
    state, alerts = update_movie_state(
        empty_movie_state(), current(flatrate=["Netflix"]), confirm_runs=1
    )

    assert alerts == {"flatrate": {"Netflix"}}
    assert state["notified"]["flatrate"] == ["Netflix"]


def test_a_provider_already_reported_does_not_alert_again():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Netflix"]), confirm_runs=1
    )

    _, alerts = update_movie_state(state, current(flatrate=["Netflix"]), confirm_runs=1)

    assert alerts == {}


def test_single_sighting_is_withheld_until_confirmed_across_runs():
    state, alerts = update_movie_state(
        empty_movie_state(), current(flatrate=["Max"]), confirm_runs=2
    )

    assert alerts == {}
    assert state["pending"]["flatrate"] == {"Max": 1}


def test_provider_alerts_once_it_survives_the_confirmation_window():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Max"]), confirm_runs=2
    )

    state, alerts = update_movie_state(state, current(flatrate=["Max"]), confirm_runs=2)

    assert alerts == {"flatrate": {"Max"}}
    assert state["pending"]["flatrate"] == {}


def test_a_provider_that_flaps_away_before_confirming_never_alerts():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Max"]), confirm_runs=3
    )

    state, alerts = update_movie_state(state, current(), confirm_runs=3)

    assert alerts == {}
    assert state["pending"]["flatrate"] == {}


def test_flap_resets_the_counter_rather_than_resuming_it():
    """Two non-consecutive sightings must not add up to a confirmation."""
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Max"]), confirm_runs=3
    )
    state, _ = update_movie_state(state, current(), confirm_runs=3)

    state, alerts = update_movie_state(state, current(flatrate=["Max"]), confirm_runs=3)

    assert alerts == {}
    assert state["pending"]["flatrate"] == {"Max": 1}


def test_provider_that_disappears_is_dropped_so_a_true_return_can_alert():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Netflix"]), confirm_runs=1
    )

    state, _ = update_movie_state(state, current(), confirm_runs=1)

    assert state["notified"]["flatrate"] == []


def test_returning_provider_alerts_again_after_a_genuine_absence():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Netflix"]), confirm_runs=1
    )
    state, _ = update_movie_state(state, current(), confirm_runs=1)

    _, alerts = update_movie_state(state, current(flatrate=["Netflix"]), confirm_runs=1)

    assert alerts == {"flatrate": {"Netflix"}}


def test_categories_are_tracked_independently():
    state, alerts = update_movie_state(
        empty_movie_state(),
        current(flatrate=["Netflix"], rent=["Apple TV"]),
        confirm_runs=1,
    )

    assert alerts == {"flatrate": {"Netflix"}, "rent": {"Apple TV"}}


def test_same_provider_in_two_categories_alerts_for_each():
    _, alerts = update_movie_state(
        empty_movie_state(),
        current(rent=["Apple TV"], buy=["Apple TV"]),
        confirm_runs=1,
    )

    assert alerts == {"rent": {"Apple TV"}, "buy": {"Apple TV"}}


def test_only_the_newly_added_provider_alerts_when_others_persist():
    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Netflix"]), confirm_runs=1
    )

    _, alerts = update_movie_state(
        state, current(flatrate=["Netflix", "Max"]), confirm_runs=1
    )

    assert alerts == {"flatrate": {"Max"}}


def test_unchanged_run_produces_no_alerts_the_spec_success_condition():
    state = empty_movie_state()
    providers = current(flatrate=["Netflix"], buy=["Apple TV"])

    state, _ = update_movie_state(state, providers, confirm_runs=1)
    _, alerts = update_movie_state(state, providers, confirm_runs=1)

    assert alerts == {}


def test_state_round_trips_through_json_without_changing_behavior():
    import json

    state, _ = update_movie_state(
        empty_movie_state(), current(flatrate=["Max"]), confirm_runs=2
    )

    revived = json.loads(json.dumps(state))
    _, alerts = update_movie_state(
        revived, current(flatrate=["Max"]), confirm_runs=2
    )

    assert alerts == {"flatrate": {"Max"}}
