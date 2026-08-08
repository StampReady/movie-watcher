from watcher.report import ATTRIBUTION, build_report


def alert(title, **categories):
    return {
        "title": title,
        "link": f"https://www.themoviedb.org/movie/1/watch",
        "alerts": {k: set(v) for k, v in categories.items()},
    }


def test_subject_names_the_single_new_movie():
    report = build_report([alert("Dune", flatrate=["Netflix"])], region="US")

    assert "Dune" in report.subject


def test_subject_counts_when_several_movies_changed():
    report = build_report(
        [alert("Dune", flatrate=["Netflix"]), alert("Heat", rent=["Apple TV"])],
        region="US",
    )

    assert "2" in report.subject


def test_body_uses_human_labels_not_tmdb_jargon():
    report = build_report([alert("Dune", flatrate=["Netflix"])], region="US")

    assert "Streaming" in report.body
    assert "flatrate" not in report.body


def test_body_lists_the_provider():
    report = build_report([alert("Dune", flatrate=["Netflix"])], region="US")

    assert "Netflix" in report.body


def test_justwatch_attribution_is_always_present():
    """Required by TMDB's terms wherever this data is displayed."""
    report = build_report([alert("Dune", flatrate=["Netflix"])], region="US")

    assert ATTRIBUTION in report.body


def test_region_is_stated_so_results_are_not_ambiguous():
    report = build_report([alert("Dune", flatrate=["Netflix"])], region="GB")

    assert "GB" in report.body


def test_providers_are_listed_in_stable_alphabetical_order():
    report = build_report([alert("Dune", flatrate=["Netflix", "Max", "Hulu"])], "US")

    assert report.body.index("Hulu") < report.body.index("Max") < report.body.index(
        "Netflix"
    )


def test_warnings_are_included_so_failures_are_visible():
    report = build_report(
        [alert("Dune", flatrate=["Netflix"])], region="US", warnings=["Heat: not found"]
    )

    assert "Heat: not found" in report.body


def test_report_is_generated_for_warnings_even_with_no_availability_change():
    report = build_report([], region="US", warnings=["Heat: not found"])

    assert report is not None
    assert "Heat: not found" in report.body


def test_no_changes_and_no_warnings_produces_nothing_to_send():
    assert build_report([], region="US") is None
