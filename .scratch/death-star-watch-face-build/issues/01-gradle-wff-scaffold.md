# 01: Resource-Only WFF v2 Gradle Project Scaffold & Scripts

**What to build:** Establish the minimal resource-only Android/Gradle Watch Face Format (WFF v2) project targeting Pixel Watch 3 (41mm, `408×408` logical canvas), including `AndroidManifest.xml` (`android:hasCode="false"`, WFF `version="2"`, no `<service>`), `watch_face_info.xml`, `strings.xml`, a valid starter `watchface.xml` (`#000000` scene), local validation/sideloading helper scripts (`scripts/validate.sh`, `scripts/sideload.sh`), and automated Python tests verifying manifest, resource metadata, and starter WFF XML structure.

**Spec:** `.scratch/death-star-watch-face/spec.md` (Sections 1, 6.1, 7)

**Blocked by:** None (can start immediately)

**Status:** done

- [x] Gradle root & `app` module files (`settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `app/build.gradle.kts`) configured for resource-only WFF v2 (`compileSdk = 34`, `minSdk = 34`, `targetSdk = 34`, `applicationId = "com.swtime.deathstar"`, zero Kotlin/Java source dependencies)
- [x] `app/src/main/AndroidManifest.xml` declares `android.hardware.type.watch`, `android:hasCode="false"`, `com.google.wear.watchface.format.version = "2"`, and zero `<service>` tags
- [x] `app/src/main/res/xml/watch_face_info.xml`, `app/src/main/res/values/strings.xml`, and starter `app/src/main/res/raw/watchface.xml` (`width="408" height="408"`) exist and pass XML parsing checks
- [x] `scripts/validate.sh` (invoking `wff-validator.jar 2` + `memory-footprint.jar` with 10 MB ambient / 100 MB active caps) and `scripts/sideload.sh` (`./gradlew assembleDebug`, `adb install -r`, `set-watchface` broadcast) are executable and documented
- [x] Automated Python test suite (`tests/test_scaffold.py`) passes via `python3 -m unittest discover -s tests`

## Comments

- Merged onto `feat/death-star-watch-face` in `c1cf0cb6` (refined with shared `scripts/_common.sh` relative-path resolution in `fa9a3ed7`).
