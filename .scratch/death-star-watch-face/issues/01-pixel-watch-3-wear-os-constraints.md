# Pixel Watch 3 & Wear OS Watch Face Platform Constraints

Type: research
Status: resolved

## Question

On a **Pixel Watch 3 (41mm, 408×408px, Wear OS 5+)**, what watch face architectures can be sideloaded for personal use (Google Watch Face Format XML vs. legacy Jetpack Watch Face Service), what Watch Face Format version and capabilities are supported (trigonometric/orbital math expressions, vector/SVG paths, dynamic layering/occlusion, Wear OS complications, seconds-level animation, Always-On Display pixel-ratio/refresh constraints, haptics), and what is the cleanest local build and ADB sideloading toolchain?

## Answer

Full cited research report: [01-pixel-watch-3-wear-os-constraints.md](../research/01-pixel-watch-3-wear-os-constraints.md).

- **Architecture lock-in (WFF only):** Pixel Watch 3 (41mm: 408×408 px, 320 ppi, 1–60 Hz LTPO AMOLED) launched on Wear OS 5.0 (updated to 5.1 / 6) and exclusively supports Google's declarative **Watch Face Format (WFF)** (`android:hasCode="false"`). Legacy Jetpack `WatchFaceService` APKs are not supported by the system picker/runtime even when sideloaded via ADB.
- **WFF version baseline:** Declare `com.google.wear.watchface.format.version` = `"2"` for universal Pixel Watch 3 compatibility (Wear OS 5), or `"3"`/`"4"` if confirmed on Wear OS 5.1/6 and using `blendMode` (v3) or `<Reference>` / ambient transitions (v4).
- **Orbital math & animation:** Full trig/math expressions (`sin`, `cos`, `rad`, `deg`, `sqrt`, `pow`, `clamp`, `? :`) work inside `<Transform>` with `[SECOND]`, `[SECOND_MILLISECOND]`, `[MINUTE_SECOND]`, `[HOUR_0_23_MINUTE]`, plus optional `<Animation>`.
- **Front/back orbital occlusion:** WFF uses strict XML painter's order (no dynamic `zIndex`). Occlusion behind/in front of Yavin Prime is cleanly achieved via mirrored `back_orbit` and `front_orbit` `<Group>` layers toggled by `alpha` (`0`–`255`) or `<Condition>`.
- **Vector vs. raster art & glow:** `<PartDraw>` supports 5 primitives (`Line`, `Ellipse`, `Arc`, `Rectangle`, `RoundRectangle`) with gradients/strokes—no raw SVG `<path>`. Use `<PartDraw>` for rings/sightlines/reticles and pre-rendered PNG/WebP `<PartImage>` sprites for detailed art; use `<OutGlow>`/`<Shadow>` on text and layered strokes/radial gradients/glow PNGs (or `blendMode` on WFF v3+) for shape glow.
- **Complications & fonts:** Up to 8 `<ComplicationSlot>` instances (`SHORT_TEXT`, `LONG_TEXT`, `RANGED_VALUE`, `MONOCHROMATIC_IMAGE`, `SMALL_IMAGE`, `PHOTO_IMAGE`, `GOAL_PROGRESS`, `WEIGHTED_ELEMENTS`, `EMPTY`) with box, oval, and bezel-hugging `<BoundingArc>` bounds; custom `.ttf`/`.otf` fonts in `res/font/` or `<BitmapFont>`.
- **AOD hard limits:** ≤ 15% on-pixel ratio (≥ 85% pure `#000000` black), ≤ 10 MB ambient memory (vs. 100 MB interactive), and 1 update/minute (hide seconds/high-frequency elements in `AMBIENT`).
- **No haptics:** WFF has zero executable code and no vibration/haptic API.
- **Local build & sideload toolchain:** Minimal resource-only Gradle WFF project validated with `wff-validator.jar` + `memory-footprint.jar` (`google/watchface`), tested on Wear OS Emulator, and sideloaded via Wireless Debugging ADB or direct USB-ADB over the Pixel Watch 3 pogo USB-C charging cable.
