# Pixel Watch 3 (41mm) & Wear OS 5+ Watch Face Architecture Constraints

**Research Question:** On a **Pixel Watch 3 (41mm, 408×408px, Wear OS 5+)**, what watch face architectures can be sideloaded for personal use (Google Watch Face Format XML vs. legacy Jetpack Watch Face Service), what Watch Face Format version and capabilities are supported (trigonometric/orbital math expressions, vector/SVG paths, dynamic layering/occlusion, Wear OS complications, seconds-level animation, Always-On Display pixel-ratio/refresh constraints, haptics), and what is the cleanest local build and ADB sideloading toolchain?

---

## 1. Executive Summary & Architectural Verdict

- **Only Watch Face Format (WFF) is viable on Pixel Watch 3.** Because Pixel Watch 3 launched with Wear OS 5 pre-installed, the platform exclusively supports declarative **Watch Face Format** XML watch faces (`android:hasCode="false"`). Legacy executable Jetpack `WatchFaceService` APKs are structurally unsupported on devices launching with Wear OS 5+—even when sideloaded via `adb install`.
- **WFF covers the entire visual & orbital feature set declaratively:** WFF natively provides trigonometric functions (`sin`, `cos`, `rad`, `deg`), ternary conditionals (`? :`), floating-point time sources (`[SECOND_MILLISECOND]`, `[MINUTE_SECOND]`, `[HOUR_0_23_MINUTE]`), `<Transform>` + `<Animation>`, `<PartDraw>` geometric vector primitives, `<PartImage>` raster sprites, up to 8 `<ComplicationSlot>` elements, custom TTF/OTF/bitmap fonts, and `<Variant mode="AMBIENT">` for Always-On Display (AOD) compliance.
- **Dynamic front/back occlusion (e.g., orbiting behind and in front of Yavin Prime) is achievable** via painter's-algorithm dual layers (`back_orbit` before the planet, `front_orbit` after the planet) toggled by `<Transform target="alpha" value="..." />` (`0`/`255`) or `<Condition>`.
- **Hard platform limits to design around:**
  1. **No haptics / vibration API** (WFF has zero executable code; no `Vibrator` access).
  2. **No raw SVG or arbitrary SVG `<path>` elements** in `<PartDraw>` (use geometric primitives `Line`, `Ellipse`, `Arc`, `Rectangle`, `RoundRectangle`, plus pre-rendered PNG/WebP sprites in `<PartImage>`).
  3. **Ambient (AOD) budgets:** **≤ 15% on-pixel ratio** (≥ 85% pure black), **≤ 10 MB memory** (vs. **100 MB** interactive), and **1 update/minute** (hide `[SECOND]`/`[SECOND_MILLISECOND]` updates in ambient mode).
- **Cleanest local toolchain:** A minimal, resource-only **Gradle / Android Studio WFF project** (`res/raw/watchface.xml`, `res/xml/watch_face_info.xml`, `AndroidManifest.xml` with `android:hasCode="false"`), validated locally with Google's official `wff-validator.jar` and `memory-footprint.jar` (`github.com/google/watchface`), tested on a Wear OS 5/6 Emulator, and sideloaded directly to the Pixel Watch 3 via **ADB over Wireless Debugging (Wi-Fi) or the included pogo-pin USB-C Fast Charging Cable**.

---

## 2. Hardware & OS Baseline: Google Pixel Watch 3 (41mm)

From Google's official Pixel Watch technical specifications ([Google Pixel Watch Specs](https://g.co/pixelwatch/specs)):

| Specification | Pixel Watch 3 (41mm) |
| :--- | :--- |
| **Display Panel** | Actua AMOLED LTPO, DCI-P3 color gamut, Custom 3D Corning Gorilla Glass 5 |
| **Resolution & Density** | **408 × 408 px** circular, **320 ppi** |
| **Refresh Rate** | Responsive LTPO **1–60 Hz** (Always-on display supported) |
| **Brightness** | **1 nit** minimum (AOD) to **2,000 nits** peak |
| **Dimensions / Weight** | 41 mm diameter × 12.3 mm height; 31 g (without band) |
| **SoC & Co-processor** | Qualcomm Snapdragon W5 Gen 1 + Cortex-M33 co-processor (MCU offloads WFF rendering) |
| **Memory & Storage** | 2 GB SDRAM, 32 GB eMMC |
| **Battery** | 307 mAh typical (up to 24h with AOD) |
| **OS Release Progression** | Launched on **Wear OS 5.0** (Android 14 / API 34); updated to **Wear OS 5.1** (Android 15 / API 35, March 2025) and **Wear OS 6** (Android 16 / API 36) ([Google Pixel Watch Support](https://support.google.com/googlepixelwatch)) |
| **Debugging Interfaces** | **Wireless Debugging** over Wi-Fi (ADB ≥ 30.0.0) and **USB-ADB** via the included magnetic 4-pin pogo USB-C Fast Charging Cable ([Android Wear OS Debugging](https://developer.android.com/training/wearables/get-started/debugging)) |

---

## 3. Sideloadable Watch Face Architectures: WFF vs. Legacy Jetpack `WatchFaceService`

### Platform Mandate on Devices Launching with Wear OS 5+
Per Android Developers Wear OS documentation ([Watch Face Format Guide](https://developer.android.com/training/wearables/watch-faces/watch-face-format); [Watch Face Format Overview](https://developer.android.com/training/wearables/wff)):

- **Devices that launch with Wear OS 5 pre-installed—including Pixel Watch 3—only support Watch Face Format (WFF).**
- **Legacy Jetpack `WatchFaceService` (`androidx.wear.watchface`, `CanvasWatchFaceService`, `Gles2WatchFaceService`) is deprecated and blocked:**
  - Google removed/restricted third-party executable watch face runtime bindings on Wear OS 5+ launch devices so watch face rendering can run natively inside the Wear OS platform renderer and hardware MCU for battery efficiency.
  - **ADB sideloading implication:** Even if `adb install` succeeds at the Android PackageManager level for a legacy `WatchFaceService` APK, the Wear OS 5+ system watch face host/picker on Pixel Watch 3 will refuse to bind or render third-party Jetpack `WatchFaceService` APKs.
  - **Google Play enforcement:** As of January 2026, Google Play also fully requires WFF for installing and updating watch faces across all Wear OS devices ([Watch Face Format Guide](https://developer.android.com/training/wearables/watch-faces/watch-face-format)).
- **Verdict:** Build exclusively on **Watch Face Format (WFF)** declarative XML (`android:hasCode="false"`). Do not invest in Jetpack `WatchFaceService`.

---

## 4. Watch Face Format (WFF) Version Matrix & Target Selection

Per Android's official [Watch Face Format Release Notes](https://developer.android.com/training/wearables/wff/release-notes) and [WFF Setup Guide](https://developer.android.com/training/wearables/wff/setup):

| WFF Version | Minimum Wear OS | Minimum API Level | Key Capabilities Added |
| :--- | :--- | :--- | :--- |
| **Version 1** | Wear OS 4 | API 33 | Baseline declarative XML (`WatchFace`, `Scene`, `Group`, `PartDraw`, `PartImage`, `PartText`, `ComplicationSlot`, expressions, `Transform`, `Condition`, `Variant`, `renderMode` masks). |
| **Version 2** | **Wear OS 5** | **API 34** | **Flavors** (preset style configs), **Weather** condition/forecast data sources, `GOAL_PROGRESS` & `WEIGHTED_ELEMENTS` complication types, **Heart Rate** system complication data source. |
| **Version 3** | **Wear OS 5.1** | **API 35** | **`blendMode`** on `Part*` elements (Android Graphics blend modes for compositing/glow), auto-sizing text, weighted constraints on lines, additional timezone data sources. |
| **Version 4** | **Wear OS 6** | **API 36** | **Smooth ambient-to-interactive transition animations**, user-selected photos, enhanced color transformations & `Group` color tinting, **`<Reference>`** element (single-source transforms across elements). |
| **Version 5** | Wear OS 7 | API 37 | `blendMode` on `Group` & `ComplicationSlot`, line spacing & vertical alignment on `Text`/`TextCircular`, `minSize` on auto-sized `Font`, `Stroke` `join` attribute, nested `ListOption`. |

### Version Recommendation for Pixel Watch 3
Official guidance ([WFF Setup Guide](https://developer.android.com/training/wearables/wff/setup)) recommends declaring the **lowest** `com.google.wear.watchface.format.version` that provides all required features:
- **Safest universal target:** `android:value="2"` — runs on every Pixel Watch 3 out of the box (Wear OS 5.0+) and includes all orbital math, occlusion, drawing primitives, and complication features.
- **Optional upgrades (verify installed OS on watch via `adb shell getprop ro.build.version.sdk`):**
  - `android:value="3"` (API 35 / Wear OS 5.1+) if you want hardware `blendMode` compositing (e.g., additive glow on tactical vector overlays).
  - `android:value="4"` (API 36 / Wear OS 6+) if you want native ambient↔interactive transition animations or `<Reference>` single-sourcing of orbital transforms across front/back occlusion layers.

---

## 5. WFF Capabilities & Constraints for the Orbital Watch Face

### 5.1 Logical Coordinate Space (`450×450` vs. `408×408`)
- The root `<WatchFace width="..." height="...">` attributes define a **logical coordinate space**, not physical pixels; Wear OS automatically scales it to the watch's physical resolution ([WFF Setup Guide](https://developer.android.com/training/wearables/wff/setup)).
- **Standard ecosystem canvas:** `450 × 450` (scales cleanly to 408×408 and any other round watch).
- **1:1 Pixel Watch 3 (41mm) option:** Setting `width="408" height="408"` maps 1 logical unit = 1 physical pixel on the 41mm Pixel Watch 3, avoiding fractional downscaling blur on 1px tactical gridlines and pre-rendered pixel-exact PNG/WebP sprites. (Multi-size support can also be declared via `res/xml/watch_face_shapes.xml` if needed later.)

### 5.2 Arithmetic, Trigonometric & Orbital Math Expressions
Per [Build Expressions](https://developer.android.com/training/wearables/wff/expression/expression) and [SourceType Reference](https://developer.android.com/reference/tools/watch-face-format/data-sources/source-type):

- **Trigonometric & math functions supported:**
  - `sin(x)`, `cos(x)`, `tan(x)`, `asin(x)`, `acos(x)`, `atan(x)` (trigonometric inputs/outputs are in **radians**).
  - `rad(deg)` (degrees → radians) and `deg(rad)` (radians → degrees).
  - `sqrt()`, `pow(base, exp)`, `abs()`, `round()`, `floor()`, `ceil()`, `fract()`, `clamp(val, min, max)`.
- **Operators & conditionals:**
  - Arithmetic (`+`, `-`, `*`, `/`, `%`), comparisons (`<`, `<=`, `>`, `>=`, `==`, `!=`), and the **ternary operator** `condition ? true_val : false_val`.
  - In XML attribute values (like `<Transform value="..." />`), escape `<` and `>` as `&lt;` and `&gt;`. Inside `<Expression>` child text nodes, wrap in `<![CDATA[ ... ]]>`.
- **Key time data sources** (wrapped in `[...]`):
  - `[SECOND]` — integer `0`–`59` (1 Hz).
  - `[MILLISECOND]` — integer `0`–`999` (high-frequency).
  - `[SECOND_MILLISECOND]` — float `0.0`–`59.999` (continuous sweep seconds).
  - `[MINUTE]` (`0`–`59`) and `[MINUTE_SECOND]` — float `0.0`–`59.999...` (smooth continuous minute progress).
  - `[HOUR_0_23]`, `[HOUR_0_23_MINUTE]` (smooth 24h), `[HOUR_0_11_MINUTE]` (smooth 12h), `[UTC_TIMESTAMP]`.
- **Orbital coordinate `<Transform>` pattern:**
  - `<Group>`, `<PartDraw>`, and `<PartImage>` expose transformable attributes including `x`, `y`, `width`, `height`, `pivotX`, `pivotY`, `angle`, `scaleX`, `scaleY`, and `alpha` ([Organize Elements in Groups](https://developer.android.com/training/wearables/wff/group/group)).
  - An inclined elliptical orbit centered at `(cx, cy)` with semi-axes `(rx, ry)` and phase angle `theta` (in degrees, e.g., driven by `[MINUTE_SECOND] * 6` or `[SECOND_MILLISECOND] * 6`) can be computed directly:
    ```xml
    <Transform target="x" value="204 + 130 * cos(rad([MINUTE_SECOND] * 6)) - 16" />
    <Transform target="y" value="204 + 48 * sin(rad([MINUTE_SECOND] * 6)) - 16" />
    ```
  - Tilted ellipses simply apply the standard 2D rotation matrix inline (`x' = cx + rx*cos(a)*cos(t) - ry*sin(a)*sin(t)`, `y' = cy + rx*cos(a)*sin(t) + ry*sin(a)*cos(t)`).
  - Optional `<Animation duration="..." fps="15" interpolation="LINEAR|EASE_IN_OUT|CUBIC_BEZIER" />` inside `<Transform>` smoothly interpolates stepped updates (e.g., interpolating 1 Hz `[SECOND]` ticks if avoiding `[SECOND_MILLISECOND]`). Default `fps` is `15`.

### 5.3 Dynamic Layering & Front/Back Orbital Occlusion
- **Rendering order:** WFF uses strict **painter's algorithm (XML document order)**—later siblings in `<Scene>` paint over earlier siblings. There is **no dynamic `zIndex` attribute**.
- **Two declarative patterns for passing behind Yavin Prime for half an orbit and in front for the other half:**
  1. **Dual-layer `alpha` toggle (simplest & cleanest):** Declare two identical orbiting-body groups—`death_star_back` *before* the Yavin Prime layer and `death_star_front` *after* the Yavin Prime layer—driving `x`/`y` with the same orbital math and toggling `alpha` (`0` = transparent, `255` = opaque) based on orbital depth (e.g., `sin(rad(theta))`):
     ```xml
     <!-- Layer 1: Behind Yavin Prime when sin(theta) < 0 -->
     <Group name="death_star_back" x="0" y="0" width="32" height="32">
         <Transform target="x" value="..." />
         <Transform target="y" value="..." />
         <Transform target="alpha" value="sin(rad([MINUTE_SECOND] * 6)) &lt; 0 ? 255 : 0" />
         <!-- Death Star sprite or PartDraw -->
     </Group>

     <!-- Layer 2: Yavin Prime -->
     <Group name="yavin_prime" ... />

     <!-- Layer 3: In front of Yavin Prime when sin(theta) >= 0 -->
     <Group name="death_star_front" x="0" y="0" width="32" height="32">
         <Transform target="x" value="..." />
         <Transform target="y" value="..." />
         <Transform target="alpha" value="sin(rad([MINUTE_SECOND] * 6)) &gt;= 0 ? 255 : 0" />
         <!-- Same Death Star sprite or PartDraw -->
     </Group>
     ```
     *(Tip: On WFF v4 / Wear OS 6+, `<Reference>` can single-source the shared transform expressions if desired.)*
  2. **`<Condition>` branching:** Wrap the back and front `<Group>` nodes in `<Condition><Expressions><Expression name="is_behind"><![CDATA[...]]></Expression></Expressions><Compare expression="is_behind">...</Compare></Condition>` ([Organize Elements in Groups](https://developer.android.com/training/wearables/wff/group/group)).
- **Masking & blending:**
  - `renderMode="SOURCE" | "MASK" | "ALL"` on `PartDraw` / `PartImage` supports clipping masks (e.g., circular bezel masks or planetary shadow terminators) ([Apply Masks, Blend Effects, and Tints](https://developer.android.com/training/wearables/wff/effects/effects)).
  - `blendMode` (WFF v3+, Wear OS 5.1+) adds Android Graphics blend modes (e.g., `SRC_OVER`, `MULTIPLY`, `SCREEN`) applied in scene-graph order ([Effects Guide](https://developer.android.com/training/wearables/wff/effects/effects)).

### 5.4 Vector Graphics (`<PartDraw>`), Raster Assets (`<PartImage>`) & Glow Effects
- **`<PartDraw>` vector primitives:** Supports `<Line>`, `<Rectangle>`, `<RoundRectangle>`, `<Ellipse>`, and `<Arc>` ([PartDraw Reference](https://developer.android.com/training/wearables/wff/group/part/draw/part-draw)).
  - Styled via `<Stroke>` / `<WeightedStroke>` and `<Fill>`.
  - `<Fill>` supports solid colors plus `<LinearGradient>`, `<RadialGradient>`, and `<SweepGradient>` ([Effects Guide](https://developer.android.com/training/wearables/wff/effects/effects)).
  - **Important limitation:** Raw **SVG files are not supported**, and `<PartDraw>` does not accept arbitrary SVG `<path d="...">` strings. Construct tactical reticles, orbital ellipses, tick marks, and targeting arcs from the 5 geometric primitives, and render complex art (planet bands, Death Star dish/grid, scanline overlays) as raster assets.
- **`<PartImage>` & `<Image resource="..." />`:**
  - Assets live in `res/drawable/` and are referenced by bare name (`resource="yavin_prime"`, **no** `@drawable/` prefix and **no** file extension).
  - Use **PNG** or **WebP** sized to exact display dimensions (avoid oversized textures to stay well under memory limits). Android `VectorDrawable` XMLs have historical/component-specific limitations in WFF runtimes, so raster PNG/WebP is the safest format for complex artwork.
- **Glow / CRT Tactical Effects:**
  - **Text glow:** `<Font>` natively supports `<OutGlow>` and `<Shadow>` child elements ([Work with Text](https://developer.android.com/training/wearables/wff/group/part/text/)).
  - **Shape / line / planet glow:** `<PartDraw>` has no built-in Gaussian blur filter. Achieve crisp tactical-display glow via:
    1. Stacked concentric `<Stroke>` primitives (wide low-alpha outer stroke + narrow bright core stroke),
    2. `<RadialGradient>` fills inside `<Ellipse>` for atmospheric/orbital halos,
    3. Pre-rendered soft-glow PNG/WebP overlays in `<PartImage>`, and/or
    4. `blendMode` on WFF v3+ (Wear OS 5.1+).

### 5.5 Wear OS Complications (`<ComplicationSlot>`) & Custom Typography
Per [Provide Useful Data Through Complications](https://developer.android.com/training/wearables/wff/complication/complication) and [Work with Text](https://developer.android.com/training/wearables/wff/group/part/text/):

- **Slot limit:** Up to **8** `<ComplicationSlot>` elements per watch face.
- **Supported `supportedTypes`:** `SHORT_TEXT`, `LONG_TEXT`, `RANGED_VALUE`, `MONOCHROMATIC_IMAGE`, `SMALL_IMAGE`, `PHOTO_IMAGE`, `EMPTY`, plus WFF v2+ `GOAL_PROGRESS` and `WEIGHTED_ELEMENTS`.
- **Bounding / tap-target shapes:** `<BoundingBox>`, `<BoundingRoundBox>`, `<BoundingOval>`, and **`<BoundingArc>`** (ideal for curved perimeter readouts along the 41mm circular bezel).
- **Default system providers:** Configured via `<DefaultProviderPolicy defaultSystemProvider="..." defaultSystemProviderType="..." />` (e.g., `WATCH_BATTERY`, `STEP_COUNT`, `DATE`, `HEART_RATE` on v2+, `NEXT_EVENT`, `WORLD_CLOCK`).
- **Full custom styling:** Each `<Complication type="...">` renders arbitrary `<PartText>`, `<PartImage>`, and `<PartDraw>` children bound to `[COMPLICATION.TEXT]`, `[COMPLICATION.TITLE]`, `[COMPLICATION.RANGED_VALUE_VALUE]`, `[COMPLICATION.RANGED_VALUE_MIN]`, `[COMPLICATION.RANGED_VALUE_MAX]`, `[COMPLICATION.MONOCHROMATIC_IMAGE]`, `[COMPLICATION.SMALL_IMAGE_AMBIENT]`, etc.
- **Custom fonts:** Drop `.ttf` or `.otf` files into `res/font/` and reference them via `<Font family="..." />` (with `<OutGlow>` / `<Shadow>`), or define custom pixel/CRT bitmap glyphs via `<BitmapFonts><BitmapFont>` in `res/drawable/`.
- **Ambient styling:** Hide heavy complication chrome or dim colors in AOD via `<Variant mode="AMBIENT" target="alpha" value="0" />` or color variants inside child groups/parts.

### 5.6 Active Mode vs. Ambient (AOD) Refresh, OPR, Burn-In & Memory Budgets
Per [Optimize Memory Usage](https://developer.android.com/training/wearables/wff/optimize-memory) and [Build Expressions](https://developer.android.com/training/wearables/wff/expression/expression):

| Constraint | Interactive (Active) Mode | Ambient (Always-On Display) Mode |
| :--- | :--- | :--- |
| **Refresh / Tick Rate** | Up to 60 Hz display; `[SECOND]` = 1 Hz; `[SECOND_MILLISECOND]`/`[MILLISECOND]` = continuous (higher battery draw); `<Animation>` default `fps="15"` | **Once per minute** standard WFF update; high-frequency / second-precision animations and expressions are paused/disallowed—hide second-driven elements with `<Variant mode="AMBIENT" target="alpha" value="0" />` |
| **Memory Cap** | **100 MB** max (decoded bitmaps, fonts, XML layers) | **10 MB** max — use sparse `<PartDraw>` outlines and text in AOD rather than large full-screen bitmaps |
| **On-Pixel Ratio (OPR)** | Unconstrained | **≤ 15% lit pixels** (≥ 85% pure `#000000` black) to preserve battery and prevent OLED burn-in |
| **Burn-In Protection** | N/A | Managed at platform level for WFF; design guidelines mandate thin outlines, no large solid bright fills, low-luminance/sparse layouts |

> **Battery Design Tip:** On a 307 mAh Pixel Watch 3 (41mm), continuous `[MILLISECOND]` / `[SECOND_MILLISECOND]` transforms trigger frequent redraws and noticeably increase active-mode battery drain ([Build Expressions](https://developer.android.com/training/wearables/wff/expression/expression)). Reserve sub-second sweep strictly for interactive mode (or step at 1 Hz `[SECOND]` with subtle `<Animation>` easing) and hide it completely in `AMBIENT` mode.

### 5.7 Haptics, Vibration & Touch Interactivity
- **Haptics / Vibration: NOT supported in WFF.** Because WFF packages declare `android:hasCode="false"` and ship zero executable DEX code, there is no `Vibrator`, `VibrationEffect`, or XML haptic tag in WFF v1–v5 ([Watch Face Format Overview](https://developer.android.com/training/wearables/wff)).
- **Supported declarative touch interactions:** Tapping `<ComplicationSlot>` regions (launches the complication's provider app), `<Launch>` shortcuts on parts, and declarative tap-state cycling (e.g., `change="TAP"` on photo/image lists).
- **Design implication:** Do not plan haptic cues (e.g., vibrating on orbit clearance or hourly chimes) inside the watch face APK.

---

## 6. Cleanest Local Build, Validation & ADB Sideloading Toolchain

### 6.1 Recommended Setup: Resource-Only Gradle / Android Studio WFF Module
Modeled directly on Google's official [`android/wear-os-samples/tree/main/WatchFaceFormat`](https://github.com/android/wear-os-samples/tree/main/WatchFaceFormat) sample and [WFF Setup Guide](https://developer.android.com/training/wearables/wff/setup):

```text
app/
├── build.gradle.kts                  # compileSdk 34+, minSdk 33/34, zero Kotlin/Java deps
└── src/main/
    ├── AndroidManifest.xml           # hasCode="false", WFF version property, NO <service>
    └── res/
        ├── drawable/                 # preview.png + optimized PNG/WebP sprites
        ├── font/                     # optional .ttf / .otf tactical display fonts
        ├── raw/
        │   └── watchface.xml         # root <WatchFace width="408" height="408">
        ├── values/
        │   └── strings.xml           # app_name, complication labels, config labels
        └── xml/
            └── watch_face_info.xml   # Preview, Editable, Category, AvailableInRetail
```

**Minimal `AndroidManifest.xml`** ([WFF Setup Guide](https://developer.android.com/training/wearables/wff/setup)):
```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature android:name="android.hardware.type.watch" />

    <application
        android:label="@string/app_name"
        android:hasCode="false">
        <property
            android:name="com.google.wear.watchface.format.version"
            android:value="2" />
    </application>
</manifest>
```
*(No `<service>` tag, no `WallpaperService`, no `.kt`/`.java` source files.)*

**Minimal `res/xml/watch_face_info.xml`:**
```xml
<WatchFaceInfo>
    <Preview value="@drawable/preview" />
    <Editable value="true" />
    <Category value="CATEGORY_EMPTY" />
    <AvailableInRetail value="true" />
</WatchFaceInfo>
```

### 6.2 Official CLI Validation & Memory Check (`google/watchface`)
Google publishes official WFF validation and optimization CLI tools at [`github.com/google/watchface`](https://github.com/google/watchface) (easily wired as Gradle tasks in local builds):
1. **XSD Schema Validation** (catches typos, unsupported attributes for target WFF version, invalid nesting):
   ```bash
   java -jar wff-validator.jar 2 app/src/main/res/raw/watchface.xml
   ```
2. **Memory Footprint Evaluation** (enforces the 10 MB ambient / 100 MB active budgets):
   ```bash
   java -jar memory-footprint.jar \
     --watch-face app/build/outputs/apk/debug/app-debug.apk \
     --ambient-limit-mb 10 \
     --active-limit-mb 100
   ```
3. **WFF Optimizer** (also in `google/watchface`): strips redundant layers and optimizes XML/bitmaps.

### 6.3 Emulator & Physical Pixel Watch 3 Sideloading Workflow
Per [Debug a Wear OS App](https://developer.android.com/training/wearables/get-started/debugging):

1. **Fast visual iteration on Wear OS Emulator:** Run a Wear OS 5 (API 34) or Wear OS 6 (API 36) round emulator image in Android Studio.
2. **Prepare Pixel Watch 3 for ADB:**
   - On watch: **Settings → System → About → Versions** → tap **Build number** 7 times.
   - **Settings → Developer options** → enable **ADB debugging**.
   - **Option A — Wireless Debugging (Wi-Fi, same network, ADB ≥ 30.0.0):** Enable **Wireless debugging** → tap **Pair new device**:
     ```bash
     adb pair <watch-ip>:<pairing-port>      # enter 6-digit code (one-time)
     adb connect <watch-ip>:<connect-port>   # reconnect as needed
     ```
   - **Option B — Direct USB-ADB:** Plug the Pixel Watch 3's included magnetic 4-pin pogo USB-C Fast Charging Cable directly into the development computer and accept the RSA debugging prompt on the watch.
3. **Build, sideload, activate & inspect logs:**
   ```bash
   ./gradlew assembleDebug
   adb install -r app/build/outputs/apk/debug/app-debug.apk

   # Programmatically set the sideloaded watch face as active:
   adb shell am broadcast \
     -a com.google.android.wearable.app.DEBUG_SURFACE \
     --es operation set-watchface \
     --es watchFaceId <your.application.id>

   # Inspect WFF XML / missing resource / expression runtime errors:
   adb logcat | grep -i "runtime"
   ```

### 6.4 Raw Gradle WFF XML vs. Samsung Watch Face Studio (WFS)
- **Raw Gradle + `watchface.xml` (Recommended):** Plain-text XML in git, full manual control over trigonometric orbital expressions and dual-layer occlusion, zero GUI-export lock-in, directly scriptable with `wff-validator.jar` and `memory-footprint.jar`, builds in seconds via `./gradlew assembleDebug`.
- **Samsung Watch Face Studio ([developer.samsung.com/watch-face-studio](https://developer.samsung.com/watch-face-studio)):** Visual GUI editor that compiles to WFF v1/v2+ and includes a convenient built-in AOD On-Pixel-Ratio (OPR) timeline analyzer, but stores projects in opaque binary `.wfs` files and constrains complex hand-crafted XML expression trees. Best kept optional (or skipped in favor of a simple Python/PIL OPR check script on rendered screenshots).

---

## 7. Downstream Design Implications Checklist

- **Architecture:** Strictly Watch Face Format XML (`android:hasCode="false"`, target `WFF v2` baseline or `v3`/`v4` if watch firmware is confirmed on Wear OS 5.1/6).
- **Canvas:** Use `408×408` logical space for 1:1 physical pixel crispness on Pixel Watch 3 (41mm) (or `450×450` if cross-device portability is prioritized).
- **Orbital motion & occlusion:** Compute elliptical `(x, y)` via `sin()`/`cos()`/`rad()` inside `<Transform>`; implement behind/in-front-of-Yavin occlusion using two mirrored `<Group>` layers (before & after Yavin Prime) toggled with `<Transform target="alpha" value="... ? 255 : 0" />`.
- **Artwork pipeline:** Use `<PartDraw>` (`Line`, `Ellipse`, `Arc`, `Rectangle`, `RoundRectangle`, gradients) for crisp tactical lines/orbits/reticles and pre-rendered PNG/WebP sprites in `<PartImage>` for complex bodies (Yavin Prime, Death Star, CRT glow halos). Do not rely on raw SVGs or Android `VectorDrawable`.
- **Complications:** Up to 8 `<ComplicationSlot>` elements; `<BoundingArc>` works well around the circular bezel; custom `.ttf`/`.otf` fonts go in `res/font/` and support `<OutGlow>` / `<Shadow>`.
- **AOD / Ambient mode:** Keep OPR **≤ 15%**, ambient memory **≤ 10 MB**, hide `[SECOND]`/`[SECOND_MILLISECOND]` animations via `<Variant mode="AMBIENT" target="alpha" value="0" />`, and update orbital state at 1-minute cadence in ambient mode.
- **No haptics:** Do not design vibration/haptic alerts into the watch face.

---

## 8. Primary Sources

1. **Google Pixel Watch 3 Technical Specifications:** [g.co/pixelwatch/specs](https://g.co/pixelwatch/specs) & [Google Pixel Watch Help Center](https://support.google.com/googlepixelwatch)
2. **Watch Face Format Overview & Migration Guide:** [developer.android.com/training/wearables/watch-faces/watch-face-format](https://developer.android.com/training/wearables/watch-faces/watch-face-format)
3. **Watch Face Format Reference Root:** [developer.android.com/training/wearables/wff](https://developer.android.com/training/wearables/wff)
4. **Watch Face Format Setup (`AndroidManifest.xml`, `watch_face_info.xml`, `watchface.xml`):** [developer.android.com/training/wearables/wff/setup](https://developer.android.com/training/wearables/wff/setup)
5. **Watch Face Format Release Notes & Version Matrix (v1–v5):** [developer.android.com/training/wearables/wff/release-notes](https://developer.android.com/training/wearables/wff/release-notes)
6. **Build Expressions (`sin`, `cos`, `rad`, `deg`, ternary `? :`):** [developer.android.com/training/wearables/wff/expression/expression](https://developer.android.com/training/wearables/wff/expression/expression)
7. **Data Sources (`SourceType` — `SECOND_MILLISECOND`, `MINUTE_SECOND`, etc.):** [developer.android.com/reference/tools/watch-face-format/data-sources/source-type](https://developer.android.com/reference/tools/watch-face-format/data-sources/source-type)
8. **Organize Elements in Groups (`Group`, `Transform`, `Condition`, `Variant`):** [developer.android.com/training/wearables/wff/group/group](https://developer.android.com/training/wearables/wff/group/group)
9. **Vector Drawing (`PartDraw`, `Line`, `Ellipse`, `Arc`, `Rectangle`, `RoundRectangle`):** [developer.android.com/training/wearables/wff/group/part/draw/part-draw](https://developer.android.com/training/wearables/wff/group/part/draw/part-draw)
10. **Masks, Blend Effects, Gradients & Tints (`renderMode`, `blendMode`):** [developer.android.com/training/wearables/wff/effects/effects](https://developer.android.com/training/wearables/wff/effects/effects)
11. **Work with Text (`Font`, `res/font`, `BitmapFont`, `OutGlow`, `Shadow`):** [developer.android.com/training/wearables/wff/group/part/text/](https://developer.android.com/training/wearables/wff/group/part/text/)
12. **Complications (`ComplicationSlot`, `supportedTypes`, `Bounding*`):** [developer.android.com/training/wearables/wff/complication/complication](https://developer.android.com/training/wearables/wff/complication/complication)
13. **Optimize Memory Usage (10 MB Ambient / 100 MB Active, OPR ≤ 15%):** [developer.android.com/training/wearables/wff/optimize-memory](https://developer.android.com/training/wearables/wff/optimize-memory)
14. **Debug & Sideload Wear OS Apps (Wireless Debugging, USB-ADB, `adb pair/connect/install`):** [developer.android.com/training/wearables/get-started/debugging](https://developer.android.com/training/wearables/get-started/debugging)
15. **Official Watch Face Format Samples:** [github.com/android/wear-os-samples/tree/main/WatchFaceFormat](https://github.com/android/wear-os-samples/tree/main/WatchFaceFormat)
16. **Official Google WFF Validator, Memory Footprint & Optimizer Tools:** [github.com/google/watchface](https://github.com/google/watchface)
17. **Samsung Watch Face Studio:** [developer.samsung.com/watch-face-studio](https://developer.samsung.com/watch-face-studio)
