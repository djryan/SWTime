# Build-Ready Design & Technical Specification: Death Star Countdown Watch Face

**Target Device:** Google Pixel Watch 3 (41mm — 408×408 px circular LTPO AMOLED, 320 ppi, Wear OS 5.0 / 5.1 / 6)  
**Target Platform Format:** Google Watch Face Format (**WFF v2**, `android:hasCode="false"`)  
**Distribution:** Personal sideload via ADB (Wireless Debugging or pogo USB-C Fast Charging Cable)  
**Canonical Glossary:** [GLOSSARY.md](../../GLOSSARY.md)  
**Validated Interactive Prototype:** [watch-face-prototype.html](./prototype/watch-face-prototype.html) (Variant A — `Classic Rebel Table`)  
**Wayfinder Decision Map:** [map.md](./map.md)

---

## 1. Product Overview & Scope Boundaries

### 1.1 Concept
A personal Wear OS time-of-day watch face synthesizing two iconic displays from *Star Wars: Episode IV – A New Hope* (1977):
1. **Rebel War Room Circular Tactical Table** ([`MgngnzNEXzM`](https://www.youtube.com/watch?v=MgngnzNEXzM)) — inverted from its white-backlit tabletop onto **true OLED black (`#000000`)**, preserving its circular geometry, dark-crimson crenellated perimeter border, centered deep-crimson Yavin Prime with four inward black T-notches, counter-clockwise orbiting amber-orange chevron Death Star, stationary cobalt-blue Yavin 4 emblem, live red **Firing Wedge** and emerald **Safe Sector** meeting along a live **Tangent Sightline**, and end-of-hour **Clearance Lock** beam.
2. **Death Star Overbridge Countdown Viewscreen** — contributing the 1977 forward-slanted (`~14°`), blocky Arabic digital numerals with diagonal slashed zeros (`Ø`) in `00:MM:SS` format, placed cleanly in the open upper hemisphere alongside three diegetic **Telemetry Slots**.

### 1.2 Explicitly Out of Scope (v1)
- **Public Google Play Store distribution:** Personal sideloading on Pixel Watch 3 (41mm) only; no store review, multi-OEM scaling, or IP-distancing work.
- **Audio & haptics:** Visual cues only (WFF v2 has zero executable DEX code and no `Vibrator`/haptic API).
- **Manual timer or calendar-event countdown modes:** Strictly a time-of-day watch face with a 60-minute hourly **Orbital Cycle** (custom event countdowns deferred to a potential v2 effort).
- **User-configurable color/theme flavors:** Single locked classic OLED-black Variant A theme in v1 (all 3 **Telemetry Slots** remain fully customizable on-watch via Wear OS's native complication picker).
- **Legacy Jetpack `WatchFaceService`:** Structurally unsupported on Pixel Watch 3 (Wear OS 5+ launch device); WFF XML only.
- **Non-Wear OS platforms:** Apple Watch, Garmin, Pebble, Amazfit, etc.

---

## 2. Domain Vocabulary

All code, XML comments, asset filenames, and documentation use the canonical terms defined in [GLOSSARY.md](../../GLOSSARY.md):

- **Orbital Cycle** — The recurring 60-minute hourly progression (`:00` through `:59`).
- **Occluded Approach** — `:00:00`–`:04:59` (first 5 min): full **Safe Sector**, no **Firing Wedge**.
- **Circumnavigation** — `:05:00`–`:58:59` (54 min): **Firing Wedge** expands counter-clockwise as **Safe Sector** narrows along the **Tangent Sightline**.
- **Clearance Lock** — `:59:00`–`:59:59` (final 60 sec): broad wedges collapse into a focused red-orange firing beam locked onto Yavin 4 with a 1 Hz Active pulse; resets cleanly at `:00:00`.
- **Firing Wedge** — Expanding translucent red sector (`44°` spread from the Death Star) bounded by the **Tangent Sightline**.
- **Safe Sector** — Shrinking translucent emerald-green occluded region enclosing Yavin 4 behind Yavin Prime's limb.
- **Tangent Sightline** — Live dividing line from the Death Star tangent to Yavin Prime's lower limb separating the **Firing Wedge** from the **Safe Sector**.
- **Primary Clock** — Large, high-contrast warm-white `HH:MM` time-of-day readout in the upper hemisphere.
- **Countdown Readout** — Secondary Overbridge red-orange `00:MM:SS` readout below the **Primary Clock** (collapsing to `00:MM` in AOD).
- **Telemetry Slot** — User-configurable Wear OS complication region styled with diegetic 1977 Rebel typography, hairline brackets, and monochrome HUD-tinted icons.

---

## 3. Visual Design & 408×408px Layout Specification (Variant A)

### 3.1 Coordinate System & Core Proportions
- **Logical Canvas:** `width="408" height="408"` (`1 logical unit = 1 physical pixel` on Pixel Watch 3 41mm).
- **Dial Center:** `(cx, cy) = (204, 204)`, outer viewport radius `R = 204`.
- **Angle Convention Note:**
  - *Screen-trig degrees (`θ_trig`)* used in asset generation: `0°` = 3:00, `+90°` = 6:00, `180°` = 9:00, `-90°` = 12:00 (counter-clockwise = decreasing angle).
  - *WFF `<PartDraw><Arc>` degrees (`θ_wff`)*: `0°` = 12:00, `+90°` = 3:00, `+180°` = 6:00 (clockwise positive). Conversion: `θ_wff = θ_trig + 90°`.

| Element | Center / Position | Dimensions / Radii | Active Appearance | AOD Appearance |
|---|---|---|---|---|
| **Background** | `(0, 0)` | `408 × 408` | Pure `#000000` | Pure `#000000` |
| **Crimson Crenellated Border** | `(204, 204)` | `r = 182–198 px`; recessed top notch `-142°` to `-38°` (`θ_trig`) | Solid `#841B20` asymmetric blocks + `#B42B30` notch end-caps (`r = 174–198`) | `1.2 px` outline only, `rgba(138, 30, 34, 0.55)` |
| **Outer Orbital Range Arc** | `(204, 204)` | `Ro = 158 px` | `1.2 px` ring `rgba(92, 108, 128, 0.38)` + subtle inner drafting arc (`r = 107`) & midline rail ticks | `1.2 px` ring `rgba(65, 78, 94, 0.35)` only |
| **Yavin Prime** | `(204, 204)` | `Rp = 48 px` | Solid `#681713`, `1.6 px` rim `#9C251F`, 4 inward `#08090C` T-notches (`2.4 px`, depth `9 px`, crossbar `10 px`) at 12/3/6/9 o'clock | Pure `#000000` fill, `2.0 px` `#8B2420` outline, `#681A16` T-notches |
| **Death Star** | Orbit `r_ds = 68.16 px` (`1.42 × Rp`) | `17.6 px` dia. (`r = 8.8 px`) | `#F0802A` disc, `1.2 px` `#120C08` rim, `#101216` directional chevron aligned along **Tangent Sightline** | `#000000` fill, `1.8 px` `#E6782A` ring |
| **Yavin 4** | `(320.6, 246.4)` (`r_y4 = 124.03 px`, `θ_trig = +20°`) | `27.8 px` dia. (`r = 13.9 px`) | `#2F8AE6` annulus, `#07090D` core (`r = 6.1 px`), `#8AC4FF` `1.8 px` outer C-bracket (`-63°` to `+158°` `θ_trig`) | `2.0 px` `#3B8BE0` hollow ring |
| **Firing Wedge** | Apex at Death Star, clipped at `Ro = 158 px` | `44°` spread clockwise from **Tangent Sightline** | `rgba(226, 46, 36, 0.56)` fill, `1.2 px` `rgba(255, 92, 76, 0.85)` rim | `1.4 px` `rgba(232, 59, 48, 0.70)` outline only |
| **Safe Sector** | `Rp = 48 px` to `Ro = 158 px`, top bound `aSafeTop = -2°` (`θ_trig`) | Bounded clockwise by live **Tangent Sightline** | `rgba(48, 186, 74, 0.44)` fill, `1.2 px` `rgba(72, 220, 100, 0.80)` rim | Zero-bitmap `<PartDraw>` `1.4 px` `rgba(48, 186, 74, 0.65)` outer `<Arc>` + `-2°` `<Line>` |
| **Tangent Sightline** | Death Star → `Ro = 158 px` grazing Yavin Prime | `1.5 px` (Active) / `1.1 px` (AOD) | `rgba(255, 224, 180, 0.85)` | `rgba(255, 190, 120, 0.55)` |
| **Clearance Lock Beam (`:59`)** | `(158.0, 254.3)` → `(320.6, 246.4)` | `2.6 px` core + `9 px` halo + `19–21 px` reticle on Yavin 4 | `#FF7A30` core + `rgba(255, 72, 34, 0.38)` halo + 4-tick `#FF4C2C` reticle, 1 Hz alpha pulse (`255` / `140`) | Static `1.8 px` `rgba(232, 72, 42, 0.85)` beam + `19 px` reticle, no halo |
| **Primary Clock** | Centered `(204, 91)` | `42 px` cap height (`<BitmapFont>`) | `#F5EBD8` warm white, ~14° forward slant, slashed `0` (`Ø`), subtle phosphor halo | `#9A9488`, thinner stroke (`~11%` weight), no glow |
| **Countdown Readout** | Centered `(204, 130)` | `17 px` cap height (`<BitmapFont>`) | `#FF3F20` Overbridge red-orange (`00:MM:SS`), ~14° slant, slashed `0` (`Ø`) | `#9E3422`, `00:MM` (`:SS` omitted), no glow |
| **Top Bezel Arc Slot** | Arc centered `(204, 204)`, `r = 181 px` | `~10:15 → ~1:45` (`-142°..-38°`), `~332 px` arc length | `16.5 px` (`LONG_TEXT`) / `18 px` (`SHORT_TEXT`) bold `#EDE0C8`, `#F0802A` monochrome icon, `rgba(175, 148, 118, 0.36)` inner hairline arc | Dimmed `#867F74` text only (icon & arc hidden) |
| **Upper-Left & Upper-Right Flank Bays** | `(84, 151)` and `(324, 151)` | `72 × 50 px` bracketed tap zones | `19 px` bold `#EFE2CC`, `16 px` `#D89B5E` monochrome icon above, `54 × 4 px` tactical bar underneath (`#F0802A` left / `#30BA4A` right), `1.3 px` `rgba(180, 145, 110, 0.45)` outer bracket | Dimmed `#847D72` `19 px` text only (bracket, icon, bar hidden) |

### 3.2 Crimson Crenellated Border Segments (`θ_trig` degrees, `rOut = 198 px`)
Asymmetric 17-block perimeter ring leaving a clean `-142°` to `-38°` (`104°` span) recessed telemetry window at 12 o'clock:

```text
[-34,-24,186], [-21,-8,182], [-5,4,189], [7,22,183], [25,34,187],
[37,52,182], [55,63,190], [66,84,184], [87,94,189], [97,115,182],
[118,127,188], [130,146,183], [149,158,190], [161,177,182],
[180,190,188], [193,210,183], [213,214,187]
```
Each tuple is `[startDeg, endDeg, innerRadiusPx]`. Radial end-caps (`1.6 px`, `#B42B30`, `r = 174..198`) sit at `-142°` and `-38°` in Active mode.

---

## 4. Orbital Cycle Semantics & Exact WFF v2 Expressions

### 4.1 Verified Geometric Constants
From `Rp = 48`, `Ro = 158`, `r_ds = 68.16`, `r_y4 = 124.03`, `a_y4 = +20°`:
- `delta_ds = acos(48 / 68.16) = 45.23°`
- `delta_y4 = acos(48 / 124.03) = 67.23°`
- `a_tan_clear = 20° + 67.23° = 87.23°` → **`a_ds_clear = 87.23° + 45.23° = 132.46°`**
- **`a_ds_start (:00) = 212.00°`** (`tanOuter_trig = 94.45°`, `tanOuter_wff = 184.45°`)
- **`a_ds_emerge (:05) = 192.00°`** (`tanOuter_trig = 74.45°`, `tanOuter_wff = 164.45°`)
- **`a_ds_sliver (:58) = 138.96°`** (`tanOuter_trig = 21.42°`, `tanOuter_wff = 111.42°`)
- **`a_ds_clear (:59) = 132.46°`** (`tanOuter_trig = 14.92°`, `tanOuter_wff = 104.92°`)

### 4.2 Three-Phase 60-Minute Progression (1-Minute Orbital Steps)
Because the rotating orbital assembly is rendered in its **reference orientation at `:05` (`a_ds = 192.00°`, `Δθ = 0°`)**, the rigid-body rotation delta `Δθ(m)` (in degrees; negative = counter-clockwise in WFF `angle`) is piecewise-linear in `[MINUTE]`:

| Phase | `[MINUTE]` | Death Star `a_ds` | Group `angle` (`Δθ`) | Firing Wedge Alpha | Safe Sector Alpha | Clearance Lock Alpha |
|---|---|---|---|---|---|---|
| **Occluded Approach** | `0..4` | `212° → 196°` (`-4.00°/min`) | `20 - [MINUTE] * 4` | `0` | `255` | `0` |
| **Circumnavigation** | `5..58` | `192° → 138.96°` (`-1.0007°/min`) | `-([MINUTE] - 5) * 1.0007` | `255` | `255` | `0` |
| **Clearance Lock** | `59` | `132.46°` (locked) | `-59.54` | `0` | `0` | Active: `[SECOND] % 2 == 0 ? 255 : 140` / AOD: `255` |

**Combined WFF v2 `angle` expression** (escape `<` as `&lt;` in XML attributes):
```xml
<Transform target="angle"
  value="[MINUTE] &lt; 5 ? (20 - [MINUTE] * 4) : ([MINUTE] == 59 ? -59.54 : -([MINUTE] - 5) * 1.0007)" />
```

**Combined WFF v2 AOD Safe Sector `<Arc>` sweep** (`startAngle="88"`, i.e., `aSafeTop = -2° + 90°`):
- At `Δθ = 0°` (`:05`), `tanOuter_wff = 164.45°`, so `endAngle = 164.45 + Δθ`:
```xml
<!-- Inside AOD-only Safe Sector <PartDraw> (visible when [MINUTE] <= 58) -->
<Arc x="46" y="46" width="316" height="316" startAngle="88" endAngle="164.45">
    <Transform target="endAngle"
      value="164.45 + ([MINUTE] &lt; 5 ? (20 - [MINUTE] * 4) : -([MINUTE] - 5) * 1.0007)" />
    <Stroke color="#A630BA4A" thickness="1.4" />
</Arc>
```

### 4.3 Time-of-Day & Countdown Readout Expressions
- **Primary Clock (`HH:MM`, respects system `[IS_24_HOUR_MODE]`):**
  - **24-hour mode (`[IS_24_HOUR_MODE] == 1`):** Leading zero (`02:15`, `14:15`) via `[HOUR_0_23_Z]:[MINUTE_Z]`.
  - **12-hour mode (`[IS_24_HOUR_MODE] == 0`):** No leading zero and no `AM`/`PM` (`2:15`, `12:05`) via `[HOUR_1_12]:[MINUTE_Z]`.
  - Implement via two `<Condition>` branches on `[IS_24_HOUR_MODE]` (cleanest, zero string-padding edge cases).
- **Countdown Readout (`00:59:59` at `:00:00` → `00:00:00` at `:59:59`):**
  - Active (`1 Hz` update):
    ```xml
    <Template>00:%02d:%02d
        <Parameter expression="59 - [MINUTE]" />
        <Parameter expression="59 - [SECOND]" />
    </Template>
    ```
  - Ambient / AOD (`1/min` update — `:SS` hidden via `<Variant mode="AMBIENT" target="alpha" value="0" />` on the Active part and `value="255"` on the AOD part):
    ```xml
    <Template>00:%02d
        <Parameter expression="59 - [MINUTE]" />
    </Template>
    ```

---

## 5. Complications & Telemetry Slots Specification (3 Slots)

All three `<ComplicationSlot>` instances use `isCustomizable="true"` and Android's `SYNC_TO_DEVICE` font (`weight="BOLD"`), ensuring full Unicode/symbol support for arbitrary Wear OS data providers (**At a Glance**, Calendar, Weather, Fitbit, etc.).

| `slotId` | Name | WFF Geometry & Bounds | `supportedTypes` | Default Provider | Active Styling | Empty (`EMPTY`) | AOD Behavior |
|---|---|---|---|---|---|---|---|
| `1` | **Top Bezel Arc** | `<BoundingArc>` centered `(204, 204)`, `r = 181`, `startAngle="-52"`, `endAngle="52"` (`104°` top notch, `thickness="28"`) | `LONG_TEXT SHORT_TEXT MONOCHROMATIC_IMAGE EMPTY` | `DATE` (`SHORT_TEXT`) — swappable to **At a Glance** (`LONG_TEXT`) | `TextCircular` curved text (`16.5` for `LONG_TEXT` with `ellipsis="TRUE"`, `18` for `SHORT_TEXT`), `#EDE0C8`, `#F0802A` monochrome icon, subtle `1.1 px` inner arc (`r = 169`) | Hide inner arc & icon completely (pure `#000000`) | Dimmed `#867F74` curved text only; hide icon & inner arc (`<Variant mode="AMBIENT" target="alpha" value="0" />`) |
| `2` | **Upper-Left Flank** | `<BoundingBox x="48" y="126" width="72" height="50" />` (center `(84, 151)`) | `SHORT_TEXT RANGED_VALUE GOAL_PROGRESS MONOCHROMATIC_IMAGE EMPTY` | `WATCH_BATTERY` (`RANGED_VALUE`) | `19` bold `#EFE2CC` value, `16×16` `#D89B5E` tinted icon above, `54×4` horizontal `#F0802A` progress bar for `RANGED_VALUE`/`GOAL_PROGRESS`, `1.3 px` left hairline bracket (`[`) | Hide bracket, icon, and bar completely | Dimmed `#847D72` `19` text only centered vertically; hide bracket, icon & bar |
| `3` | **Upper-Right Flank** | `<BoundingBox x="288" y="126" width="72" height="50" />` (center `(324, 151)`) | `SHORT_TEXT RANGED_VALUE GOAL_PROGRESS MONOCHROMATIC_IMAGE EMPTY` | `STEP_COUNT` (`GOAL_PROGRESS` / `SHORT_TEXT`) | `19` bold `#EFE2CC` value, `16×16` `#D89B5E` tinted icon above, `54×4` horizontal `#30BA4A` progress bar for `RANGED_VALUE`/`GOAL_PROGRESS`, `1.3 px` right hairline bracket (`]`) | Hide bracket, icon, and bar completely | Dimmed `#847D72` `19` text only centered vertically; hide bracket, icon & bar |

### 5.1 At a Glance (`LONG_TEXT`) Formatting in Slot 1
Inside `<Complication type="LONG_TEXT">` on Slot 1:
- Render `[COMPLICATION.MONOCHROMATIC_IMAGE]` tinted `#F0802A` (hidden in AOD).
- Render curved `<TextCircular ellipsis="TRUE">` combining `[COMPLICATION.TITLE]` and `[COMPLICATION.TEXT]` when title is non-empty (`"%s · %s"`), falling back cleanly to `"[COMPLICATION.TEXT]"` when title is empty.
- Ranged progress bar width on Slots 2 & 3:
  ```xml
  <Transform target="width"
    value="54 * clamp(([COMPLICATION.RANGED_VALUE_VALUE] - [COMPLICATION.RANGED_VALUE_MIN]) / ([COMPLICATION.RANGED_VALUE_MAX] - [COMPLICATION.RANGED_VALUE_MIN]), 0, 1)" />
  ```
  (and `54 * clamp([COMPLICATION.GOAL_PROGRESS_VALUE] / [COMPLICATION.GOAL_PROGRESS_TARGET_VALUE], 0, 1)` for `GOAL_PROGRESS`).

---

## 6. WFF v2 Scene Graph, Asset Pipeline & Gradle Project Structure

### 6.1 Resource-Only Gradle Project Layout
```text
SWTime/
├── tools/
│   └── generate_assets.py             # Reproducible 1:1 408px PNG & BitmapFont generator (Pillow/Cairo)
├── app/
│   ├── build.gradle.kts               # compileSdk 34, minSdk 34, targetSdk 34, zero Kotlin/Java deps
│   └── src/main/
│       ├── AndroidManifest.xml        # android:hasCode="false", WFF version="2", NO <service>
│       └── res/
│           ├── drawable/              # Generated pixel-exact PNGs + preview.png + BitmapFont glyphs
│           ├── raw/
│           │   └── watchface.xml      # Root <WatchFace width="408" height="408">
│           ├── values/
│           │   └── strings.xml        # App name & complication slot labels
│           └── xml/
│               └── watch_face_info.xml
└── GLOSSARY.md
```

### 6.2 XML Scene-Graph Painter's Order (Back → Front)
WFF renders in strict XML document order. `<Scene backgroundColor="#FF000000">` stacks layers as follows:

1. **Layer 1 — Static Outer Dial Chrome (`dial_chrome_active.png` / `dial_chrome_aod.png`):** Crimson crenellated outer ring (`-142°..-38°` notch), outer `r = 158` range arc, subtle inner drafting arc & midline hints.
2. **Layer 2 — Emerald Safe Sector (`[MINUTE] <= 58`):**
   - *Active `<Group>` (hidden in `AMBIENT` via `<Variant mode="AMBIENT" target="alpha" value="0" />`):*
     * Sibling 2a (`renderMode="MASK"`): Rotating `<Group x="46" y="46" width="316" height="316" pivotX="0.5" pivotY="0.5">` driven by `Δθ(m)` containing a solid `#FFFFFF` half-plane mask (`safe_sector_mask.png`) whose straight edge aligns exactly to the reference `:05` **Tangent Sightline** (`r = 48` offset from center) and covers the counter-clockwise side!
     * Sibling 2b (`renderMode="SOURCE"`): Static `safe_sector_active.png` (`316×316`, pre-rendered full maximum emerald wedge from `a_ds_start` to `aSafeTop = -2°`, `r = 48..158`).
   - *AOD `<Group>` (visible only in `AMBIENT` when `[MINUTE] <= 58`):* Zero-bitmap `<PartDraw>` containing the dynamic outer green `<Arc>` (`startAngle="88"`, dynamic `endAngle`) + static `<Line>` along `aSafeTop = -2°`.
3. **Layer 3 — Red Firing Wedge (`5 <= [MINUTE] <= 58`):**
   - Rotating `<Group x="46" y="46" width="316" height="316" pivotX="0.5" pivotY="0.5">` driven by `Δθ(m)`:
     * Active: `firing_wedge_active.png` (`316×316`, `44°` translucent red wedge + rim + bright **Tangent Sightline** in `:05` reference orientation).
     * AOD: `firing_wedge_aod.png` (`316×316`, thin `1.4 px` hollow outline + dimmed **Tangent Sightline**).
4. **Layer 4 — Occluded Approach Tangent Sightline (`[MINUTE] <= 4`):**
   - Rotating `<Group>` driven by `Δθ(m)` drawing only the crisp **Tangent Sightline** (`tangent_line_active.png` / `tangent_line_aod.png`, or `<PartDraw><Line>` rotated rigidly) so the emerald **Safe Sector** has its clean grazing tangent edge even before the red **Firing Wedge** emerges at `:05`.
5. **Layer 5 — Clearance Lock Firing Beam & Reticle (`[MINUTE] == 59`):**
   - Active: `clearance_beam_active.png` (`408×408` or cropped `220×80` bounding box from Death Star `(158, 254)` to Yavin 4 `(321, 246)`) with `<Transform target="alpha" value="[SECOND] % 2 == 0 ? 255 : 140" />`.
   - AOD: Static `clearance_beam_aod.png` (cropped `220×80`, `1.8 px` outline, no halo).
6. **Layer 6 — Celestial Bodies (Foreground Over Wedges):**
   - Static Yavin Prime + Yavin 4 (`planets_active.png` / `planets_aod.png`, `408×408` or separate small cropped sprites: `yavin_prime` `104×104` at `(152, 152)` + `yavin_4` `44×44` at `(299, 224)` — **separate cropped sprites save ~0.6 MB RAM**!).
   - Rotating Death Star `<Group x="46" y="46" width="316" height="316" pivotX="0.5" pivotY="0.5">` driven by `Δθ(m)`, placing cropped `death_star_active.png` / `death_star_aod.png` (`24×24`) at its `:05` reference position `(91, 144)` inside the `316×316` group (chevron automatically stays tangent at every minute!).
7. **Layer 7 — Upper-Hemisphere Typography (`<BitmapFont>`):**
   - **Primary Clock** (`42 px`, `<BitmapFont name="overbridge_42_active">` / `overbridge_42_aod`, centered `(204, 91)`).
   - **Countdown Readout** (`17 px`, `<BitmapFont name="overbridge_17_active">` / `overbridge_17_aod`, centered `(204, 130)`).
8. **Layer 8 — 3 `<ComplicationSlot>` Elements (Top Bezel Arc, Upper-Left Flank, Upper-Right Flank):**
   - Declared at the top of `<Scene>`'s hit-testable layer stack so taps launch provider apps cleanly.

### 6.3 Asset Manifest & Decoded Memory Budget
Decoded ARGB_8888 footprint = `width × height × 4 bytes`:

| Asset(s) | Dimensions | Active RAM | AOD RAM | Notes |
|---|---|---|---|---|
| `dial_chrome_active` / `_aod` | `408 × 408` | `0.67 MB` | `0.67 MB` | Crenellated border + hairline rings |
| `safe_sector_active` + `safe_sector_mask` | `316 × 316` (×2) | `0.80 MB` | `0.00 MB` | AOD uses zero-bitmap `<PartDraw>` `<Arc>` + `<Line>` |
| `firing_wedge_active` / `_aod` | `316 × 316` | `0.40 MB` | `0.40 MB` | `:05` reference orientation, rotated by `Δθ(m)` |
| `clearance_beam_active` / `_aod` | `220 × 80` (cropped) | `0.07 MB` | `0.07 MB` | Cropped to `(140, 210)`–`(360, 290)` |
| `yavin_prime` (`104×104`), `yavin_4` (`44×44`), `death_star` (`24×24`) | Cropped sprites (Active + AOD) | `0.05 MB` | `0.05 MB` | Crisp 1:1 pixel art |
| `<BitmapFont>` glyphs (`0`–`9`, `:` × 42px & 17px, Active + AOD) | 11 tiny glyphs per font | `0.04 MB` | `0.04 MB` | Generated from exact Variant A vector stroke paths |
| **Total Estimated Decoded Bitmap RAM** | — | **`~2.03 MB`** | **`~1.23 MB`** | **Well under 100 MB Active / 10 MB AOD hard caps!** |

> **Asset Generator Requirement:** `tools/generate_assets.py` MUST read the single source of truth for Variant A constants (`Rp = 48`, `Ro = 158`, `r_ds = 68.16`, `r_y4 = 124.03`, `a_y4 = 20°`, `CRENELLATION_BLOCKS`, and the 1977 slanted slashed-zero glyph segments) and render with 4× supersampling downsampled to crisp 1:1 `408×408` PNGs so Active and AOD layers align to the sub-pixel.

---

## 7. Verification, Testing & Pixel Watch 3 Sideloading Runbook

### Stage 1 — Official WFF CLI Validation (`github.com/google/watchface`)
Run before every emulator/device install:
```bash
# 1. XSD Schema Validation for WFF v2
java -jar wff-validator.jar 2 app/src/main/res/raw/watchface.xml

# 2. Build debug APK
./gradlew assembleDebug

# 3. Enforce Wear OS memory budgets (10 MB ambient / 100 MB active)
java -jar memory-footprint.jar \
  --watch-face app/build/outputs/apk/debug/app-debug.apk \
  --ambient-limit-mb 10 \
  --active-limit-mb 100
```
**Pass criteria:** Zero XML schema errors; ambient footprint ≤ 10 MB (target < 2 MB); active footprint ≤ 100 MB (target < 5 MB).

### Stage 2 — Wear OS 5/6 Emulator & AOD OPR Verification
Deploy to a Wear OS 5 (API 34) or Wear OS 6 (API 36) round emulator and verify the full visual matrix:
- [ ] **`:02` (Occluded Approach):** Full emerald **Safe Sector**, no red **Firing Wedge**, crisp **Tangent Sightline**, Death Star emerging upper-left.
- [ ] **`:20` & `:42` (Circumnavigation):** Smooth counter-clockwise sweep; red **Firing Wedge** and green **Safe Sector** meet cleanly with zero gap/overlap along **Tangent Sightline**; Death Star chevron stays aligned to tangent.
- [ ] **`:58` (Razor Sliver):** Green sliver hugs Yavin 4's lower rim cleanly.
- [ ] **`:59` (Clearance Lock):** Both broad wedges disappear; firing beam locks onto Yavin 4 with 1 Hz Active pulse; countdown ticks `00:00:59` → `00:00:00` and cleanly resets to **Occluded Approach** at `:00:00`.
- [ ] **12h vs. 24h:** `2:15` (no leading zero, no AM/PM) in 12h mode; `02:15` / `14:15` in 24h mode.
- [ ] **Telemetry Slots:** Test default **Date / Battery / Steps**, swap Slot 1 to **At a Glance (`LONG_TEXT`)** verifying curved truncation (`ellipsis="TRUE"`) and legibility, and set each slot to **`EMPTY`** verifying brackets/bars/icons vanish completely.
- [ ] **AOD Mode & OPR ≤ 15%:** Capture an AOD emulator screenshot (`adb exec-out screencap -p > aod.png`) and measure circular OPR via a quick Python/Pillow script; confirm **OPR ≤ 15%** (target ~4–8%), `00:MM` countdown (no `:SS`), static `:59` beam outline, and dimmed text-only Telemetry Slots.

### Stage 3 — Physical Pixel Watch 3 (41mm) ADB Sideloading
1. On Pixel Watch 3: **Settings → System → About → Versions** → tap **Build number** 7× → **Settings → Developer options** → enable **ADB debugging** (and **Wireless debugging** if installing over Wi-Fi; or connect directly via the included 4-pin pogo USB-C Fast Charging Cable).
2. Connect, install, and activate:
   ```bash
   # Wireless Debugging (skip if using pogo USB-C cable):
   adb pair <watch-ip>:<pairing-port>
   adb connect <watch-ip>:<connect-port>

   # Install & programmatically activate watch face:
   adb install -r app/build/outputs/apk/debug/app-debug.apk
   adb shell am broadcast \
     -a com.google.wearable.app.DEBUG_SURFACE \
     --es operation set-watchface \
     --es watchFaceId com.swtime.deathstar

   # Check for any WFF expression/resource runtime warnings:
   adb logcat -d | grep -iE "watchface|wff|runtime"
   ```
3. On the watch, long-press the face → **Customize** → verify all 3 **Telemetry Slots** open the native Wear OS complication picker and assign Google **At a Glance** to the Top Bezel Arc.

---

## 8. Primary Sources & Decision Trail
- **Wayfinder Map:** [map.md](./map.md)
- **Domain Glossary:** [GLOSSARY.md](../../GLOSSARY.md)
- **Wear OS / Pixel Watch 3 Platform Research:** [01-pixel-watch-3-wear-os-constraints.md](./research/01-pixel-watch-3-wear-os-constraints.md)
- **1977 *A New Hope* Visual Reference Breakdown:** [02-yavin-4-visual-reference-breakdown.md](./research/02-yavin-4-visual-reference-breakdown.md)
- **Validated Interactive Prototype (Variant A):** [watch-face-prototype.html](./prototype/watch-face-prototype.html)
- **Resolved Decision Tickets:** [01](./issues/01-pixel-watch-3-wear-os-constraints.md) · [02](./issues/02-yavin-4-visual-reference-breakdown.md) · [03](./issues/03-timekeeping-orbital-mapping.md) · [04](./issues/04-complications-rebel-telemetry.md) · [05](./issues/05-interactive-visual-prototype.md) · [06](./issues/06-technical-architecture-sideloading.md) · [07](./issues/07-assemble-build-ready-spec.md)
