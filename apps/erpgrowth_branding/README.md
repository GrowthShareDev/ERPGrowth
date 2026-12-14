### ERPGrowthBranding

Branding only for ERPGrowth: the Growth Share look across the whole desk, plus a
settings page where each tenant can change colors and the dashboard look. No
business logic. Uninstall it and the ERP works the same, only unbranded.

### Installation

This app lives in the `apps/` folder of the ERPGrowth repo. Install it with `apps/install.sh`, see `apps/README.md`.
Then run `bench build --app erpgrowth_branding` and reload the desk.

### Growth Share palette

| Red | Use | Green | Use |
|---|---|---|---|
| `#1A0402` | dark mode sidebar, dark text on light fills | `#021A04` | dark mode sidebar (green preset) |
| `#C8102E` | primary (red preset) | `#003E29` | chart color |
| `#BF1932` | reserved | `#076C44` | accent, primary (green preset) |
| `#F40A0B` | chart color | `#0BF40A` | chart color |
| `#FEF5F4` | light sidebar and navbar tint | `#F4FEF5` | light tint (green preset) |
| | | `#CCFF00` | chart color (third series) |

The default is the **Growth Share Red** preset. **Growth Share Green** is the
second preset, and **Custom** lets a tenant pick any colors.

### Tenant settings

Open **ERPGrowth Theme Settings** in the desk (System Manager role). Options:

- Name and logo: brand name, logo, favicon and loading screen image, all
  uploaded from the form and changeable any time. Favicon and loading screen
  use the logo when left empty. Uploads are made public automatically, because
  the login page shows the logo before anyone signs in. They are written to
  Website Settings, which Frappe uses for the login page, desk, loading screen
  and browser tab, and the logo also replaces the Frappe and ERPNext app icons
  in the desk. Clearing a field clears it there too.
- Theme preset: Growth Share Red, Growth Share Green or Custom
- Light mode colors: primary, accent, sidebar and navbar
- Dark mode colors: primary, sidebar and navbar
- Desk: tint the sidebar and navbar, brand colored focus rings
- Dashboards: card corners (Sharp, Default, Rounded), accent line on number
  cards, six chart colors
- Readability check: every save is refused if text would fall below a 4.5:1
  contrast ratio (WCAG AA), with the failing places listed

Saving applies the theme at once for the person saving, and on next page load
for everyone else. Each site keeps its own settings, so every tenant has its own
look. Light and dark mode follow each user's own theme choice in Frappe.

### How it works

1. `public/css/erpgrowth_brand.css` holds the default brand tokens (`--gs-*`) for
   light and dark mode, and maps Frappe's own CSS variables onto them.
2. `ERPGrowth Theme Settings` builds the tenant's tokens on the server
   (`theme/__init__.py`), and `extend_bootinfo` sends them to the desk.
3. `public/js/erpgrowth_theme.js` puts them in a `<style>` after the stylesheet,
   so they win by load order, and gives charts that name no colors of their
   own the `--gs-chart-*` palette.

Frappe variables overridden (check each after a Frappe update):

| Variable | Set to |
|---|---|
| `--primary` | `--gs-primary-ink` (primary, made readable as text in dark mode) |
| `--brand-color`, `--progress-bar-bg` | `--gs-primary` |
| `--desk-sidebar-bg`, `--navbar-bg` | `--gs-sidebar-bg` |
| `--dock-ink-active` | `--gs-primary-ink` |
| `--focus-default`, `--focus-outline-default` | ring in `--gs-focus` |
| `--bt-solid-bg`, `--bt-solid-bg-hover`, `--bt-solid-bg-active`, `--bt-solid-fg`, `--bt-focus` | brand fill, on `.btn.btn-primary` and solid `.es-button` that is not red |

Selectors used: `:root`, `[data-theme="light"]`, `[data-theme="dark"]`,
`.btn.btn-primary`, `.es-button[data-variant="solid"]:not([data-theme="red"])`,
`.frappe-island` (chart palette, `--chart-categorical-1` to `6` and
`--chart-sequential-1` to `9`), `.widget` (corner radius) and
`.widget.number-widget-box` (accent line, drawn as an inset shadow so sizes
never change).

JavaScript wraps two Frappe functions, each only if it exists:
`frappe.utils.get_chart_palette` (classic charts) and `frappe.ui.chart` (adds
the brand colors to a frappe-charts config that has none). The second is needed
because the chart island sets its dark mode colors inside its shadow root,
where CSS cannot reach.

Checked against Frappe v17 develop (`b15a87e`) on 2026-12-14: desk, list, form,
dashboard with number cards and charts, login page, light and dark mode, and
uninstall (the desk returns to the stock look with no errors).

### Tests

```bash
cd apps/erpgrowth_branding && python -m unittest erpgrowth_branding.tests.test_theme
```

Pure Python, no bench needed. One test keeps the stylesheet defaults in sync
with the Python presets.

### Uninstall

`before_uninstall` takes back only the name and images this app wrote to Website
Settings, so a value someone set there by hand stays.

### Not done yet

- Print formats and letter heads for invoices
- Tenant colors on the login page (it uses the default brand colors)

### License

GNU General Public License v3, see `license.txt`.
