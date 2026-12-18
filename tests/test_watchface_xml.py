"""Tests for WFF v2 watchface.xml: BitmapFonts, Orbital Cycle, Clocks, and AOD."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import struct
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
WATCHFACE_XML = REPO_ROOT / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
DRAWABLE_DIR = REPO_ROOT / "app" / "src" / "main" / "res" / "drawable"


def png_dimensions(path: Path) -> tuple[int, int]:
    """Read (width, height) from a PNG IHDR chunk."""
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG: {path}")
    return struct.unpack(">II", header[16:24])


# =============================================================================
# WFF v2 EXPRESSION PARSER & EVALUATOR (STDLIB RECURSIVE-DESCENT)
# =============================================================================
_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(?P<SOURCE>\[[A-Z0-9_.]+\])"
    r"|(?P<NUMBER>\d+(?:\.\d+)?)"
    r"|(?P<OP>==|!=|<=|>=|&&|\|\||[+\-*/%<>?:()!])"
    r"|(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)"
    r")"
)


class _WffExprParser:
    """Strict recursive-descent evaluator for Watch Face Format expressions."""

    def __init__(self, expr: str, env: dict[str, object]) -> None:
        self.expr = expr
        self.env = env
        self.tokens: list[tuple[str, str]] = []
        pos = 0
        while pos < len(expr):
            if expr[pos].isspace():
                pos += 1
                continue
            m = _TOKEN_RE.match(expr, pos)
            if not m:
                raise SyntaxError(f"Unexpected token at {pos} in WFF expression: {expr!r}")
            kind = m.lastgroup
            assert kind is not None
            self.tokens.append((kind, m.group(kind)))
            pos = m.end()
        self.idx = 0

    def _peek(self) -> tuple[str, str] | None:
        return self.tokens[self.idx] if self.idx < len(self.tokens) else None

    def _consume(self, expected_val: str | None = None) -> tuple[str, str]:
        tok = self._peek()
        if tok is None:
            raise SyntaxError(f"Unexpected end of expression: {self.expr!r}")
        if expected_val is not None and tok[1] != expected_val:
            raise SyntaxError(
                f"Expected {expected_val!r}, got {tok[1]!r} in {self.expr!r}"
            )
        self.idx += 1
        return tok

    def parse(self) -> object:
        val = self._parse_ternary()
        if self._peek() is not None:
            raise SyntaxError(
                f"Trailing token {self._peek()!r} in WFF expression: {self.expr!r}"
            )
        return val

    def _parse_ternary(self) -> object:
        cond = self._parse_or()
        if self._peek() == ("OP", "?"):
            self._consume("?")
            true_val = self._parse_ternary()
            self._consume(":")
            false_val = self._parse_ternary()
            return true_val if bool(cond) else false_val
        return cond

    def _parse_or(self) -> object:
        left = self._parse_and()
        while self._peek() == ("OP", "||"):
            self._consume("||")
            right = self._parse_and()
            left = bool(left) or bool(right)
        return left

    def _parse_and(self) -> object:
        left = self._parse_equality()
        while self._peek() == ("OP", "&&"):
            self._consume("&&")
            right = self._parse_equality()
            left = bool(left) and bool(right)
        return left

    def _parse_equality(self) -> object:
        left = self._parse_comparison()
        while self._peek() in (("OP", "=="), ("OP", "!=")):
            _, op = self._consume()
            right = self._parse_comparison()
            left = (left == right) if op == "==" else (left != right)
        return left

    def _parse_comparison(self) -> object:
        left = self._parse_additive()
        while self._peek() in (("OP", "<"), ("OP", "<="), ("OP", ">"), ("OP", ">=")):
            _, op = self._consume()
            right = self._parse_additive()
            if op == "<":
                left = left < right
            elif op == "<=":
                left = left <= right
            elif op == ">":
                left = left > right
            else:
                left = left >= right
        return left

    def _parse_additive(self) -> object:
        left = self._parse_multiplicative()
        while self._peek() in (("OP", "+"), ("OP", "-")):
            _, op = self._consume()
            right = self._parse_multiplicative()
            left = (left + right) if op == "+" else (left - right)
        return left

    def _parse_multiplicative(self) -> object:
        left = self._parse_unary()
        while self._peek() in (("OP", "*"), ("OP", "/"), ("OP", "%")):
            _, op = self._consume()
            right = self._parse_unary()
            if op == "*":
                left = left * right
            elif op == "/":
                left = left / right
            else:
                left = left % right
        return left

    def _parse_unary(self) -> object:
        tok = self._peek()
        if tok == ("OP", "-"):
            self._consume("-")
            return -self._parse_unary()
        if tok == ("OP", "+"):
            self._consume("+")
            return +self._parse_unary()
        if tok == ("OP", "!"):
            self._consume("!")
            return not bool(self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> object:
        tok = self._peek()
        if tok is None:
            raise SyntaxError(f"Unexpected end of expression: {self.expr!r}")
        kind, val = tok
        if kind == "OP" and val == "(":
            self._consume("(")
            inner = self._parse_ternary()
            self._consume(")")
            return inner
        if kind == "NUMBER":
            self._consume()
            return float(val) if "." in val else int(val)
        if kind == "SOURCE":
            self._consume()
            key = val[1:-1]
            if key not in self.env:
                raise KeyError(f"Unknown WFF data source [{key}] in {self.expr!r}")
            return self.env[key]
        if kind == "IDENT":
            self._consume()
            if val == "true":
                return True
            if val == "false":
                return False
            raise SyntaxError(f"Unexpected identifier {val!r} in {self.expr!r}")
        raise SyntaxError(f"Unexpected token {tok!r} in {self.expr!r}")


def eval_wff_expr(expr: str, env: dict[str, object]) -> object:
    """Evaluate a WFF v2 expression string against a data-source dictionary."""
    return _WffExprParser(expr.strip(), env).parse()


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


def _resolve_attrs(
    el: ET.Element, env: dict[str, object], ambient: bool
) -> tuple[dict[str, object], bool]:
    """Compute effective attributes after applying <Transform> and <Variant>."""
    attrs: dict[str, object] = dict(el.attrib)
    uses_second = False
    for child in el:
        if child.tag == "Transform":
            target = child.attrib["target"]
            val_expr = child.attrib["value"]
            if "[SECOND]" in val_expr or "[SECOND_" in val_expr:
                uses_second = True
            attrs[target] = eval_wff_expr(val_expr, env)
        elif child.tag == "Variant":
            if ambient and child.attrib.get("mode") == "AMBIENT":
                target = child.attrib["target"]
                val_str = child.attrib["value"]
                attrs[target] = eval_wff_expr(val_str, env)
    return attrs, uses_second


def _render_template(template_el: ET.Element, env: dict[str, object]) -> tuple[str, bool]:
    """Format a WFF <Template> element using its <Parameter> children."""
    fmt = template_el.text or ""
    params: list[object] = []
    uses_second = False
    for child in template_el:
        if child.tag == "Parameter":
            expr = child.attrib["expression"]
            if "[SECOND]" in expr or "[SECOND_" in expr:
                uses_second = True
            params.append(eval_wff_expr(expr, env))
            if child.tail:
                fmt += child.tail
    formatted = fmt % tuple(params) if params else fmt
    return formatted, uses_second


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
            expr_map: dict[str, str] = {}
            exprs_el = node.find("Expressions")
            if exprs_el is not None:
                for expr_el in exprs_el.findall("Expression"):
                    expr_map[expr_el.attrib["name"]] = (expr_el.text or "").strip()
            matched = False
            for child in node:
                if child.tag == "Compare":
                    expr_text = expr_map[child.attrib["expression"]]
                    if bool(eval_wff_expr(expr_text, env)):
                        for sub in child:
                            walk(sub, ox, oy, parent_alpha, parent_angle, inherited_second)
                        matched = True
                        break
            if not matched:
                default_el = node.find("Default")
                if default_el is not None:
                    for sub in default_el:
                        walk(sub, ox, oy, parent_alpha, parent_angle, inherited_second)
            return

        attrs, own_second = _resolve_attrs(node, env, state.ambient)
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
                    a_attrs, a_sec = _resolve_attrs(child, env, state.ambient)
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
                    l_attrs, l_sec = _resolve_attrs(child, env, state.ambient)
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
            rendered_text, t_sec = _render_template(tmpl_el, env)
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
                self.assertEqual(scene.lines, [])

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
                    self.assertEqual(arc.stroke_color, "#A630BA4A")
                    self.assertAlmostEqual(arc.stroke_thickness, 1.4, places=2)

                    self.assertEqual(len(scene.lines), 1)
                    line = scene.lines[0]
                    # aSafeTop = -2 deg from Rp=48 to Ro=158 about (204, 204)
                    self.assertAlmostEqual(line.dial_x1, 251.97, places=1)
                    self.assertAlmostEqual(line.dial_y1, 202.32, places=1)
                    self.assertAlmostEqual(line.dial_x2, 361.90, places=1)
                    self.assertAlmostEqual(line.dial_y2, 198.49, places=1)
                    self.assertEqual(line.stroke_color, "#A630BA4A")
                    self.assertAlmostEqual(line.stroke_thickness, 1.4, places=2)
                else:
                    self.assertEqual(scene.arcs, [])
                    self.assertEqual(scene.lines, [])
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


if __name__ == "__main__":
    unittest.main()
