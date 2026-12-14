"""HTTP client for the WooCommerce REST API (wc/v3). Talks HTTP only.

Handles auth, error mapping and pagination. It never touches ERP documents.
The HTTP session is injectable so tests run without a network.
"""

from __future__ import annotations

from datetime import UTC, datetime, timezone

from erpgrowth.integrations.errors import (
	AuthError,
	ConnectorTimeout,
	NotFoundError,
	PermanentError,
	RateLimitError,
	RetryableError,
)

PAGE_SIZE = 100
BATCH_SIZE = 100


def to_iso_utc(value: datetime) -> str:
	"""Format for modified_after and modified_before, used with dates_are_gmt=true."""
	if value.tzinfo is None:
		raise ValueError("Datetime must be timezone aware")
	return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")


class WooClient:
	def __init__(
		self,
		base_url: str,
		consumer_key: str,
		consumer_secret: str,
		api_version: str = "wc/v3",
		timeout: float = 30,
		http=None,
		allow_insecure: bool = False,
	):
		if not base_url.lower().startswith("https://") and not allow_insecure:
			raise PermanentError("WooCommerce store URL must use https")
		self.api_root = f"{base_url.rstrip('/')}/wp-json/{api_version.strip('/')}"
		self._auth = (consumer_key, consumer_secret)
		self._timeout = timeout
		self._http = http

	def _session(self):
		if self._http is None:
			import requests

			self._http = requests.Session()
		return self._http

	def request(self, method: str, path: str, params: dict | None = None, json: dict | None = None):
		"""Return (decoded JSON, response headers). Raises a ConnectorError subclass."""
		url = f"{self.api_root}/{path.lstrip('/')}"
		try:
			response = self._session().request(
				method,
				url,
				params=params,
				json=json,
				auth=self._auth,
				timeout=self._timeout,
				allow_redirects=False,
			)
		except TimeoutError as exc:
			raise ConnectorTimeout(f"Timed out calling {path}") from exc
		except OSError as exc:  # requests exceptions subclass OSError
			raise ConnectorTimeout(f"Connection failed calling {path}: {type(exc).__name__}") from exc

		status = response.status_code
		if status in (401, 403):
			raise AuthError(f"WooCommerce rejected the API keys (HTTP {status})")
		if status == 404:
			raise NotFoundError(f"Not found: {path}")
		if status == 429:
			retry_after = response.headers.get("Retry-After")
			raise RateLimitError("Rate limited", retry_after=float(retry_after) if retry_after else None)
		if 300 <= status < 400:
			raise PermanentError(f"Unexpected redirect (HTTP {status}), check the store URL")
		if status >= 500:
			raise RetryableError(f"WooCommerce server error (HTTP {status})")
		if status >= 400:
			raise PermanentError(f"WooCommerce rejected the request (HTTP {status})")

		try:
			data = response.json()
		except ValueError as exc:
			# A WAF or maintenance page answering 200 with HTML is temporary
			raise RetryableError("WooCommerce returned a non JSON answer") from exc
		return data, response.headers

	def test_connection(self) -> None:
		self.request("GET", "system_status", params={"_fields": "environment"})

	def list_orders(
		self,
		since: datetime,
		until: datetime | None = None,
		page: int = 1,
		per_page: int = PAGE_SIZE,
		fields: str | None = None,
	):
		"""Orders modified in the window, oldest first. Returns (orders, total_pages)."""
		params = {
			"modified_after": to_iso_utc(since),
			"dates_are_gmt": "true",
			"orderby": "modified",
			"order": "asc",
			"page": page,
			"per_page": per_page,
		}
		if until is not None:
			params["modified_before"] = to_iso_utc(until)
		if fields:
			params["_fields"] = fields
		data, headers = self.request("GET", "orders", params=params)
		return data, int(headers.get("X-WP-TotalPages", 1) or 1)

	def get_order(self, order_id: str) -> dict:
		data, _ = self.request("GET", f"orders/{order_id}", params={"dates_are_gmt": "true"})
		return data

	def update_order_status(self, order_id: str, status: str) -> dict:
		data, _ = self.request("PUT", f"orders/{order_id}", json={"status": status})
		return data

	def add_order_note(self, order_id: str, note: str) -> dict:
		# customer_note False keeps it private, shown to staff only
		data, _ = self.request(
			"POST", f"orders/{order_id}/notes", json={"note": note, "customer_note": False}
		)
		return data

	def batch_update_stock(self, updates: list[dict], product_id: int | None = None) -> list[dict]:
		"""Update stock in chunks of 100.

		`updates` items look like {"id": 12, "stock_quantity": 5}. Pass
		`product_id` to update variations of that product, otherwise products.
		"""
		path = f"products/{product_id}/variations/batch" if product_id else "products/batch"
		results = []
		for start in range(0, len(updates), BATCH_SIZE):
			chunk = [
				{"id": u["id"], "manage_stock": True, "stock_quantity": u["stock_quantity"]}
				for u in updates[start : start + BATCH_SIZE]
			]
			data, _ = self.request("POST", path, json={"update": chunk})
			results.extend(data.get("update", []))
		return results
