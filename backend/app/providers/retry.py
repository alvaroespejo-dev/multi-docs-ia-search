"""Shared retry helper for provider SDK calls (exponential backoff on transient errors)."""
import logging
import time
from typing import Callable, TypeVar

log = logging.getLogger(__name__)

T = TypeVar("T")

RETRYABLE_CODES = {429, 500, 502, 503, 504}


def status_code_of(exc: Exception) -> int | None:
    """Extract an HTTP status code from the different SDK exception shapes."""
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


def call_with_retries(
    fn: Callable[[], T],
    *,
    max_attempts: int = 4,
    initial_delay: float = 2.0,
    max_delay: float = 30.0,
    label: str = "provider call",
) -> T:
    delay = initial_delay
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            code = status_code_of(exc)
            if code not in RETRYABLE_CODES or attempt == max_attempts:
                raise
            log.warning("%s failed (%s), retry %d in %.0fs", label, code, attempt, delay)
            time.sleep(delay)
            delay = min(delay * 2, max_delay)
    raise RuntimeError("unreachable")
