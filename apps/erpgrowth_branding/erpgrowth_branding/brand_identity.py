"""Tenant name, logo, favicon and loading screen image.

Frappe already reads these from Website Settings (login page, desk, loading
screen, browser tab), so ERPGrowth Theme Settings writes them there. Only fields
the tenant set are written, and uninstalling takes back exactly what this app
wrote, so a value someone set by hand in Website Settings is never lost.
"""

import frappe

# ERPGrowth Theme Settings field -> Website Settings field
WEBSITE_FIELDS = {
	"brand_name": "app_name",
	"app_logo": "app_logo",
	"favicon": "favicon",
	"splash_image": "splash_image",
}

# Apps whose desk icon shows the tenant logo. Our own apps keep their own icons.
REBRANDED_APPS = ("frappe", "erpnext")


def wanted_website_values(settings) -> dict:
	"""What Website Settings should hold for this tenant. Favicon and loading
	screen fall back to the logo."""
	logo = settings.get("app_logo")
	return {
		"app_name": settings.get("brand_name") or None,
		"app_logo": logo or None,
		"favicon": settings.get("favicon") or logo or None,
		"splash_image": settings.get("splash_image") or logo or None,
	}


def make_files_public(settings):
	"""A logo has to load on the login page, before anyone signs in, so its file
	must be public. Moves any private upload to public and updates the link."""
	for field in ("app_logo", "favicon", "splash_image"):
		url = settings.get(field)
		if not url or not url.startswith("/private/"):
			continue
		name = frappe.db.get_value(
			"File",
			{"file_url": url, "attached_to_doctype": settings.doctype},
			"name",
		) or frappe.db.get_value("File", {"file_url": url}, "name")
		if not name:
			continue
		file = frappe.get_doc("File", name)
		file.is_private = 0
		file.save(ignore_permissions=True)
		settings.set(field, file.file_url)


def sync_to_website_settings(settings, previous=None):
	"""Write the tenant's name and images into Website Settings.

	A field the tenant cleared is cleared there too, but only if it still holds
	the value this app wrote before.
	"""
	wanted = wanted_website_values(settings)
	before = wanted_website_values(previous) if previous else {}
	website = frappe.get_single("Website Settings")
	changed = False
	for field, value in wanted.items():
		current = website.get(field) or None
		if value:
			if current != value:
				website.set(field, value)
				changed = True
		elif current and current == before.get(field):
			website.set(field, None)
			changed = True
	if changed:
		website.save(ignore_permissions=True)


def clear_from_website_settings(settings):
	"""Remove only the values this app put in Website Settings."""
	ours = wanted_website_values(settings)
	website = frappe.get_single("Website Settings")
	changed = False
	for field, value in ours.items():
		if value and website.get(field) == value:
			website.set(field, None)
			changed = True
	if changed:
		website.save(ignore_permissions=True)


def apply_to_boot(bootinfo, settings):
	"""Show the tenant logo on the Frappe and ERPNext app icons in the desk."""
	logo = settings.get("app_logo")
	if not logo:
		return
	for app in bootinfo.get("app_data") or []:
		if isinstance(app, dict) and app.get("app_name") in REBRANDED_APPS:
			app["app_logo_url"] = logo
