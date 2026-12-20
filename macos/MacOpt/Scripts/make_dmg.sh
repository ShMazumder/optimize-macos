#!/usr/bin/env bash
# Builds a drag-to-Applications compressed .dmg from build/MacOpt.app.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
APP_NAME=${APP_NAME:-MacOpt}
APP_BUNDLE="$ROOT/build/${APP_NAME}.app"

if [[ -f "$ROOT/version.env" ]]; then
  source "$ROOT/version.env"
else
  MARKETING_VERSION=${MARKETING_VERSION:-0.2.0}
fi

if [[ ! -d "$APP_BUNDLE" ]]; then
  echo "App bundle missing; packaging first..."
  "$ROOT/Scripts/package_app.sh" release
fi

RAW_ARCHES=$(lipo -archs "$APP_BUNDLE/Contents/MacOS/$APP_NAME")
ARCH_COUNT=$(wc -w <<<"$RAW_ARCHES" | tr -d ' ')
if [[ "$ARCH_COUNT" -gt 1 ]]; then
  ARCH_TAG="universal"
else
  ARCH_TAG="$RAW_ARCHES"
fi
DMG_PATH="$ROOT/build/${APP_NAME}-${MARKETING_VERSION}-${ARCH_TAG}.dmg"
STAGE_DIR="$ROOT/.build/dmg-stage"

rm -rf "$STAGE_DIR" "$DMG_PATH"
mkdir -p "$STAGE_DIR"

cp -R "$APP_BUNDLE" "$STAGE_DIR/${APP_NAME}.app"
ln -s /Applications "$STAGE_DIR/Applications"

hdiutil create \
  -volname "mac-opt ${MARKETING_VERSION}" \
  -srcfolder "$STAGE_DIR" \
  -ov \
  -format UDZO \
  "$DMG_PATH"

rm -rf "$STAGE_DIR"
echo "Created $DMG_PATH"
