#!/usr/bin/env bash
# QR code for the showcase booth: the app's public URL as PNG (slides, print) and SVG (scales for a poster).
#
#   src/deployment/gke/qr.sh                          # URL from `pulumi stack output url`
#   src/deployment/gke/qr.sh https://brickedup.example.org
#
# Writes docs/milestone5/qr.png and qr.svg. Needs uv (it fetches the `qrcode` package into a throwaway env).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${OUT:-$HERE/../../../docs/milestone5}"
url="${1:-$(cd "$HERE" && pulumi stack output url)}"
[[ "$url" == https://* ]] || { echo "qr: expected an https:// URL, got '$url'" >&2; exit 1; }
# Error correction H (30%): still scans from across a booth, at an angle, or with a sticker on it.
uvx --quiet --from 'qrcode[pil]==8.2' qr --error-correction H "$url" > "$OUT/qr.png"
uvx --quiet --from 'qrcode[pil]==8.2' qr --error-correction H --factory svg-path "$url" > "$OUT/qr.svg"
echo "qr: $url -> $OUT/qr.png, $OUT/qr.svg"
