"""Growth Share theme: brand palette, presets and the CSS that maps them onto Frappe.

Pure Python with no Frappe import, so it can be unit tested without a bench.
Everything here is cosmetic. It only produces CSS custom properties.
"""

from erpgrowth_branding.theme.colors import (
	best_text_color,
	contrast_ratio,
	is_hex_color,
	mix,
	normalize_hex,
	readable_on,
	rgba,
)

# The Growth Share brand palette, as given by the team on 2026-12-14.
RED = {
	"red_950": "#1A0402",
	"red_700": "#C8102E",
	"red_650": "#BF1932",
	"red_500": "#F40A0B",
	"red_50": "#FEF5F4",
}
GREEN = {
	"green_950": "#021A04",
	"green_800": "#003E29",
	"green_700": "#076C44",
	"green_400": "#0BF40A",
	"green_50": "#F4FEF5",
	"lime": "#CCFF00",
}

# Text colors used on brand fills. The darkest brand shades read as near black.
LIGHT_TEXT = "#FFFFFF"
DARK_TEXT = RED["red_950"]

MIN_CONTRAST = 4.5

# Frappe's page backgrounds (Espresso surface-base) in each mode, used to make
# brand colors that are drawn as text readable.
PAGE_BG = {"light": "#FFFFFF", "dark": "#171717"}

CORNER_RADIUS = {
	"Sharp": "4px",
	"Default": "",  # keep Frappe's own radius
	"Rounded": "16px",
}

# Theme fields a tenant can edit, with the preset values. Keys match the fields
# of the ERPGrowth Theme Settings doctype.
PRESETS = {
	"Growth Share Red": {
		"primary_color": RED["red_700"],
		"accent_color": GREEN["green_700"],
		"sidebar_color": RED["red_50"],
		"dark_primary_color": RED["red_700"],
		"dark_sidebar_color": RED["red_950"],
		# Ordered so neighbouring series never share a hue family
		"chart_color_1": RED["red_700"],
		"chart_color_2": GREEN["green_700"],
		"chart_color_3": GREEN["lime"],
		"chart_color_4": RED["red_500"],
		"chart_color_5": GREEN["green_800"],
		"chart_color_6": GREEN["green_400"],
	},
	"Growth Share Green": {
		"primary_color": GREEN["green_700"],
		"accent_color": RED["red_700"],
		"sidebar_color": GREEN["green_50"],
		"dark_primary_color": GREEN["green_700"],
		"dark_sidebar_color": GREEN["green_950"],
		"chart_color_1": GREEN["green_700"],
		"chart_color_2": RED["red_700"],
		"chart_color_3": GREEN["lime"],
		"chart_color_4": GREEN["green_800"],
		"chart_color_5": RED["red_500"],
		"chart_color_6": GREEN["green_400"],
	},
}
DEFAULT_PRESET = "Growth Share Red"
CUSTOM = "Custom"

COLOR_FIELDS = tuple(PRESETS[DEFAULT_PRESET])
CHART_FIELDS = tuple(f"chart_color_{i}" for i in range(1, 7))

DEFAULT_OPTIONS = {
	"tint_sidebar": 1,
	"brand_focus_ring": 1,
	"card_corner_style": "Default",
	"number_card_accent": 1,
}


def resolve(values: dict | None) -> dict:
	"""Fill a settings dict with preset and default values.

	A known preset wins over stored colors, so picking a preset always gives the
	exact brand palette. "Custom" keeps the tenant's colors and falls back to the
	default preset for any empty or invalid one.
	"""
	values = dict(values or {})
	preset = values.get("theme_preset") or DEFAULT_PRESET
	base = PRESETS.get(preset, PRESETS[DEFAULT_PRESET])

	out = {"theme_preset": preset}
	for field in COLOR_FIELDS:
		value = values.get(field) if preset == CUSTOM else None
		out[field] = normalize_hex(value) if is_hex_color(value) else base[field]

	for field, default in DEFAULT_OPTIONS.items():
		value = values.get(field)
		out[field] = default if value is None or value == "" else value
	if out["card_corner_style"] not in CORNER_RADIUS:
		out["card_corner_style"] = "Default"
	return out


def fill_for(primary: str, mode: str = "light") -> dict:
	"""Button fill, hover, active and text colors for one primary color."""
	text = best_text_color(primary, LIGHT_TEXT, DARK_TEXT)
	# Hover and pressed states step toward the text color's opposite, so a dark
	# fill gets darker and a light fill (with dark text) gets darker too.
	return {
		"fill": primary,
		"hover": mix(primary, "#000000", 0.12),
		"active": mix(primary, "#000000", 0.24),
		"text": text,
		"focus": rgba(primary, 0.35),
		# Frappe also draws --primary as text (links in grids, sidebars, search)
		"ink": readable_on(primary, PAGE_BG[mode], MIN_CONTRAST),
	}


def contrast_report(values: dict) -> list[dict]:
	"""Contrast checks the theme must pass (WCAG AA for normal text)."""
	v = resolve(values)
	checks = []
	for label, color in (
		("Primary buttons (light mode)", v["primary_color"]),
		("Primary buttons (dark mode)", v["dark_primary_color"]),
	):
		text = best_text_color(color, LIGHT_TEXT, DARK_TEXT)
		checks.append(
			{
				"label": label,
				"background": color,
				"text": text,
				"ratio": round(contrast_ratio(color, text), 2),
			}
		)
	if v["tint_sidebar"]:
		# Sidebar text in light mode is Frappe's ink gray 8 (#383838), in dark mode its gray 100 (#f3f3f3).
		checks.append(
			{
				"label": "Sidebar text (light mode)",
				"background": v["sidebar_color"],
				"text": "#383838",
				"ratio": round(contrast_ratio(v["sidebar_color"], "#383838"), 2),
			}
		)
		checks.append(
			{
				"label": "Sidebar text (dark mode)",
				"background": v["dark_sidebar_color"],
				"text": "#F3F3F3",
				"ratio": round(contrast_ratio(v["dark_sidebar_color"], "#F3F3F3"), 2),
			}
		)
	for check in checks:
		check["passes"] = check["ratio"] >= MIN_CONTRAST
	return checks


# How far each sequential chart stop moves from chart color 1 toward white. The
# first stop is the color itself, because one-series bar and line charts use it.
SEQUENTIAL_STEPS = (0, 0.15, 0.3, 0.42, 0.55, 0.68, 0.8, 0.88, 0.94)


def sequential_ramp(color: str) -> list[str]:
	"""Nine stops, dark to light, for one-color charts and heatmaps."""
	return [mix(color, "#FFFFFF", amount) for amount in SEQUENTIAL_STEPS]


def chart_palette(values: dict) -> list[str]:
	v = resolve(values)
	return [v[field] for field in CHART_FIELDS]


def _block(selector: str, props: dict) -> str:
	lines = [f"\t{name}: {value};" for name, value in props.items() if value]
	return f"{selector} {{\n" + "\n".join(lines) + "\n}\n"


def build_css(values: dict | None) -> str:
	"""CSS for a tenant theme: brand tokens per mode, then the Frappe variables they drive.

	Only custom properties are set. Selectors are limited to the token roots
	(:root and the dark theme root) and two stable button classes, so a Frappe
	update can at worst make a token stop applying, never break a screen.
	"""
	v = resolve(values)
	light = fill_for(v["primary_color"])
	dark = fill_for(v["dark_primary_color"], "dark")
	radius = CORNER_RADIUS[v["card_corner_style"]]

	def tokens(fill: dict, sidebar: str, frappe_sidebar: str) -> dict:
		return {
			"--gs-primary": fill["fill"],
			"--gs-primary-hover": fill["hover"],
			"--gs-primary-active": fill["active"],
			"--gs-on-primary": fill["text"],
			"--gs-primary-ink": fill["ink"],
			"--gs-focus": fill["focus"],
			"--gs-accent": v["accent_color"],
			"--gs-sidebar-bg": sidebar if v["tint_sidebar"] else frappe_sidebar,
			"--gs-card-radius": radius,
			"--gs-card-accent": v["accent_color"] if v["number_card_accent"] else "transparent",
			**{f"--gs-chart-{i}": v[f"chart_color_{i}"] for i in range(1, 7)},
			**{f"--gs-chart-seq-{i}": c for i, c in enumerate(sequential_ramp(v["chart_color_1"]), 1)},
		}

	css = "/* ERPGrowth tenant theme, generated from ERPGrowth Theme Settings */\n"
	css += _block(':root,\n[data-theme="light"]', tokens(light, v["sidebar_color"], "var(--surface-sidebar)"))
	css += _block('[data-theme="dark"]', tokens(dark, v["dark_sidebar_color"], "var(--surface-gray-1)"))
	if not v["brand_focus_ring"]:
		css += _block(
			':root,\n[data-theme="light"],\n[data-theme="dark"]', {"--gs-focus": "var(--gs-focus-neutral)"}
		)
	return css
