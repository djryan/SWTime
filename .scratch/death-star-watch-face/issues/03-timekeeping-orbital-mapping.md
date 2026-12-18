# Timekeeping & Orbital Mapping Semantics

Type: grilling
Status: resolved
Blocked by: 01, 02

## Question

How does real time map onto the tactical display (and how do we synthesize Display 1's circular Rebel table with Display 2's Overbridge countdown numerals)? Specifically:
- What time cycle drives the Death Star's counter-clockwise orbit around Yavin Prime and the live red/green tangent-occlusion wedges (e.g., hourly clearance cycle, minute cycle, or 12h/24h cycle)?
- What cycle does the slanted slashed-zero countdown readout track, and how does the primary time-of-day clock stay <1-second glanceable without clashing with it?
- Should we use an OLED-black inversion of the Rebel tactical table (keeping all colors/shapes on `#000000`) or stay closer to the off-white backlit table in Active mode?
- What visual cue plays when the green safe sector pinches to zero / the Death Star clears the planet into firing range (note: WFF has no haptic API, so cues are purely visual)?

## Answer

- **Visual Polarity & Two-Display Synthesis:** Invert Display 1 (the circular Rebel War Room tactical table from `MgngnzNEXzM`) onto **true OLED black (`#000000`)**—preserving its crimson crenellated outer ring, center deep-crimson Yavin Prime with 4 T-notches, orbiting amber-orange chevron Death Star, stationary cobalt-blue Yavin 4, and live red **Firing Wedge** / emerald **Safe Sector**—and synthesize it with Display 2 (Death Star Overbridge) **1977 forward-slanted slashed-zero (`Ø`) Arabic numerals** in the open upper hemisphere.
- **60-Minute Orbital Cycle & Three-Phase Timeline:** One **Orbital Cycle** spans each clock hour (`:00` → `:59`), stepping counter-clockwise across three phases:
  1. **`:00:00` – `:04:59` (Occluded Approach — 5 min):** Death Star emerges around Yavin Prime's upper-left limb; full emerald **Safe Sector**, no **Firing Wedge** yet.
  2. **`:05:00` – `:58:59` (Circumnavigation — 54 min):** **Firing Wedge** emerges and sweeps counter-clockwise along the **Tangent Sightline** while the **Safe Sector** narrows steadily to a razor sliver at `:58:59`.
  3. **`:59:00` – `:59:59` (Clearance Lock — final 60 sec):** **Safe Sector** pinches to zero, both broad wedges collapse, and a focused red-orange firing beam locks onto Yavin 4 while the countdown finishes its final minute (`00:00:59` → `00:00:00`), cleanly resetting to **Occluded Approach** at `:00:00`.
- **Primary Clock vs. Countdown Readout (Upper Hemisphere):**
  - **Primary Clock (`HH:MM`):** Large, high-contrast **warm white / pale amber** with no seconds, following the watch's system 12h/24h setting (`[IS_24_HOUR_MODE]`): no leading zero and no `AM`/`PM` in 12h mode (`2:15`); leading zero in 24h mode (`02:15` / `14:15`).
  - **Countdown Readout (`00:MM:SS`):** Smaller **Overbridge red-orange (`#FF3B1F`)** slanted slashed-zero numerals directly below the Primary Clock, ticking monotonically from `00:59:59` (at `:00:00`) down to `00:00:00` (at `:59:59`). In **AOD**, collapses to **`00:MM`** (dropping `:SS` for 1/min ambient compliance).
- **Motion Cadence & Battery Discipline:**
  - **Active mode:** Orbital geometry (`Death Star`, **Firing Wedge**, **Safe Sector**, **Tangent Sightline**) advances in **1-minute steps** (`:00–:58`, ~2–3px/min at 408px); **Countdown Readout** ticks at **1 Hz** (`[SECOND]`); **Clearance Lock** (`:59:00–:59:59`) adds a subtle **1 Hz pulsing intensity/glow** on the focused firing beam.
  - **AOD mode:** Static 1/min updates (`:59` still shows **Clearance Lock** beam outline; `:SS` and 1 Hz pulse hidden).
- **Domain vocabulary recorded:** Initialized `GLOSSARY.md` with **Orbital Cycle**, **Occluded Approach**, **Circumnavigation**, **Firing Wedge**, **Safe Sector**, **Tangent Sightline**, **Clearance Lock**, **Primary Clock**, and **Countdown Readout**.
