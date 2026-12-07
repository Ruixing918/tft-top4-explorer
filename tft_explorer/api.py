"""Small Riot HTTP client with bounded retries and separate routing hosts."""

import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


PLATFORM_ROUTES = {"na1": "americas", "euw1": "europe"}


class RiotAPIError(RuntimeError):
    """A request failed; messages deliberately omit credentials and response bodies."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class RiotClient:
    """Access an NA/EUW account and TFT match history using one private key.

    Invariants: requests use HTTPS and header authentication; automatic retries are
    bounded; 401/403 responses are never retried. This first version is sequential.
    """

    def __init__(self, api_key: str, platform: str = "na1"):
        if platform not in PLATFORM_ROUTES:
            raise ValueError("Supported platforms for this first step: na1, euw1.")
        if not api_key.strip():
            raise ValueError("API key must not be empty.")
        self._api_key = api_key.strip()
        self.platform = platform
        self.region = PLATFORM_ROUTES[platform]
        self._last_request = None
        self.requests_made = 0

    def _get(self, path: str, params: dict | None = None):
        """Fetch JSON with conservative pacing and up to two automatic retries."""
        url = f"https://{self.region}.api.riotgames.com{path}"
        if params:
            url += "?" + urlencode(params)
        for attempt in range(3):
            if self._last_request is not None:
                time.sleep(max(0, 1.3 - (time.monotonic() - self._last_request)))
            self._last_request = time.monotonic()
            self.requests_made += 1
            request = Request(
                url,
                headers={
                    "X-Riot-Token": self._api_key,
                    "Accept": "application/json",
                    "User-Agent": "TFT-Top4-Explorer/0.1 (SI507 school project)",
                },
            )
            try:
                with urlopen(request, timeout=25) as response:
                    return json.load(response)
            except HTTPError as error:
                status = error.code
                retry_after = error.headers.get("Retry-After", "1")
                error.close()
                if status in (401, 403):
                    raise RiotAPIError(
                        f"The Riot endpoint returned HTTP {status}. Check the key, endpoint "
                        "access, and request headers. This status alone does not prove the key expired.",
                        status_code=status,
                    ) from None
                if status == 404:
                    raise RiotAPIError(
                        "Riot returned HTTP 404. Check the Riot ID, platform, or match ID.",
                        status_code=status,
                    ) from None
                if status == 429:
                    if attempt == 2:
                        break
                    try:
                        delay = max(1.0, float(retry_after))
                    except ValueError:
                        raise RiotAPIError(
                            "Rate limited with an unreadable Retry-After header. "
                            "Stopped without sending another request."
                        ) from None
                    if not 0 < delay <= 60:
                        raise RiotAPIError(
                            "Rate limited for more than 60 seconds or invalid duration. "
                            "Stopped; wait before trying again."
                        ) from None
                    print(f"Rate limited. Waiting {delay:g} seconds before retrying...", flush=True)
                    time.sleep(delay)
                    continue
                if status in (500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise RiotAPIError(f"Riot returned HTTP {status}.", status_code=status) from None
            except (URLError, TimeoutError, OSError):
                raise RiotAPIError("Network request failed. Check your connection and try again.") from None
            except (ValueError, UnicodeError):
                raise RiotAPIError("Riot returned a response that could not be decoded as JSON.") from None
        raise RiotAPIError("Riot rate limit still applies after two retries. Try again later.")

    def account_puuid(self, riot_id: str) -> str:
        """Resolve a Riot ID, including its #tag, to an account PUUID."""
        name, separator, tag = riot_id.strip().rpartition("#")
        if not separator or not name.strip() or not tag.strip():
            raise ValueError("Use a complete Riot ID, for example PlayerName#NA1.")
        path = (
            "/riot/account/v1/accounts/by-riot-id/"
            f"{quote(name.strip(), safe='')}/{quote(tag.strip(), safe='')}"
        )
        payload = self._get(path)
        if not isinstance(payload, dict) or not isinstance(payload.get("puuid"), str):
            raise RiotAPIError("Account response does not contain a PUUID.")
        return payload["puuid"]

    def match_ids(
        self, puuid: str, count: int = 20, *, start: int = 0,
        start_time: int | None = None, end_time: int | None = None,
    ) -> list[str]:
        """Return paginated IDs, optionally bounded by epoch seconds, not game mode."""
        if not 1 <= count <= 100:
            raise ValueError("Match history count must be between 1 and 100.")
        if start < 0:
            raise ValueError("History start index must not be negative.")
        params = {"start": start, "count": count}
        if start_time is not None:
            params["startTime"] = start_time
        if end_time is not None:
            params["endTime"] = end_time
        payload = self._get(
            f"/tft/match/v1/matches/by-puuid/{quote(puuid, safe='')}/ids",
            params,
        )
        if not isinstance(payload, list) or any(not isinstance(x, str) for x in payload):
            raise RiotAPIError("Unexpected match-history response; expected a list of IDs.")
        return list(dict.fromkeys(payload))

    def match(self, match_id: str) -> dict:
        """Return one complete raw match response."""
        payload = self._get(f"/tft/match/v1/matches/{quote(match_id, safe='')}")
        if not isinstance(payload, dict):
            raise RiotAPIError("Unexpected match response; expected a JSON object.")
        return payload
