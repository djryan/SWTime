"""Automated test suite for Death Star Watch Face asset & BitmapFont generator.

Tests run using only Python 3.12 stdlib (unittest, struct, zlib, math).
Expected geometry values come directly from spec.md Sections 3 and 4.1.
"""

from __future__ import annotations

import math
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def decode_png(path: Path) -> tuple[int, int, int, int, bytes]:
    """Decode an 8-bit RGBA (filter-0) PNG into (width, height, bit_depth, color_type, rgba_bytes)."""
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path} missing valid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_parts: list[bytes] = []
    seen_iend = False
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        data = raw[pos + 8 : pos + 8 + length]
        crc = struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])[0]
        expected_crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        if crc != expected_crc:
            raise AssertionError(f"{path} corrupt CRC in chunk {ctype!r}")
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", data
            )
            if (comp, filt, interlace) != (0, 0, 0):
                raise AssertionError(f"{path} unexpected PNG IHDR flags")
        elif ctype == b"IDAT":
            idat_parts.append(data)
        elif ctype == b"IEND":
            seen_iend = True
            break
    if not seen_iend:
        raise AssertionError(f"{path} missing IEND chunk")
    decompressed = zlib.decompress(b"".join(idat_parts))
    stride = width * 4
    expected_len = height * (1 + stride)
    if len(decompressed) != expected_len:
        raise AssertionError(
            f"{path} decompressed size {len(decompressed)} != {expected_len}"
        )
    rgba = bytearray(width * height * 4)
    for y in range(height):
        row_start = y * (1 + stride)
        flt = decompressed[row_start]
        if flt != 0:
            raise AssertionError(f"{path} unsupported filter {flt} on row {y}")
        rgba[y * stride : (y + 1) * stride] = decompressed[
            row_start + 1 : row_start + 1 + stride
        ]
    return width, height, bit_depth, color_type, bytes(rgba)


def get_pixel(rgba: bytes, width: int, x: int, y: int) -> tuple[int, int, int, int]:
    idx = (y * width + x) * 4
    return rgba[idx], rgba[idx + 1], rgba[idx + 2], rgba[idx + 3]


class TestVariantAGeometry(unittest.TestCase):
    """Verify single-source-of-truth Variant A constants & orbital math against spec 4.1."""

    def test_variant_a_constants(self) -> None:
        from tools import generate_assets as ga

        self.assertEqual(ga.CANVAS_SIZE, 408)
        self.assertEqual(ga.DIAL_CX, 204)
        self.assertEqual(ga.DIAL_CY, 204)
        self.assertEqual(ga.RP, 48)
        self.assertEqual(ga.RO, 158)
        self.assertAlmostEqual(ga.R_DS, 68.16, places=2)
        self.assertAlmostEqual(ga.R_Y4, 124.03, places=2)
        self.assertAlmostEqual(ga.A_Y4_DEG, 20.0, places=2)
        self.assertEqual(len(ga.CRENELLATION_BLOCKS), 17)
        self.assertEqual(ga.CRENELLATION_BLOCKS[0], (-34, -24, 186, 198))
        self.assertEqual(ga.CRENELLATION_BLOCKS[-1], (213, 214, 187, 198))

    def test_orbital_geometry_key_minutes(self) -> None:
        from tools import generate_assets as ga

        # Independent literals from spec.md Section 4.1 & 3.1
        g00 = ga.compute_orbital_geometry(0)
        self.assertAlmostEqual(math.degrees(g00["a_ds"]), 212.00, places=2)
        self.assertAlmostEqual(math.degrees(g00["tan_outer_angle"]), 94.45, places=2)
        self.assertAlmostEqual(g00["y4"][0], 320.55, places=1)
        self.assertAlmostEqual(g00["y4"][1], 246.42, places=1)

        g05 = ga.compute_orbital_geometry(5)
        self.assertAlmostEqual(math.degrees(g05["a_ds"]), 192.00, places=2)
        self.assertAlmostEqual(math.degrees(g05["tan_outer_angle"]), 74.45, places=2)
        self.assertAlmostEqual(math.degrees(g05["dir_tan"]), 56.77, places=2)

        g58 = ga.compute_orbital_geometry(58)
        self.assertAlmostEqual(math.degrees(g58["a_ds"]), 138.97, places=1)
        self.assertAlmostEqual(math.degrees(g58["tan_outer_angle"]), 21.42, places=1)

        g59 = ga.compute_orbital_geometry(59)
        self.assertAlmostEqual(math.degrees(g59["a_ds"]), 132.47, places=1)
        self.assertAlmostEqual(math.degrees(g59["tan_outer_angle"]), 14.92, places=1)
        self.assertAlmostEqual(g59["ds"][0], 158.0, places=1)
        self.assertAlmostEqual(g59["ds"][1], 254.3, places=1)


class TestSceneAndActorAssets(unittest.TestCase):
    """Verify generated scene layers and cropped actor sprites (dimensions, colors, mask math)."""

    _tmpdir: tempfile.TemporaryDirectory[str]
    out_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        from tools import generate_assets as ga

        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.out_dir = Path(cls._tmpdir.name)
        ga.generate_scene_and_actor_assets(cls.out_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_scene_and_actor_dimensions_and_non_empty(self) -> None:
        expected = {
            "dial_chrome_active.png": (408, 408),
            "dial_chrome_aod.png": (408, 408),
            "safe_sector_active.png": (316, 316),
            "safe_sector_mask.png": (316, 316),
            "firing_wedge_active.png": (316, 316),
            "firing_wedge_aod.png": (316, 316),
            "tangent_line_active.png": (316, 316),
            "tangent_line_aod.png": (316, 316),
            "clearance_beam_active.png": (220, 80),
            "clearance_beam_aod.png": (220, 80),
            "yavin_prime_active.png": (104, 104),
            "yavin_prime_aod.png": (104, 104),
            "yavin_4_active.png": (44, 44),
            "yavin_4_aod.png": (44, 44),
            "death_star_active.png": (24, 24),
            "death_star_aod.png": (24, 24),
        }
        for filename, (exp_w, exp_h) in expected.items():
            path = self.out_dir / filename
            self.assertTrue(path.is_file(), f"Missing {filename}")
            w, h, bit_depth, color_type, rgba = decode_png(path)
            self.assertEqual((w, h), (exp_w, exp_h), f"Wrong size for {filename}")
            self.assertEqual(bit_depth, 8, f"Expected 8-bit PNG for {filename}")
            self.assertEqual(color_type, 6, f"Expected RGBA PNG for {filename}")
            max_alpha = max(rgba[3::4])
            self.assertGreater(max_alpha, 0, f"{filename} is completely transparent")

    def test_dial_chrome_active_vs_aod_pixels(self) -> None:
        w, _, _, _, act = decode_png(self.out_dir / "dial_chrome_active.png")
        _, _, _, _, aod = decode_png(self.out_dir / "dial_chrome_aod.png")

        # Inside block [97, 115, 182, 198] at angle 106 deg, r = 190
        a = math.radians(106.0)
        bx = int(round(204 + 190 * math.cos(a)))
        by = int(round(204 + 190 * math.sin(a)))
        r, g, b, al = get_pixel(act, w, bx, by)
        self.assertEqual((r, g, b, al), (0x84, 0x1B, 0x20, 255))

        # AOD block interior must be transparent (outline-only)
        self.assertEqual(get_pixel(aod, w, bx, by)[3], 0)

        # Recessed top notch at 12 o'clock (-90 deg, r = 190) must be clear in both
        self.assertEqual(get_pixel(act, w, 204, 204 - 190)[3], 0)
        self.assertEqual(get_pixel(aod, w, 204, 204 - 190)[3], 0)

        # Midline horizontal drafting tick at (204 + 100, 204): visible in Active, absent in AOD
        self.assertGreater(get_pixel(act, w, 304, 204)[3], 20)
        self.assertEqual(get_pixel(aod, w, 304, 204)[3], 0)

    def test_safe_sector_and_mask_geometry(self) -> None:
        w, _, _, _, safe = decode_png(self.out_dir / "safe_sector_active.png")
        _, _, _, _, mask = decode_png(self.out_dir / "safe_sector_mask.png")

        # Inside :00 Safe Sector near Yavin 4 (angle +20 deg, r = 110) -> emerald green
        a_y4 = math.radians(20.0)
        sx = int(round(158 + 110 * math.cos(a_y4)))
        sy = int(round(158 + 110 * math.sin(a_y4)))
        r, g, b, al = get_pixel(safe, w, sx, sy)
        self.assertGreater(g, 150)
        self.assertGreater(al, 90)
        self.assertLess(al, 150)  # translucent ~0.44 alpha

        # Upper hemisphere (-45 deg, r = 100) must be transparent in safe_sector_active
        ux = int(round(158 + 100 * math.cos(math.radians(-45.0))))
        uy = int(round(158 + 100 * math.sin(math.radians(-45.0))))
        self.assertEqual(get_pixel(safe, w, ux, uy)[3], 0)

        # Inside Yavin Prime (r < 48) must be transparent in safe_sector_active
        self.assertEqual(get_pixel(safe, w, 158, 158)[3], 0)

        # safe_sector_mask in :05 reference orientation (a_tan = 146.77 deg, tanOuter = 74.45 deg):
        # 1) CCW side of tangent (angle +20 deg, r = 110) must be opaque white #FFFFFFFF
        self.assertEqual(get_pixel(mask, w, sx, sy), (255, 255, 255, 255))

        # 2) CW side of tangent (angle +100 deg, r = 120) must be transparent (clipped out)
        cx_p = int(round(158 + 120 * math.cos(math.radians(100.0))))
        cy_p = int(round(158 + 120 * math.sin(math.radians(100.0))))
        self.assertEqual(get_pixel(mask, w, cx_p, cy_p)[3], 0)

        # 3) Behind tanPt on lower-left limb (angle 160 deg, r = 52 -> phi = +13 deg)
        #    MUST be transparent so rotating mask to :58 never leaks behind Yavin Prime!
        bx_p = int(round(158 + 52 * math.cos(math.radians(160.0))))
        by_p = int(round(158 + 52 * math.sin(math.radians(160.0))))
        self.assertEqual(get_pixel(mask, w, bx_p, by_p)[3], 0)

    def test_firing_wedge_and_tangent_line(self) -> None:
        from tools import generate_assets as ga

        w, _, _, _, fw_act = decode_png(self.out_dir / "firing_wedge_active.png")
        _, _, _, _, fw_aod = decode_png(self.out_dir / "firing_wedge_aod.png")
        _, _, _, _, tl_act = decode_png(self.out_dir / "tangent_line_active.png")
        _, _, _, _, tl_aod = decode_png(self.out_dir / "tangent_line_aod.png")

        g05 = ga.compute_orbital_geometry(5, cx=158, cy=158)
        dsx, dsy = g05["ds"]
        mid_dir = g05["dir_tan"] + math.radians(22.0)  # middle of 44-deg wedge
        wx = int(round(dsx + 70 * math.cos(mid_dir)))
        wy = int(round(dsy + 70 * math.sin(mid_dir)))

        # Active wedge interior has translucent red fill
        r, g, b, al = get_pixel(fw_act, w, wx, wy)
        self.assertGreater(r, 200)
        self.assertLess(g, 80)
        self.assertGreater(al, 110)

        # AOD wedge interior is hollow (transparent)
        self.assertEqual(get_pixel(fw_aod, w, wx, wy)[3], 0)

        # Tangent sightline midpoint must be lit in all 4 tangent/wedge assets
        tox, toy = g05["tan_outer"]
        tx = int(round((dsx + tox) * 0.5))
        ty = int(round((dsy + toy) * 0.5))
        for name, buf in [
            ("firing_wedge_active", fw_act),
            ("firing_wedge_aod", fw_aod),
            ("tangent_line_active", tl_act),
            ("tangent_line_aod", tl_aod),
        ]:
            # Check 3x3 neighborhood around line midpoint for crisp anti-aliased stroke
            max_a = max(
                get_pixel(buf, w, tx + dx, ty + dy)[3]
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
            )
            self.assertGreater(max_a, 90, f"{name} missing tangent sightline pixel")

        # Tangent-only layers must be transparent inside the wedge interior
        self.assertEqual(get_pixel(tl_act, w, wx, wy)[3], 0)
        self.assertEqual(get_pixel(tl_aod, w, wx, wy)[3], 0)

    def test_clearance_beam_and_actors(self) -> None:
        # Clearance beam: Active has 9px halo; AOD has crisp 1.8px core only
        bw, _, _, _, cb_act = decode_png(self.out_dir / "clearance_beam_active.png")
        _, _, _, _, cb_aod = decode_png(self.out_dir / "clearance_beam_aod.png")
        # Midpoint between DS (158, 254.3) and Y4 (320.6, 246.4) in local crop (140, 210) -> (99, 40)
        self.assertGreater(get_pixel(cb_act, bw, 99, 40)[3], 200)
        self.assertGreater(get_pixel(cb_aod, bw, 99, 40)[3], 150)
        # 3.5px perpendicular off beam axis: halo visible in Active, transparent in AOD
        self.assertGreater(get_pixel(cb_act, bw, 99, 36)[3], 30)
        self.assertEqual(get_pixel(cb_aod, bw, 99, 36)[3], 0)

        # Yavin Prime: solid #681713 center in Active, opaque #000000 in AOD, inward T-notch at 12 o'clock
        yp_w, _, _, _, yp_act = decode_png(self.out_dir / "yavin_prime_active.png")
        _, _, _, _, yp_aod = decode_png(self.out_dir / "yavin_prime_aod.png")
        self.assertEqual(get_pixel(yp_act, yp_w, 52, 52), (0x68, 0x17, 0x13, 255))
        self.assertEqual(get_pixel(yp_aod, yp_w, 52, 52), (0x00, 0x00, 0x00, 255))
        # T-notch stem at 12 o'clock (x=52, y=52-44=8) -> dark #08090C in Active
        self.assertEqual(get_pixel(yp_act, yp_w, 52, 8), (0x08, 0x09, 0x0C, 255))

        # Yavin 4: cobalt #2F8AE6 annulus + dark #07090D core in Active, hollow ring in AOD
        y4_w, _, _, _, y4_act = decode_png(self.out_dir / "yavin_4_active.png")
        _, _, _, _, y4_aod = decode_png(self.out_dir / "yavin_4_aod.png")
        self.assertEqual(get_pixel(y4_act, y4_w, 22, 22), (0x07, 0x09, 0x0D, 255))
        self.assertEqual(get_pixel(y4_act, y4_w, 22 + 10, 22), (0x2F, 0x8A, 0xE6, 255))
        self.assertEqual(get_pixel(y4_aod, y4_w, 22, 22)[3], 0)

        # Death Star: amber-orange disc with dark chevron in Active, opaque black core + orange ring in AOD
        ds_w, _, _, _, ds_act = decode_png(self.out_dir / "death_star_active.png")
        _, _, _, _, ds_aod = decode_png(self.out_dir / "death_star_aod.png")
        # Near rim at (12, 5) should be amber #F0802A in Active
        r, g, b, al = get_pixel(ds_act, ds_w, 12, 5)
        self.assertGreater(r, 200)
        self.assertGreater(g, 100)
        self.assertEqual(al, 255)
        # AOD center is opaque black #000000
        self.assertEqual(get_pixel(ds_aod, ds_w, 12, 12), (0, 0, 0, 255))

    def test_safe_sector_mask_rotation_at_58_no_leak(self) -> None:
        """Simulate WFF rotating safe_sector_mask by delta_theta at :58 (-53.037 deg)."""
        w, _, _, _, safe = decode_png(self.out_dir / "safe_sector_active.png")
        _, _, _, _, mask = decode_png(self.out_dir / "safe_sector_mask.png")

        # At :58, delta_theta = -(58 - 5) * 1.0007 = -53.0371 deg (CCW rotation of mask)
        dtheta = math.radians(-53.0371)
        ca, sa = math.cos(-dtheta), math.sin(-dtheta)  # inverse rotation to sample mask
        cx = cy = 158.0

        def sample_masked_alpha(x: int, y: int) -> float:
            safe_a = get_pixel(safe, w, x, y)[3] / 255.0
            rx, ry = x - cx, y - cy
            mx = int(round(cx + rx * ca - ry * sa))
            my = int(round(cy + rx * sa + ry * ca))
            if not (0 <= mx < w and 0 <= my < w):
                return 0.0
            mask_a = get_pixel(mask, w, mx, my)[3] / 255.0
            return safe_a * mask_a

        # 1) Point in the :58 emerald sliver (angle +10 deg, r = 110) must remain visible
        sliver_x = int(round(cx + 110 * math.cos(math.radians(10.0))))
        sliver_y = int(round(cy + 110 * math.sin(math.radians(10.0))))
        self.assertGreater(sample_masked_alpha(sliver_x, sliver_y), 0.35)

        # 2) Point in the :00 Safe Sector behind Yavin Prime limb (angle 150 deg, r = 50)
        #    MUST be completely clipped out at :58!
        back_x = int(round(cx + 50 * math.cos(math.radians(150.0))))
        back_y = int(round(cy + 50 * math.sin(math.radians(150.0))))
        self.assertEqual(sample_masked_alpha(back_x, back_y), 0.0)

        # 3) Point at 6 o'clock (angle 90 deg, r = 110) was emerald at :00 but swept by :58
        swept_x = int(round(cx + 110 * math.cos(math.radians(90.0))))
        swept_y = int(round(cy + 110 * math.sin(math.radians(90.0))))
        self.assertEqual(sample_masked_alpha(swept_x, swept_y), 0.0)


class TestBitmapFontsPreviewAndManifest(unittest.TestCase):
    """Verify all 44 BitmapFont glyphs, preview.png, determinism, and RAM budgets."""

    _tmpdir: tempfile.TemporaryDirectory[str]
    out_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        from tools import generate_assets as ga

        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.out_dir = Path(cls._tmpdir.name)
        ga.generate_all(cls.out_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_all_44_bitmap_font_glyphs_present_and_slashed_slanted(self) -> None:
        glyph_names = [str(d) for d in range(10)] + ["colon"]
        variants = {
            "bf_clock_active": (42, (0xF5, 0xEB, 0xD8)),
            "bf_clock_aod": (42, (0x9A, 0x94, 0x88)),
            "bf_cd_active": (17, (0xFF, 0x3F, 0x20)),
            "bf_cd_aod": (17, (0xE8, 0x4D, 0x2C)),
        }
        for prefix, (cap_h, (er, eg, eb)) in variants.items():
            for gname in glyph_names:
                p = self.out_dir / f"{prefix}_{gname}.png"
                self.assertTrue(p.is_file(), f"Missing glyph {p.name}")
                w, h, bd, ct, rgba = decode_png(p)
                self.assertEqual((bd, ct), (8, 6))
                self.assertGreaterEqual(h, cap_h, f"{p.name} height < cap height {cap_h}")
                self.assertGreater(max(rgba[3::4]), 200, f"{p.name} missing solid stroke")

            # Verify slashed zero (Ø): center of '0' must be solidly lit by diagonal slash
            w0, h0, _, _, rgba0 = decode_png(self.out_dir / f"{prefix}_0.png")
            cx0, cy0 = w0 // 2, h0 // 2
            center_max_a = max(
                get_pixel(rgba0, w0, cx0 + dx, cy0 + dy)[3]
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
            )
            self.assertGreater(
                center_max_a, 200, f"{prefix}_0 missing 1977 diagonal slash across center"
            )

            # Verify peak pixel color matches expected variant RGB closely
            best_idx = max(range(0, len(rgba0), 4), key=lambda i: rgba0[i + 3])
            self.assertAlmostEqual(rgba0[best_idx], er, delta=4)
            self.assertAlmostEqual(rgba0[best_idx + 1], eg, delta=4)
            self.assertAlmostEqual(rgba0[best_idx + 2], eb, delta=4)

            # Verify forward slant (~14 deg): top third centroid X > bottom third centroid X
            top_xs: list[float] = []
            bot_xs: list[float] = []
            for y in range(h0):
                for x in range(w0):
                    a = get_pixel(rgba0, w0, x, y)[3]
                    if a >= 180:
                        if y < h0 // 3:
                            top_xs.append(x)
                        elif y >= (2 * h0) // 3:
                            bot_xs.append(x)
            self.assertTrue(top_xs and bot_xs)
            self.assertGreater(
                sum(top_xs) / len(top_xs),
                sum(bot_xs) / len(bot_xs) + (1.5 if cap_h == 17 else 4.0),
                f"{prefix}_0 lacks expected ~14 deg forward slant",
            )

        # Verify AOD clock glyphs use a thinner stroke weight than Active clock glyphs
        _, _, _, _, act8 = decode_png(self.out_dir / "bf_clock_active_8.png")
        _, _, _, _, aod8 = decode_png(self.out_dir / "bf_clock_aod_8.png")
        act_solid = sum(1 for a in act8[3::4] if a >= 200)
        aod_solid = sum(1 for a in aod8[3::4] if a >= 200)
        self.assertLess(aod_solid, act_solid, "AOD clock glyph should have thinner stroke")

    def test_preview_png_representative_24_frame(self) -> None:
        w, h, bd, ct, rgba = decode_png(self.out_dir / "preview.png")
        self.assertEqual((w, h, bd, ct), (408, 408, 8, 6))
        # Center Yavin Prime is solid #681713
        self.assertEqual(get_pixel(rgba, w, 204, 204), (0x68, 0x17, 0x13, 255))
        # Corners outside 408px circle are transparent
        self.assertEqual(get_pixel(rgba, w, 2, 2)[3], 0)
        # Upper hemisphere has warm-white Primary Clock pixels near y=91
        clock_lit = sum(
            1
            for y in range(68, 114)
            for x in range(130, 278)
            if get_pixel(rgba, w, x, y)[0] > 200 and get_pixel(rgba, w, x, y)[1] > 190
        )
        self.assertGreater(clock_lit, 250, "preview.png missing Primary Clock digits")
        # Countdown Readout red-orange pixels near y=130
        cd_lit = sum(
            1
            for y in range(118, 142)
            for x in range(145, 265)
            if get_pixel(rgba, w, x, y)[0] > 200 and get_pixel(rgba, w, x, y)[1] < 110
        )
        self.assertGreater(cd_lit, 80, "preview.png missing Countdown Readout digits")

    def test_ram_budgets_and_deterministic_regeneration(self) -> None:
        import re
        from tools import generate_assets as ga

        all_pngs = sorted(self.out_dir.glob("*.png"))
        self.assertEqual(len(all_pngs), 61, "Expected 17 scene/actor/preview + 44 glyph PNGs")
        for p in all_pngs:
            self.assertRegex(p.stem, r"^[a-z0-9_]+$", f"Invalid Android drawable name: {p.name}")

        active_bytes = 0
        aod_bytes = 0
        for p in all_pngs:
            w, h, _, _, _ = decode_png(p)
            decoded = w * h * 4
            if p.name == "preview.png":
                continue
            if "_aod" in p.stem:
                aod_bytes += decoded
            else:
                active_bytes += decoded

        self.assertLess(active_bytes, 5_000_000, f"Active RAM {active_bytes} >= 5 MB")
        self.assertLess(aod_bytes, 2_000_000, f"AOD RAM {aod_bytes} >= 2 MB")

        # Deterministic regeneration: second run matches byte-for-byte
        with tempfile.TemporaryDirectory() as tmp2:
            out2 = Path(tmp2)
            ga.generate_all(out2)
            for p1 in all_pngs:
                p2 = out2 / p1.name
                self.assertEqual(
                    p1.read_bytes(), p2.read_bytes(), f"Non-deterministic output for {p1.name}"
                )

    def test_committed_drawable_directory_up_to_date(self) -> None:
        drawable_dir = REPO_ROOT / "app/src/main/res/drawable"
        self.assertTrue(drawable_dir.is_dir(), "Missing app/src/main/res/drawable/")
        generated = sorted(self.out_dir.glob("*.png"))
        committed = sorted(drawable_dir.glob("*.png"))
        self.assertEqual(
            [p.name for p in committed],
            [p.name for p in generated],
            "Committed drawables do not match generated manifest",
        )
        for p_gen in generated:
            p_com = drawable_dir / p_gen.name
            self.assertEqual(
                p_com.read_bytes(),
                p_gen.read_bytes(),
                f"Committed {p_gen.name} is stale; re-run tools/generate_assets.py",
            )


if __name__ == "__main__":
    unittest.main()
