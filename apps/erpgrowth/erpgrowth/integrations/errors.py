"""Connector errors.

The sync runner decides to retry, stop or send an order to review from the
class of the error alone, never from message text.
"""


class ConnectorError(Exception):
	"""Base class for every connector error."""


class RetryableError(ConnectorError):
	"""Temporary problem. Retry with backoff."""

	def __init__(self, message: str = "", retry_after: float | None = None):
		super().__init__(message)
		self.retry_after = retry_after


class RateLimitError(RetryableError):
	"""The platform asked us to slow down (HTTP 429)."""


class ConnectorTimeout(RetryableError):
	"""No answer in time, or the connection failed."""


class AuthError(ConnectorError):
	"""Bad or revoked credentials. Never retried, the store is flagged."""


class NotFoundError(ConnectorError):
	"""The remote record does not exist."""


class PermanentError(ConnectorError):
	"""The request can never succeed as sent. Goes to Needs Review."""


class NotSupported(ConnectorError):
	"""This connector does not offer the operation."""


class InvalidSignature(ConnectorError):
	"""A webhook failed signature verification."""
