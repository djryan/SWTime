# Yavin 4 Tactical Display Visual Reference Breakdown

Type: research
Status: resolved

## Question

What are the exact visual elements, layout proportions, color palette, vector line styles, planetary/orbital geometry (Yavin Prime, Yavin 4, Death Star path and occlusion), firing-range sightlines/reticles, typography/numeral conventions, and countdown progression shown in the *Star Wars: Episode IV – A New Hope* Yavin 4 tactical countdown sequence (`https://www.youtube.com/watch?v=MgngnzNEXzM`)?

## Answer

Full cited research report: [02-yavin-4-visual-reference-breakdown.md](../research/02-yavin-4-visual-reference-breakdown.md).

- **Critical film correction (`MgngnzNEXzM` is the circular white-backlit Rebel tactical table, not a black wireframe CRT):** The clip depicts **Display 1 — the Rebel Command Center circular backlit acrylic tactical table**, with a milky off-white background (`#DCE0E4`–`#ECEEF0`), flat color-blocked translucent wedges, hairline black drafting linework, and **zero numerals or text**.
- **Exact circular geometry (measured against disc radius `R`):**
  - **Yavin Prime (center, `r ≈ 0.28 R`):** Solid deep-crimson disc (`#5B1410`–`#6F1A14`) with 4 inward black T-notches at 90° intervals.
  - **Death Star (`r_orbit ≈ 0.36–0.38 R`):** Small amber-orange circle (`#E66E24`–`#F0802A`) with a black directional chevron, orbiting counter-clockwise around Yavin Prime's limb.
  - **Yavin 4 (`r ≈ 0.62–0.65 R`, lower-right ~2:30–4:00):** Stationary cobalt-blue ring emblem (`#287ED6`–`#3B93E8`) with black core and partial C-bracket inside the green safe sector.
  - **Live tangent-occlusion dual wedges (`r_outer ≈ 0.80 R`):** A red firing wedge (~40–45° cone from the Death Star) and an emerald-green safe/occluded sector meet along the live tangent line grazing Yavin Prime's lower limb. As the Death Star orbits counter-clockwise, red expands and green pinches to zero; at clearance, both broad wedges collapse into a focused red-orange firing beam onto Yavin 4.
  - **Outer perimeter (`r ≈ 0.85–0.98 R`):** Asymmetric dark-crimson stepped/crenellated data ring (`#7B181C`–`#941E22`) that naturally frames a circular watch bezel.
  - **Open upper hemisphere (~9:30 → ~2:30):** Wedge-free negative space ideal for primary Time-of-Day + Wear OS complications.
- **1977 countdown typography (Display 2 — Death Star Overbridge viewscreen):** The iconic on-screen countdown numerals come from the cross-cut black-CRT Overbridge screen: forward-slanted (~15–20°) blocky red-orange 7-segment Arabic numerals in `00:MM:SS` format with **diagonal slashed zeroes (`Ø`)** and no `"T-MINUS"` prefix (no Aurebesh, which did not exist in 1977).
- **408×408px OLED adaptation note:** Literal white-backlit polarity would burn battery and violate AOD OPR limits; an OLED-black (`#000000`) inversion of Display 1 paired with Display 2's 1977 slanted slashed-zero numerals preserves all 6 iconic beats while remaining Wear OS OLED-friendly.
