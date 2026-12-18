# 03: Core WFF v2 Orbital Display, Clocks & AOD Scene Graph

**What to build:** Implement Layers 1–7 in `app/src/main/res/raw/watchface.xml` wiring the 60-minute hourly **Orbital Cycle** (`:00–:04` **Occluded Approach**, `:05–:58` **Circumnavigation**, `:59` **Clearance Lock** with 1 Hz Active pulse), rigid-body rotating **Death Star + Firing Wedge + Tangent Sightline**, rotating `renderMode="MASK"` emerald **Safe Sector** (with zero-bitmap `<PartDraw><Arc>` + `<Line>` in AOD), and upper-hemisphere `<BitmapFont>` **Primary Clock** (`HH:MM`, system `[IS_24_HOUR_MODE]` 12h/24h, no AM/PM) and **Countdown Readout** (`00:MM:SS` Active / `00:MM` AOD), verified by automated XML, resource-integrity, and expression-evaluation tests.

**Spec:** `.scratch/death-star-watch-face/spec.md` (Sections 2, 3, 4, 6.2) and `GLOSSARY.md`

**Blocked by:** 01, 02

**Status:** done

- [x] `watchface.xml` declares all 4 `<BitmapFonts>` (`overbridge_42_active`, `overbridge_42_aod`, `overbridge_17_active`, `overbridge_17_aod`) mapping `0`–`9` and `:` to generated drawables
- [x] Implements exact Layers 1–7 in spec painter's order on a `408×408` `<Scene backgroundColor="#FF000000">` with `<Variant mode="AMBIENT">` switching for Active vs. AOD
- [x] Exact piecewise-linear 1-min rotation expression (`-4.00°/min` for `:00–:04`, `-1.0007°/min` for `:05–:58`, `-59.54°` at `:59`) drives Death Star, Firing Wedge, Tangent Sightline, and Safe Sector `renderMode="MASK"` in lockstep; AOD Safe Sector `<Arc>` runs `startAngle="88"` to `164.45 + Δθ`
- [x] Primary Clock handles 12h (`[HOUR_1_12]:[MINUTE_Z]`) vs. 24h (`[HOUR_0_23_Z]:[MINUTE_Z]`) via `[IS_24_HOUR_MODE]` with no AM/PM; Countdown Readout ticks `00:59:59` → `00:00:00` in Active and collapses to `00:MM` in AOD
- [x] Automated Python test suite (`tests/test_watchface_xml.py`) validates XML structure, WFF v2 attribute/tag constraints, every `resource="..."` exists in `res/drawable/` (bare name, no `@drawable/` or `.png`), and evaluates every WFF expression across `:00`, `:02`, `:04`, `:05`, `:20`, `:42`, `:58`, `:59` (Active & AOD, 12h & 24h)

## Comments

- Merged onto `feat/death-star-watch-face` in `12fb870d` (refined with `round()` integer countdown formatting, simplified dead-branch angle transforms, and shared `tests/wff_test_utils.py` in `fa9a3ed7`).
