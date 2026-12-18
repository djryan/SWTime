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

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ADB_BIN="${ADB_BIN:-adb}"
APK_PATH="${APK_PATH:-${REPO_ROOT}/app/build/outputs/apk/debug/app-debug.apk}"
WATCH_FACE_ID="${WATCH_FACE_ID:-com.swtime.deathstar}"

if [[ -n "${GRADLE_CMD:-}" ]]; then
    if ! command -v "${GRADLE_CMD}" >/dev/null 2>&1 && [[ ! -x "${GRADLE_CMD}" ]]; then
        echo "Error: GRADLE_CMD '${GRADLE_CMD}' is not executable or on PATH." >&2
        exit 1
    fi
elif [[ -x "${REPO_ROOT}/gradlew" ]]; then
    GRADLE_CMD="${REPO_ROOT}/gradlew"
elif command -v gradle >/dev/null 2>&1; then
    GRADLE_CMD="gradle"
else
    echo "Error: Neither '${REPO_ROOT}/gradlew' nor 'gradle' on PATH was found." >&2
    echo "Install Gradle, generate the Gradle wrapper, or set GRADLE_CMD." >&2
    exit 1
fi

if ! command -v "${ADB_BIN}" >/dev/null 2>&1 && [[ ! -x "${ADB_BIN}" ]]; then
    echo "Error: adb executable not found ('${ADB_BIN}'). Install Android Platform-Tools or set ADB_BIN." >&2
    exit 1
fi

ADB_CMD=("${ADB_BIN}")
if [[ -n "${ADB_SERIAL:-}" ]]; then
    ADB_CMD+=(-s "${ADB_SERIAL}")
fi

echo "==> Building debug APK via ${GRADLE_CMD} assembleDebug"
(cd "${REPO_ROOT}" && "${GRADLE_CMD}" assembleDebug)

if [[ ! -f "${APK_PATH}" ]]; then
    echo "Error: Expected debug APK not found at '${APK_PATH}' after assembleDebug." >&2
    exit 1
fi

echo "==> Installing ${APK_PATH}"
"${ADB_CMD[@]}" install -r "${APK_PATH}"

echo "==> Activating watch face '${WATCH_FACE_ID}'"
"${ADB_CMD[@]}" shell am broadcast \
    -a com.google.wearable.app.DEBUG_SURFACE \
    --es operation set-watchface \
    --es watchFaceId "${WATCH_FACE_ID}"

echo "Sideload complete. Inspect runtime logs with:"
echo "  ${ADB_BIN} logcat -d | grep -iE \"watchface|wff|runtime\""
