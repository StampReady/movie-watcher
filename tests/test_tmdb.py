import pytest

from watcher.tmdb import TMDBAuthError, TMDBClient, TMDBError


class FakeTransport:
    """Records requested URLs and replays queued responses."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def test_missing_api_key_fails_before_any_network_call():
    """The kill switch: never run half-configured and send a bad email."""
    with pytest.raises(TMDBAuthError):
        TMDBClient("")


def test_search_returns_results_list():
    transport = FakeTransport({"results": [{"id": 1, "title": "Dune"}]})
    client = TMDBClient("key", transport=transport)

    assert client.search_movie("Dune")[0]["title"] == "Dune"


def test_api_key_is_sent_and_query_is_url_encoded():
    transport = FakeTransport({"results": []})
    client = TMDBClient("secret-key", transport=transport)

    client.search_movie("Dune: Part Two")

    url = transport.urls[0]
    assert "api_key=secret-key" in url
    assert "Dune%3A+Part+Two" in url or "Dune%3A%20Part%20Two" in url


def test_watch_providers_hits_the_expected_endpoint():
    transport = FakeTransport({"results": {}})
    client = TMDBClient("key", transport=transport)

    client.watch_providers(693134)

    assert "/movie/693134/watch/providers" in transport.urls[0]


def test_auth_failure_is_distinguishable_from_other_errors():
    transport = FakeTransport(TMDBAuthError("401"))
    client = TMDBClient("bad-key", transport=transport)

    with pytest.raises(TMDBAuthError):
        client.search_movie("Dune")


def test_transport_failure_surfaces_as_tmdb_error():
    transport = FakeTransport(TMDBError("boom"))
    client = TMDBClient("key", transport=transport)

    with pytest.raises(TMDBError):
        client.watch_providers(1)
