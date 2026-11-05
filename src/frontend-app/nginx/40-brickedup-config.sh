#!/bin/sh
# Runs at container start (the nginx image runs /docker-entrypoint.d/*.sh before nginx). Writes the runtime config
# the page loads first, so the API's address is a deployment setting, not something baked in at build time.
set -eu

url="${API_BASE_URL%/}"
# Only a plain http(s) URL may be written into JavaScript: nothing that could close the string.
case "$url" in
  http://*|https://*) ;;
  *) echo "API_BASE_URL must start with http:// or https:// (got '$url')" >&2; exit 1 ;;
esac
case "$url" in
  *[\"\'\\\<\>\ ]*) echo "API_BASE_URL contains characters not allowed in a URL here: '$url'" >&2; exit 1 ;;
esac

printf 'window.BRICKEDUP_CONFIG = {\n  apiBaseUrl: "%s",\n};\n' "$url" > /usr/share/nginx/html/config.js
echo "frontend: API_BASE_URL=$url"
