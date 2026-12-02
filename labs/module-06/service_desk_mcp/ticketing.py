# service_desk_mcp/ticketing.py: the one place the server talks to the ticketing API (Module 6 guide §4.1–§4.2)
"""A pooled ``httpx`` client with per-attempt timeouts, bounded retries and error mapping.

Retries are only safe for requests that cannot happen twice: reads, and writes that carry an
idempotency key. Errors split in two: a ``ToolError`` is safe to show the model; any other
exception is an operator's problem, masked by FastMCP and logged.
"""

from __future__ import annotations

import asyncio
import os

import httpx
from fastmcp.exceptions import ToolError

TIMEOUT = httpx.Timeout(5.0, connect=2.0)         # per attempt; the tool's timeout bounds the total
RETRIES = 2
RETRYABLE = {429, 502, 503, 504}


def _timeout_message(method: str) -> str:
    if method == "GET":
        return "The ticketing system did not answer in time. Nothing was changed; try again shortly."
    return ("The ticketing system did not answer in time. The change may or may not have been applied: "
            "check with get_ticket before trying again.")


def _result(response: httpx.Response) -> dict:
    """Map an API response to a dict, or to an error the model can act on, or to one it cannot."""
    if response.status_code < 300:
        return response.json() if response.content else {}
    detail = response.json().get("detail", response.text) if response.content else response.reason_phrase
    # TODO (Lab 01 Part 3): map the failure. Two kinds of error, and the split is the lesson (guide §4.2):
    #   - 404 and 409: raise ToolError(str(detail)): the model can correct the ID or the request.
    #   - 422: raise ToolError(f"The ticketing system rejected the request: {detail}").
    #   - 429, 502, 503, 504 (RETRYABLE): raise ToolError("The ticketing system is busy. Try again in a minute.").
    #   - anything else (401, 403, 500 ...): an operator problem. Raise RuntimeError with the method,
    #     the path and the status, so the log has the full story; FastMCP masks it for the model.
    raise NotImplementedError("Lab 01 Part 3: implement the error mapping in _result()")


class TicketingClient:
    def __init__(self, base_url: str, api_key: str) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=TIMEOUT,
                                       headers={"Authorization": f"Bearer {api_key}"})

    @classmethod
    def from_env(cls) -> TicketingClient:
        return cls(os.environ.get("TICKETING_URL", "http://127.0.0.1:8081"), os.environ["TICKETING_API_KEY"])

    async def aclose(self) -> None:
        await self._http.aclose()

    async def request(self, method: str, path: str, *, idempotency_key: str | None = None, **kwargs) -> dict:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        retry_safe = method == "GET" or idempotency_key is not None     # never repeat a non-idempotent write
        for attempt in range(RETRIES + 1):
            try:
                response = await self._http.request(method, path, headers=headers, **kwargs)
            except httpx.TimeoutException:
                if retry_safe and attempt < RETRIES:
                    await asyncio.sleep(0.5 * 2 ** attempt)
                    continue
                raise ToolError(_timeout_message(method)) from None
            except httpx.TransportError:
                raise ToolError("The ticketing system is unreachable. Try again later; nothing was changed.") from None
            if response.status_code in RETRYABLE and retry_safe and attempt < RETRIES:
                await asyncio.sleep(0.5 * 2 ** attempt)
                continue
            return _result(response)
        raise AssertionError("unreachable")
