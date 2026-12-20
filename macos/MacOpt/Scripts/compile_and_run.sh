#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_BUNDLE="${ROOT_DIR}/build/MacOpt.app"
APP_PROCESS_PATTERN="MacOpt.app/Contents/MacOS/MacOpt"

pkill -f "${APP_PROCESS_PATTERN}" 2>/dev/null || true

SIGNING_MODE="${SIGNING_MODE:-adhoc}" "${ROOT_DIR}/Scripts/package_app.sh" release

open "${APP_BUNDLE}"
