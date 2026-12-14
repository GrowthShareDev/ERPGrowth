"""WooCommerce webhook verification and parsing.

WooCommerce signs the raw request body with HMAC-SHA256 using the webhook
secret and sends it base64 encoded in `X-WC-Webhook-Signature`.
Never re-serialise the JSON before checking, the signature covers the exact bytes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json

from erpgrowth.integrations.base import WebhookEvent
from erpgrowth.integrations.errors import InvalidSignature, PermanentError
from erpgrowth.integrations.woocommerce.mapper import parse_gmt

SIGNATURE_HEADER = "x-wc-webhook-signature"
TOPIC_HEADER = "x-wc-webhook-topic"

HANDLED_TOPICS = frozenset({"order.created", "order.updated"})


def _lower(headers: dict) -> dict:
	return {str(k).lower(): v for k, v in (headers or {}).items()}


def compute_signature(secret: str, raw_body: bytes) -> str:
	digest = hmac.new(secret.encode(), raw_body, hashlib.sha256).digest()
	return base64.b64encode(digest).decode()


def verify_signature(secret: str, headers: dict, raw_body: bytes) -> bool:
	"""Constant time check. A missing secret or header always fails."""
	if not secret:
		return False
	received = _lower(headers).get(SIGNATURE_HEADER)
	if not received:
		return False
	return hmac.compare_digest(compute_signature(secret, raw_body), received)


def parse_webhook(secret: str, headers: dict, raw_body: bytes) -> WebhookEvent:
	"""Verify, then parse. Raises InvalidSignature before reading the body."""
	if not verify_signature(secret, headers, raw_body):
		raise InvalidSignature("WooCommerce webhook signature did not match")

	topic = _lower(headers).get(TOPIC_HEADER, "")
	try:
		payload = json.loads(raw_body)
	except ValueError:
		# WooCommerce sends a form encoded ping (webhook_id=N) when a webhook
		# is created. It is signed, valid and carries nothing to import.
		return WebhookEvent(topic=topic or "ping", external_id=None, event_time_utc=None, payload={})

	if not isinstance(payload, dict):
		raise PermanentError("WooCommerce webhook body is not a JSON object")

	return WebhookEvent(
		topic=topic,
		external_id=str(payload["id"]) if payload.get("id") is not None else None,
		event_time_utc=parse_gmt(payload.get("date_modified_gmt")),
		payload=payload,
	)


def should_process(event: WebhookEvent) -> bool:
	"""Only order topics with an order id are worth a background job."""
	return event.topic in HANDLED_TOPICS and event.external_id is not None
