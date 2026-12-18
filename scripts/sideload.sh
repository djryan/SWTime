#!/usr/bin/env bash
# Build, sideload, and activate the Death Star Countdown Watch Face via ADB.
#
# Environment variables (all optional):
#   GRADLE_CMD     Path/name of gradlew or gradle (default: ./gradlew, fallback: gradle)
#   ADB_BIN        Path/name of adb executable (default: adb)
#   ADB_SERIAL     Optional device serial passed via `adb -s <serial>`
#   APK_PATH       Built debug APK path (default: <repo>/app/build/outputs/apk/debug/app-debug.apk)
#   WATCH_FACE_ID  Android applicationId to activate (default: com.swtime.deathstar)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=scripts/_common.sh
source "${SCRIPT_DIR}/_common.sh"

ADB_BIN="${ADB_BIN:-adb}"
APK_PATH="${APK_PATH:-${REPO_ROOT}/app/build/outputs/apk/debug/app-debug.apk}"
WATCH_FACE_ID="${WATCH_FACE_ID:-com.swtime.deathstar}"

resolve_gradle_cmd "${REPO_ROOT}"

if ! command -v "${ADB_BIN}" >/dev/null 2>&1 && [[ ! -x "${ADB_BIN}" ]]; then
    echo "Error: adb executable not found ('${ADB_BIN}'). Install Android Platform-Tools or set ADB_BIN." >&2
    exit 1
fi

ADB_CMD=("${ADB_BIN}")
if [[ -n "${ADB_SERIAL:-}" ]]; then
    ADB_CMD+=(-s "${ADB_SERIAL}")
fi

build_debug_apk "${REPO_ROOT}" "${APK_PATH}"

echo "==> Installing ${APK_PATH}"
"${ADB_CMD[@]}" install -r "${APK_PATH}"

echo "==> Activating watch face '${WATCH_FACE_ID}'"
"${ADB_CMD[@]}" shell am broadcast \
    -a com.google.wearable.app.DEBUG_SURFACE \
    --es operation set-watchface \
    --es watchFaceId "${WATCH_FACE_ID}"

echo "Sideload complete. Inspect runtime logs with:"
echo "  ${ADB_BIN} logcat -d | grep -iE \"watchface|wff|runtime\""
