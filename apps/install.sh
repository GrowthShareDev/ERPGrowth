#!/usr/bin/env bash
# Link ERPGrowth apps from this repo into a Frappe bench.
# Usage: apps/install.sh <bench-path> <app> [<app> ...]
# Does not install apps on any site. Run `bench --site <site> install-app <app>` after.
set -euo pipefail

if [ "$#" -lt 2 ]; then
	echo "Usage: $0 <bench-path> <app> [<app> ...]" >&2
	exit 1
fi

APPS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH="$(cd "$1" && pwd)"
shift

if [ ! -f "$BENCH/sites/apps.txt" ] || [ ! -x "$BENCH/env/bin/pip" ]; then
	echo "Not a bench folder: $BENCH" >&2
	exit 1
fi

for app in "$@"; do
	src="$APPS_DIR/$app"
	dest="$BENCH/apps/$app"

	if [ ! -f "$src/$app/hooks.py" ]; then
		echo "Unknown app: $app (no $src/$app/hooks.py)" >&2
		exit 1
	fi

	if [ -e "$dest" ] && [ ! -L "$dest" ]; then
		echo "Skipping $app: $dest exists and is not a link" >&2
		continue
	fi

	ln -sfn "$src" "$dest"
	"$BENCH/env/bin/pip" install --quiet -e "$dest"

	if ! grep -qx "$app" "$BENCH/sites/apps.txt"; then
		# make sure the last line ends with a newline before appending
		[ -n "$(tail -c1 "$BENCH/sites/apps.txt")" ] && echo >> "$BENCH/sites/apps.txt"
		printf '%s\n' "$app" >> "$BENCH/sites/apps.txt"
	fi

	echo "Linked $app"
done

echo "Done. Next: bench build, then bench --site <site> install-app <app>"
