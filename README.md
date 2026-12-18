# Death Star Countdown Watch Face (`SWTime`)

A personal **Wear OS 5+ Watch Face Format (WFF v2)** watch face built for the **Google Pixel Watch 3 (41mm, 408×408 circular OLED)**, synthesizing the 1977 *Star Wars: Episode IV – A New Hope* Rebel War Room circular tactical table with the Death Star Overbridge digital countdown on true OLED black (`#000000`).

- **Format:** Resource-only WFF v2 (`android:hasCode="false"`, zero DEX/Kotlin/Java runtime)
- **Canvas:** Native `408×408 px` (`1:1` physical pixel alignment on Pixel Watch 3 41mm)
- **Decoded Bitmap Footprint:** `~2.03 MB` Active / `~1.23 MB` AOD (well below Wear OS `100 MB` / `10 MB` caps)
- **Measured AOD Circular OPR:** `2.1%–2.6%` across all orbital phases (`≤ 15.0%` AMOLED cap)

---

## Domain Vocabulary

All XML comments, tests, assets, and scripts use the canonical terms defined in [`GLOSSARY.md`](./GLOSSARY.md):

| Term | Meaning |
|---|---|
| **Orbital Cycle** | Recurring 60-minute hourly progression (`:00`–`:59`) driving the Death Star counter-clockwise around Yavin Prime toward firing clearance on Yavin 4. |
| **Occluded Approach** | `:00`–`:04` — full emerald **Safe Sector**, no red **Firing Wedge**, crisp **Tangent Sightline**. |
| **Circumnavigation** | `:05`–`:58` — red **Firing Wedge** expands counter-clockwise as the emerald **Safe Sector** narrows to a razor sliver along the **Tangent Sightline**. |
| **Clearance Lock** | `:59` — both broad wedges collapse into a focused red-orange firing beam and reticle locked onto Yavin 4 (1 Hz pulse in Active, static outline in AOD), resetting cleanly at `:00`. |
| **Primary Clock** | Large warm-white `HH:MM` Overbridge readout (`42 px` cap height, forward-slanted with slashed zero `Ø`, respecting system 12h/24h mode with no `AM`/`PM`). |
| **Countdown Readout** | Secondary Overbridge red-orange countdown (`00:MM:SS` in Active, collapsing to `00:MM` in AOD). |
| **Telemetry Slot** | Three customizable Wear OS `<ComplicationSlot>` regions styled with diegetic Rebel typography, hairline brackets, and monochrome HUD-tinted icons. |

---

## Architecture & Scene Graph

```text
SWTime/
├── app/
│   ├── build.gradle.kts                     # Resource-only Android app (compileSdk/minSdk/targetSdk 34)
│   └── src/main/
│       ├── AndroidManifest.xml              # android:hasCode="false", WFF version="2"
│       └── res/
│           ├── drawable/                    # Generated 1:1 408px PNGs, cropped sprites, preview.png, 44 BitmapFont glyphs
│           ├── raw/watchface.xml            # WFF v2 8-layer scene graph & 4 <BitmapFont> definitions
│           ├── values/strings.xml           # App title & localized Telemetry Slot labels
│           └── xml/watch_face_info.xml      # Watch face preview & editable metadata
├── tools/
│   └── generate_assets.py                   # Zero-dependency Python 3.12 4× supersampled PNG & BitmapFont generator
├── scripts/
│   ├── _common.sh                           # Shared Gradle discovery & debug APK build helpers
│   ├── validate.sh                          # Official WFF v2 XSD validator + Gradle debug build + memory-footprint check
│   └── sideload.sh                          # Build, ADB install, and activate on Pixel Watch 3
├── tests/
│   ├── wff_test_utils.py                    # Shared WFF v2 expression parser & XML attribute/template evaluator
│   ├── test_scaffold.py                     # Gradle scaffold, manifest, strings, and shell script verification
│   ├── test_assets.py                       # Variant A geometry, PNG pixel accuracy, mask bounds, and RAM caps
│   ├── test_watchface_xml.py                # Layers 1–7 WFF v2 evaluator (orbital math, 12h/24h clock, countdown, AOD)
│   └── test_aod_opr.py                      # Layer 8 Telemetry Slots evaluator + 408×408 AOD OPR compositor
└── GLOSSARY.md                              # Canonical domain vocabulary
```

### `<Scene>` Painter's Order (`app/src/main/res/raw/watchface.xml`)

1. **Layer 1 — Static Outer Dial Chrome:** Asymmetric 17-block crimson crenellated ring with recessed `-142°..-38°` top telemetry window and `r = 158` orbital range ring.
2. **Layer 2 — Emerald Safe Sector (`[MINUTE] <= 58`):** Active rotating `MASK` + static `SOURCE` pair; zero-bitmap `<PartDraw>` `<Arc>` + `<Line>` in AOD.
3. **Layer 3 — Red Firing Wedge (`5 <= [MINUTE] <= 58`):** Rigidly rotated `44°` red wedge + **Tangent Sightline** (hollow outline in AOD).
4. **Layer 4 — Occluded Approach Tangent Sightline (`[MINUTE] <= 4`):** Crisp grazing tangent edge prior to **Firing Wedge** emergence.
5. **Layer 5 — Clearance Lock Beam & Reticle (`[MINUTE] == 59`):** Cropped `220×80` firing beam with 1 Hz Active alpha pulse and static AOD outline.
6. **Layer 6 — Celestial Bodies:** Cropped Yavin Prime (`104×104`), Yavin 4 (`44×44`), and counter-clockwise orbiting Death Star (`24×24`).
7. **Layer 7 — Upper-Hemisphere Typography:** 4 custom `<BitmapFont>` sets (`overbridge_42_active/aod`, `overbridge_17_active/aod`) for the **Primary Clock** and **Countdown Readout**.
8. **Layer 8 — 3 Telemetry Slots (`<ComplicationSlot>`, top of hit-test stack):**
   - `slotId="1"` (**Top Bezel Arc**): `<BoundingArc>` (`r = 181`, `-52°..+52°`), default `DATE`, supports **At a Glance** `LONG_TEXT` (uses integer `size="17"` per WFF v2 XSD integer font-size constraints), `SHORT_TEXT`, `MONOCHROMATIC_IMAGE`, `EMPTY`.
   - `slotId="2"` (**Upper-Left Flank**, `72×50`): `<BoundingBox>`, default `WATCH_BATTERY` (`RANGED_VALUE`) with amber tactical bar.
   - `slotId="3"` (**Upper-Right Flank**, `72×50`): `<BoundingBox>`, default `STEP_COUNT` (`GOAL_PROGRESS`) with emerald tactical bar.
   - Setting any slot to `EMPTY` hides all brackets, bars, inner arcs, and icons completely; `AMBIENT` collapses all populated slots to dimmed text only.

---

## Asset Regeneration

All PNG layers, cropped sprites, `preview.png`, and 44 `<BitmapFont>` glyphs are deterministically generated with Python 3.12 standard library only (no Pillow/Cairo required):

```bash
python3 tools/generate_assets.py
```

---

## Automated Test Suite

Run all 4 stdlib `unittest` modules (scaffold, asset geometry & pixel checks, Layers 1–7 WFF expression evaluator, Layer 8 **Telemetry Slots** evaluator, and full 408×408 AOD OPR compositor):

```bash
python3 -m unittest discover -s tests -v
```

---

## Official WFF v2 CLI Validation

Download `wff-validator.jar` and `memory-footprint.jar` from [`github.com/google/watchface`](https://github.com/google/watchface) (place them in `tools/` or override `WFF_VALIDATOR_JAR` / `MEMORY_FOOTPRINT_JAR`), then run:

```bash
./scripts/validate.sh
```

This runs WFF v2 XSD validation against `app/src/main/res/raw/watchface.xml`, builds `app-debug.apk` via Gradle (`./gradlew assembleDebug`), and enforces Wear OS memory limits (`≤ 10 MB` ambient / `≤ 100 MB` active).

> **Gradle Wrapper:** `./gradlew` is not committed by default—generate it on first Android Studio project sync or by running `gradle wrapper` (the helper scripts also fall back to `gradle` on `PATH` or a custom `GRADLE_CMD`).

---

## Pixel Watch 3 (41mm) ADB Sideloading

1. **Enable ADB on Pixel Watch 3:**
   - **Settings → System → About → Versions** → tap **Build number** 7×.
   - **Settings → Developer options** → enable **ADB debugging** (and **Wireless debugging** for Wi-Fi, or attach the 4-pin pogo USB-C Fast Charging Cable).
2. **Connect via Wireless Debugging (skip if using pogo USB-C):**
   ```bash
   adb pair <watch-ip>:<pairing-port>
   adb connect <watch-ip>:<connect-port>
   ```
3. **Build, install, and activate:**
   ```bash
   ./scripts/sideload.sh
   ```
   (Set `ADB_SERIAL=<device-id>` if multiple ADB targets are attached.)
4. **Inspect runtime logs & customize Telemetry Slots:**
   ```bash
   adb logcat -d | grep -iE "watchface|wff|runtime"
   ```
   Long-press the active watch face on the watch → **Customize** → assign Google **At a Glance** to the **Top Bezel Arc** or configure/clear any of the 3 **Telemetry Slots**.

---

## Signed Release APK

`app/build.gradle.kts` reads optional release signing settings from a gitignored `keystore.properties` file at the repo root (or environment variables `SWTIME_KEYSTORE`, `SWTIME_KEYSTORE_PASSWORD`, `SWTIME_KEY_ALIAS`, `SWTIME_KEY_PASSWORD`):

```properties
storeFile=signing/swtime-release.jks
storePassword=<password>
keyAlias=swtime-release
keyPassword=<password>
```

Build the signed release APK with:

```bash
./gradlew assembleRelease
```

Output lands at `app/build/outputs/apk/release/app-release.apk`. When switching a watch from a debug-signed APK to a release-signed APK, uninstall the debug build first so Android accepts the new signature:

```bash
adb uninstall com.swtime.deathstar
adb install app/build/outputs/apk/release/app-release.apk
```
