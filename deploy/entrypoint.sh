#!/usr/bin/env bash
set -euo pipefail
umask 0002

bench=/home/frappe/frappe-bench
assets=$bench/sites/assets
baked=$bench/assets

# All application containers see the same sites volume. Publish the link atomically.
if [[ $(readlink -- "$assets" || true) != "$baked" ]]; then
    temporary=$(mktemp -d "$bench/sites/.assets-link.XXXXXX")
    trap 'rm -f -- "$temporary/assets"; rmdir -- "$temporary"' EXIT
    ln -s -- "$baked" "$temporary/assets"
    mv -Tf -- "$temporary/assets" "$assets"
    rmdir -- "$temporary"
    trap - EXIT
fi

exec "$@"
