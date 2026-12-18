# Complications & Rebel Telemetry Design

Type: grilling
Status: resolved
Blocked by: 01

## Question

Which Wear OS complication slots should this watch face support (how many slots, which complication data types such as short text, ranged value, monochromatic image, and where they sit on the 408×408px circular dial), and how should they be styled so they read like native 1977 Rebel tactical telemetry without crowding the orbital display or primary clock?

## Answer

- **3 Telemetry Slots (Unobstructed Upper-Hemisphere Architecture):**
  1. **Top Bezel Arc (`~10:30 → ~1:30`, curved `<BoundingArc>`):** Wide single-line curved telemetry window (~320px linear arc length) sized to support Google's **At a Glance** (`LONG_TEXT`) complication (`[Icon] [Title] · [Text]`), plus `SHORT_TEXT`, `MONOCHROMATIC_IMAGE`, and `EMPTY`. Default provider: **Date** (freely swappable to **At a Glance**, Next Event, Weather, etc. on the watch).
  2. **Upper-Left Flank (`~9:30–10:15`):** Compact bay framing the left side of the **Primary Clock** / **Countdown Readout**. Supports `SHORT_TEXT`, `RANGED_VALUE`, `GOAL_PROGRESS`, `MONOCHROMATIC_IMAGE`, and `EMPTY`. Default provider: **Watch Battery**.
  3. **Upper-Right Flank (`~1:45–2:30`):** Compact bay framing the right side of the **Primary Clock** / **Countdown Readout**. Supports `SHORT_TEXT`, `RANGED_VALUE`, `GOAL_PROGRESS`, `MONOCHROMATIC_IMAGE`, and `EMPTY`. Default provider: **Step Count**.
  - Yavin Prime's solid crimson disc and the lower orbital display (**Firing Wedge**, **Safe Sector**, Death Star, Yavin 4) remain 100% unobstructed.
- **Crimson Crenellated Border Integration:** Open a clean **recessed telemetry notch** at the top of the dark-crimson stepped border so the curved Top Bezel Arc sits flush at the rim without shrinking the orbital geometry inward.
- **Diegetic 1977 Rebel Tactical Styling:** No Material circular pills or multi-color app badges. Render **Telemetry Slots** with crisp technical typography, subtle hairline drafting brackets, **monochrome HUD-tinted icons**, and thin tactical gauge arcs/bars for `RANGED_VALUE` / `GOAL_PROGRESS` data (with `ellipsis="TRUE"` on `LONG_TEXT`).
- **Empty-Slot Cleanliness:** When any **Telemetry Slot** is set to `EMPTY`, hide all brackets, gauges, and frames completely so the space returns cleanly to OLED black.
- **AOD Behavior:** Collapse **Telemetry Slots** to **dimmed text-only values** in AOD—hiding hairline brackets, progress gauges, and icons to preserve the ≤ 15% AOD on-pixel-ratio budget while keeping Date/At-a-Glance/Battery/Steps readable at a glance.
- **Domain vocabulary updated:** Added **Telemetry Slot** to `GLOSSARY.md`.
