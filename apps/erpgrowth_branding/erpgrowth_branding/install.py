import frappe

from erpgrowth_branding import brand_identity


def before_uninstall():
	"""Take back the name, logo and favicon this app put in Website Settings."""
	if frappe.db.exists("DocType", "ERPGrowth Theme Settings"):
		brand_identity.clear_from_website_settings(frappe.get_single("ERPGrowth Theme Settings"))


def after_install():
	"""Save the theme once, so the default brand name reaches the login page and browser tab."""
	settings = frappe.get_single("ERPGrowth Theme Settings")
	settings.theme_preset = settings.theme_preset or "Growth Share Red"
	settings.brand_name = settings.brand_name or "ERP Growth"
	settings.save(ignore_permissions=True)
