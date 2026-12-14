"""Pure functions that turn WooCommerce payloads into ERP-shaped dicts and back.

No frappe imports and no network, so every rule here is unit tested on recorded
sample payloads. Money is Decimal, times are timezone aware UTC.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timezone
from decimal import Decimal

# Orders we import. Unpaid and draft orders wait until they are paid.
IMPORT_STATUSES = frozenset({"processing", "on-hold"})

WOO_TO_CANONICAL = {
	"pending": "Pending Payment",
	"processing": "Confirmed",
	"on-hold": "On Hold",
	"completed": "Delivered",
	"cancelled": "Cancelled",
	"refunded": "Refunded",
	"failed": "Failed",
}

# What the ERP tells WooCommerce. Shipped has no Woo status, it goes as a note.
CANONICAL_TO_WOO = {
	"Pending Payment": "pending",
	"Confirmed": "processing",
	"On Hold": "on-hold",
	"Packed": "processing",
	"Shipped": None,
	"Delivered": "completed",
	"Cancelled": "cancelled",
	"Refunded": "refunded",
	"Returned": "refunded",
	"Failed": "failed",
}

BD_MOBILE = re.compile(r"^\+8801[3-9]\d{8}$")


def parse_gmt(value: str | None) -> datetime | None:
	"""Parse a WooCommerce `*_gmt` timestamp such as 2026-12-14T10:00:00."""
	if not value:
		return None
	parsed = datetime.fromisoformat(value)
	if parsed.tzinfo is None:
		return parsed.replace(tzinfo=UTC)
	return parsed.astimezone(UTC)


def money(value) -> Decimal:
	if value in (None, ""):
		return Decimal("0")
	return Decimal(str(value))


def normalize_phone_bd(raw: str | None) -> tuple[str, bool]:
	"""Return (phone, is_valid_bd_mobile).

	Valid Bangladesh mobiles become +8801XXXXXXXXX. Anything else is returned
	cleaned but unchanged, with False, so the order still imports.
	"""
	if not raw:
		return "", False
	cleaned = re.sub(r"[^\d+]", "", raw)
	digits = cleaned.lstrip("+")
	if digits.startswith("880"):
		candidate = f"+{digits}"
	elif digits.startswith("0") and len(digits) == 11:
		candidate = f"+88{digits}"
	elif len(digits) == 10 and digits.startswith("1"):
		candidate = f"+880{digits}"
	else:
		return cleaned, False
	if BD_MOBILE.match(candidate):
		return candidate, True
	return cleaned, False


def _address(raw: dict) -> dict:
	phone, _ = normalize_phone_bd(raw.get("phone"))
	return {
		"first_name": raw.get("first_name") or "",
		"last_name": raw.get("last_name") or "",
		"company": raw.get("company") or "",
		"address_1": raw.get("address_1") or "",
		"address_2": raw.get("address_2") or "",
		"city": raw.get("city") or "",
		"state": raw.get("state") or "",
		"postcode": raw.get("postcode") or "",
		"country": raw.get("country") or "",
		"phone": phone,
	}


def map_line_item(item: dict) -> dict:
	qty = money(item.get("quantity"))
	subtotal = money(item.get("subtotal"))
	total = money(item.get("total"))
	return {
		"external_line_id": str(item.get("id")),
		"product_id": item.get("product_id") or None,
		"variation_id": item.get("variation_id") or None,
		"sku": item.get("sku") or "",
		"name": item.get("name") or "",
		"qty": qty,
		# Woo subtotal and total never include tax, tax is in *_tax fields
		"rate": (subtotal / qty) if qty else Decimal("0"),
		"discount": subtotal - total,
		"tax": money(item.get("total_tax")),
	}


def map_order(raw: dict, store_key: str, status_map: dict[str, str] | None = None) -> dict:
	"""Convert one WooCommerce order into the dict the handler consumes."""
	order_id = str(raw["id"])
	status = raw.get("status") or ""
	billing = _address(raw.get("billing") or {})
	shipping = _address(raw.get("shipping") or {})
	phone, phone_valid = normalize_phone_bd((raw.get("billing") or {}).get("phone"))
	status_map = {**WOO_TO_CANONICAL, **(status_map or {})}

	return {
		"external_key": f"{store_key}:{order_id}",
		"external_id": order_id,
		"number": str(raw.get("number") or order_id),
		"status": status,
		"canonical_status": status_map.get(status),
		"importable": status in IMPORT_STATUSES,
		"is_cod": raw.get("payment_method") == "cod",
		"payment_method": raw.get("payment_method") or "",
		"payment_method_title": raw.get("payment_method_title") or "",
		"transaction_id": raw.get("transaction_id") or "",
		"currency": raw.get("currency") or "",
		"prices_include_tax": bool(raw.get("prices_include_tax")),
		"created_utc": parse_gmt(raw.get("date_created_gmt")),
		"modified_utc": parse_gmt(raw.get("date_modified_gmt")),
		"customer": {
			"name": f"{billing['first_name']} {billing['last_name']}".strip(),
			"email": (raw.get("billing") or {}).get("email") or "",
			"phone": phone,
			"phone_valid": phone_valid,
			"woo_customer_id": raw.get("customer_id") or None,
		},
		"billing": billing,
		"shipping": shipping,
		"lines": [map_line_item(item) for item in raw.get("line_items") or []],
		"shipping_lines": [
			{
				"method_title": line.get("method_title") or "",
				"total": money(line.get("total")),
				"tax": money(line.get("total_tax")),
			}
			for line in raw.get("shipping_lines") or []
		],
		"fee_lines": [
			{
				"name": line.get("name") or "",
				"total": money(line.get("total")),
				"tax": money(line.get("total_tax")),
			}
			for line in raw.get("fee_lines") or []
		],
		"coupons": [c.get("code") for c in raw.get("coupon_lines") or [] if c.get("code")],
		"discount_total": money(raw.get("discount_total")),
		"total": money(raw.get("total")),
		"total_tax": money(raw.get("total_tax")),
		"customer_note": raw.get("customer_note") or "",
	}


def is_stale(incoming_modified: datetime | None, stored_modified: datetime | None) -> bool:
	"""True if an update is older than what we already hold. Equal counts as stale."""
	if incoming_modified is None or stored_modified is None:
		return False
	return incoming_modified <= stored_modified


def woo_status_for(canonical_status: str) -> str | None:
	"""Woo status to push for an ERP status. None means send a note only."""
	if canonical_status not in CANONICAL_TO_WOO:
		raise ValueError(f"No WooCommerce status mapping for {canonical_status!r}")
	return CANONICAL_TO_WOO[canonical_status]


def pushable_qty(actual: float, reserved: float, safety: float = 0) -> int:
	"""Stock to show the shop: actual minus reserved minus safety, never below 0."""
	return max(int(actual - reserved - safety), 0)


def shipped_note(courier: str, tracking_code: str) -> str:
	return f"Shipped with {courier}. Tracking code: {tracking_code}"
