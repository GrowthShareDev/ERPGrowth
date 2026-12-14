// ERPGrowth brand layer: applies the tenant theme from ERPGrowth Theme Settings.
// Cosmetic only. If anything here is missing or changes in Frappe, the desk falls
// back to the default brand tokens in erpgrowth_brand.css, or to stock Frappe.

frappe.provide("erpgrowth_branding");

erpgrowth_branding.STYLE_ID = "erpgrowth-tenant-theme";

// Put the tenant's CSS (built on the server) after the static brand stylesheet,
// so its --gs-* tokens win. Passing nothing removes it and shows the defaults.
erpgrowth_branding.apply_theme = function (css) {
	let style = document.getElementById(erpgrowth_branding.STYLE_ID);
	if (!css) {
		style?.remove();
		return;
	}
	if (!style) {
		style = document.createElement("style");
		style.id = erpgrowth_branding.STYLE_ID;
		document.head.appendChild(style);
	}
	style.textContent = css;
};

// Frappe reads chart colours from CSS when it draws a chart. Read the brand's six
// chart tokens instead, so dashboards follow the theme and the light or dark mode.
erpgrowth_branding.chart_palette = function () {
	const style = getComputedStyle(document.documentElement);
	const palette = [1, 2, 3, 4, 5, 6].map((i) =>
		style.getPropertyValue(`--gs-chart-${i}`).trim()
	);
	return palette.every(Boolean) ? palette : null;
};

(function () {
	const theme = frappe.boot?.erpgrowth_theme;
	if (theme?.css) erpgrowth_branding.apply_theme(theme.css);

	const original = frappe.utils?.get_chart_palette;
	if (typeof original === "function" && !original.__erpgrowth) {
		const branded = function () {
			return erpgrowth_branding.chart_palette() || original.apply(this, arguments);
		};
		branded.__erpgrowth = true;
		frappe.utils.get_chart_palette = branded;
	}

	// Desk charts in the frappe-charts format (dashboards, reports) that name no
	// colours of their own get the brand palette as literal colours. The chart
	// island's own dark mode palette sits inside its shadow root, out of reach of
	// the stylesheet, so this is what keeps dark mode charts on brand.
	const original_chart = frappe.ui?.chart;
	if (typeof original_chart === "function" && !original_chart.__erpgrowth) {
		const branded_chart = function (el, config) {
			const is_frappe_charts = config?.data?.datasets && config.type !== "heatmap";
			if (is_frappe_charts && !config.colors?.length) {
				const palette = erpgrowth_branding.chart_palette();
				if (palette) config = { ...config, colors: palette };
			}
			return original_chart.call(this, el, config);
		};
		// keep frappe.ui.chart.is_classic and the other helpers hung on it
		Object.assign(branded_chart, original_chart);
		branded_chart.__erpgrowth = true;
		frappe.ui.chart = branded_chart;
	}
})();
