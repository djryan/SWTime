"""Tests for WFF v2 watchface.xml: BitmapFonts, Orbital Cycle, Clocks, and AOD."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import struct
import sys
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.wff_test_utils import (
    eval_wff_expr,
    render_template,
    resolve_element_attrs,
    select_condition_children,
)

WATCHFACE_XML = REPO_ROOT / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
DRAWABLE_DIR = REPO_ROOT / "app" / "src" / "main" / "res" / "drawable"


def png_dimensions(path: Path) -> tuple[int, int]:
    """Read (width, height) from a PNG IHDR chunk."""
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG: {path}")
    return struct.unpack(">II", header[16:24])


@dataclass(frozen=True)
class WatchTimeState:
    hour_24: int
    minute: int
    second: int = 0
    is_24_hour_mode: bool = False
    ambient: bool = False

    def to_env(self) -> dict[str, object]:
        hour_1_12 = self.hour_24 % 12
        if hour_1_12 == 0:
            hour_1_12 = 12
        return {
            "HOUR_0_23": self.hour_24,
            "HOUR_0_23_Z": f"{self.hour_24:02d}",
            "HOUR_1_12": hour_1_12,
            "MINUTE": self.minute,
            "MINUTE_Z": f"{self.minute:02d}",
            "SECOND": self.second,
            "SECOND_Z": f"{self.second:02d}",
            "IS_24_HOUR_MODE": self.is_24_hour_mode,
        }


@dataclass(frozen=True)
class RenderedImage:
    name: str
    resource: str
    dial_x: float
    dial_y: float
    width: int
    height: int
    eff_alpha: float
    angle: float
    render_mode: str
    uses_second: bool


@dataclass(frozen=True)
class RenderedArc:
    name: str
    dial_cx: float
    dial_cy: float
    width: float
    height: float
    start_angle: float
    end_angle: float
    direction: str
    stroke_color: str
    stroke_thickness: float
    eff_alpha: float
    uses_second: bool


@dataclass(frozen=True)
class RenderedLine:
    name: str
    dial_x1: float
    dial_y1: float
    dial_x2: float
    dial_y2: float
    stroke_color: str
    stroke_thickness: float
    eff_alpha: float
    uses_second: bool


@dataclass(frozen=True)
class RenderedText:
    name: str
    family: str
    size: float
    text: str
    align: str
    dial_cx: float
    dial_cy: float
    eff_alpha: float
    uses_second: bool


@dataclass
class EvaluatedScene:
    images: list[RenderedImage]
    arcs: list[RenderedArc]
    lines: list[RenderedLine]
    texts: list[RenderedText]
    draw_order: list[str]


def evaluate_scene(root: ET.Element, state: WatchTimeState) -> EvaluatedScene:
    """Walk <Scene> in document painter's order and evaluate all active nodes."""
    env = state.to_env()
    scene = root.find("Scene")
    assert scene is not None
    result = EvaluatedScene(images=[], arcs=[], lines=[], texts=[], draw_order=[])

    def walk(
        node: ET.Element,
        ox: float,
        oy: float,
        parent_alpha: float,
        parent_angle: float,
        inherited_second: bool,
    ) -> None:
        if node.tag == "Condition":
            for sub in select_condition_children(node, env):
                walk(sub, ox, oy, parent_alpha, parent_angle, inherited_second)
            return

        attrs, own_second = resolve_element_attrs(node, env, state.ambient)
        uses_second = inherited_second or own_second
        own_alpha = float(attrs.get("alpha", 255))
        eff_alpha = parent_alpha * (own_alpha / 255.0)
        if eff_alpha <= 0.0:
            return

        x = ox + float(attrs.get("x", 0))
        y = oy + float(attrs.get("y", 0))
        angle = parent_angle + float(attrs.get("angle", 0))

        if node.tag == "Group":
            for child in node:
                if child.tag in ("Transform", "Variant"):
                    continue
                walk(child, x, y, eff_alpha, angle, uses_second)
        elif node.tag == "PartImage":
            img_el = node.find("Image")
            assert img_el is not None
            res = img_el.attrib["resource"]
            name = str(attrs.get("name", res))
            result.images.append(
                RenderedImage(
                    name=name,
                    resource=res,
                    dial_x=x,
                    dial_y=y,
                    width=int(float(attrs["width"])),
                    height=int(float(attrs["height"])),
                    eff_alpha=eff_alpha,
                    angle=angle,
                    render_mode=str(attrs.get("renderMode", "SOURCE")),
                    uses_second=uses_second,
                )
            )
            result.draw_order.append(f"image:{name}")
        elif node.tag == "PartDraw":
            part_name = str(attrs.get("name", "PartDraw"))
            for child in node:
                if child.tag == "Arc":
                    a_attrs, a_sec = resolve_element_attrs(child, env, state.ambient)
                    stroke = child.find("Stroke")
                    assert stroke is not None
                    result.arcs.append(
                        RenderedArc(
                            name=part_name,
                            dial_cx=x + float(a_attrs["centerX"]),
                            dial_cy=y + float(a_attrs["centerY"]),
                            width=float(a_attrs["width"]),
                            height=float(a_attrs["height"]),
                            start_angle=float(a_attrs["startAngle"]),
                            end_angle=float(a_attrs["endAngle"]),
                            direction=str(a_attrs.get("direction", "CLOCKWISE")),
                            stroke_color=stroke.attrib["color"].upper(),
                            stroke_thickness=float(stroke.attrib["thickness"]),
                            eff_alpha=eff_alpha,
                            uses_second=uses_second or a_sec,
                        )
                    )
                    result.draw_order.append(f"arc:{part_name}")
                elif child.tag == "Line":
                    l_attrs, l_sec = resolve_element_attrs(child, env, state.ambient)
                    stroke = child.find("Stroke")
                    assert stroke is not None
                    result.lines.append(
                        RenderedLine(
                            name=part_name,
                            dial_x1=x + float(l_attrs["startX"]),
                            dial_y1=y + float(l_attrs["startY"]),
                            dial_x2=x + float(l_attrs["endX"]),
                            dial_y2=y + float(l_attrs["endY"]),
                            stroke_color=stroke.attrib["color"].upper(),
                            stroke_thickness=float(stroke.attrib["thickness"]),
                            eff_alpha=eff_alpha,
                            uses_second=uses_second or l_sec,
                        )
                    )
                    result.draw_order.append(f"line:{part_name}")
        elif node.tag == "PartText":
            part_name = str(attrs.get("name", "PartText"))
            width = float(attrs["width"])
            height = float(attrs["height"])
            text_el = node.find("Text")
            assert text_el is not None
            bf_el = text_el.find("BitmapFont")
            assert bf_el is not None
            tmpl_el = bf_el.find("Template")
            assert tmpl_el is not None
            rendered_text, t_sec = render_template(tmpl_el, env)
            result.texts.append(
                RenderedText(
                    name=part_name,
                    family=bf_el.attrib["family"],
                    size=float(bf_el.attrib["size"]),
                    text=rendered_text,
                    align=text_el.attrib.get("align", "CENTER"),
                    dial_cx=x + width * 0.5,
                    dial_cy=y + height * 0.5,
                    eff_alpha=eff_alpha,
                    uses_second=uses_second or t_sec,
                )
            )
            result.draw_order.append(f"text:{part_name}")

    for top_child in scene:
        walk(top_child, 0.0, 0.0, 255.0, 0.0, False)
    return result


class TestWatchFaceRootAndBitmapFonts(unittest.TestCase):
    """Slice 1: Root <WatchFace>, <BitmapFonts>, and Layer 8 deferral."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()

    def test_root_watchface_scene_and_three_complication_slots(self) -> None:
        self.assertEqual(self.root.tag, "WatchFace")
        self.assertEqual(self.root.attrib.get("width"), "408")
        self.assertEqual(self.root.attrib.get("height"), "408")
        self.assertEqual(self.root.attrib.get("clipShape"), "CIRCLE")

        metadata = self.root.find("Metadata")
        self.assertIsNotNone(metadata)
        assert metadata is not None
        self.assertEqual(metadata.attrib.get("key"), "CLOCK_TYPE")
        self.assertEqual(metadata.attrib.get("value"), "DIGITAL")

        scene = self.root.find("Scene")
        self.assertIsNotNone(scene)
        assert scene is not None
        self.assertEqual((scene.attrib.get("backgroundColor") or "").upper(), "#FF000000")

        # Layer 8 declares all 3 Telemetry Slot <ComplicationSlot> elements (slotIds 1, 2, 3)
        slots = self.root.findall(".//ComplicationSlot")
        self.assertEqual([s.attrib.get("slotId") for s in slots], ["1", "2", "3"])

    def test_all_four_bitmap_fonts_declared_with_exact_glyph_dimensions(self) -> None:
        bf_container = self.root.find("BitmapFonts")
        self.assertIsNotNone(bf_container, "<BitmapFonts> must be declared under <WatchFace>")
        assert bf_container is not None

        expected_fonts = {
            "overbridge_42_active": ("bf_clock_active", 36, 18, 48),
            "overbridge_42_aod": ("bf_clock_aod", 36, 18, 48),
            "overbridge_17_active": ("bf_cd_active", 16, 8, 22),
            "overbridge_17_aod": ("bf_cd_aod", 16, 8, 22),
        }

        declared = {
            bf.attrib.get("name"): bf for bf in bf_container.findall("BitmapFont")
        }
        self.assertEqual(set(declared.keys()), set(expected_fonts.keys()))

        expected_chars = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"]
        for font_name, (prefix, digit_w, colon_w, height) in expected_fonts.items():
            bf_el = declared[font_name]
            chars = {
                ch.attrib.get("name"): ch for ch in bf_el.findall("Character")
            }
            self.assertEqual(
                set(chars.keys()),
                set(expected_chars),
                f"{font_name} must map digits 0-9 and ':'",
            )
            for ch_name in expected_chars:
                ch_el = chars[ch_name]
                suffix = "colon" if ch_name == ":" else ch_name
                expected_res = f"{prefix}_{suffix}"
                expected_w = colon_w if ch_name == ":" else digit_w
                res = ch_el.attrib.get("resource", "")
                self.assertEqual(res, expected_res)
                self.assertFalse(res.startswith("@drawable/"))
                self.assertFalse(res.endswith(".png"))
                self.assertEqual(int(ch_el.attrib["width"]), expected_w)
                self.assertEqual(int(ch_el.attrib["height"]), height)

                png_path = DRAWABLE_DIR / f"{res}.png"
                self.assertTrue(png_path.is_file(), f"Missing drawable {png_path.name}")
                self.assertEqual(png_dimensions(png_path), (expected_w, height))


class TestWffSchemaAndResourceHygiene(unittest.TestCase):
    """Slice 2a: Structural WFF v2 schema hygiene and drawable resource integrity."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()

    def test_every_resource_attribute_is_bare_existing_png_matching_dimensions(self) -> None:
        all_res_els = [el for el in self.root.iter() if "resource" in el.attrib]
        self.assertGreaterEqual(len(all_res_els), 60, "Expected 44 glyphs + 16 scene/actor images")

        comp_images = {
            img for comp in self.root.findall(".//Complication") for img in comp.findall(".//Image")
        }
        dynamic_re = re.compile(r"^\[COMPLICATION\.[A-Z0-9_]+\]$")

        for el in all_res_els:
            self.assertIn(
                el.tag,
                ("Image", "Character"),
                f"resource attribute only valid on <Image>/<Character>, found on <{el.tag}>",
            )
            res = el.attrib["resource"]
            if res.startswith("[") and res.endswith("]"):
                self.assertRegex(
                    res,
                    dynamic_re,
                    f"Dynamic resource binding must match [COMPLICATION.*]: {res}",
                )
                self.assertEqual(el.tag, "Image", f"Dynamic binding only valid on <Image>: {res}")
                self.assertIn(
                    el,
                    comp_images,
                    f"Dynamic complication binding {res} must reside inside <Complication>",
                )
                continue
            self.assertFalse(res.startswith("@drawable/"), f"Must not use @drawable/: {res}")
            self.assertFalse(res.endswith(".png"), f"Must not include .png extension: {res}")
            png_path = DRAWABLE_DIR / f"{res}.png"
            self.assertTrue(png_path.is_file(), f"Referenced drawable missing: {png_path}")

        for part_img in self.root.findall(".//PartImage"):
            self.assertNotIn("resource", part_img.attrib, "<PartImage> must wrap <Image resource=...>")
            img = part_img.find("Image")
            self.assertIsNotNone(img, "<PartImage> must contain an <Image> child")
            assert img is not None
            res = img.attrib["resource"]
            if res.startswith("[") and res.endswith("]"):
                self.assertRegex(res, dynamic_re)
                continue
            png_w, png_h = png_dimensions(DRAWABLE_DIR / f"{res}.png")
            self.assertEqual(
                (int(part_img.attrib["width"]), int(part_img.attrib["height"])),
                (png_w, png_h),
                f"<PartImage {part_img.attrib.get('name')}> size must match {res}.png",
            )

    def test_wff_v2_tag_and_attribute_constraints(self) -> None:
        # <Arc> must use centerX/centerY, never x/y
        arcs = self.root.findall(".//Arc")
        self.assertGreaterEqual(len(arcs), 1, "Expected AOD Safe Sector <Arc>")
        for arc in arcs:
            self.assertIn("centerX", arc.attrib)
            self.assertIn("centerY", arc.attrib)
            self.assertNotIn("x", arc.attrib)
            self.assertNotIn("y", arc.attrib)
            self.assertIsNotNone(arc.find("Stroke"))

        # <Line> must use startX/startY/endX/endY and <Stroke>
        lines = self.root.findall(".//Line")
        self.assertGreaterEqual(len(lines), 1, "Expected AOD Safe Sector -2 deg <Line>")
        for line in lines:
            for attr in ("startX", "startY", "endX", "endY"):
                self.assertIn(attr, line.attrib)
            self.assertIsNotNone(line.find("Stroke"))

        # <Compare> and <Default> must each wrap exactly one root child element
        for tag in ("Compare", "Default"):
            for branch in self.root.findall(f".//{tag}"):
                self.assertEqual(
                    len(list(branch)),
                    1,
                    f"WFF v2 XSD requires exactly one child inside <{tag}>",
                )

        # No element should combine <Transform target="alpha"> and <Variant mode="AMBIENT" target="alpha">
        for el in self.root.iter():
            has_alpha_transform = any(
                c.tag == "Transform" and c.attrib.get("target") == "alpha" for c in el
            )
            has_alpha_variant = any(
                c.tag == "Variant"
                and c.attrib.get("mode") == "AMBIENT"
                and c.attrib.get("target") == "alpha"
                for c in el
            )
            self.assertFalse(
                has_alpha_transform and has_alpha_variant,
                f"Element <{el.tag} name={el.attrib.get('name')}> mixes alpha Transform and AMBIENT Variant",
            )

    def test_aod_mode_has_zero_second_dependencies_across_all_key_minutes(self) -> None:
        for minute in (0, 2, 4, 5, 20, 42, 58, 59):
            scene = evaluate_scene(
                self.root, WatchTimeState(hour_24=14, minute=minute, second=37, ambient=True)
            )
            for item in (*scene.images, *scene.arcs, *scene.lines, *scene.texts):
                self.assertFalse(
                    item.uses_second,
                    f"AOD visible element {item.name!r} at :{minute:02d} must not depend on [SECOND]",
                )


class TestOrbitalCycleAndAodLayers(unittest.TestCase):
    """Slice 2b: Layers 1-6 painter's order, orbital math, masking, and AOD vectors."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()

    # Independent spec literals from spec.md Sections 4.1 & 4.2
    KEY_MINUTES: tuple[tuple[int, str, float, float | None], ...] = (
        (0, "occluded", 20.0, 184.45),
        (2, "occluded", 12.0, 176.45),
        (4, "occluded", 4.0, 168.45),
        (5, "circumnav", 0.0, 164.45),
        (20, "circumnav", -15.0105, 149.4395),
        (42, "circumnav", -37.0259, 127.4241),
        (58, "circumnav", -53.0371, 111.4129),
        (59, "clearance", -59.54, None),
    )

    def test_painters_order_active_circumnavigation_occluded_and_clearance(self) -> None:
        # Circumnavigation (:20): Dial Chrome -> Safe Sector (MASK/SOURCE) -> Firing Wedge -> Yavin Prime -> Yavin 4 -> Death Star
        s20 = evaluate_scene(self.root, WatchTimeState(hour_24=2, minute=20, second=0, ambient=False))
        res_order_20 = [img.resource for img in s20.images]
        self.assertEqual(
            res_order_20,
            [
                "dial_chrome_active",
                "safe_sector_mask",
                "safe_sector_active",
                "firing_wedge_active",
                "yavin_prime_active",
                "yavin_4_active",
                "death_star_active",
            ],
        )

        # Occluded Approach (:02): Dial Chrome -> Safe Sector -> Tangent Sightline -> Planets -> Death Star
        s02 = evaluate_scene(self.root, WatchTimeState(hour_24=2, minute=2, second=0, ambient=False))
        res_order_02 = [img.resource for img in s02.images]
        self.assertEqual(
            res_order_02,
            [
                "dial_chrome_active",
                "safe_sector_mask",
                "safe_sector_active",
                "tangent_line_active",
                "yavin_prime_active",
                "yavin_4_active",
                "death_star_active",
            ],
        )

        # Clearance Lock (:59): Dial Chrome -> Clearance Beam -> Planets -> Death Star
        s59 = evaluate_scene(self.root, WatchTimeState(hour_24=2, minute=59, second=0, ambient=False))
        res_order_59 = [img.resource for img in s59.images]
        self.assertEqual(
            res_order_59,
            [
                "dial_chrome_active",
                "clearance_beam_active",
                "yavin_prime_active",
                "yavin_4_active",
                "death_star_active",
            ],
        )

    def test_orbital_cycle_angles_and_layer_visibility_active_and_aod(self) -> None:
        for minute, phase, expected_angle, expected_aod_end in self.KEY_MINUTES:
            with self.subTest(minute=minute, mode="active"):
                scene = evaluate_scene(
                    self.root, WatchTimeState(hour_24=2, minute=minute, second=0, ambient=False)
                )
                by_res = {img.resource: img for img in scene.images}

                # Dial chrome + celestial bodies always visible
                self.assertIn("dial_chrome_active", by_res)
                self.assertIn("yavin_prime_active", by_res)
                self.assertIn("yavin_4_active", by_res)
                self.assertIn("death_star_active", by_res)
                self.assertAlmostEqual(by_res["death_star_active"].angle, expected_angle, places=4)

                # Zero AOD vector safe sector in Active mode
                self.assertEqual(scene.arcs, [])
                safe_lines = [l for l in scene.lines if l.name == "safe_sector_aod_draw"]
                self.assertEqual(safe_lines, [])

                if phase == "occluded":
                    self.assertIn("safe_sector_active", by_res)
                    self.assertIn("safe_sector_mask", by_res)
                    self.assertEqual(by_res["safe_sector_mask"].render_mode, "MASK")
                    self.assertEqual(by_res["safe_sector_active"].render_mode, "SOURCE")
                    self.assertAlmostEqual(by_res["safe_sector_mask"].angle, expected_angle, places=4)
                    self.assertIn("tangent_line_active", by_res)
                    self.assertAlmostEqual(by_res["tangent_line_active"].angle, expected_angle, places=4)
                    self.assertNotIn("firing_wedge_active", by_res)
                    self.assertNotIn("clearance_beam_active", by_res)
                elif phase == "circumnav":
                    self.assertIn("safe_sector_active", by_res)
                    self.assertIn("safe_sector_mask", by_res)
                    self.assertAlmostEqual(by_res["safe_sector_mask"].angle, expected_angle, places=4)
                    self.assertIn("firing_wedge_active", by_res)
                    self.assertAlmostEqual(by_res["firing_wedge_active"].angle, expected_angle, places=4)
                    self.assertNotIn("tangent_line_active", by_res)
                    self.assertNotIn("clearance_beam_active", by_res)
                else:
                    self.assertNotIn("safe_sector_active", by_res)
                    self.assertNotIn("safe_sector_mask", by_res)
                    self.assertNotIn("firing_wedge_active", by_res)
                    self.assertNotIn("tangent_line_active", by_res)
                    self.assertIn("clearance_beam_active", by_res)
                    self.assertEqual(by_res["clearance_beam_active"].eff_alpha, 255.0)

            with self.subTest(minute=minute, mode="aod"):
                scene = evaluate_scene(
                    self.root, WatchTimeState(hour_24=2, minute=minute, second=1, ambient=True)
                )
                by_res = {img.resource: img for img in scene.images}

                self.assertIn("dial_chrome_aod", by_res)
                self.assertIn("yavin_prime_aod", by_res)
                self.assertIn("yavin_4_aod", by_res)
                self.assertIn("death_star_aod", by_res)
                self.assertAlmostEqual(by_res["death_star_aod"].angle, expected_angle, places=4)

                # Zero Safe Sector bitmaps in AOD
                self.assertNotIn("safe_sector_active", by_res)
                self.assertNotIn("safe_sector_mask", by_res)

                if expected_aod_end is not None:
                    self.assertEqual(len(scene.arcs), 1)
                    arc = scene.arcs[0]
                    self.assertAlmostEqual(arc.dial_cx, 204.0, places=2)
                    self.assertAlmostEqual(arc.dial_cy, 204.0, places=2)
                    self.assertAlmostEqual(arc.width, 316.0, places=2)
                    self.assertAlmostEqual(arc.height, 316.0, places=2)
                    self.assertAlmostEqual(arc.start_angle, 88.0, places=2)
                    self.assertAlmostEqual(arc.end_angle, expected_aod_end, places=4)
                    self.assertEqual(arc.direction, "CLOCKWISE")
                    self.assertEqual(arc.stroke_color, "#F238E05C")
                    self.assertAlmostEqual(arc.stroke_thickness, 2.4, places=2)

                    safe_lines = [l for l in scene.lines if l.name == "safe_sector_aod_draw"]
                    self.assertEqual(len(safe_lines), 1)
                    line = safe_lines[0]
                    # aSafeTop = -2 deg from Rp=48 to Ro=158 about (204, 204)
                    self.assertAlmostEqual(line.dial_x1, 251.97, places=1)
                    self.assertAlmostEqual(line.dial_y1, 202.32, places=1)
                    self.assertAlmostEqual(line.dial_x2, 361.90, places=1)
                    self.assertAlmostEqual(line.dial_y2, 198.49, places=1)
                    self.assertEqual(line.stroke_color, "#F238E05C")
                    self.assertAlmostEqual(line.stroke_thickness, 2.4, places=2)
                else:
                    self.assertEqual(scene.arcs, [])
                    safe_lines = [l for l in scene.lines if l.name == "safe_sector_aod_draw"]
                    self.assertEqual(safe_lines, [])
                    self.assertIn("clearance_beam_aod", by_res)
                    self.assertEqual(by_res["clearance_beam_aod"].eff_alpha, 255.0)

                if phase == "occluded":
                    self.assertIn("tangent_line_aod", by_res)
                    self.assertAlmostEqual(by_res["tangent_line_aod"].angle, expected_angle, places=4)
                    self.assertNotIn("firing_wedge_aod", by_res)
                elif phase == "circumnav":
                    self.assertIn("firing_wedge_aod", by_res)
                    self.assertAlmostEqual(by_res["firing_wedge_aod"].angle, expected_angle, places=4)
                    self.assertNotIn("tangent_line_aod", by_res)

    def test_clearance_lock_1hz_active_pulse_and_static_aod(self) -> None:
        even_active = evaluate_scene(
            self.root, WatchTimeState(hour_24=14, minute=59, second=0, ambient=False)
        )
        odd_active = evaluate_scene(
            self.root, WatchTimeState(hour_24=14, minute=59, second=1, ambient=False)
        )
        even_beam = next(i for i in even_active.images if i.resource == "clearance_beam_active")
        odd_beam = next(i for i in odd_active.images if i.resource == "clearance_beam_active")
        self.assertEqual(even_beam.eff_alpha, 255.0)
        self.assertEqual(odd_beam.eff_alpha, 140.0)

        for sec in (0, 1, 58, 59):
            aod = evaluate_scene(
                self.root, WatchTimeState(hour_24=14, minute=59, second=sec, ambient=True)
            )
            aod_beam = next(i for i in aod.images if i.resource == "clearance_beam_aod")
            self.assertEqual(aod_beam.eff_alpha, 255.0)

    def test_cropped_actor_and_beam_coordinates_align_with_variant_a_geometry(self) -> None:
        # At :05 (delta_theta = 0), Death Star sprite center must land at (137, 190) in dial space
        s05 = evaluate_scene(self.root, WatchTimeState(hour_24=2, minute=5, second=0, ambient=False))
        by_res = {img.resource: img for img in s05.images}

        yp = by_res["yavin_prime_active"]
        self.assertEqual((yp.dial_x, yp.dial_y, yp.width, yp.height), (152.0, 152.0, 104, 104))

        y4 = by_res["yavin_4_active"]
        self.assertEqual((y4.dial_x, y4.dial_y, y4.width, y4.height), (299.0, 224.0, 44, 44))

        ds = by_res["death_star_active"]
        self.assertEqual((ds.width, ds.height), (24, 24))
        ds_center_x = ds.dial_x + ds.width * 0.5
        ds_center_y = ds.dial_y + ds.height * 0.5
        self.assertAlmostEqual(ds_center_x, 137.33, delta=0.5)
        self.assertAlmostEqual(ds_center_y, 189.83, delta=0.5)

        # At :59, cropped clearance beam sits at (140, 210, 220, 80)
        s59 = evaluate_scene(self.root, WatchTimeState(hour_24=2, minute=59, second=0, ambient=False))
        beam = next(i for i in s59.images if i.resource == "clearance_beam_active")
        self.assertEqual((beam.dial_x, beam.dial_y, beam.width, beam.height), (140.0, 210.0, 220, 80))

    def test_layers_3_and_4_angle_transforms_omit_dead_branches(self) -> None:
        l3 = self.root.find(".//Group[@name='layer_3_firing_wedge']")
        l4 = self.root.find(".//Group[@name='layer_4_tangent_sightline']")
        self.assertIsNotNone(l3)
        self.assertIsNotNone(l4)
        assert l3 is not None and l4 is not None

        l3_angle = next(
            c.attrib["value"] for c in l3 if c.tag == "Transform" and c.attrib.get("target") == "angle"
        )
        l4_angle = next(
            c.attrib["value"] for c in l4 if c.tag == "Transform" and c.attrib.get("target") == "angle"
        )
        self.assertEqual(l3_angle, "-([MINUTE] - 5) * 1.0007")
        self.assertEqual(l4_angle, "20 - [MINUTE] * 4")


class TestTypographyPrimaryClockAndCountdown(unittest.TestCase):
    """Slice 3: Layer 7 Primary Clock (12h/24h) and Countdown Readout (Active/AOD)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()
        bf_container = cls.root.find("BitmapFonts")
        assert bf_container is not None
        cls.font_chars = {
            bf.attrib["name"]: {ch.attrib["name"] for ch in bf.findall("Character")}
            for bf in bf_container.findall("BitmapFont")
        }

    def test_typography_renders_in_foreground_after_celestial_bodies(self) -> None:
        scene = evaluate_scene(
            self.root, WatchTimeState(hour_24=14, minute=20, second=15, is_24_hour_mode=True, ambient=False)
        )
        self.assertEqual(len(scene.texts), 2)
        last_image_idx = max(
            i for i, entry in enumerate(scene.draw_order) if entry.startswith("image:")
        )
        first_text_idx = min(
            i for i, entry in enumerate(scene.draw_order) if entry.startswith("text:")
        )
        self.assertGreater(
            first_text_idx,
            last_image_idx,
            "Layer 7 typography must render in front of Layers 1-6 graphics",
        )

    def test_primary_clock_12h_and_24h_active_and_aod_without_am_pm(self) -> None:
        cases = (
            # (hour_24, minute, expected_12h, expected_24h)
            (0, 5, "12:05", "00:05"),
            (2, 15, "2:15", "02:15"),
            (12, 0, "12:00", "12:00"),
            (14, 15, "2:15", "14:15"),
            (23, 59, "11:59", "23:59"),
        )
        for hour_24, minute, exp_12h, exp_24h in cases:
            for is_24h, expected in ((False, exp_12h), (True, exp_24h)):
                for ambient in (False, True):
                    with self.subTest(hour_24=hour_24, minute=minute, is_24h=is_24h, ambient=ambient):
                        scene = evaluate_scene(
                            self.root,
                            WatchTimeState(
                                hour_24=hour_24,
                                minute=minute,
                                second=30,
                                is_24_hour_mode=is_24h,
                                ambient=ambient,
                            ),
                        )
                        self.assertEqual(len(scene.texts), 2)
                        clock = scene.texts[0]
                        self.assertEqual(clock.text, expected)
                        self.assertNotIn("AM", clock.text.upper())
                        self.assertNotIn("PM", clock.text.upper())
                        self.assertEqual(clock.align, "CENTER")
                        self.assertAlmostEqual(clock.dial_cx, 204.0, places=1)
                        self.assertAlmostEqual(clock.dial_cy, 91.0, places=1)
                        expected_family = "overbridge_42_aod" if ambient else "overbridge_42_active"
                        self.assertEqual(clock.family, expected_family)
                        self.assertEqual(clock.size, 48.0)
                        self.assertEqual(clock.eff_alpha, 255.0)
                        # Every rendered character must exist in the declared BitmapFont (no stray whitespace)
                        for ch in clock.text:
                            self.assertIn(ch, self.font_chars[clock.family])

    def test_countdown_readout_active_seconds_and_aod_minutes_only(self) -> None:
        active_cases = (
            (0, 0, "00:59:59"),
            (2, 29, "00:57:30"),
            (4, 59, "00:55:00"),
            (5, 0, "00:54:59"),
            (20, 44, "00:39:15"),
            (42, 0, "00:17:59"),
            (58, 59, "00:01:00"),
            (59, 0, "00:00:59"),
            (59, 59, "00:00:00"),
        )
        for minute, second, expected in active_cases:
            with self.subTest(mode="active", minute=minute, second=second):
                scene = evaluate_scene(
                    self.root,
                    WatchTimeState(hour_24=14, minute=minute, second=second, ambient=False),
                )
                self.assertEqual(len(scene.texts), 2)
                cd = scene.texts[1]
                self.assertEqual(cd.text, expected)
                self.assertEqual(cd.family, "overbridge_17_active")
                self.assertEqual(cd.size, 22.0)
                self.assertEqual(cd.align, "CENTER")
                self.assertAlmostEqual(cd.dial_cx, 204.0, places=1)
                self.assertAlmostEqual(cd.dial_cy, 130.0, places=1)
                self.assertEqual(cd.eff_alpha, 255.0)
                for ch in cd.text:
                    self.assertIn(ch, self.font_chars[cd.family])

        aod_cases = (
            (0, "00:59"),
            (2, "00:57"),
            (4, "00:55"),
            (5, "00:54"),
            (20, "00:39"),
            (42, "00:17"),
            (58, "00:01"),
            (59, "00:00"),
        )
        for minute, expected in aod_cases:
            with self.subTest(mode="aod", minute=minute):
                scene = evaluate_scene(
                    self.root,
                    WatchTimeState(hour_24=14, minute=minute, second=47, ambient=True),
                )
                self.assertEqual(len(scene.texts), 2)
                cd = scene.texts[1]
                self.assertEqual(cd.text, expected)
                self.assertEqual(cd.family, "overbridge_17_aod")
                self.assertEqual(cd.size, 22.0)
                self.assertEqual(cd.align, "CENTER")
                self.assertAlmostEqual(cd.dial_cx, 204.0, places=1)
                self.assertAlmostEqual(cd.dial_cy, 130.0, places=1)
                self.assertEqual(cd.eff_alpha, 255.0)
                self.assertFalse(cd.uses_second, "AOD Countdown Readout must not depend on [SECOND]")
                for ch in cd.text:
                    self.assertIn(ch, self.font_chars[cd.family])

    def test_countdown_templates_use_integer_round_parameters(self) -> None:
        active_pt = self.root.find(".//PartText[@name='countdown_readout_active']")
        aod_pt = self.root.find(".//PartText[@name='countdown_readout_aod']")
        self.assertIsNotNone(active_pt)
        self.assertIsNotNone(aod_pt)
        assert active_pt is not None and aod_pt is not None

        active_params = [p.attrib["expression"] for p in active_pt.findall(".//Parameter")]
        aod_params = [p.attrib["expression"] for p in aod_pt.findall(".//Parameter")]
        self.assertEqual(active_params, ["round(59 - [MINUTE])", "round(59 - [SECOND])"])
        self.assertEqual(aod_params, ["round(59 - [MINUTE])"])


class TestV11MilestonesAndTrailMarkers(unittest.TestCase):
    """Verify v1.1 film-milestone escalation cues, 5s reset flash, and :15/:30/:45 orbital trail dots."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()

    def _group_alpha(self, group_name: str, state: WatchTimeState) -> float:
        group = self.root.find(f".//Group[@name='{group_name}']")
        self.assertIsNotNone(group, f"Missing <Group name='{group_name}'>")
        assert group is not None
        env = state.to_env()
        alpha = float(group.attrib.get("alpha", "255"))
        for child in group:
            if child.tag == "Transform" and child.attrib.get("target") == "alpha":
                alpha = float(eval_wff_expr(child.attrib["value"], env))
            elif child.tag == "Variant" and state.ambient and child.attrib.get("mode") == "AMBIENT" and child.attrib.get("target") == "alpha":
                alpha = float(child.attrib["value"])
        return alpha

    def test_accumulating_orbital_trail_markers_15_30_45(self) -> None:
        cases = (
            (0, (0, 0, 0)),
            (14, (0, 0, 0)),
            (15, (220, 0, 0)),
            (29, (220, 0, 0)),
            (30, (220, 220, 0)),
            (44, (220, 220, 0)),
            (45, (220, 220, 220)),
            (58, (220, 220, 220)),
            (59, (0, 0, 0)),
        )
        for minute, expected in cases:
            for ambient in (False, True):
                st = WatchTimeState(hour_24=14, minute=minute, second=0, ambient=ambient)
                actual = tuple(
                    int(self._group_alpha(name, st))
                    for name in ("orbital_trail_15", "orbital_trail_30", "orbital_trail_45")
                )
                self.assertEqual(actual, expected, f"Trail mismatch at :{minute:02d} ambient={ambient}")

    def test_milestone_warning_imminent_and_countdown_bar_windows(self) -> None:
        # :44 calm -> :45-:54 warning -> :55-:58 imminent + hot tangent + bar -> :59 clearance + bar
        for minute, exp_15m, exp_5m, exp_bar in (
            (44, 0, 0, 0),
            (45, 255, 0, 0),
            (54, 255, 0, 0),
            (55, 0, 255, 255),
            (58, 0, 255, 255),
            (59, 0, 0, 255),
            (0, 0, 0, 0),
        ):
            st = WatchTimeState(hour_24=14, minute=minute, second=0, ambient=False)
            self.assertEqual(int(self._group_alpha("milestone_15m_warning", st)), exp_15m, f":{minute:02d}")
            self.assertEqual(int(self._group_alpha("milestone_5m_imminent", st)), exp_5m, f":{minute:02d}")
            self.assertEqual(int(self._group_alpha("countdown_imminent_bar", st)), exp_bar, f":{minute:02d}")

        # Verify 1 Hz pulse on :55-:58 reticle in Active and static in AOD
        s56_even = evaluate_scene(self.root, WatchTimeState(hour_24=14, minute=56, second=0, ambient=False))
        s56_odd = evaluate_scene(self.root, WatchTimeState(hour_24=14, minute=56, second=1, ambient=False))
        even_ret = [l for l in s56_even.lines if l.name == "milestone_5m_reticle_active"]
        odd_ret = [l for l in s56_odd.lines if l.name == "milestone_5m_reticle_active"]
        self.assertEqual(len(even_ret), 4)
        self.assertEqual(even_ret[0].eff_alpha, 255.0)
        self.assertEqual(odd_ret[0].eff_alpha, 165.0)

        s56_aod = evaluate_scene(self.root, WatchTimeState(hour_24=14, minute=56, second=1, ambient=True))
        aod_ret = [l for l in s56_aod.lines if l.name == "milestone_5m_reticle_aod"]
        self.assertEqual(len(aod_ret), 4)
        self.assertEqual(aod_ret[0].eff_alpha, 255.0)
        self.assertFalse(aod_ret[0].uses_second)

    def test_top_of_hour_5s_reset_flash_active_only(self) -> None:
        flash_draw = self.root.find(".//PartDraw[@name='milestone_reset_flash_draw']")
        self.assertIsNotNone(flash_draw)
        assert flash_draw is not None
        alpha_expr = flash_draw.find("Transform[@target='alpha']").attrib["value"]

        # Fades smoothly across :00:00..:00:05 and turns off at :00:06 and :01:00
        expected_alphas = [255, 213, 171, 129, 87, 45, 0]
        for sec, exp in enumerate(expected_alphas):
            val = int(eval_wff_expr(alpha_expr, WatchTimeState(hour_24=14, minute=0, second=sec).to_env()))
            self.assertEqual(val, exp, f"Flash alpha mismatch at :00:{sec:02d}")
        self.assertEqual(
            int(eval_wff_expr(alpha_expr, WatchTimeState(hour_24=14, minute=1, second=0).to_env())),
            0,
        )
        # Hidden completely in AOD
        self.assertEqual(
            int(self._group_alpha("milestone_reset_flash_active", WatchTimeState(hour_24=14, minute=0, second=0, ambient=True))),
            0,
        )


if __name__ == "__main__":
    unittest.main()
