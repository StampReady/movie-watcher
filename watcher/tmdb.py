"""Minimal TMDB client built on the standard library.

Deliberately dependency-free so the scheduled workflow needs no install step
and a local run works on a bare Python install.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://api.themoviedb.org/3"
USER_AGENT = "movie-watcher/1.0 (+https://github.com/)"


class TMDBError(Exception):
    """TMDB could not be reached or returned an unusable response."""


class TMDBAuthError(TMDBError):
    """The API key is missing, malformed, or rejected."""


def _http_get(url, timeout=20, retries=2):
    """GET and decode JSON, retrying only errors that are plausibly transient."""
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise TMDBAuthError(
                    f"TMDB rejected the API key (HTTP {exc.code}). "
                    "Check the TMDB_API_KEY secret."
                ) from None
            # 429 is rate limiting and 5xx is TMDB being unhealthy; both pass.
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise TMDBError(f"TMDB returned HTTP {exc.code} for {url}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise TMDBError(f"Could not reach TMDB: {exc}") from None
        except json.JSONDecodeError:
            raise TMDBError("TMDB returned a response that was not JSON") from None

    raise TMDBError("TMDB request failed after retries")


class TMDBClient:
    def __init__(self, api_key, transport=None):
        # Fail before any network call so a misconfigured run can never reach
        # the point of sending a malformed or empty notification.
        if not (api_key or "").strip():
            raise TMDBAuthError(
                "TMDB_API_KEY is not set. Add it as a repository secret "
                "(Settings > Secrets and variables > Actions)."
            )
        self.api_key = api_key.strip()
        self._transport = transport or _http_get

    def _url(self, path, **params):
        params["api_key"] = self.api_key
        return f"{BASE_URL}{path}?{urllib.parse.urlencode(params)}"

    def search_movie(self, title, year=None):
        params = {"query": title, "include_adult": "false"}
        if year is not None:
            params["year"] = year
        payload = self._transport(self._url("/search/movie", **params))
        return (payload or {}).get("results") or []

    def watch_providers(self, movie_id):
        return self._transport(self._url(f"/movie/{movie_id}/watch/providers"))
