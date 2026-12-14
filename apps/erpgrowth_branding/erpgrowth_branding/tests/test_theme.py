import json
import re
import unittest
from pathlib import Path

from erpgrowth_branding.theme import (
	CHART_FIELDS,
	COLOR_FIELDS,
	CUSTOM,
	DEFAULT_PRESET,
	GREEN,
	PRESETS,
	RED,
	build_css,
	chart_palette,
	contrast_report,
	fill_for,
	resolve,
	sequential_ramp,
)
from erpgrowth_branding.theme.colors import (
	best_text_color,
	contrast_ratio,
	is_hex_color,
	mix,
	normalize_hex,
	readable_on,
)

APP = Path(__file__).parents[1]
BRAND_CSS = APP / "public" / "css" / "erpgrowth_brand.css"
SETTINGS_JSON = (
	APP / "erpgrowthbranding" / "doctype" / "erpgrowth_theme_settings" / "erpgrowth_theme_settings.json"
)


class TestColors(unittest.TestCase):
	def test_hex_parsing(self):
		self.assertTrue(is_hex_color("#abc"))
		self.assertTrue(is_hex_color("C8102E"))
		self.assertFalse(is_hex_color("red"))
		self.assertFalse(is_hex_color("#12345"))
		self.assertFalse(is_hex_color(None))
		self.assertEqual(normalize_hex("abc"), "#AABBCC")
		self.assertEqual(normalize_hex(" #c8102e "), "#C8102E")

	def test_contrast_matches_wcag_reference_values(self):
		self.assertAlmostEqual(contrast_ratio("#000000", "#FFFFFF"), 21.0, places=2)
		self.assertAlmostEqual(contrast_ratio("#777777", "#FFFFFF"), 4.48, places=2)

	def test_mix(self):
		self.assertEqual(mix("#000000", "#FFFFFF", 0.5), "#808080")
		self.assertEqual(mix("#C8102E", "#000000", 0), "#C8102E")

	def test_text_color_choice(self):
		self.assertEqual(best_text_color("#C8102E", "#FFFFFF", "#1A0402"), "#FFFFFF")
		self.assertEqual(best_text_color("#CCFF00", "#FFFFFF", "#1A0402"), "#1A0402")

	def test_readable_on_dark_page(self):
		ink = readable_on("#C8102E", "#171717")
		self.assertGreaterEqual(contrast_ratio(ink, "#171717"), 4.5)
		# already readable colors are left alone
		self.assertEqual(readable_on("#C8102E", "#FFFFFF"), "#C8102E")


class TestPresets(unittest.TestCase):
	def test_presets_only_use_the_brand_palette(self):
		brand = set(RED.values()) | set(GREEN.values())
		for name, preset in PRESETS.items():
			self.assertEqual(set(preset), set(COLOR_FIELDS), name)
			self.assertLessEqual(set(preset.values()), brand, name)

	def test_presets_pass_contrast(self):
		for name in PRESETS:
			for check in contrast_report({"theme_preset": name}):
				self.assertTrue(check["passes"], f"{name}: {check}")

	def test_resolve_defaults(self):
		v = resolve({})
		self.assertEqual(v["theme_preset"], DEFAULT_PRESET)
		self.assertEqual(v["primary_color"], RED["red_700"])
		self.assertEqual(v["tint_sidebar"], 1)
		self.assertEqual(v["card_corner_style"], "Default")

	def test_preset_wins_over_stored_colors(self):
		v = resolve({"theme_preset": "Growth Share Green", "primary_color": "#123456"})
		self.assertEqual(v["primary_color"], GREEN["green_700"])

	def test_custom_keeps_valid_colors_and_falls_back_for_bad_ones(self):
		v = resolve({"theme_preset": CUSTOM, "primary_color": "#123456", "accent_color": "nope"})
		self.assertEqual(v["primary_color"], "#123456")
		self.assertEqual(v["accent_color"], PRESETS[DEFAULT_PRESET]["accent_color"])

	def test_low_contrast_custom_color_fails(self):
		report = contrast_report({"theme_preset": CUSTOM, "sidebar_color": "#555555"})
		failing = [c["label"] for c in report if not c["passes"]]
		self.assertEqual(failing, ["Sidebar text (light mode)"])

	def test_lime_primary_gets_dark_text(self):
		fill = fill_for(GREEN["lime"])
		self.assertEqual(fill["text"], RED["red_950"])

	def test_settings_defaults_match_default_preset(self):
		fields = {f["fieldname"]: f for f in json.loads(SETTINGS_JSON.read_text())["fields"]}
		self.assertEqual(fields["theme_preset"]["default"], DEFAULT_PRESET)
		self.assertEqual(fields["theme_preset"]["options"].split("\n"), [*PRESETS, CUSTOM])
		for field, value in PRESETS[DEFAULT_PRESET].items():
			self.assertEqual(fields[field].get("default"), value, field)

	def test_chart_palette(self):
		self.assertEqual(chart_palette({}), [PRESETS[DEFAULT_PRESET][f] for f in CHART_FIELDS])


class TestCss(unittest.TestCase):
	def test_both_modes_are_themed(self):
		css = build_css({})
		self.assertIn(':root,\n[data-theme="light"] {', css)
		self.assertIn('[data-theme="dark"] {', css)
		self.assertIn("--gs-sidebar-bg: #FEF5F4;", css)
		self.assertIn("--gs-sidebar-bg: #1A0402;", css)

	def test_only_custom_properties_are_set(self):
		css = build_css({"theme_preset": CUSTOM, "primary_color": "#123456", "brand_focus_ring": 0})
		declarations = re.findall(r"^\s+([^:\s]+):", css, flags=re.M)
		self.assertTrue(declarations)
		for name in declarations:
			self.assertTrue(name.startswith("--gs-"), name)
		self.assertNotIn("!important", css)

	def test_options_turn_off_cleanly(self):
		css = build_css({"tint_sidebar": 0, "number_card_accent": 0, "brand_focus_ring": 0})
		self.assertIn("--gs-sidebar-bg: var(--surface-sidebar);", css)
		self.assertIn("--gs-sidebar-bg: var(--surface-gray-1);", css)
		self.assertIn("--gs-card-accent: transparent;", css)
		self.assertIn("--gs-focus: var(--gs-focus-neutral);", css)

	def test_sequential_ramp_starts_at_chart_color_and_lightens(self):
		ramp = sequential_ramp("#C8102E")
		self.assertEqual(len(ramp), 9)
		self.assertEqual(ramp[0], "#C8102E")
		ratios = [contrast_ratio(c, "#FFFFFF") for c in ramp]
		self.assertEqual(ratios, sorted(ratios, reverse=True))

	def test_corner_styles(self):
		self.assertIn("--gs-card-radius: 4px;", build_css({"card_corner_style": "Sharp"}))
		self.assertNotIn("--gs-card-radius", build_css({"card_corner_style": "Default"}))
		self.assertNotIn("--gs-card-radius", build_css({"card_corner_style": "Bogus"}))

	def test_static_stylesheet_has_the_default_tokens(self):
		"""erpgrowth_brand.css must carry the same defaults the settings produce."""
		static = BRAND_CSS.read_text()
		default_blocks = build_css({}).split("\n", 1)[1]
		self.assertIn(default_blocks, static)

	def test_static_stylesheet_has_no_important(self):
		self.assertNotIn("!important", BRAND_CSS.read_text())


if __name__ == "__main__":
	unittest.main()
