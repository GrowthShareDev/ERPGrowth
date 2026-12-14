// Copyright (c) 2026, Growth Share Team and contributors
// For license information, please see license.txt

frappe.ui.form.on("ERPGrowth Theme Settings", {
	refresh(frm) {
		frm.trigger("render_contrast");
		// After a save the server sends the new theme back: show it right away.
		if (frm.doc.__onload?.theme_css && !frm.is_dirty() && window.erpgrowth_branding) {
			erpgrowth_branding.apply_theme(frm.doc.__onload.theme_css);
		}
	},

	theme_preset(frm) {
		const preset = frm.doc.__onload?.presets?.[frm.doc.theme_preset];
		if (!preset) return;
		for (const [field, value] of Object.entries(preset)) {
			frm.set_value(field, value);
		}
	},

	render_contrast(frm) {
		const checks = frm.doc.__onload?.contrast || [];
		const rows = checks
			.map(
				(c) => `<tr>
					<td>${frappe.utils.escape_html(__(c.label))}</td>
					<td><span style="background:${c.background};color:${c.text};padding:2px 8px;border-radius:4px;">Aa</span></td>
					<td>${c.ratio}:1</td>
					<td>${c.passes ? __("Passes") : __("Too low")}</td>
				</tr>`
			)
			.join("");
		frm.get_field("contrast_html").$wrapper.html(
			checks.length
				? `<p class="text-muted">${__(
						"Text needs a contrast of at least 4.5:1 to be easy to read."
				  )}</p>
				<table class="table table-bordered"><thead><tr>
					<th>${__("Where")}</th><th>${__("Sample")}</th><th>${__("Contrast")}</th><th>${__("Result")}</th>
				</tr></thead><tbody>${rows}</tbody></table>`
				: ""
		);
	},
});
