#!/usr/bin/env bash
# Shared Gradle discovery and APK build helpers for scripts/validate.sh and scripts/sideload.sh.

resolve_gradle_cmd() {
    local repo_root="$1"

    if [[ -n "${GRADLE_CMD:-}" ]]; then
        if [[ "${GRADLE_CMD}" == */* ]]; then
            if [[ ! -x "${GRADLE_CMD}" ]]; then
                echo "Error: GRADLE_CMD '${GRADLE_CMD}' is not executable." >&2
                exit 1
            fi
            # Absolutize relative paths before changing directory to repo_root.
            GRADLE_CMD="$(cd "$(dirname "${GRADLE_CMD}")" && pwd)/$(basename "${GRADLE_CMD}")"
        elif ! command -v "${GRADLE_CMD}" >/dev/null 2>&1; then
            echo "Error: GRADLE_CMD '${GRADLE_CMD}' is not executable or on PATH." >&2
            exit 1
        fi
    elif [[ -x "${repo_root}/gradlew" ]]; then
        GRADLE_CMD="${repo_root}/gradlew"
    elif command -v gradle >/dev/null 2>&1; then
        GRADLE_CMD="gradle"
    else
        echo "Error: Neither '${repo_root}/gradlew' nor 'gradle' on PATH was found." >&2
        echo "Install Gradle, generate the Gradle wrapper (via Android Studio sync or 'gradle wrapper'), or set GRADLE_CMD." >&2
        exit 1
    fi
}

build_debug_apk() {
    local repo_root="$1"
    local apk_path="$2"

    echo "==> Building debug APK via ${GRADLE_CMD} assembleDebug"
    (cd "${repo_root}" && "${GRADLE_CMD}" assembleDebug)

    if [[ ! -f "${apk_path}" ]]; then
        echo "Error: Expected debug APK not found at '${apk_path}' after assembleDebug." >&2
        exit 1
    fi
}
