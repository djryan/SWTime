# Technical Architecture & Sideloading Spec

Type: grilling
Status: resolved
Blocked by: 01, 05

## Question

Given the validated Variant A visual prototype and Pixel Watch 3 Watch Face Format (WFF v2+) constraints, lock the remaining technical and implementation-spec decisions:
- **WFF version target & authoring toolchain:** WFF `2` (universal Wear OS 5) vs. `3`/`4` (Wear OS 5.1/6), and minimal resource-only Gradle WFF XML + `google/watchface` CLI validators vs. Samsung Watch Face Studio.
- **Dynamic tangent-wedge & asset generation architecture:** How to implement Variant A's live 1-minute stepped **Firing Wedge**, **Safe Sector**, **Tangent Sightline**, crimson crenellated border, slanted slashed-zero (`Ø`) numerals (`<BitmapFont>` vs. custom `.ttf`), and actor icons cleanly within WFF's 5 `<PartDraw>` primitives, `renderMode="MASK"` clipping masks, and `<PartImage>` sprites (staying well within 100 MB Active / 10 MB AOD memory budgets).
- **Exact AOD burn-in & OPR verification strategy:** Concrete `<Variant mode="AMBIENT">` rules and `memory-footprint.jar` / OPR verification checks.
- **User-configurable v1 settings:** Whether v1 ships as a single locked classic Rebel OLED-black configuration or exposes WFF `<UserConfigurations>` (e.g., color theme flavors).
- **Local build & ADB sideloading workflow:** Exact Gradle build, WFF CLI validation, Wear OS emulator check, and ADB install/activation commands for Pixel Watch 3 (41mm).

## Answer

- **WFF Target & Logical Canvas:**
  - Target **Watch Face Format v2** (`com.google.wear.watchface.format.version = "2"`, `android:hasCode="false"`, universal across Wear OS 5.0 / 5.1 / 6 on Pixel Watch 3).
  - Logical coordinate space: **1:1 `408×408`** (`<WatchFace width="408" height="408">`), mapping 1 logical unit = 1 physical pixel on Pixel Watch 3 (41mm) to avoid fractional scaling blur on 1px hairlines and bitmap glyphs.
- **Authoring & Asset Toolchain:**
  - Minimal resource-only **Gradle / Android Studio WFF project** (`AndroidManifest.xml`, `res/xml/watch_face_info.xml`, `res/raw/watchface.xml`, `res/drawable/`).
  - Paired with a **reproducible asset-generator script** (e.g., Python/Pillow or Node/Canvas) that generates all pixel-exact Variant A PNG layers and `<BitmapFont>` numeral glyphs directly into `res/drawable/` from the single source of truth for Variant A coordinates.
- **Dynamic Orbital Wedge & Typography Architecture:**
  - **Static dial base:** Flattened into 1 Active PNG (`dial_base_active.png`) + 1 sparse AOD outline PNG (`dial_base_aod.png`) covering the crimson crenellated border (with `-142°..-38°` top notch), centered Yavin Prime (`r = 48px`) + 4 inward T-notches, stationary cobalt-blue Yavin 4 (`+20°`, `r = 124px`), and hairline orbital range arcs (`r = 158px`).
  - **Rigid-body rotating orbital group (`pivotX="0.5" pivotY="0.5"`):** Single linear 1-minute stepped `<Transform target="angle">` expression across `:00–:58` rotates the pre-rendered **Firing Wedge** sprite (`firing_wedge_active.png` / `firing_wedge_aod.png`), **Death Star** icon sprite (automatically aligning its directional chevron with the tangent), and bright **Tangent Sightline**—hiding the Firing Wedge when `[MINUTE] < 5` (**Occluded Approach**) and hiding both wedges when `[MINUTE] == 59` (**Clearance Lock**).
  - **Emerald Safe Sector:** Static full-sweep Active PNG (`safe_sector_active.png`, bounded at `-2°` above Yavin 4) clipped by a sibling rotating `<Group renderMode="MASK">` half-plane aligned to the live **Tangent Sightline**; in AOD, replaced by zero-bitmap `<PartDraw><Arc>` + `<Line>` outlines.
  - **Clearance Lock (`:59`):** Static firing-beam + Yavin 4 target-lock reticle layer shown when `[MINUTE] == 59`, with a 1 Hz Active pulse (`[SECOND] % 2 == 0 ? 255 : 140`) and static outline in AOD.
  - **Typography:**
    - **Primary Clock (`42px`) & Countdown Readout (`17px`):** Custom WFF **`<BitmapFont>`** glyphs (`0`–`9`, `:`) rendered by the asset script with authentic 1977 Overbridge ~14° forward slant and diagonal slashed zeros (`Ø`).
    - **3 Telemetry Slots (`16.5–19px`):** Android **`SYNC_TO_DEVICE`** font for full Unicode/symbol coverage across arbitrary **At a Glance**, Calendar, and Weather providers.
- **v1 Configuration Scope:** Ship v1 with a **single locked classic OLED-black Variant A theme** (full native Wear OS on-watch customization for all 3 **Telemetry Slots**; optional `<ColorConfiguration>` flavors deferred beyond v1).
- **3-Stage Verification & Pixel Watch 3 Sideloading Workflow:**
  1. **Official CLI validation (`github.com/google/watchface`):** `wff-validator.jar 2` (XSD schema) + `memory-footprint.jar` (enforce ≤ 10 MB ambient / ≤ 100 MB active).
  2. **Emulator & AOD OPR check:** Wear OS 5/6 round emulator inspection across `:02`, `:20`, `:58`, `:59`, **At a Glance**, and `EMPTY` states, verifying AOD OPR ≤ 15%.
  3. **Direct ADB sideload to Pixel Watch 3 (41mm):** `./gradlew assembleDebug` → `adb install -r` (via Wireless Debugging Wi-Fi or pogo USB-C charging cable) → `adb shell am broadcast -a com.google.wearable.app.DEBUG_SURFACE --es operation set-watchface --es watchFaceId <applicationId>`.
