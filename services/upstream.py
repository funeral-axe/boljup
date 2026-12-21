"""Bounded, read-only HTTPS requests. No user-controlled endpoint or API key."""
import httpx
from services.contracts import ToolFailure

HTTP_TIMEOUT = httpx.Timeout(7.0, connect=4.0, pool=4.0)
MAX_BYTES = 2_000_000


def fetch(client, url, params=None):
    try:
        with client.stream("GET", url, params=params, timeout=HTTP_TIMEOUT) as response:
            response.raise_for_status()
            parts, total = [], 0
            for part in response.iter_bytes():
                total += len(part)
                if total > MAX_BYTES:
                    raise ToolFailure("invalid_response")
                parts.append(part)
            return b"".join(parts)
    except httpx.TimeoutException as exc:
        raise ToolFailure("upstream_timeout", True) from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ToolFailure("upstream_unavailable", status == 429 or status >= 500) from exc
    except httpx.RequestError as exc:
        raise ToolFailure("upstream_unavailable", True) from exc
