# Interactive Visual Layout & Motion Prototype

Type: prototype
Status: resolved
Blocked by: 01, 02, 03, 04

## Question

On a circular 408×408px Pixel Watch 3 (41mm) viewport, how should the OLED-black Rebel tactical dial (crimson crenellated border with recessed top telemetry notch, centered Yavin Prime + 4 T-notches, orbiting orange chevron Death Star, blue Yavin 4, live red **Firing Wedge**, emerald **Safe Sector**, **Tangent Sightline**, and **Clearance Lock** beam), the upper-hemisphere **Primary Clock** (`HH:MM`) and Overbridge red-orange **Countdown Readout** (`00:MM:SS`), and the 3 **Telemetry Slots** (wide curved Top Bezel Arc supporting At a Glance `LONG_TEXT` + 2 Upper Flank bays) be arranged, sized, colored, and animated across both Active and Always-On Display (AOD) states for maximum glanceable readability and 1977 *A New Hope* authenticity?

## Answer

Validated interactive prototype asset: [watch-face-prototype.html](../prototype/watch-face-prototype.html) (evaluated 3 structurally distinct variants `A`, `B`, `C` at 1:1 408×408px Pixel Watch 3 scale).

- **Winning Variant: Variant A (`Classic Rebel Table`) with Wear OS standard-size complications.**
- **Validated 408×408px Spatial Geometry (`cx = 204, cy = 204`, `R = 204`):**
  - **Crimson Crenellated Outer Ring:** `r = 182–198px`, asymmetric stepped blocks (`#841b20`) with a recessed top notch from `-142°` to `-38°` (`~10:15 → ~1:45`, framed by `#b42b30` radial end-caps).
  - **Outer Orbital Range Arc:** `r = 158px` hairline ring (`rgba(92, 108, 128, 0.38)`), subtle inner arc and midline drafting hints.
  - **Yavin Prime:** Dead-center `(204, 204)`, `r = 48px`, deep crimson `#681713` with `#9c251f` rim and 4 crisp inward black T-notches at 12/3/6/9 o'clock.
  - **Death Star:** `r_orbit = 68px` (`1.42 × r_yavin`), `~18px` dia. amber-orange `#f0802a` disc with black directional chevron pointing along the **Tangent Sightline**; sweeps counter-clockwise from `212°` (`:00`) → `192°` (`:05`, Firing Wedge emerges) → `aDsClear + 6.5°` (`:58`, razor green sliver) → `aDsClear ≈ 132.7°` (`:59`, **Clearance Lock**).
  - **Yavin 4:** Stationary at `+20°` (~3:40 o'clock), `r = 124px`, `~28px` dia. cobalt-blue ring (`#2f8ae6`) with dark core and outer `#8ac4ff` C-bracket.
  - **Live Wedges & Clearance Lock:** Translucent emerald **Safe Sector** (`rgba(48,186,74,0.44)`) + red **Firing Wedge** (`rgba(226,46,36,0.56)`, ~44° spread from Death Star) meeting at the bright **Tangent Sightline**; at `:59`, both wedges collapse into a pulsing red-orange firing beam + target-lock reticle on Yavin 4.
  - **Upper-Hemisphere Numerals (1977 Overbridge forward-slanted ~14°, slashed-zero `Ø`):**
    - **Primary Clock (`HH:MM`):** Centered `(204, 91)`, `42px` cap height, warm white `#f5ebd8` (no seconds, no `AM`/`PM`).
    - **Countdown Readout (`00:MM:SS`):** Centered `(204, 130)`, `17px` cap height, Overbridge red-orange `#ff3f20` (collapses to `00:MM` in AOD).
  - **Standard-Size Telemetry Slots (Wear OS readability validated):**
    - **Top Bezel Arc (`~10:15 → ~1:45`):** Curved text at `r = 181px`, **`16.5px`** bold for `LONG_TEXT` (**At a Glance**: `[Icon] [Title] · [Text]`) / **`18px`** bold for `SHORT_TEXT` (`Date`), `#ede0c8`, with `#f0802a` monochrome contextual icon and subtle inner hairline arc.
    - **Upper-Left & Upper-Right Flank Bays:** Centered at `(84, 151)` and `(324, 151)`, **`72×50px`** hairline-bracketed tap zones, **`19px`** bold primary values (`#efe2cc`), `~16px` monochrome tinted icons above, and `54×4px` horizontal tactical progress bars underneath (`#f0802a` / `#30ba4a`). Clean clearance from Countdown Readout, Yavin Prime, and `:00` Death Star position.
- **Validated AOD Collapse (well under ≤ 15% OPR):** Hollow crimson outline for Yavin Prime + crenellated border, thin red/green outline-only wedges (or `:59` firing-beam outline), dimmed hollow Death Star & Yavin 4 rings, dimmed `#9a9488` Primary Clock, `00:MM` Countdown Readout, and dimmed text-only Telemetry Slots (brackets, bars, and icons hidden).
