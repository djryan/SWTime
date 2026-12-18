# Death Star Countdown Watch Face

Labels: `wayfinder:map`

## Destination

A build-ready design and technical specification—backed by platform feasibility research and an interactive visual prototype—for a personal, sideloaded **Pixel Watch 3 (41mm, 408×408px)** Wear OS time-of-day watch face with Wear OS complications, faithfully styled after the 1977 *Star Wars: Episode IV – A New Hope* Yavin 4 / Death Star orbital countdown tactical display (https://www.youtube.com/watch?v=MgngnzNEXzM), covering both Active and Always-On Display (AOD) modes.

## Notes

- **Domain**: Personal sideloaded Wear OS watch face for **Pixel Watch 3 (41mm, 408×408px round OLED)**.
- **Aesthetic**: OLED-black (`#000000`) inversion of the 1977 *A New Hope* circular Rebel War Room tactical table (`MgngnzNEXzM` — crimson crenellated border, center Yavin Prime + 4 T-notches, orbiting amber-orange Death Star, blue Yavin 4, live red Firing Wedge / emerald Safe Sector) paired with Death Star Overbridge slanted slashed-zero (`Ø`) Arabic numerals.
- **Core purpose**: Time-of-day watch face first (immediately readable at a glance) with orbital scene + countdown driven by real time, plus configurable Wear OS complications styled into the tactical HUD.
- **Skills every session should consult**: `grilling` and `domain-modeling` (lazily create and maintain `GLOSSARY.md` at the repo root as canonical watch-face terms crystallize); `research` for research tickets; `prototype` for prototype tickets.
- **Tracker**: Local markdown tracker under `.scratch/death-star-watch-face/`. Research outputs live in `.scratch/death-star-watch-face/research/`.
- **Planning only**: This map produces decisions and a build-ready spec (plus throwaway interactive prototype), not the final production APK.

## Decisions so far

<!-- one line per closed ticket: [title](link): one-line gist of the answer -->

- [Pixel Watch 3 & Wear OS Watch Face Platform Constraints](./issues/01-pixel-watch-3-wear-os-constraints.md): Pixel Watch 3 exclusively runs declarative Watch Face Format (WFF) v2+ (no legacy `WatchFaceService`, no haptics), supporting full orbital trig math, dual-layer occlusion, `<PartDraw>` primitives + `<PartImage>` sprites, up to 8 complication slots, ≤15% AOD OPR, and local Gradle + ADB sideloading.
- [Yavin 4 Tactical Display Visual Reference Breakdown](./issues/02-yavin-4-visual-reference-breakdown.md): `MgngnzNEXzM` depicts the circular white-backlit Rebel War Room tactical table (crimson crenellated border, center Yavin Prime with 4 T-notches, orbiting orange chevron Death Star, blue Yavin 4, live red/green tangent-occlusion wedges, zero numerals), while the slanted red slashed-zero `00:MM:SS` countdown comes from the cross-cut black-CRT Overbridge screen—making an OLED-black inversion of the circular table plus Overbridge numerals the natural 408×408px synthesis.
- [Timekeeping & Orbital Mapping Semantics](./issues/03-timekeeping-orbital-mapping.md): 60-minute hourly Orbital Cycle (`:00–:04` Occluded Approach → `:05–:58` Circumnavigation → `:59` Clearance Lock firing beam with 1 Hz pulse) on an OLED-black inversion of the Rebel table; upper hemisphere pairs a large warm-white system-12h/24h Primary Clock (`HH:MM`, no AM/PM) with a smaller Overbridge red-orange `00:MM:SS` Countdown Readout (`00:59:59` → `00:00:00`, collapsing to `00:MM` in AOD), stepping orbital geometry 1/min for battery discipline.
- [Complications & Rebel Telemetry Design](./issues/04-complications-rebel-telemetry.md): 3 diegetic Telemetry Slots (wide curved Top Bezel Arc `~10:30–1:30` recessed into the crimson border and `LONG_TEXT`/At-a-Glance ready, plus Upper-Left and Upper-Right Flank bays; defaults Date, Battery, Steps), styled with hairline brackets, monochrome HUD-tinted icons, thin ranged gauges, hidden when `EMPTY`, and dimmed text-only in AOD.
- [Interactive Visual Layout & Motion Prototype](./issues/05-interactive-visual-prototype.md): Locked Variant A (`Classic Rebel Table`) at 408×408px with Wear OS standard reading sizes—centered Yavin Prime (`r = 48px`), `158px` orbital range arc, recessed crimson border notch (`-142°..-38°`), `42px` warm-white Primary Clock + `17px` Overbridge red-orange Countdown Readout, `16.5–18px` curved Top Bezel Arc (At a Glance ready), `19px` flank bays (`72×50px` tap zones), and low-OPR hollow-outline AOD collapse ([prototype](./prototype/watch-face-prototype.html)).
- [Technical Architecture & Sideloading Spec](./issues/06-technical-architecture-sideloading.md): WFF v2 on a 1:1 `408×408` canvas via a resource-only Gradle project + reproducible asset-generator script; rigid-body rotation for Death Star/Firing Wedge/Tangent Sightline + rotating `renderMode="MASK"` half-plane for Safe Sector (zero-bitmap `<PartDraw>` AOD arc) + custom `<BitmapFont>` Overbridge slashed-zero digits + `SYNC_TO_DEVICE` Telemetry Slots; single locked v1 OLED-black theme; 3-stage `google/watchface` CLI + Emulator/OPR + ADB sideload gate.
- [Assemble Build-Ready Design & Technical Spec](./issues/07-assemble-build-ready-spec.md): Consolidated all locked decisions, verified exact WFF v2 orbital/AOD math expressions, asset manifest (`~2.03 MB` Active / `~1.23 MB` AOD), complication bindings, and ADB sideloading runbook into the final build-ready spec at [spec.md](./spec.md).

## Not yet specified

<!-- see "Fog of war": in-scope fog you can't ticket yet; graduates as the frontier advances -->

*(All fog has graduated into live tickets: [Technical Architecture & Sideloading Spec](./issues/06-technical-architecture-sideloading.md) and [Assemble Build-Ready Design & Technical Spec](./issues/07-assemble-build-ready-spec.md).)*

## Out of scope

- **Public Google Play Store distribution**: Personal sideloaded use on the user's Pixel Watch 3 (41mm) only; no store review, multi-OEM scaling, or trademark-distancing work.
- **Audio & sound effects**: Visuals only (optional subtle haptic cue if Wear OS permits).
- **Manual timer or calendar-event countdown mode**: Deferred to a potential v2 effort; v1 is strictly a time-of-day watch face.
- **Non-Wear OS watch platforms**: Apple Watch, Garmin Connect IQ, Pebble/Rebble, Amazfit/Zepp OS, etc.
- **Production watch-face APK implementation**: This map ends at the build-ready design & technical spec.
