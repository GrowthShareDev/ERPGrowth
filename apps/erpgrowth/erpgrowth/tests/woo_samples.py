"""Hand written WooCommerce payloads shaped like the wc/v3 API.

All names, numbers and addresses are invented. Replace or extend these with
real recorded payloads from the staging store once it is connected.
"""

import copy

SIMPLE_ORDER = {
	"id": 1001,
	"number": "1001",
	"status": "processing",
	"currency": "BDT",
	"prices_include_tax": False,
	"date_created_gmt": "2026-12-14T10:00:00",
	"date_modified_gmt": "2026-12-14T10:05:30",
	"customer_id": 0,
	"payment_method": "bacs",
	"payment_method_title": "Bank transfer",
	"transaction_id": "",
	"discount_total": "0.00",
	"total": "2300.00",
	"total_tax": "0.00",
	"customer_note": "Please call before delivery",
	"billing": {
		"first_name": "Test",
		"last_name": "Buyer",
		"company": "",
		"address_1": "House 1, Road 2",
		"address_2": "",
		"city": "Dhaka",
		"state": "BD-13",
		"postcode": "1212",
		"country": "BD",
		"email": "test.buyer@example.com",
		"phone": "01712-345678",
	},
	"shipping": {
		"first_name": "Test",
		"last_name": "Buyer",
		"company": "",
		"address_1": "House 1, Road 2",
		"address_2": "",
		"city": "Dhaka",
		"state": "BD-13",
		"postcode": "1212",
		"country": "BD",
		"phone": "",
	},
	"line_items": [
		{
			"id": 11,
			"name": "Cotton Panjabi",
			"product_id": 501,
			"variation_id": 0,
			"quantity": 2,
			"subtotal": "2000.00",
			"total": "2000.00",
			"total_tax": "0.00",
			"sku": "PNJ-001",
		}
	],
	"shipping_lines": [{"id": 21, "method_title": "Inside Dhaka", "total": "300.00", "total_tax": "0.00"}],
	"fee_lines": [],
	"coupon_lines": [],
}


def cod_order_with_coupon() -> dict:
	order = copy.deepcopy(SIMPLE_ORDER)
	order.update(
		{
			"id": 1002,
			"number": "1002",
			"payment_method": "cod",
			"payment_method_title": "Cash on delivery",
			"discount_total": "200.00",
			"total": "2100.00",
			"coupon_lines": [{"id": 31, "code": "WELCOME10", "discount": "200.00"}],
			"line_items": [
				{
					"id": 12,
					"name": "Cotton Panjabi - Blue / L",
					"product_id": 502,
					"variation_id": 9021,
					"quantity": 2,
					"subtotal": "2000.00",
					"total": "1800.00",
					"total_tax": "0.00",
					"sku": "PNJ-002-BL-L",
				}
			],
		}
	)
	order["fee_lines"] = [{"id": 41, "name": "COD fee", "total": "100.00", "total_tax": "0.00"}]
	return order
