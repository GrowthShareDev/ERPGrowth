"""Redaction for anything written to Sync Log (see docs/SECURITY.md).

Secrets are replaced completely. Customer PII is masked so a log row can still
be matched by a human without exposing the person.
"""

from __future__ import annotations

import re

SECRET_KEYS = re.compile(
	r"(secret|token|password|passwd|api[_-]?key|consumer[_-]?key|authorization|signature|cookie)",
	re.IGNORECASE,
)
EMAIL_KEYS = {"email", "billing_email", "customer_email"}
PHONE_KEYS = {"phone", "mobile", "billing_phone", "shipping_phone"}
ADDRESS_KEYS = {"address_1", "address_2", "address", "street"}
NAME_KEYS = {"first_name", "last_name", "full_name", "customer_name"}

MASK = "***"


def mask_email(value: str) -> str:
	if "@" not in value:
		return MASK
	local, _, domain = value.partition("@")
	return f"{local[:1]}{MASK}@{domain}"


def mask_phone(value: str) -> str:
	digits = re.sub(r"\D", "", value)
	return f"{MASK}{digits[-3:]}" if len(digits) > 3 else MASK


def mask_name(value: str) -> str:
	return f"{value[:1]}{MASK}" if value else value


def redact(data):
	"""Return a deep copy of `data` with secrets removed and PII masked."""
	if isinstance(data, dict):
		out = {}
		for key, value in data.items():
			lowered = str(key).lower()
			if SECRET_KEYS.search(lowered):
				out[key] = MASK
			elif isinstance(value, str) and lowered in EMAIL_KEYS:
				out[key] = mask_email(value)
			elif isinstance(value, str) and lowered in PHONE_KEYS:
				out[key] = mask_phone(value)
			elif isinstance(value, str) and lowered in ADDRESS_KEYS:
				out[key] = MASK if value else value
			elif isinstance(value, str) and lowered in NAME_KEYS:
				out[key] = mask_name(value)
			else:
				out[key] = redact(value)
		return out
	if isinstance(data, list):
		return [redact(item) for item in data]
	return data
