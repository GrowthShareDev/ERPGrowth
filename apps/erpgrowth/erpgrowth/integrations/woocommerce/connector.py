"""WooCommerce implementation of StoreConnector."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from erpgrowth.integrations.base import (
	Page,
	PushResult,
	RemoteTotals,
	StatusUpdate,
	StockUpdate,
	StoreConnector,
	WebhookEvent,
)
from erpgrowth.integrations.errors import ConnectorError
from erpgrowth.integrations.woocommerce import webhooks
from erpgrowth.integrations.woocommerce.client import PAGE_SIZE, WooClient
from erpgrowth.integrations.woocommerce.mapper import money


class WooCommerceConnector(StoreConnector):
	platform = "WooCommerce"
	capabilities = frozenset({"orders", "stock", "status"})

	def __init__(self, client: WooClient, webhook_secret: str = ""):
		self.client = client
		self._webhook_secret = webhook_secret

	def test_connection(self) -> None:
		self.client.test_connection()

	def fetch_orders(
		self, since: datetime, until: datetime | None = None, page_cursor: str | None = None
	) -> Page:
		page = int(page_cursor or 1)
		orders, total_pages = self.client.list_orders(since, until, page=page)
		next_cursor = str(page + 1) if page < total_pages else None
		return Page(items=orders, next_cursor=next_cursor)

	def fetch_order(self, external_id: str) -> dict:
		return self.client.get_order(external_id)

	def order_totals(self, since: datetime, until: datetime) -> RemoteTotals:
		count = 0
		totals: dict[str, Decimal] = defaultdict(Decimal)
		ids_by_status: dict[str, list[str]] = defaultdict(list)
		page = 1
		while True:
			orders, total_pages = self.client.list_orders(
				since,
				until,
				page=page,
				fields="id,status,total,currency",
			)
			for order in orders:
				count += 1
				totals[order.get("currency") or ""] += money(order.get("total"))
				ids_by_status[order.get("status") or ""].append(str(order["id"]))
			if page >= total_pages:
				break
			page += 1
		return RemoteTotals(count, dict(totals), dict(ids_by_status))

	def push_stock(self, updates: list[StockUpdate]) -> list[PushResult]:
		"""Push stock. Products are batched together, variations per parent product."""
		results: list[PushResult] = []
		simple = [u for u in updates if not u.variation_id]
		by_parent: dict[int, list[StockUpdate]] = defaultdict(list)
		for update in updates:
			if update.variation_id:
				by_parent[update.product_id].append(update)

		if simple:
			results.extend(
				self._push_batch(
					simple,
					key=lambda u: u.product_id,
					call=lambda rows: self.client.batch_update_stock(rows),
				)
			)
		for parent_id, rows in by_parent.items():
			results.extend(
				self._push_batch(
					rows,
					key=lambda u: u.variation_id,
					call=lambda payload, parent_id=parent_id: self.client.batch_update_stock(
						payload, product_id=parent_id
					),
				)
			)
		return results

	@staticmethod
	def _push_batch(updates, key, call) -> list[PushResult]:
		payload = [{"id": key(u), "stock_quantity": max(int(u.qty), 0)} for u in updates]
		try:
			answers = call(payload)
		except ConnectorError as exc:
			return [PushResult(ok=False, external_id=str(key(u)), error=type(exc).__name__) for u in updates]
		answered = {str(a.get("id")): a for a in answers}
		results = []
		for update in updates:
			item = answered.get(str(key(update)))
			if item is None:
				results.append(PushResult(False, str(key(update)), "NoAnswer"))
			elif item.get("error"):
				results.append(PushResult(False, str(key(update)), str(item["error"].get("code", "Error"))))
			else:
				results.append(PushResult(True, str(key(update))))
		return results

	def push_status(self, update: StatusUpdate) -> PushResult:
		try:
			if update.status:
				self.client.update_order_status(update.external_id, update.status)
			if update.note:
				self.client.add_order_note(update.external_id, update.note)
		except ConnectorError as exc:
			return PushResult(False, update.external_id, type(exc).__name__)
		return PushResult(True, update.external_id)

	def verify_webhook(self, headers: dict, raw_body: bytes) -> bool:
		return webhooks.verify_signature(self._webhook_secret, headers, raw_body)

	def parse_webhook(self, headers: dict, raw_body: bytes) -> WebhookEvent:
		return webhooks.parse_webhook(self._webhook_secret, headers, raw_body)
