#!/bin/bash
# Sends dist/Pounceling.app to Apple and staples the ticket, so macOS opens it without a warning.
# Needs APPLE_ID, APPLE_TEAM_ID and APPLE_APP_PASSWORD. The app must already be signed (MAC_SIGN_IDENTITY during the build).
set -e
APP="${1:-dist/Pounceling.app}"
codesign --verify --deep --strict "$APP"
TMP="$(mktemp -d)"
ditto -c -k --keepParent "$APP" "$TMP/app.zip"
xcrun notarytool submit "$TMP/app.zip" --apple-id "$APPLE_ID" --team-id "$APPLE_TEAM_ID" --password "$APPLE_APP_PASSWORD" --wait
xcrun stapler staple "$APP"
spctl --assess --type execute --verbose "$APP"
