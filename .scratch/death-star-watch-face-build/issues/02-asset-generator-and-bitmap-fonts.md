# 02: Reproducible 408px Variant A Asset & BitmapFont Generator

**What to build:** Build a zero-dependency pure-Python 3.12 (`zlib` + `struct`, 4× supersampled anti-aliased) reproducible asset generator (`tools/generate_assets.py`) that renders every pixel-exact Variant A PNG layer, cropped actor sprite, `preview.png`, and 1977 Overbridge forward-slanted slashed-zero (`Ø`) `<BitmapFont>` glyph (`0`–`9` + `:` at `42px` and `17px`, Active + AOD) straight into `app/src/main/res/drawable/`, backed by automated TDD tests verifying dimensions, transparency, color accuracy, exact Variant A geometry constants, and decoded RAM budgets.

**Spec:** `.scratch/death-star-watch-face/spec.md` (Sections 3, 4.1, 6.2, 6.3) and `.scratch/death-star-watch-face/prototype/watch-face-prototype.html`

**Blocked by:** None (can start immediately)

**Status:** done

- [x] `tools/generate_assets.py` runs cleanly with stdlib Python 3.12 (`python3 tools/generate_assets.py`) and deterministically generates all assets into `app/src/main/res/drawable/`
- [x] Generates all required Active & AOD PNGs: `dial_chrome_active.png`, `dial_chrome_aod.png` (`408×408`), `safe_sector_active.png`, `safe_sector_mask.png`, `firing_wedge_active.png`, `firing_wedge_aod.png`, `tangent_line_active.png`, `tangent_line_aod.png` (`316×316`, `:05` reference orientation), `clearance_beam_active.png`, `clearance_beam_aod.png` (`220×80` cropped), `yavin_prime_active.png`, `yavin_prime_aod.png` (`104×104`), `yavin_4_active.png`, `yavin_4_aod.png` (`44×44`), `death_star_active.png`, `death_star_aod.png` (`24×24`), plus `preview.png` (`408×408` representative `:24` frame)
- [x] Generates pixel-exact 1977 forward-slanted (~14°) slashed-zero (`Ø`) `<BitmapFont>` glyph PNGs (`0`–`9` and `colon`) for all 4 font variants: `bf_clock_active_*` (`42px`), `bf_clock_aod_*` (`42px`), `bf_cd_active_*` (`17px`), `bf_cd_aod_*` (`17px`)
- [x] Automated Python test suite (`tests/test_assets.py`) verifies every PNG header/dimensions/non-empty alpha, exact decoded Active RAM `< 5 MB` & AOD RAM `< 2 MB`, and deterministic regeneration

## Comments

- Merged onto `feat/death-star-watch-face` in `368087d4` (61 deterministic RGBA PNGs; 2.47 MB Active / 1.68 MB AOD decoded RAM).
