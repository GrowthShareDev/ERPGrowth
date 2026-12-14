"""Small color helpers: hex parsing, mixing and WCAG contrast."""

import re

_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def is_hex_color(value) -> bool:
	return isinstance(value, str) and bool(_HEX.match(value.strip()))


def normalize_hex(value: str) -> str:
	"""'#abc', 'abc' or '#AABBCC' to '#AABBCC'."""
	match = _HEX.match(value.strip())
	if not match:
		raise ValueError(f"Not a hex color: {value!r}")
	digits = match.group(1)
	if len(digits) == 3:
		digits = "".join(c * 2 for c in digits)
	return "#" + digits.upper()


def to_rgb(value: str) -> tuple[int, int, int]:
	digits = normalize_hex(value)[1:]
	return tuple(int(digits[i : i + 2], 16) for i in (0, 2, 4))


def to_hex(rgb) -> str:
	return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def mix(color: str, other: str, amount: float) -> str:
	"""Blend `amount` (0 to 1) of `other` into `color`."""
	a, b = to_rgb(color), to_rgb(other)
	return to_hex(x + (y - x) * amount for x, y in zip(a, b, strict=True))


def rgba(color: str, alpha: float) -> str:
	r, g, b = to_rgb(color)
	return f"rgba({r}, {g}, {b}, {alpha})"


def relative_luminance(color: str) -> float:
	def channel(c: int) -> float:
		c = c / 255
		return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

	r, g, b = (channel(c) for c in to_rgb(color))
	return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
	la, lb = relative_luminance(a), relative_luminance(b)
	hi, lo = max(la, lb), min(la, lb)
	return (hi + 0.05) / (lo + 0.05)


def best_text_color(background: str, light: str, dark: str) -> str:
	"""Whichever of `light` and `dark` reads better on `background`."""
	return light if contrast_ratio(background, light) >= contrast_ratio(background, dark) else dark


def readable_on(color: str, background: str, minimum: float = 4.5) -> str:
	"""`color`, lightened or darkened just enough to read as text on `background`."""
	toward = "#FFFFFF" if relative_luminance(background) < 0.5 else "#000000"
	step = 0.0
	result = normalize_hex(color)
	while contrast_ratio(result, background) < minimum and step < 1:
		step = round(step + 0.05, 2)
		result = mix(color, toward, step)
	return result
