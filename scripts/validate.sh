#!/usr/bin/env bash
# Validate the Death Star Countdown Watch Face (WFF v2 XSD + Wear OS memory caps).
#
# Environment variables (all optional):
#   WFF_VALIDATOR_JAR    Path to wff-validator.jar from https://github.com/google/watchface
#                        (default: <repo>/tools/wff-validator.jar)
#   MEMORY_FOOTPRINT_JAR Path to memory-footprint.jar from https://github.com/google/watchface
#                        (default: <repo>/tools/memory-footprint.jar)
#   GRADLE_CMD           Path/name of gradlew or gradle (default: ./gradlew, fallback: gradle)
#   JAVA_BIN             Path/name of java executable (default: java)
#   APK_PATH             Built debug APK path (default: <repo>/app/build/outputs/apk/debug/app-debug.apk)
#   AMBIENT_LIMIT_MB     Ambient (AOD) memory cap in MB (default: 10)
#   ACTIVE_LIMIT_MB      Interactive (Active) memory cap in MB (default: 100)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=scripts/_common.sh
source "${SCRIPT_DIR}/_common.sh"

WATCHFACE_XML="${REPO_ROOT}/app/src/main/res/raw/watchface.xml"
WFF_VALIDATOR_JAR="${WFF_VALIDATOR_JAR:-${REPO_ROOT}/tools/wff-validator.jar}"
MEMORY_FOOTPRINT_JAR="${MEMORY_FOOTPRINT_JAR:-${REPO_ROOT}/tools/memory-footprint.jar}"
JAVA_BIN="${JAVA_BIN:-java}"
APK_PATH="${APK_PATH:-${REPO_ROOT}/app/build/outputs/apk/debug/app-debug.apk}"
AMBIENT_LIMIT_MB="${AMBIENT_LIMIT_MB:-10}"
ACTIVE_LIMIT_MB="${ACTIVE_LIMIT_MB:-100}"

if ! command -v "${JAVA_BIN}" >/dev/null 2>&1 && [[ ! -x "${JAVA_BIN}" ]]; then
    echo "Error: Java executable not found ('${JAVA_BIN}'). Install a JDK or set JAVA_BIN." >&2
    exit 1
fi

if [[ ! -f "${WATCHFACE_XML}" ]]; then
    echo "Error: watchface.xml not found at '${WATCHFACE_XML}'." >&2
    exit 1
fi

if [[ ! -f "${WFF_VALIDATOR_JAR}" ]]; then
    echo "Error: wff-validator.jar not found at '${WFF_VALIDATOR_JAR}'." >&2
    echo "Download it from https://github.com/google/watchface or set WFF_VALIDATOR_JAR=/path/to/wff-validator.jar." >&2
    exit 1
fi

if [[ ! -f "${MEMORY_FOOTPRINT_JAR}" ]]; then
    echo "Error: memory-footprint.jar not found at '${MEMORY_FOOTPRINT_JAR}'." >&2
    echo "Download it from https://github.com/google/watchface or set MEMORY_FOOTPRINT_JAR=/path/to/memory-footprint.jar." >&2
    exit 1
fi

resolve_gradle_cmd "${REPO_ROOT}"

echo "==> Running WFF v2 XSD validation on ${WATCHFACE_XML}"
"${JAVA_BIN}" -jar "${WFF_VALIDATOR_JAR}" 2 "${WATCHFACE_XML}"

build_debug_apk "${REPO_ROOT}" "${APK_PATH}"

echo "==> Evaluating Wear OS memory footprint (ambient <= ${AMBIENT_LIMIT_MB} MB, active <= ${ACTIVE_LIMIT_MB} MB)"
"${JAVA_BIN}" -jar "${MEMORY_FOOTPRINT_JAR}" \
    --watch-face "${APK_PATH}" \
    --ambient-limit-mb "${AMBIENT_LIMIT_MB}" \
    --active-limit-mb "${ACTIVE_LIMIT_MB}"

echo "Validation passed."
