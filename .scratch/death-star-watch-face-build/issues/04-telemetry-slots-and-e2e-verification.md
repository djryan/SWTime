# 04: Diegetic Telemetry Slots, Composited AOD OPR Verification & README

**What to build:** Implement Layer 8 in `app/src/main/res/raw/watchface.xml` adding all 3 configurable Wear OS `<ComplicationSlot>` **Telemetry Slots** (curved Top Bezel Arc `<BoundingArc>` recessed into the `-142°..-38°` crimson border notch supporting **At a Glance** `LONG_TEXT`, plus Upper-Left & Upper-Right `72×50` Flank Bays at `16.5–19px` standard reading sizes, diegetic brackets/tinted icons/tactical bars, complete `EMPTY` hiding, and dimmed text-only AOD collapse), add an end-to-end Python compositor test verifying actual AOD On-Pixel-Ratio (OPR) ≤ 15% across all orbital phases, and write a crisp `README.md` with build, validation, and Pixel Watch 3 ADB sideloading steps.

**Spec:** `.scratch/death-star-watch-face/spec.md` (Sections 5, 6.2, 7) and `GLOSSARY.md`

**Blocked by:** 03

**Status:** done

- [x] `slotId="1"` (**Top Bezel Arc**): `<BoundingArc>` centered `(204, 204)`, `r = 181`, `startAngle="-52"`, `endAngle="52"`, `supportedTypes="LONG_TEXT SHORT_TEXT MONOCHROMATIC_IMAGE EMPTY"`, default `DATE`, curved `TextCircular` (`17` integer WFF v2 `LONG_TEXT` with `ellipsis="TRUE"` / `18` `SHORT_TEXT`), `#F0802A` monochrome icon & inner arc hidden in `EMPTY` and `AMBIENT`
- [x] `slotId="2"` (**Upper-Left Flank**, `(48, 126, 72×50)`, default `WATCH_BATTERY`) and `slotId="3"` (**Upper-Right Flank**, `(288, 126, 72×50)`, default `STEP_COUNT` / `GOAL_PROGRESS`): `supportedTypes="SHORT_TEXT RANGED_VALUE GOAL_PROGRESS MONOCHROMATIC_IMAGE EMPTY"`, `19` bold `SYNC_TO_DEVICE` values, `16×16` tinted icon, `54×4` ranged/goal bar, outer hairline bracket, all hidden when `EMPTY`, collapsed to dimmed text-only in `AMBIENT`
- [x] End-to-end Python compositor test (`tests/test_aod_opr.py`) composites the actual generated AOD PNG layers + AOD Safe Sector `<Arc>` + AOD numerals + AOD Telemetry Slot text across `:02`, `:20`, `:58`, `:59` and asserts measured circular OPR ≤ 15% (and zero WFF schema/resource regressions across `tests/`)
- [x] `README.md` documents the project architecture, asset regeneration (`python3 tools/generate_assets.py`), Python test suite (`python3 -m unittest discover -s tests`), CLI validation (`scripts/validate.sh`), and Pixel Watch 3 ADB sideloading (`scripts/sideload.sh`)

## Comments

- Merged onto `feat/death-star-watch-face` in `45258cdf` (refined in `fa9a3ed7` with Slot 1 `-42..42` zero-jump alignment, Slot 3 `GOAL_PROGRESS` default emerald bar, `26px` Flank text height, and XSD-safe `EMPTY` groups; measured worst-case AOD circular OPR: `2.43–2.59%`).
