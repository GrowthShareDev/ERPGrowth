import json
import unittest
from datetime import UTC, datetime, timezone

from erpgrowth.integrations.errors import InvalidSignature, PermanentError
from erpgrowth.integrations.woocommerce import webhooks
from erpgrowth.tests.woo_samples import SIMPLE_ORDER

SECRET = "test-secret"


def signed_headers(body: bytes, topic="order.updated", secret=SECRET):
	return {
		"X-WC-Webhook-Signature": webhooks.compute_signature(secret, body),
		"X-WC-Webhook-Topic": topic,
	}


class TestSignature(unittest.TestCase):
	def setUp(self):
		self.body = json.dumps(SIMPLE_ORDER).encode()

	def test_known_vector(self):
		# base64(HMAC-SHA256("key", "The quick brown fox jumps over the lazy dog"))
		self.assertEqual(
			webhooks.compute_signature("key", b"The quick brown fox jumps over the lazy dog"),
			"97yD9DBThCSxMpjmqm+xQ+9NWaFJRhdZl0edvC0aPNg=",
		)

	def test_valid(self):
		self.assertTrue(webhooks.verify_signature(SECRET, signed_headers(self.body), self.body))

	def test_header_name_is_case_insensitive(self):
		headers = {k.lower(): v for k, v in signed_headers(self.body).items()}
		self.assertTrue(webhooks.verify_signature(SECRET, headers, self.body))

	def test_tampered_body_fails(self):
		headers = signed_headers(self.body)
		self.assertFalse(webhooks.verify_signature(SECRET, headers, self.body + b" "))

	def test_wrong_secret_fails(self):
		self.assertFalse(webhooks.verify_signature("other", signed_headers(self.body), self.body))

	def test_missing_header_fails(self):
		self.assertFalse(webhooks.verify_signature(SECRET, {}, self.body))
		self.assertFalse(webhooks.verify_signature(SECRET, None, self.body))

	def test_empty_secret_always_fails(self):
		headers = signed_headers(self.body, secret="")
		self.assertFalse(webhooks.verify_signature("", headers, self.body))


class TestParse(unittest.TestCase):
	def test_order_event(self):
		body = json.dumps(SIMPLE_ORDER).encode()
		event = webhooks.parse_webhook(SECRET, signed_headers(body, "order.created"), body)
		self.assertEqual(event.topic, "order.created")
		self.assertEqual(event.external_id, "1001")
		self.assertEqual(event.event_time_utc, datetime(2026, 12, 14, 10, 5, 30, tzinfo=UTC))
		self.assertTrue(webhooks.should_process(event))

	def test_bad_signature_raises_before_parsing(self):
		body = json.dumps(SIMPLE_ORDER).encode()
		headers = signed_headers(body, secret="wrong")
		with self.assertRaises(InvalidSignature):
			webhooks.parse_webhook(SECRET, headers, body)

	def test_creation_ping_is_valid_but_ignored(self):
		body = b"webhook_id=42"
		event = webhooks.parse_webhook(SECRET, signed_headers(body, topic=""), body)
		self.assertEqual(event.topic, "ping")
		self.assertIsNone(event.external_id)
		self.assertFalse(webhooks.should_process(event))

	def test_other_topics_are_not_processed(self):
		body = json.dumps({"id": 5}).encode()
		event = webhooks.parse_webhook(SECRET, signed_headers(body, "product.updated"), body)
		self.assertFalse(webhooks.should_process(event))

	def test_json_that_is_not_an_object(self):
		body = b"[1, 2]"
		with self.assertRaises(PermanentError):
			webhooks.parse_webhook(SECRET, signed_headers(body), body)
