#!/usr/bin/env bash
# Signs MacOpt.app with Developer ID, builds a DMG, notarizes, and staples.
# Required env:
#   APP_IDENTITY="Developer ID Application: Your Name (TEAMID)"
#   NOTARY_PROFILE="your-keychain-profile"   (created via xcrun notarytool store-credentials)
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
APP_NAME=${APP_NAME:-MacOpt}
APP_BUNDLE="$ROOT/build/${APP_NAME}.app"

: "${APP_IDENTITY:?Set APP_IDENTITY (Developer ID Application: ...)}"
: "${NOTARY_PROFILE:?Set NOTARY_PROFILE (xcrun notarytool keychain profile)}"

SIGNING_MODE=developer APP_IDENTITY="$APP_IDENTITY" ARCHES="${ARCHES:-arm64 x86_64}" \
  "$ROOT/Scripts/package_app.sh" release

codesign --verify --deep --strict --verbose=2 "$APP_BUNDLE"

DMG_OUT=$("$ROOT/Scripts/make_dmg.sh" | tail -n 1 | awk '{print $2}')
echo "Submitting $DMG_OUT for notarization..."
xcrun notarytool submit "$DMG_OUT" --keychain-profile "$NOTARY_PROFILE" --wait
xcrun stapler staple "$DMG_OUT"
xcrun stapler validate "$DMG_OUT"
spctl --assess --type execute --verbose "$APP_BUNDLE"
echo "Notarized and stapled: $DMG_OUT"
