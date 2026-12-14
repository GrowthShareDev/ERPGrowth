# Copyright (c) 2026, Growth Share Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from erpgrowth_branding import brand_identity
from erpgrowth_branding.theme import (
	COLOR_FIELDS,
	CUSTOM,
	PRESETS,
	build_css,
	contrast_report,
	resolve,
)
from erpgrowth_branding.theme.colors import is_hex_color, normalize_hex


class ERPGrowthThemeSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		accent_color: DF.Color | None
		app_logo: DF.AttachImage | None
		brand_focus_ring: DF.Check
		brand_name: DF.Data | None
		card_corner_style: DF.Literal["Sharp", "Default", "Rounded"]
		chart_color_1: DF.Color | None
		chart_color_2: DF.Color | None
		chart_color_3: DF.Color | None
		chart_color_4: DF.Color | None
		chart_color_5: DF.Color | None
		chart_color_6: DF.Color | None
		dark_primary_color: DF.Color | None
		dark_sidebar_color: DF.Color | None
		favicon: DF.Attach | None
		number_card_accent: DF.Check
		primary_color: DF.Color | None
		sidebar_color: DF.Color | None
		splash_image: DF.AttachImage | None
		theme_preset: DF.Literal["Growth Share Red", "Growth Share Green", "Custom"]
		tint_sidebar: DF.Check
	# end: auto-generated types

	def onload(self):
		# A site that never saved this form shows the colors in use, not blanks
		for field, value in resolve(self.as_dict()).items():
			if not self.get(field):
				self.set(field, value)
		values = self.as_dict()
		self.set_onload("theme_css", build_css(values))
		self.set_onload("contrast", contrast_report(values))
		self.set_onload("presets", PRESETS)

	def validate(self):
		if self.theme_preset == CUSTOM:
			self.check_custom_colors()
		# Store the exact colors that will be used, so the form shows what you get.
		self.update(
			{field: value for field, value in resolve(self.as_dict()).items() if field in COLOR_FIELDS}
		)
		self.check_contrast()
		brand_identity.make_files_public(self)

	def on_update(self):
		brand_identity.sync_to_website_settings(self, self.get_doc_before_save())

	def check_custom_colors(self):
		for field in COLOR_FIELDS:
			value = self.get(field)
			if not value:
				continue
			if not is_hex_color(value):
				frappe.throw(
					_("{0} must be a hex color such as #C8102E").format(
						frappe.bold(_(self.meta.get_label(field)))
					)
				)
			self.set(field, normalize_hex(value))

	def check_contrast(self):
		failing = [check for check in contrast_report(self.as_dict()) if not check["passes"]]
		if not failing:
			return
		rows = "".join(f"<li>{_(check['label'])}: {check['ratio']}:1</li>" for check in failing)
		frappe.throw(
			_("These colors make text hard to read (at least 4.5:1 is needed):")
			+ f"<ul>{rows}</ul>"
			+ _("Pick a darker or lighter shade."),
			title=_("Low Contrast"),
		)


def extend_bootinfo(bootinfo):
	"""Send the site's theme to the desk. Never blocks the desk from loading."""
	try:
		settings = frappe.get_cached_doc("ERPGrowth Theme Settings")
	except Exception:
		# Not installed yet, or mid migration: the static default theme still applies.
		return
	bootinfo.erpgrowth_theme = {"css": build_css(settings.as_dict())}
	brand_identity.apply_to_boot(bootinfo, settings)
