import itertools
import random
import unittest

from erpgrowth.integrations.redact import redact
from erpgrowth.integrations.retry import backoff_seconds
from erpgrowth.tests.woo_samples import SIMPLE_ORDER


class TestRedact(unittest.TestCase):
	def test_secrets_are_removed_everywhere(self):
		data = {
			"consumer_key": "ck_123",
			"headers": {"Authorization": "Basic abc", "X-WC-Webhook-Signature": "sig"},
			"nested": [{"api_key": "k", "webhook_secret": "s", "ok": 1}],
		}
		out = redact(data)
		self.assertEqual(out["consumer_key"], "***")
		self.assertEqual(out["headers"]["Authorization"], "***")
		self.assertEqual(out["headers"]["X-WC-Webhook-Signature"], "***")
		self.assertEqual(out["nested"][0], {"api_key": "***", "webhook_secret": "***", "ok": 1})

	def test_order_pii_is_masked_but_ids_survive(self):
		out = redact(SIMPLE_ORDER)
		billing = out["billing"]
		self.assertEqual(billing["email"], "t***@example.com")
		self.assertEqual(billing["phone"], "***678")
		self.assertEqual(billing["address_1"], "***")
		self.assertEqual(billing["first_name"], "T***")
		self.assertEqual(billing["city"], "Dhaka")
		self.assertEqual(out["id"], 1001)
		self.assertEqual(out["total"], "2300.00")

	def test_input_is_not_modified(self):
		redact(SIMPLE_ORDER)
		self.assertEqual(SIMPLE_ORDER["billing"]["email"], "test.buyer@example.com")

	def test_edge_values(self):
		self.assertEqual(redact({"email": "not-an-email"})["email"], "***")
		self.assertEqual(redact({"phone": "12"})["phone"], "***")
		self.assertEqual(redact({"address_1": ""})["address_1"], "")
		self.assertEqual(redact(None), None)


class TestBackoff(unittest.TestCase):
	def setUp(self):
		self.rng = random.Random(0)

	def test_grows_then_caps(self):
		delays = [backoff_seconds(n, rng=random.Random(1)) for n in range(1, 9)]
		self.assertTrue(all(b >= a for a, b in itertools.pairwise(delays)))
		self.assertLessEqual(delays[-1], 3600 * 1.1)
		self.assertGreaterEqual(delays[0], 60)
		self.assertLessEqual(delays[0], 66)

	def test_retry_after_wins_when_longer(self):
		self.assertEqual(backoff_seconds(1, retry_after=500, rng=self.rng), 500)
		self.assertLess(backoff_seconds(1, retry_after=1, rng=self.rng), 100)

	def test_attempt_must_be_positive(self):
		with self.assertRaises(ValueError):
			backoff_seconds(0)
