"""Retry timing for sync jobs."""

from __future__ import annotations

import random

DEFAULT_BASE_SECONDS = 60
DEFAULT_CAP_SECONDS = 3600
DEFAULT_MAX_ATTEMPTS = 6


def backoff_seconds(
	attempt: int,
	base: int = DEFAULT_BASE_SECONDS,
	cap: int = DEFAULT_CAP_SECONDS,
	retry_after: float | None = None,
	rng: random.Random | None = None,
) -> float:
	"""Delay before retry number `attempt` (1 for the first retry).

	Exponential from `base`, capped at `cap`, plus up to 10 percent jitter.
	A `retry_after` sent by the platform wins when it is longer.
	"""
	if attempt < 1:
		raise ValueError("attempt starts at 1")
	rng = rng or random
	delay = min(base * 2 ** (attempt - 1), cap)
	delay += delay * 0.1 * rng.random()
	if retry_after is not None:
		delay = max(delay, retry_after)
	return delay
