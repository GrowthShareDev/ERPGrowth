import unittest
from datetime import UTC, datetime, timezone
from decimal import Decimal

from erpgrowth.integrations.base import StatusUpdate, StockUpdate
from erpgrowth.integrations.errors import (
	AuthError,
	ConnectorTimeout,
	NotFoundError,
	PermanentError,
	RateLimitError,
	RetryableError,
)
from erpgrowth.integrations.woocommerce.client import WooClient, to_iso_utc
from erpgrowth.integrations.woocommerce.connector import WooCommerceConnector

SINCE = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)


class FakeResponse:
	def __init__(self, status=200, body=None, headers=None, bad_json=False):
		self.status_code = status
		self._body = body if body is not None else {}
		self.headers = headers or {}
		self._bad_json = bad_json

	def json(self):
		if self._bad_json:
			raise ValueError("not json")
		return self._body


class FakeHttp:
	"""Plays back queued responses and records every call."""

	def __init__(self, *responses):
		self.responses = list(responses)
		self.calls = []

	def request(self, method, url, **kwargs):
		self.calls.append((method, url, kwargs))
		item = self.responses.pop(0)
		if isinstance(item, Exception):
			raise item
		return item


def make_client(*responses, **kwargs):
	http = FakeHttp(*responses)
	return WooClient("https://shop.example.com/", "ck_x", "cs_x", http=http, **kwargs), http


class TestClientErrors(unittest.TestCase):
	def assert_maps(self, response, error_class):
		client, _ = make_client(response)
		with self.assertRaises(error_class):
			client.get_order("1")

	def test_status_codes_map_to_error_classes(self):
		self.assert_maps(FakeResponse(401), AuthError)
		self.assert_maps(FakeResponse(403), AuthError)
		self.assert_maps(FakeResponse(404), NotFoundError)
		self.assert_maps(FakeResponse(500), RetryableError)
		self.assert_maps(FakeResponse(503), RetryableError)
		self.assert_maps(FakeResponse(400), PermanentError)
		self.assert_maps(FakeResponse(302), PermanentError)

	def test_rate_limit_carries_retry_after(self):
		client, _ = make_client(FakeResponse(429, headers={"Retry-After": "42"}))
		with self.assertRaises(RateLimitError) as ctx:
			client.get_order("1")
		self.assertEqual(ctx.exception.retry_after, 42.0)
		self.assertIsInstance(ctx.exception, RetryableError)

	def test_html_answer_with_200_is_retryable(self):
		self.assert_maps(FakeResponse(200, bad_json=True), RetryableError)

	def test_network_failures_are_retryable(self):
		self.assert_maps_exc(TimeoutError("slow"))
		self.assert_maps_exc(ConnectionResetError("reset"))

	def assert_maps_exc(self, exc):
		client, _ = make_client(exc)
		with self.assertRaises(ConnectorTimeout):
			client.get_order("1")

	def test_http_store_url_is_refused(self):
		with self.assertRaises(PermanentError):
			WooClient("http://shop.example.com", "k", "s")
		WooClient("http://localhost:8080", "k", "s", allow_insecure=True)

	def test_redirects_are_not_followed_and_keys_stay_out_of_the_url(self):
		client, http = make_client(FakeResponse(200, {"id": 1}))
		client.get_order("1")
		_method, url, kwargs = http.calls[0]
		self.assertEqual(url, "https://shop.example.com/wp-json/wc/v3/orders/1")
		self.assertFalse(kwargs["allow_redirects"])
		self.assertEqual(kwargs["auth"], ("ck_x", "cs_x"))
		self.assertNotIn("ck_x", url)


class TestClientCalls(unittest.TestCase):
	def test_list_orders_params_and_paging(self):
		client, http = make_client(FakeResponse(200, [{"id": 1}], headers={"X-WP-TotalPages": "3"}))
		orders, pages = client.list_orders(SINCE, SINCE.replace(hour=12), page=2)
		self.assertEqual((orders, pages), ([{"id": 1}], 3))
		params = http.calls[0][2]["params"]
		self.assertEqual(params["modified_after"], "2026-12-14T10:00:00")
		self.assertEqual(params["modified_before"], "2026-12-14T12:00:00")
		self.assertEqual(params["dates_are_gmt"], "true")
		self.assertEqual(params["orderby"], "modified")
		self.assertEqual(params["order"], "asc")
		self.assertEqual(params["page"], 2)
		self.assertEqual(params["per_page"], 100)

	def test_naive_datetime_is_refused(self):
		with self.assertRaises(ValueError):
			to_iso_utc(datetime(2026, 12, 14, 10, 0))

	def test_local_time_is_converted_to_utc(self):
		dhaka = datetime.fromisoformat("2026-12-14T16:00:00+06:00")
		self.assertEqual(to_iso_utc(dhaka), "2026-12-14T10:00:00")

	def test_batch_stock_splits_in_chunks_of_100(self):
		answers = [FakeResponse(200, {"update": []}) for _ in range(3)]
		client, http = make_client(*answers)
		client.batch_update_stock([{"id": i, "stock_quantity": 1} for i in range(250)])
		sizes = [len(call[2]["json"]["update"]) for call in http.calls]
		self.assertEqual(sizes, [100, 100, 50])
		self.assertTrue(all(call[1].endswith("/products/batch") for call in http.calls))
		self.assertEqual(http.calls[0][2]["json"]["update"][0]["manage_stock"], True)

	def test_variation_batch_uses_parent_path(self):
		client, http = make_client(FakeResponse(200, {"update": []}))
		client.batch_update_stock([{"id": 9, "stock_quantity": 2}], product_id=502)
		self.assertTrue(http.calls[0][1].endswith("/products/502/variations/batch"))

	def test_private_note(self):
		client, http = make_client(FakeResponse(200, {"id": 5}))
		client.add_order_note("1001", "hello")
		self.assertEqual(http.calls[0][2]["json"], {"note": "hello", "customer_note": False})


class TestConnector(unittest.TestCase):
	def connector(self, *responses):
		client, http = make_client(*responses)
		return WooCommerceConnector(client, webhook_secret="s"), http

	def test_fetch_orders_cursor(self):
		conn, _ = self.connector(
			FakeResponse(200, [{"id": 1}], headers={"X-WP-TotalPages": "2"}),
			FakeResponse(200, [{"id": 2}], headers={"X-WP-TotalPages": "2"}),
		)
		first = conn.fetch_orders(SINCE)
		self.assertEqual(first.next_cursor, "2")
		last = conn.fetch_orders(SINCE, page_cursor=first.next_cursor)
		self.assertIsNone(last.next_cursor)

	def test_order_totals_walks_every_page(self):
		page1 = [
			{"id": 1, "status": "processing", "total": "100.50", "currency": "BDT"},
			{"id": 2, "status": "on-hold", "total": "50", "currency": "BDT"},
		]
		page2 = [{"id": 3, "status": "processing", "total": "10", "currency": "BDT"}]
		conn, http = self.connector(
			FakeResponse(200, page1, headers={"X-WP-TotalPages": "2"}),
			FakeResponse(200, page2, headers={"X-WP-TotalPages": "2"}),
		)
		totals = conn.order_totals(SINCE, SINCE.replace(day=15))
		self.assertEqual(totals.count, 3)
		self.assertEqual(totals.grand_total_by_currency, {"BDT": Decimal("160.50")})
		self.assertEqual(totals.ids_by_status["processing"], ["1", "3"])
		self.assertEqual(http.calls[0][2]["params"]["_fields"], "id,status,total,currency")

	def test_push_stock_mixes_products_and_variations(self):
		conn, http = self.connector(
			FakeResponse(200, {"update": [{"id": 501}, {"id": 503, "error": {"code": "bad_id"}}]}),
			FakeResponse(200, {"update": [{"id": 9021}]}),
		)
		results = conn.push_stock(
			[
				StockUpdate(product_id=501, qty=5),
				StockUpdate(product_id=503, qty=-4),
				StockUpdate(product_id=502, variation_id=9021, qty=3),
			]
		)
		self.assertEqual(
			[(r.external_id, r.ok) for r in results], [("501", True), ("503", False), ("9021", True)]
		)
		self.assertEqual(results[1].error, "bad_id")
		self.assertEqual(http.calls[0][2]["json"]["update"][1]["stock_quantity"], 0)
		self.assertTrue(http.calls[1][1].endswith("/products/502/variations/batch"))

	def test_push_stock_failure_is_reported_per_item_not_raised(self):
		conn, _ = self.connector(FakeResponse(500))
		results = conn.push_stock([StockUpdate(product_id=501, qty=5)])
		self.assertEqual((results[0].ok, results[0].error), (False, "RetryableError"))

	def test_push_status_with_note(self):
		conn, http = self.connector(FakeResponse(200, {}), FakeResponse(200, {}))
		result = conn.push_status(StatusUpdate("1001", "completed", "Shipped with Pathao"))
		self.assertTrue(result.ok)
		self.assertEqual([c[0] for c in http.calls], ["PUT", "POST"])

	def test_push_status_note_only(self):
		conn, http = self.connector(FakeResponse(200, {}))
		self.assertTrue(conn.push_status(StatusUpdate("1001", None, "Shipped")).ok)
		self.assertEqual([c[0] for c in http.calls], ["POST"])

	def test_push_status_auth_failure(self):
		conn, _ = self.connector(FakeResponse(401))
		result = conn.push_status(StatusUpdate("1001", "completed"))
		self.assertEqual((result.ok, result.error), (False, "AuthError"))

	def test_push_product_is_not_supported_yet(self):
		from erpgrowth.integrations.errors import NotSupported

		conn, _ = self.connector()
		with self.assertRaises(NotSupported):
			conn.push_product({})
