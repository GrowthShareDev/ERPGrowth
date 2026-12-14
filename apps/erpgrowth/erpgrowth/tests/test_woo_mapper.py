import unittest
from datetime import UTC, datetime, timezone
from decimal import Decimal

from erpgrowth.integrations.woocommerce import mapper
from erpgrowth.tests.woo_samples import SIMPLE_ORDER, cod_order_with_coupon


class TestPhone(unittest.TestCase):
	def test_normalises_common_bd_formats(self):
		for raw in ("01712-345678", "+8801712345678", "8801712345678", "1712345678", " 017 1234 5678 "):
			self.assertEqual(mapper.normalize_phone_bd(raw), ("+8801712345678", True), raw)

	def test_invalid_numbers_are_kept_but_flagged(self):
		self.assertEqual(mapper.normalize_phone_bd("12345"), ("12345", False))
		self.assertEqual(mapper.normalize_phone_bd("01212345678"), ("01212345678", False))
		self.assertEqual(mapper.normalize_phone_bd(""), ("", False))
		self.assertEqual(mapper.normalize_phone_bd(None), ("", False))


class TestParseGmt(unittest.TestCase):
	def test_naive_is_utc(self):
		self.assertEqual(mapper.parse_gmt("2026-12-14T10:00:00"), datetime(2026, 12, 14, 10, 0, tzinfo=UTC))

	def test_offset_is_converted(self):
		self.assertEqual(
			mapper.parse_gmt("2026-12-14T16:00:00+06:00"), datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
		)

	def test_empty(self):
		self.assertIsNone(mapper.parse_gmt(None))
		self.assertIsNone(mapper.parse_gmt(""))


class TestMapOrder(unittest.TestCase):
	def test_simple_order(self):
		order = mapper.map_order(SIMPLE_ORDER, "shop-a")
		self.assertEqual(order["external_key"], "shop-a:1001")
		self.assertTrue(order["importable"])
		self.assertFalse(order["is_cod"])
		self.assertEqual(order["canonical_status"], "Confirmed")
		self.assertEqual(order["customer"]["phone"], "+8801712345678")
		self.assertTrue(order["customer"]["phone_valid"])
		self.assertEqual(order["customer"]["name"], "Test Buyer")
		self.assertEqual(order["total"], Decimal("2300.00"))
		self.assertEqual(order["created_utc"], datetime(2026, 12, 14, 10, 0, tzinfo=UTC))
		line = order["lines"][0]
		self.assertEqual(line["qty"], Decimal("2"))
		self.assertEqual(line["rate"], Decimal("1000"))
		self.assertEqual(line["discount"], Decimal("0"))
		self.assertIsNone(line["variation_id"])
		self.assertEqual(order["shipping_lines"][0]["total"], Decimal("300.00"))

	def test_cod_order_with_coupon_variation_and_fee(self):
		order = mapper.map_order(cod_order_with_coupon(), "shop-a")
		self.assertTrue(order["is_cod"])
		self.assertEqual(order["coupons"], ["WELCOME10"])
		self.assertEqual(order["discount_total"], Decimal("200.00"))
		self.assertEqual(order["fee_lines"][0]["total"], Decimal("100.00"))
		line = order["lines"][0]
		self.assertEqual(line["variation_id"], 9021)
		self.assertEqual(line["discount"], Decimal("200.00"))
		self.assertEqual(line["rate"], Decimal("1000"))

	def test_two_stores_never_collide(self):
		a = mapper.map_order(SIMPLE_ORDER, "shop-a")
		b = mapper.map_order(SIMPLE_ORDER, "shop-b")
		self.assertNotEqual(a["external_key"], b["external_key"])

	def test_unpaid_and_draft_orders_are_not_importable(self):
		for status in ("pending", "checkout-draft", "cancelled", "completed", "failed"):
			raw = {**SIMPLE_ORDER, "status": status}
			self.assertFalse(mapper.map_order(raw, "s")["importable"], status)
		for status in ("processing", "on-hold"):
			raw = {**SIMPLE_ORDER, "status": status}
			self.assertTrue(mapper.map_order(raw, "s")["importable"], status)

	def test_custom_status_map_overrides_default(self):
		raw = {**SIMPLE_ORDER, "status": "awaiting-call"}
		order = mapper.map_order(raw, "s", status_map={"awaiting-call": "On Hold"})
		self.assertEqual(order["canonical_status"], "On Hold")
		self.assertIsNone(mapper.map_order(raw, "s")["canonical_status"])

	def test_missing_optional_parts_do_not_crash(self):
		order = mapper.map_order({"id": 7, "status": "processing"}, "s")
		self.assertEqual(order["lines"], [])
		self.assertEqual(order["total"], Decimal("0"))
		self.assertIsNone(order["created_utc"])

	def test_zero_quantity_line_has_zero_rate(self):
		line = mapper.map_line_item({"id": 1, "quantity": 0, "subtotal": "0", "total": "0"})
		self.assertEqual(line["rate"], Decimal("0"))


class TestStale(unittest.TestCase):
	def test_older_and_equal_are_stale(self):
		stored = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
		older = datetime(2026, 12, 14, 9, 59, tzinfo=UTC)
		newer = datetime(2026, 12, 14, 10, 1, tzinfo=UTC)
		self.assertTrue(mapper.is_stale(older, stored))
		self.assertTrue(mapper.is_stale(stored, stored))
		self.assertFalse(mapper.is_stale(newer, stored))

	def test_unknown_times_are_not_stale(self):
		self.assertFalse(mapper.is_stale(None, datetime.now(UTC)))
		self.assertFalse(mapper.is_stale(datetime.now(UTC), None))


class TestOutbound(unittest.TestCase):
	def test_status_mapping(self):
		self.assertEqual(mapper.woo_status_for("Packed"), "processing")
		self.assertEqual(mapper.woo_status_for("Delivered"), "completed")
		self.assertEqual(mapper.woo_status_for("Returned"), "refunded")
		self.assertIsNone(mapper.woo_status_for("Shipped"))

	def test_unknown_status_raises(self):
		with self.assertRaises(ValueError):
			mapper.woo_status_for("Teleported")

	def test_pushable_qty(self):
		self.assertEqual(mapper.pushable_qty(10, 3, 2), 5)
		self.assertEqual(mapper.pushable_qty(10, 3), 7)
		self.assertEqual(mapper.pushable_qty(2, 5, 1), 0)
		self.assertEqual(mapper.pushable_qty(7.9, 0), 7)

	def test_shipped_note(self):
		self.assertEqual(mapper.shipped_note("Pathao", "PT123"), "Shipped with Pathao. Tracking code: PT123")
