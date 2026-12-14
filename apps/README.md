# ERPGrowth apps

Our own Frappe apps for the ERPGrowth D2C eCommerce ERP. They target
**Frappe and ERPNext v17 develop**, the same line your server runs
(Frappe `064a1bb`, ERPNext `0a03b4a` on 2026-12-14). Develop is unreleased and can
change under us, so pin the commits you test against and move to the first tagged
v17 release when it ships.

The rest of this repository is a fork of `frappe/erpnext` and is kept only as
reference. Never edit it: all our work goes in this `apps/` folder, so
upstream updates merge without conflicts.

| Folder | Title | Purpose | Depends on |
|---|---|---|---|
| `erpgrowth` | ERPGrowth | Core: store sync (WooCommerce first), order hub, couriers, payments, COD, returns, AI | erpnext |
| `erpgrowth_bd` | ERPGrowthBD | Bangladesh layer: VAT and Mushak, Pathao and Steadfast, MFS and SSLCommerz | erpnext, erpgrowth |
| `erpgrowth_branding` | ERPGrowthBranding | Branding only. No business logic. Removable | frappe |
| `erpgrowth_client_<name>` | ERPGrowthClient-<Name> | One app per client for client-specific rules | erpgrowth |

Frappe app names must be lowercase Python identifiers, so folders use
`snake_case` and the display title keeps the ERPGrowth spelling.

## Install on a bench (dev or staging only)

Needs a v17 develop bench with `frappe` and `erpnext` already installed. Use a
staging or test site, never a site with real customer data you cannot lose.

```bash
# from the root of this repo
apps/install.sh /path/to/frappe-bench erpgrowth erpgrowth_bd erpgrowth_branding

# then, per site
cd /path/to/frappe-bench
bench --site <site> install-app erpgrowth
bench --site <site> install-app erpgrowth_bd
bench --site <site> install-app erpgrowth_branding
```

The script links each app folder into the bench `apps/` folder, installs it
into the bench Python environment in editable mode and adds it to
`sites/apps.txt`. It does not touch any site.

## Adding a client app

Create it with `bench new-app erpgrowth_client_<name>` (title
`ERPGrowthClient-<Name>`), move the folder here, and set
`required_apps = ["erpgrowth"]` in its `hooks.py`.
