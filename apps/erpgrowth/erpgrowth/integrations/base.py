"""Connector interface shared by every store platform.

Adding a platform means a new folder under `integrations/` with a class that
implements `StoreConnector`. Nothing here may import frappe, so the whole
layer can be unit tested without a bench.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from erpgrowth.integrations.errors import NotSupported


@dataclass
class Page:
	items: list[dict]
	next_cursor: str | None = None


@dataclass
class StockUpdate:
	product_id: int
	qty: int
	variation_id: int | None = None
	sku: str | None = None


@dataclass
class StatusUpdate:
	external_id: str
	status: str | None = None  # platform status, None means note only
	note: str | None = None


@dataclass
class PushResult:
	ok: bool
	external_id: str | None = None
	error: str | None = None


@dataclass
class WebhookEvent:
	topic: str
	external_id: str | None
	event_time_utc: datetime | None
	payload: dict = field(default_factory=dict)


@dataclass
class RemoteTotals:
	count: int
	grand_total_by_currency: dict[str, Decimal]
	ids_by_status: dict[str, list[str]]


class StoreConnector(ABC):
	platform: str
	capabilities: frozenset[str] = frozenset()

	@abstractmethod
	def test_connection(self) -> None:
		"""Raise a ConnectorError subclass if the store cannot be reached."""

	@abstractmethod
	def fetch_orders(
		self, since: datetime, until: datetime | None = None, page_cursor: str | None = None
	) -> Page:
		"""One page of raw orders modified in the window, oldest first."""

	@abstractmethod
	def fetch_order(self, external_id: str) -> dict: ...

	@abstractmethod
	def order_totals(self, since: datetime, until: datetime) -> RemoteTotals: ...

	@abstractmethod
	def push_stock(self, updates: list[StockUpdate]) -> list[PushResult]: ...

	@abstractmethod
	def push_status(self, update: StatusUpdate) -> PushResult: ...

	@abstractmethod
	def verify_webhook(self, headers: dict, raw_body: bytes) -> bool: ...

	@abstractmethod
	def parse_webhook(self, headers: dict, raw_body: bytes) -> WebhookEvent: ...

	def push_product(self, product: dict) -> PushResult:
		raise NotSupported(f"{self.platform} does not support product push yet")
