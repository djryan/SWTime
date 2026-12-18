"""Tests for Layer 8 Telemetry Slots (<ComplicationSlot>) and composited AOD OPR.

Verifies:
1. WFF v2 schema hygiene and runtime behavior of all 3 <ComplicationSlot> Telemetry Slots
   (Top Bezel Arc, Upper-Left Flank, Upper-Right Flank), including At a Glance LONG_TEXT,
   RANGED_VALUE / GOAL_PROGRESS tactical bars, EMPTY zero-chrome hiding, and dimmed
   text-only AMBIENT collapse.
2. End-to-end 408x408 OLED compositing of actual generated AOD PNG layers, AOD Safe Sector
   <Arc>/<Line> vectors, AOD BitmapFont glyphs, and dimmed AOD Telemetry Slot text across
   all Orbital Cycle phases (:02, :20, :58, :59), asserting circular OPR <= 15.0%.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
WATCHFACE_XML = REPO_ROOT / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
STRINGS_XML = REPO_ROOT / "app" / "src" / "main" / "res" / "values" / "strings.xml"
DRAWABLE_DIR = REPO_ROOT / "app" / "src" / "main" / "res" / "drawable"


# =============================================================================
# EXTENDED WFF v2 EXPRESSION EVALUATOR (STRINGS, NULL, CLAMP)
# =============================================================================
_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(?P<SOURCE>\[[A-Z0-9_.]+\])"
    r"|(?P<STRING>\"[^\"]*\")"
    r"|(?P<NUMBER>\d+(?:\.\d+)?)"
    r"|(?P<OP>==|!=|<=|>=|&&|\|\||[+\-*/%<>?:(),!])"
    r"|(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)"
    r")"
)


class _ComplicationExprParser:
    """Recursive-descent evaluator for WFF v2 expressions (including clamp, null, strings)."""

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
        val = self._parse_ternary(True)
        if self._peek() is not None:
            raise SyntaxError(f"Trailing token {self._peek()!r} in {self.expr!r}")
        return val

    def _parse_ternary(self, active: bool) -> object:
        cond = self._parse_or(active)
        if self._peek() == ("OP", "?"):
            self._consume("?")
            take_true = active and bool(cond)
            true_val = self._parse_ternary(take_true)
            self._consume(":")
            false_val = self._parse_ternary(active and not bool(cond))
            return true_val if take_true else false_val
        return cond

    def _parse_or(self, active: bool) -> object:
        left = self._parse_and(active)
        while self._peek() == ("OP", "||"):
            self._consume("||")
            right = self._parse_and(active and not bool(left))
            left = (bool(left) or bool(right)) if active else False
        return left

    def _parse_and(self, active: bool) -> object:
        left = self._parse_equality(active)
        while self._peek() == ("OP", "&&"):
            self._consume("&&")
            right = self._parse_equality(active and bool(left))
            left = (bool(left) and bool(right)) if active else False
        return left

    def _parse_equality(self, active: bool) -> object:
        left = self._parse_comparison(active)
        while self._peek() in (("OP", "=="), ("OP", "!=")):
            _, op = self._consume()
            right = self._parse_comparison(active)
            if active:
                left = (left == right) if op == "==" else (left != right)
        return left

    def _parse_comparison(self, active: bool) -> object:
        left = self._parse_additive(active)
        while self._peek() in (("OP", "<"), ("OP", "<="), ("OP", ">"), ("OP", ">=")):
            _, op = self._consume()
            right = self._parse_additive(active)
            if active:
                if op == "<":
                    left = left < right
                elif op == "<=":
                    left = left <= right
                elif op == ">":
                    left = left > right
                else:
                    left = left >= right
        return left

    def _parse_additive(self, active: bool) -> object:
        left = self._parse_multiplicative(active)
        while self._peek() in (("OP", "+"), ("OP", "-")):
            _, op = self._consume()
            right = self._parse_multiplicative(active)
            if active:
                left = (left + right) if op == "+" else (left - right)
        return left

    def _parse_multiplicative(self, active: bool) -> object:
        left = self._parse_unary(active)
        while self._peek() in (("OP", "*"), ("OP", "/"), ("OP", "%")):
            _, op = self._consume()
            right = self._parse_unary(active)
            if active:
                if op == "*":
                    left = left * right
                elif op == "/":
                    left = left / right
                else:
                    left = left % right
        return left

    def _parse_unary(self, active: bool) -> object:
        tok = self._peek()
        if tok == ("OP", "-"):
            self._consume("-")
            val = self._parse_unary(active)
            return -val if active else 0
        if tok == ("OP", "+"):
            self._consume("+")
            val = self._parse_unary(active)
            return +val if active else 0
        if tok == ("OP", "!"):
            self._consume("!")
            val = self._parse_unary(active)
            return (not bool(val)) if active else False
        return self._parse_primary(active)

    def _parse_primary(self, active: bool) -> object:
        tok = self._peek()
        if tok is None:
            raise SyntaxError(f"Unexpected end of expression: {self.expr!r}")
        kind, val = tok
        if kind == "OP" and val == "(":
            self._consume("(")
            inner = self._parse_ternary(active)
            self._consume(")")
            return inner
        if kind == "STRING":
            self._consume()
            return val[1:-1]
        if kind == "NUMBER":
            self._consume()
            return float(val) if "." in val else int(val)
        if kind == "SOURCE":
            self._consume()
            key = val[1:-1]
            if not active:
                return 0
            if key not in self.env:
                raise KeyError(f"Unknown WFF data source [{key}] in {self.expr!r}")
            return self.env[key]
        if kind == "IDENT":
            self._consume()
            if val in ("true", "TRUE"):
                return True
            if val in ("false", "FALSE"):
                return False
            if val == "null":
                return None
            if self._peek() == ("OP", "("):
                self._consume("(")
                args: list[object] = []
                if self._peek() != ("OP", ")"):
                    args.append(self._parse_ternary(active))
                    while self._peek() == ("OP", ","):
                        self._consume(",")
                        args.append(self._parse_ternary(active))
                self._consume(")")
                if val == "clamp":
                    if len(args) != 3:
                        raise SyntaxError(f"clamp() expects 3 args in {self.expr!r}")
                    if not active:
                        return 0.0
                    v, lo, hi = float(args[0]), float(args[1]), float(args[2])
                    return max(lo, min(hi, v))
                raise SyntaxError(f"Unsupported WFF function {val!r} in {self.expr!r}")
            raise SyntaxError(f"Unexpected identifier {val!r} in {self.expr!r}")
        raise SyntaxError(f"Unexpected token {tok!r} in {self.expr!r}")


def eval_expr(expr: str, env: dict[str, object]) -> object:
    return _ComplicationExprParser(expr.strip(), env).parse()


@dataclass(frozen=True)
class SlotRenderedImage:
    name: str
    resource: str
    x: float
    y: float
    width: float
    height: float
    tint_color: str
    eff_alpha: float


@dataclass(frozen=True)
class SlotRenderedText:
    name: str
    is_circular: bool
    text: str
    family: str
    size: str
    weight: str
    color: str
    align: str
    ellipsis: str
    x: float
    y: float
    width: float
    height: float
    start_angle: float | None
    end_angle: float | None
    eff_alpha: float


@dataclass(frozen=True)
class SlotRenderedArc:
    name: str
    cx: float
    cy: float
    width: float
    height: float
    start_angle: float
    end_angle: float
    color: str
    thickness: float
    eff_alpha: float


@dataclass(frozen=True)
class SlotRenderedLine:
    name: str
    x1: float
    y1: float
    x2: float
    y2: float
    color: str
    thickness: float
    eff_alpha: float


@dataclass(frozen=True)
class SlotRenderedRect:
    name: str
    x: float
    y: float
    width: float
    height: float
    fill_color: str
    eff_alpha: float


@dataclass
class EvaluatedComplication:
    images: list[SlotRenderedImage]
    texts: list[SlotRenderedText]
    arcs: list[SlotRenderedArc]
    lines: list[SlotRenderedLine]
    rects: list[SlotRenderedRect]

    def total_elements(self) -> int:
        return (
            len(self.images)
            + len(self.texts)
            + len(self.arcs)
            + len(self.lines)
            + len(self.rects)
        )


def _resolve_node_attrs(
    el: ET.Element, env: dict[str, object], ambient: bool
) -> dict[str, object]:
    attrs: dict[str, object] = dict(el.attrib)
    for child in el:
        if child.tag == "Transform":
            attrs[child.attrib["target"]] = eval_expr(child.attrib["value"], env)
        elif child.tag == "Variant":
            if ambient and child.attrib.get("mode") == "AMBIENT":
                attrs[child.attrib["target"]] = eval_expr(child.attrib["value"], env)
    return attrs


def _format_template(tmpl_el: ET.Element, env: dict[str, object]) -> str:
    fmt = tmpl_el.text or ""
    params: list[object] = []
    for child in tmpl_el:
        if child.tag == "Parameter":
            params.append(eval_expr(child.attrib["expression"], env))
            if child.tail:
                fmt += child.tail
    return fmt % tuple(params) if params else fmt


def evaluate_complication_slot(
    root: ET.Element,
    slot_id: str,
    comp_type: str,
    env: dict[str, object],
    *,
    ambient: bool = False,
) -> EvaluatedComplication:
    """Evaluate a <ComplicationSlot> for a given complication type and ambient state."""
    slot = next(
        (s for s in root.findall(".//ComplicationSlot") if s.attrib.get("slotId") == slot_id),
        None,
    )
    if slot is None:
        raise AssertionError(f"ComplicationSlot slotId={slot_id!r} not found in watchface.xml")

    comp = next(
        (c for c in slot.findall("Complication") if c.attrib.get("type") == comp_type),
        None,
    )
    if comp is None:
        raise AssertionError(
            f"<Complication type={comp_type!r}> not found in ComplicationSlot {slot_id!r}"
        )

    out = EvaluatedComplication(images=[], texts=[], arcs=[], lines=[], rects=[])

    def walk(node: ET.Element, ox: float, oy: float, parent_alpha: float) -> None:
        if node.tag == "Condition":
            exprs: dict[str, str] = {}
            exprs_el = node.find("Expressions")
            if exprs_el is not None:
                for e in exprs_el.findall("Expression"):
                    exprs[e.attrib["name"]] = (e.text or "").strip()
            matched = False
            for ch in node:
                if ch.tag == "Compare":
                    if bool(eval_expr(exprs[ch.attrib["expression"]], env)):
                        for sub in ch:
                            walk(sub, ox, oy, parent_alpha)
                        matched = True
                        break
            if not matched:
                default_el = node.find("Default")
                if default_el is not None:
                    for sub in default_el:
                        walk(sub, ox, oy, parent_alpha)
            return

        attrs = _resolve_node_attrs(node, env, ambient)
        own_alpha = float(attrs.get("alpha", 255))
        eff_alpha = parent_alpha * (own_alpha / 255.0)
        if eff_alpha <= 0.0:
            return

        x = ox + float(attrs.get("x", 0))
        y = oy + float(attrs.get("y", 0))

        if node.tag == "Group":
            for ch in node:
                if ch.tag not in ("Transform", "Variant"):
                    walk(ch, x, y, eff_alpha)
        elif node.tag == "PartImage":
            img_el = node.find("Image")
            assert img_el is not None
            out.images.append(
                SlotRenderedImage(
                    name=str(attrs.get("name", "")),
                    resource=img_el.attrib["resource"],
                    x=x,
                    y=y,
                    width=float(attrs["width"]),
                    height=float(attrs["height"]),
                    tint_color=str(attrs.get("tintColor", "")).upper(),
                    eff_alpha=eff_alpha,
                )
            )
        elif node.tag == "PartText":
            tc = node.find("TextCircular")
            tx = node.find("Text")
            text_container = tc if tc is not None else tx
            assert text_container is not None
            font_el = text_container.find("Font")
            assert font_el is not None
            tmpl_el = font_el.find("Template")
            if tmpl_el is not None:
                rendered = _format_template(tmpl_el, env)
            else:
                rendered = (font_el.text or "").strip()
            out.texts.append(
                SlotRenderedText(
                    name=str(attrs.get("name", "")),
                    is_circular=(tc is not None),
                    text=rendered,
                    family=font_el.attrib["family"],
                    size=font_el.attrib["size"],
                    weight=font_el.attrib.get("weight", "NORMAL"),
                    color=font_el.attrib.get("color", "").upper(),
                    align=text_container.attrib.get("align", "CENTER"),
                    ellipsis=text_container.attrib.get("ellipsis", "FALSE"),
                    x=x,
                    y=y,
                    width=float(attrs["width"]),
                    height=float(attrs["height"]),
                    start_angle=float(tc.attrib["startAngle"]) if tc is not None else None,
                    end_angle=float(tc.attrib["endAngle"]) if tc is not None else None,
                    eff_alpha=eff_alpha,
                )
            )
        elif node.tag == "PartDraw":
            pname = str(attrs.get("name", "PartDraw"))
            for ch in node:
                if ch.tag == "Arc":
                    a = _resolve_node_attrs(ch, env, ambient)
                    stroke = ch.find("Stroke")
                    assert stroke is not None
                    out.arcs.append(
                        SlotRenderedArc(
                            name=pname,
                            cx=x + float(a["centerX"]),
                            cy=y + float(a["centerY"]),
                            width=float(a["width"]),
                            height=float(a["height"]),
                            start_angle=float(a["startAngle"]),
                            end_angle=float(a["endAngle"]),
                            color=stroke.attrib["color"].upper(),
                            thickness=float(stroke.attrib["thickness"]),
                            eff_alpha=eff_alpha,
                        )
                    )
                elif ch.tag == "Line":
                    l = _resolve_node_attrs(ch, env, ambient)
                    stroke = ch.find("Stroke")
                    assert stroke is not None
                    out.lines.append(
                        SlotRenderedLine(
                            name=pname,
                            x1=x + float(l["startX"]),
                            y1=y + float(l["startY"]),
                            x2=x + float(l["endX"]),
                            y2=y + float(l["endY"]),
                            color=stroke.attrib["color"].upper(),
                            thickness=float(stroke.attrib["thickness"]),
                            eff_alpha=eff_alpha,
                        )
                    )
                elif ch.tag == "Rectangle":
                    r = _resolve_node_attrs(ch, env, ambient)
                    fill = ch.find("Fill")
                    assert fill is not None
                    out.rects.append(
                        SlotRenderedRect(
                            name=pname,
                            x=x + float(r["x"]),
                            y=y + float(r["y"]),
                            width=float(r["width"]),
                            height=float(r["height"]),
                            fill_color=fill.attrib["color"].upper(),
                            eff_alpha=eff_alpha,
                        )
                    )

    for child in comp:
        walk(child, 0.0, 0.0, 255.0)
    return out


class TestTopBezelArcTelemetrySlot(unittest.TestCase):
    """Slice 1: Layer 8 Slot 1 (Top Bezel Arc) geometry, At a Glance, EMPTY, and AOD."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()
        strings_root = ET.parse(STRINGS_XML).getroot()
        cls.string_names = {s.attrib["name"] for s in strings_root.findall("string")}

    def test_slot_1_declaration_bounding_arc_and_default_policy(self) -> None:
        slot = next(
            (s for s in self.root.findall(".//ComplicationSlot") if s.attrib.get("slotId") == "1"),
            None,
        )
        self.assertIsNotNone(slot, "Slot 1 (Top Bezel Arc) must exist in watchface.xml")
        assert slot is not None

        self.assertEqual(slot.attrib.get("isCustomizable"), "TRUE")
        display_name = slot.attrib.get("displayName", "")
        self.assertEqual(display_name, "@string/slot_top_bezel_name")
        self.assertIn(display_name.removeprefix("@string/"), self.string_names)
        self.assertEqual(
            slot.attrib.get("supportedTypes"),
            "LONG_TEXT SHORT_TEXT MONOCHROMATIC_IMAGE EMPTY",
        )
        self.assertEqual(
            (slot.attrib.get("x"), slot.attrib.get("y"), slot.attrib.get("width"), slot.attrib.get("height")),
            ("0", "0", "408", "408"),
        )

        arc = slot.find("BoundingArc")
        self.assertIsNotNone(arc, "Slot 1 must declare <BoundingArc>")
        assert arc is not None
        self.assertEqual(float(arc.attrib["centerX"]), 204.0)
        self.assertEqual(float(arc.attrib["centerY"]), 204.0)
        self.assertEqual(float(arc.attrib["width"]), 362.0)   # 2 * r(181)
        self.assertEqual(float(arc.attrib["height"]), 362.0)
        self.assertEqual(float(arc.attrib["thickness"]), 28.0)
        self.assertEqual(float(arc.attrib["startAngle"]), -52.0)
        self.assertEqual(float(arc.attrib["endAngle"]), 52.0)
        self.assertEqual(arc.attrib.get("direction"), "CLOCKWISE")
        self.assertIn(arc.attrib.get("isRoundEdge", "FALSE"), ("TRUE", "FALSE"))

        policy = slot.find("DefaultProviderPolicy")
        self.assertIsNotNone(policy)
        assert policy is not None
        self.assertEqual(policy.attrib.get("defaultSystemProvider"), "DATE")
        self.assertEqual(policy.attrib.get("defaultSystemProviderType"), "SHORT_TEXT")

        # Zero stray visual elements directly under <ComplicationSlot> (all chrome must hide in EMPTY)
        for child in slot:
            self.assertIn(
                child.tag,
                ("BoundingArc", "DefaultProviderPolicy", "Complication"),
                f"Unexpected direct child <{child.tag}> inside Slot 1 (would leak into EMPTY)",
            )

    def test_slot_1_long_text_at_a_glance_short_text_empty_and_aod(self) -> None:
        # LONG_TEXT with Title + Text (At a Glance)
        env_title = {
            "COMPLICATION.TITLE": "3:00 PM",
            "COMPLICATION.TEXT": "DESIGN REVIEW",
            "COMPLICATION.MONOCHROMATIC_IMAGE": "icon_calendar",
        }
        active_long = evaluate_complication_slot(self.root, "1", "LONG_TEXT", env_title, ambient=False)
        self.assertEqual(len(active_long.texts), 1)
        t = active_long.texts[0]
        self.assertTrue(t.is_circular)
        self.assertEqual(t.text, "3:00 PM · DESIGN REVIEW")
        self.assertEqual(t.family, "SYNC_TO_DEVICE")
        self.assertEqual(t.weight, "BOLD")
        self.assertEqual(t.ellipsis, "TRUE")
        self.assertEqual(t.color, "#FFEDE0C8")
        # Integer font size for strict WFF v2 XSD compatibility (17px within 16.5-19px band)
        self.assertTrue(t.size.isdigit(), f"<Font size={t.size!r}> must be integer in WFF v2 XSD")
        self.assertEqual(int(t.size), 17)
        self.assertEqual(len(active_long.images), 1)
        self.assertEqual(active_long.images[0].resource, "[COMPLICATION.MONOCHROMATIC_IMAGE]")
        self.assertEqual(active_long.images[0].tint_color, "#FFF0802A")
        self.assertEqual(len(active_long.arcs), 1)
        self.assertAlmostEqual(active_long.arcs[0].width, 338.0, places=1)  # r = 169 inner arc

        # LONG_TEXT without Title -> clean fallback to TEXT only
        env_no_title = {
            "COMPLICATION.TITLE": "",
            "COMPLICATION.TEXT": "68° CLEAR",
            "COMPLICATION.MONOCHROMATIC_IMAGE": "icon_weather",
        }
        active_no_title = evaluate_complication_slot(self.root, "1", "LONG_TEXT", env_no_title, ambient=False)
        self.assertEqual(len(active_no_title.texts), 1)
        self.assertEqual(active_no_title.texts[0].text, "68° CLEAR")

        # LONG_TEXT in AMBIENT -> dimmed #867F74 curved text ONLY (no icon, no inner arc)
        aod_long = evaluate_complication_slot(self.root, "1", "LONG_TEXT", env_title, ambient=True)
        self.assertEqual(len(aod_long.texts), 1)
        self.assertTrue(aod_long.texts[0].is_circular)
        self.assertEqual(aod_long.texts[0].text, "3:00 PM · DESIGN REVIEW")
        self.assertEqual(aod_long.texts[0].color, "#FF867F74")
        self.assertEqual(aod_long.images, [], "Slot 1 icon must be hidden in AMBIENT")
        self.assertEqual(aod_long.arcs, [], "Slot 1 inner arc must be hidden in AMBIENT")

        # SHORT_TEXT (DATE) Active vs AMBIENT
        env_date = {
            "COMPLICATION.TITLE": "FRI",
            "COMPLICATION.TEXT": "DEC 18",
            "COMPLICATION.MONOCHROMATIC_IMAGE": "icon_date",
        }
        active_short = evaluate_complication_slot(self.root, "1", "SHORT_TEXT", env_date, ambient=False)
        self.assertEqual(len(active_short.texts), 1)
        self.assertTrue(active_short.texts[0].is_circular)
        self.assertEqual(active_short.texts[0].text, "FRI DEC 18")
        self.assertEqual(int(active_short.texts[0].size), 18)
        self.assertEqual(active_short.texts[0].color, "#FFEDE0C8")
        self.assertEqual(len(active_short.arcs), 1)

        aod_short = evaluate_complication_slot(self.root, "1", "SHORT_TEXT", env_date, ambient=True)
        self.assertEqual(len(aod_short.texts), 1)
        self.assertEqual(aod_short.texts[0].color, "#FF867F74")
        self.assertEqual(aod_short.images, [])
        self.assertEqual(aod_short.arcs, [])

        # MONOCHROMATIC_IMAGE Active vs AMBIENT
        active_mono = evaluate_complication_slot(self.root, "1", "MONOCHROMATIC_IMAGE", env_date, ambient=False)
        self.assertEqual(len(active_mono.images), 1)
        self.assertEqual(active_mono.images[0].tint_color, "#FFF0802A")
        aod_mono = evaluate_complication_slot(self.root, "1", "MONOCHROMATIC_IMAGE", env_date, ambient=True)
        self.assertEqual(aod_mono.total_elements(), 0)

        # EMPTY -> zero chrome, zero elements in both Active and AMBIENT
        self.assertEqual(evaluate_complication_slot(self.root, "1", "EMPTY", {}, ambient=False).total_elements(), 0)
        self.assertEqual(evaluate_complication_slot(self.root, "1", "EMPTY", {}, ambient=True).total_elements(), 0)


class TestFlankTelemetrySlotsAndLayer8Hygiene(unittest.TestCase):
    """Slice 2: Slots 2 & 3 (Upper-Left & Upper-Right Flanks) and Layer 8 WFF hygiene."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(WATCHFACE_XML).getroot()
        strings_root = ET.parse(STRINGS_XML).getroot()
        cls.string_names = {s.attrib["name"] for s in strings_root.findall("string")}

    def test_slots_2_and_3_declarations_bounding_boxes_and_defaults(self) -> None:
        specs = (
            ("2", "@string/slot_upper_left_flank_name", ("48", "126", "72", "50"), "WATCH_BATTERY", "RANGED_VALUE"),
            ("3", "@string/slot_upper_right_flank_name", ("288", "126", "72", "50"), "STEP_COUNT", "SHORT_TEXT"),
        )
        for slot_id, exp_display, exp_box, exp_provider, exp_type in specs:
            with self.subTest(slot_id=slot_id):
                slot = next(
                    (s for s in self.root.findall(".//ComplicationSlot") if s.attrib.get("slotId") == slot_id),
                    None,
                )
                self.assertIsNotNone(slot, f"Slot {slot_id} must exist in watchface.xml")
                assert slot is not None
                self.assertEqual(slot.attrib.get("isCustomizable"), "TRUE")
                self.assertEqual(slot.attrib.get("displayName"), exp_display)
                self.assertIn(exp_display.removeprefix("@string/"), self.string_names)
                self.assertEqual(
                    (slot.attrib.get("x"), slot.attrib.get("y"), slot.attrib.get("width"), slot.attrib.get("height")),
                    exp_box,
                )
                self.assertEqual(
                    slot.attrib.get("supportedTypes"),
                    "SHORT_TEXT RANGED_VALUE GOAL_PROGRESS MONOCHROMATIC_IMAGE EMPTY",
                )

                bbox = slot.find("BoundingBox")
                self.assertIsNotNone(bbox, f"Slot {slot_id} must declare <BoundingBox>")
                assert bbox is not None
                self.assertEqual(
                    (float(bbox.attrib["x"]), float(bbox.attrib["y"]), float(bbox.attrib["width"]), float(bbox.attrib["height"])),
                    (0.0, 0.0, 72.0, 50.0),
                )

                policy = slot.find("DefaultProviderPolicy")
                self.assertIsNotNone(policy)
                assert policy is not None
                self.assertEqual(policy.attrib.get("defaultSystemProvider"), exp_provider)
                self.assertEqual(policy.attrib.get("defaultSystemProviderType"), exp_type)

                for child in slot:
                    self.assertIn(
                        child.tag,
                        ("BoundingBox", "DefaultProviderPolicy", "Complication"),
                        f"Direct child <{child.tag}> in Slot {slot_id} would leak chrome into EMPTY",
                    )

    def test_slots_2_and_3_ranged_goal_short_mono_empty_and_aod_behavior(self) -> None:
        slot_bar_colors = (("2", "#FFF0802A", 2.0), ("3", "#FF30BA4A", 70.0))
        for slot_id, exp_bar_color, exp_bracket_x in slot_bar_colors:
            with self.subTest(slot_id=slot_id):
                # RANGED_VALUE at 84% (0..100)
                env_ranged = {
                    "COMPLICATION.TEXT": "84%",
                    "COMPLICATION.MONOCHROMATIC_IMAGE": "icon_battery",
                    "COMPLICATION.RANGED_VALUE_VALUE": 84.0,
                    "COMPLICATION.RANGED_VALUE_MIN": 0.0,
                    "COMPLICATION.RANGED_VALUE_MAX": 100.0,
                }
                act_ranged = evaluate_complication_slot(self.root, slot_id, "RANGED_VALUE", env_ranged, ambient=False)
                self.assertEqual(len(act_ranged.texts), 1)
                self.assertEqual(act_ranged.texts[0].text, "84%")
                self.assertEqual(act_ranged.texts[0].family, "SYNC_TO_DEVICE")
                self.assertEqual(act_ranged.texts[0].weight, "BOLD")
                self.assertEqual(int(act_ranged.texts[0].size), 19)
                self.assertEqual(act_ranged.texts[0].color, "#FFEFE2CC")
                self.assertEqual(len(act_ranged.images), 1)
                self.assertEqual((act_ranged.images[0].width, act_ranged.images[0].height), (16.0, 16.0))
                self.assertEqual(act_ranged.images[0].tint_color, "#FFD89B5E")
                self.assertEqual(len(act_ranged.lines), 3, "Outer hairline bracket should have 3 segments")
                self.assertTrue(
                    any(l.x1 == exp_bracket_x and l.x2 == exp_bracket_x for l in act_ranged.lines),
                    f"Slot {slot_id} bracket spine must sit at local x={exp_bracket_x}",
                )
                bar_fills = [r for r in act_ranged.rects if r.fill_color == exp_bar_color]
                self.assertEqual(len(bar_fills), 1)
                self.assertAlmostEqual(bar_fills[0].width, 54.0 * 0.84, places=3)
                self.assertEqual(bar_fills[0].height, 4.0)

                # RANGED_VALUE clamp & zero-denominator guard
                env_zero_span = dict(env_ranged, **{"COMPLICATION.RANGED_VALUE_MIN": 50.0, "COMPLICATION.RANGED_VALUE_MAX": 50.0})
                act_zero = evaluate_complication_slot(self.root, slot_id, "RANGED_VALUE", env_zero_span, ambient=False)
                bar_zero = next(r for r in act_zero.rects if r.fill_color == exp_bar_color)
                self.assertEqual(bar_zero.width, 0.0)

                # GOAL_PROGRESS at 6400 / 10000 and over-goal 14000 / 10000 (clamped to 54px)
                env_goal = {
                    "COMPLICATION.TEXT": "6.4K",
                    "COMPLICATION.MONOCHROMATIC_IMAGE": "icon_steps",
                    "COMPLICATION.GOAL_PROGRESS_VALUE": 6400.0,
                    "COMPLICATION.GOAL_PROGRESS_TARGET_VALUE": 10000.0,
                }
                act_goal = evaluate_complication_slot(self.root, slot_id, "GOAL_PROGRESS", env_goal, ambient=False)
                goal_bar = next(r for r in act_goal.rects if r.fill_color == exp_bar_color)
                self.assertAlmostEqual(goal_bar.width, 54.0 * 0.64, places=3)

                env_over = dict(env_goal, **{"COMPLICATION.GOAL_PROGRESS_VALUE": 14000.0})
                act_over = evaluate_complication_slot(self.root, slot_id, "GOAL_PROGRESS", env_over, ambient=False)
                over_bar = next(r for r in act_over.rects if r.fill_color == exp_bar_color)
                self.assertAlmostEqual(over_bar.width, 54.0, places=3)

                # SHORT_TEXT (no bar, has bracket + icon + 19 bold text)
                act_short = evaluate_complication_slot(self.root, slot_id, "SHORT_TEXT", env_goal, ambient=False)
                self.assertEqual(len(act_short.texts), 1)
                self.assertEqual(act_short.rects, [])
                self.assertEqual(len(act_short.lines), 3)
                self.assertEqual(len(act_short.images), 1)

                # MONOCHROMATIC_IMAGE Active vs AMBIENT
                act_mono = evaluate_complication_slot(self.root, slot_id, "MONOCHROMATIC_IMAGE", env_goal, ambient=False)
                self.assertEqual(len(act_mono.images), 1)
                self.assertEqual(len(act_mono.lines), 3)
                aod_mono = evaluate_complication_slot(self.root, slot_id, "MONOCHROMATIC_IMAGE", env_goal, ambient=True)
                self.assertEqual(aod_mono.total_elements(), 0)

                # AMBIENT collapse on SHORT_TEXT, RANGED_VALUE, GOAL_PROGRESS -> dimmed #847D72 text ONLY
                for comp_type, env in (
                    ("SHORT_TEXT", env_goal),
                    ("RANGED_VALUE", env_ranged),
                    ("GOAL_PROGRESS", env_goal),
                ):
                    aod = evaluate_complication_slot(self.root, slot_id, comp_type, env, ambient=True)
                    self.assertEqual(len(aod.texts), 1)
                    self.assertEqual(aod.texts[0].color, "#FF847D72")
                    self.assertEqual(int(aod.texts[0].size), 19)
                    # Centered vertically inside 50px tall bay: y + height/2 == 25.0
                    self.assertAlmostEqual(aod.texts[0].y + aod.texts[0].height * 0.5, 25.0, places=1)
                    self.assertEqual(aod.images, [], f"Slot {slot_id} {comp_type} icon must hide in AMBIENT")
                    self.assertEqual(aod.lines, [], f"Slot {slot_id} {comp_type} bracket must hide in AMBIENT")
                    self.assertEqual(aod.rects, [], f"Slot {slot_id} {comp_type} bar must hide in AMBIENT")

                # EMPTY -> zero chrome, zero elements in both Active and AMBIENT
                self.assertEqual(evaluate_complication_slot(self.root, slot_id, "EMPTY", {}, ambient=False).total_elements(), 0)
                self.assertEqual(evaluate_complication_slot(self.root, slot_id, "EMPTY", {}, ambient=True).total_elements(), 0)

    def test_layer_8_scene_order_integer_font_sizes_uppercase_booleans_and_zero_seconds(self) -> None:
        scene = self.root.find("Scene")
        assert scene is not None
        top_tags = [child.tag for child in scene]
        slot_indices = [i for i, tag in enumerate(top_tags) if tag == "ComplicationSlot"]
        self.assertEqual(len(slot_indices), 3, "Scene must declare exactly 3 ComplicationSlots")
        self.assertEqual(
            slot_indices,
            [len(top_tags) - 3, len(top_tags) - 2, len(top_tags) - 1],
            "Layer 8 ComplicationSlots must be last in <Scene> for top-of-stack hit testing",
        )

        for slot in scene.findall("ComplicationSlot"):
            raw_xml = ET.tostring(slot, encoding="unicode")
            self.assertNotIn("[SECOND", raw_xml, "Layer 8 Telemetry Slots must not depend on [SECOND]")
            for el in slot.iter():
                if el.tag == "Font":
                    size_str = el.attrib.get("size", "")
                    self.assertTrue(size_str.isdigit(), f"<Font size={size_str!r}> must be integer for WFF v2 XSD")
                for bool_attr in ("isCustomizable", "isRoundEdge", "ellipsis"):
                    if bool_attr in el.attrib:
                        self.assertIn(
                            el.attrib[bool_attr],
                            ("TRUE", "FALSE"),
                            f"{bool_attr}={el.attrib[bool_attr]!r} must be uppercase TRUE/FALSE for WFF v2 XSD",
                        )


# =============================================================================
# END-TO-END 408x408 AOD COMPOSITOR & CIRCULAR OPR MEASUREMENT
# =============================================================================
# Bold sans-serif vector stroke glyphs in normalized (0..1, 0..1) glyph cell
# for conservative AOD Telemetry Slot rasterization (Roboto Bold density).
_STROKE_GLYPHS: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    "0": ((0.15, 0.05, 0.85, 0.05), (0.85, 0.05, 0.85, 0.95), (0.85, 0.95, 0.15, 0.95), (0.15, 0.95, 0.15, 0.05)),
    "1": ((0.30, 0.18, 0.55, 0.05), (0.55, 0.05, 0.55, 0.95), (0.25, 0.95, 0.85, 0.95)),
    "2": ((0.15, 0.20, 0.85, 0.05), (0.85, 0.05, 0.85, 0.45), (0.85, 0.45, 0.15, 0.95), (0.15, 0.95, 0.85, 0.95)),
    "3": ((0.15, 0.05, 0.85, 0.05), (0.85, 0.05, 0.85, 0.95), (0.25, 0.50, 0.85, 0.50), (0.15, 0.95, 0.85, 0.95)),
    "4": ((0.15, 0.05, 0.15, 0.55), (0.15, 0.55, 0.85, 0.55), (0.72, 0.05, 0.72, 0.95)),
    "5": ((0.85, 0.05, 0.15, 0.05), (0.15, 0.05, 0.15, 0.48), (0.15, 0.48, 0.85, 0.48), (0.85, 0.48, 0.85, 0.95), (0.85, 0.95, 0.15, 0.95)),
    "6": ((0.85, 0.05, 0.15, 0.05), (0.15, 0.05, 0.15, 0.95), (0.15, 0.95, 0.85, 0.95), (0.85, 0.95, 0.85, 0.50), (0.85, 0.50, 0.15, 0.50)),
    "7": ((0.15, 0.05, 0.85, 0.05), (0.85, 0.05, 0.40, 0.95)),
    "8": ((0.15, 0.05, 0.85, 0.05), (0.85, 0.05, 0.85, 0.95), (0.85, 0.95, 0.15, 0.95), (0.15, 0.95, 0.15, 0.05), (0.15, 0.50, 0.85, 0.50)),
    "9": ((0.15, 0.05, 0.85, 0.05), (0.85, 0.05, 0.85, 0.95), (0.15, 0.05, 0.15, 0.50), (0.15, 0.50, 0.85, 0.50), (0.15, 0.95, 0.85, 0.95)),
    "A": ((0.10, 0.95, 0.50, 0.05), (0.50, 0.05, 0.90, 0.95), (0.25, 0.62, 0.75, 0.62)),
    "C": ((0.85, 0.12, 0.15, 0.12), (0.15, 0.12, 0.15, 0.88), (0.15, 0.88, 0.85, 0.88)),
    "D": ((0.15, 0.05, 0.15, 0.95), (0.15, 0.05, 0.68, 0.05), (0.68, 0.05, 0.88, 0.30), (0.88, 0.30, 0.88, 0.70), (0.88, 0.70, 0.68, 0.95), (0.68, 0.95, 0.15, 0.95)),
    "E": ((0.15, 0.05, 0.15, 0.95), (0.15, 0.05, 0.85, 0.05), (0.15, 0.50, 0.72, 0.50), (0.15, 0.95, 0.85, 0.95)),
    "F": ((0.15, 0.05, 0.15, 0.95), (0.15, 0.05, 0.85, 0.05), (0.15, 0.50, 0.72, 0.50)),
    "G": ((0.85, 0.10, 0.15, 0.10), (0.15, 0.10, 0.15, 0.90), (0.15, 0.90, 0.85, 0.90), (0.85, 0.90, 0.85, 0.52), (0.85, 0.52, 0.50, 0.52)),
    "I": ((0.25, 0.05, 0.75, 0.05), (0.50, 0.05, 0.50, 0.95), (0.25, 0.95, 0.75, 0.95)),
    "K": ((0.15, 0.05, 0.15, 0.95), (0.85, 0.05, 0.18, 0.52), (0.35, 0.42, 0.88, 0.95)),
    "M": ((0.10, 0.95, 0.10, 0.05), (0.10, 0.05, 0.50, 0.58), (0.50, 0.58, 0.90, 0.05), (0.90, 0.05, 0.90, 0.95)),
    "N": ((0.15, 0.95, 0.15, 0.05), (0.15, 0.05, 0.85, 0.95), (0.85, 0.95, 0.85, 0.05)),
    "P": ((0.15, 0.95, 0.15, 0.05), (0.15, 0.05, 0.80, 0.05), (0.80, 0.05, 0.80, 0.52), (0.80, 0.52, 0.15, 0.52)),
    "R": ((0.15, 0.95, 0.15, 0.05), (0.15, 0.05, 0.80, 0.05), (0.80, 0.05, 0.80, 0.50), (0.80, 0.50, 0.15, 0.50), (0.50, 0.50, 0.86, 0.95)),
    "S": ((0.85, 0.08, 0.15, 0.08), (0.15, 0.08, 0.15, 0.48), (0.15, 0.48, 0.85, 0.48), (0.85, 0.48, 0.85, 0.92), (0.85, 0.92, 0.15, 0.92)),
    "V": ((0.12, 0.05, 0.50, 0.95), (0.50, 0.95, 0.88, 0.05)),
    "W": ((0.08, 0.05, 0.28, 0.95), (0.28, 0.95, 0.50, 0.35), (0.50, 0.35, 0.72, 0.95), (0.72, 0.95, 0.92, 0.05)),
    ":": ((0.50, 0.28, 0.50, 0.34), (0.50, 0.68, 0.50, 0.74)),
    ".": ((0.50, 0.84, 0.50, 0.92),),
    "·": ((0.50, 0.48, 0.50, 0.54),),
    "%": ((0.15, 0.90, 0.85, 0.10), (0.22, 0.20, 0.30, 0.28), (0.70, 0.72, 0.78, 0.80)),
    " ": (),
}


def _composite_rotated_rgba(
    canvas: object,
    rgba: bytes,
    sw: int,
    sh: int,
    dial_x: float,
    dial_y: float,
    angle_deg: float,
    alpha_scale: float,
    pivot_x: float = 204.0,
    pivot_y: float = 204.0,
) -> None:
    """Composite an RGBA bitmap onto 408x408 canvas, rotating about (pivot_x, pivot_y)."""
    blend = canvas.blend_pixel  # type: ignore[attr-defined]
    if abs(angle_deg) < 1e-6:
        dx = int(round(dial_x))
        dy = int(round(dial_y))
        x0 = max(0, -dx)
        y0 = max(0, -dy)
        x1 = min(sw, canvas.width - dx)  # type: ignore[attr-defined]
        y1 = min(sh, canvas.height - dy)  # type: ignore[attr-defined]
        for sy in range(y0, y1):
            row = sy * sw * 4
            ty = sy + dy
            for sx in range(x0, x1):
                i = row + sx * 4
                sa = rgba[i + 3]
                if sa:
                    blend(sx + dx, ty, rgba[i], rgba[i + 1], rgba[i + 2], (sa / 255.0) * alpha_scale)
        return

    # Inverse-map rotated bounding box in dial coordinates around (pivot_x, pivot_y)
    rad = math.radians(angle_deg)
    ca = math.cos(rad)
    sa_sin = math.sin(rad)
    corners = (
        (dial_x, dial_y),
        (dial_x + sw, dial_y),
        (dial_x, dial_y + sh),
        (dial_x + sw, dial_y + sh),
    )
    rot_xs: list[float] = []
    rot_ys: list[float] = []
    for cx0, cy0 in corners:
        rx = cx0 - pivot_x
        ry = cy0 - pivot_y
        rot_xs.append(pivot_x + rx * ca - ry * sa_sin)
        rot_ys.append(pivot_y + rx * sa_sin + ry * ca)
    bx0 = max(0, int(math.floor(min(rot_xs))) - 1)
    by0 = max(0, int(math.floor(min(rot_ys))) - 1)
    bx1 = min(canvas.width - 1, int(math.ceil(max(rot_xs))) + 1)  # type: ignore[attr-defined]
    by1 = min(canvas.height - 1, int(math.ceil(max(rot_ys))) + 1)  # type: ignore[attr-defined]

    for py in range(by0, by1 + 1):
        dy_p = (py + 0.5) - pivot_y
        for px in range(bx0, bx1 + 1):
            dx_p = (px + 0.5) - pivot_x
            # Inverse rotation by -angle_deg
            src_dial_x = pivot_x + dx_p * ca + dy_p * sa_sin
            src_dial_y = pivot_y - dx_p * sa_sin + dy_p * ca
            sx = int(math.floor(src_dial_x - dial_x))
            sy = int(math.floor(src_dial_y - dial_y))
            if 0 <= sx < sw and 0 <= sy < sh:
                i = (sy * sw + sx) * 4
                a = rgba[i + 3]
                if a:
                    blend(px, py, rgba[i], rgba[i + 1], rgba[i + 2], (a / 255.0) * alpha_scale)


def _rasterize_straight_text(
    canvas: object,
    text: str,
    cx: float,
    cy: float,
    font_size: float,
    color: str,
) -> None:
    """Rasterize bold stroke text centered at (cx, cy) onto canvas."""
    cap_h = font_size * 0.74
    glyph_w = font_size * 0.54
    advance = font_size * 0.62
    stroke_w = max(1.6, font_size * 0.145)
    total_w = len(text) * advance - (advance - glyph_w) if text else 0.0
    x0 = cx - total_w * 0.5
    y0 = cy - cap_h * 0.5
    for idx, ch in enumerate(text.upper()):
        segs = _STROKE_GLYPHS.get(ch, _STROKE_GLYPHS["8"])
        gx = x0 + idx * advance
        for sx1, sy1, sx2, sy2 in segs:
            canvas.draw_line(  # type: ignore[attr-defined]
                gx + sx1 * glyph_w,
                y0 + sy1 * cap_h,
                gx + sx2 * glyph_w,
                y0 + sy2 * cap_h,
                stroke_w,
                color,
                cap="round",
            )


def _rasterize_curved_text(
    canvas: object,
    text: str,
    cx: float,
    cy: float,
    radius: float,
    start_angle_wff: float,
    end_angle_wff: float,
    font_size: float,
    color: str,
) -> None:
    """Rasterize bold stroke text curved clockwise along an arc (WFF 0 deg = 12:00)."""
    cap_h = font_size * 0.74
    glyph_w = font_size * 0.52
    advance_px = font_size * 0.60
    stroke_w = max(1.5, font_size * 0.145)
    span_deg = end_angle_wff - start_angle_wff
    max_arc_px = math.radians(span_deg) * radius
    chars = list(text.upper())
    max_chars = max(1, int(max_arc_px // advance_px))
    if len(chars) > max_chars:
        chars = chars[: max_chars - 1] + ["."]

    total_arc_deg = math.degrees((len(chars) * advance_px) / radius)
    mid_deg = (start_angle_wff + end_angle_wff) * 0.5
    cur_deg = mid_deg - total_arc_deg * 0.5 + math.degrees((advance_px * 0.5) / radius)

    for ch in chars:
        segs = _STROKE_GLYPHS.get(ch, _STROKE_GLYPHS["8"])
        trig_rad = math.radians(cur_deg - 90.0)
        # Unit radial outward (ux, uy) and clockwise tangent (tx, ty)
        ux, uy = math.cos(trig_rad), math.sin(trig_rad)
        tx, ty = -uy, ux
        gx = cx + radius * ux
        gy = cy + radius * uy
        for sx1, sy1, sx2, sy2 in segs:
            lx1, ly1 = (sx1 - 0.5) * glyph_w, (0.5 - sy1) * cap_h
            lx2, ly2 = (sx2 - 0.5) * glyph_w, (0.5 - sy2) * cap_h
            canvas.draw_line(  # type: ignore[attr-defined]
                gx + lx1 * tx + ly1 * ux,
                gy + lx1 * ty + ly1 * uy,
                gx + lx2 * tx + ly2 * ux,
                gy + lx2 * ty + ly2 * uy,
                stroke_w,
                color,
                cap="round",
            )
        cur_deg += math.degrees(advance_px / radius)


def measure_circular_opr(canvas: object, cx: float = 204.0, cy: float = 204.0, radius: float = 204.0) -> tuple[float, float]:
    """Compute Wear OS circular AMOLED OPR (%) and lit-pixel fraction (%) inside radius."""
    buf = canvas.buf  # type: ignore[attr-defined]
    w = canvas.width  # type: ignore[attr-defined]
    h = canvas.height  # type: ignore[attr-defined]
    r2 = radius * radius
    subpixel_sum = 0
    lit_pixels = 0
    total_pixels = 0
    for y in range(h):
        dy = (y + 0.5) - cy
        dy2 = dy * dy
        row = y * w * 4
        for x in range(w):
            dx = (x + 0.5) - cx
            if dx * dx + dy2 <= r2:
                total_pixels += 1
                i = row + x * 4
                r, g, b = buf[i], buf[i + 1], buf[i + 2]
                s = r + g + b
                if s:
                    subpixel_sum += s
                    lit_pixels += 1
    opr_pct = (subpixel_sum / (3.0 * 255.0 * total_pixels)) * 100.0
    lit_pct = (lit_pixels / total_pixels) * 100.0
    return opr_pct, lit_pct


class TestEndToEndAodOprCompositor(unittest.TestCase):
    """Slice 3: Composite actual AOD PNGs + vectors + glyphs + Telemetry Slots and assert OPR <= 15%."""

    @classmethod
    def setUpClass(cls) -> None:
        from tests.test_assets import decode_png
        from tests.test_watchface_xml import WatchTimeState, evaluate_scene
        from tools import generate_assets as ga

        cls.root = ET.parse(WATCHFACE_XML).getroot()
        cls.decode_png = staticmethod(decode_png)
        cls.WatchTimeState = WatchTimeState
        cls.evaluate_scene = staticmethod(evaluate_scene)
        cls.Canvas = ga.Canvas

        # Cache BitmapFont character lookup tables
        cls.font_map: dict[str, dict[str, tuple[str, int, int]]] = {}
        bf_root = cls.root.find("BitmapFonts")
        assert bf_root is not None
        for bf in bf_root.findall("BitmapFont"):
            cls.font_map[bf.attrib["name"]] = {
                ch.attrib["name"]: (ch.attrib["resource"], int(ch.attrib["width"]), int(ch.attrib["height"]))
                for ch in bf.findall("Character")
            }

        # Cache decoded AOD PNG buffers
        cls.png_cache: dict[str, tuple[int, int, bytes]] = {}

    @classmethod
    def _load_png(cls, resource: str) -> tuple[int, int, bytes]:
        if resource not in cls.png_cache:
            w, h, _, _, rgba = cls.decode_png(DRAWABLE_DIR / f"{resource}.png")
            cls.png_cache[resource] = (w, h, rgba)
        return cls.png_cache[resource]

    def _composite_aod_frame(
        self,
        hour_24: int,
        minute: int,
        slot1_type: str,
        slot1_env: dict[str, object],
        slot2_type: str,
        slot2_env: dict[str, object],
        slot3_type: str,
        slot3_env: dict[str, object],
    ) -> tuple[float, float]:
        canvas = self.Canvas(408, 408)
        canvas.fill_solid("#FF000000")

        # 1. Layers 1-7 from watchface.xml evaluated in AMBIENT mode
        scene = self.evaluate_scene(
            self.root,
            self.WatchTimeState(hour_24=hour_24, minute=minute, second=37, is_24_hour_mode=True, ambient=True),
        )
        for img in scene.images:
            w, h, rgba = self._load_png(img.resource)
            _composite_rotated_rgba(
                canvas,
                rgba,
                w,
                h,
                img.dial_x,
                img.dial_y,
                img.angle,
                img.eff_alpha / 255.0,
                pivot_x=204.0,
                pivot_y=204.0,
            )

        for arc in scene.arcs:
            a1 = math.radians(arc.start_angle - 90.0)
            a2 = math.radians(arc.end_angle - 90.0)
            canvas.draw_arc_stroke(
                arc.dial_cx,
                arc.dial_cy,
                arc.width * 0.5,
                a1,
                a2,
                arc.stroke_thickness,
                arc.stroke_color,
            )

        for line in scene.lines:
            canvas.draw_line(
                line.dial_x1,
                line.dial_y1,
                line.dial_x2,
                line.dial_y2,
                line.stroke_thickness,
                line.stroke_color,
            )

        for txt in scene.texts:
            glyphs = [self.font_map[txt.family][ch] for ch in txt.text]
            total_w = sum(g[1] for g in glyphs)
            max_h = max(g[2] for g in glyphs)
            cur_x = txt.dial_cx - total_w * 0.5
            top_y = txt.dial_cy - max_h * 0.5
            for res, gw, gh in glyphs:
                w, h, rgba = self._load_png(res)
                _composite_rotated_rgba(canvas, rgba, w, h, cur_x, top_y, 0.0, txt.eff_alpha / 255.0)
                cur_x += gw

        # 2. Layer 8 AOD Telemetry Slots (evaluated in AMBIENT mode)
        slot_offsets = {
            "1": (0.0, 0.0, slot1_type, slot1_env),
            "2": (48.0, 126.0, slot2_type, slot2_env),
            "3": (288.0, 126.0, slot3_type, slot3_env),
        }
        for slot_id, (sx, sy, ctype, cenv) in slot_offsets.items():
            comp = evaluate_complication_slot(self.root, slot_id, ctype, cenv, ambient=True)
            # Confirm AOD chrome collapse (zero arcs/lines/rects/images)
            self.assertEqual(comp.arcs, [])
            self.assertEqual(comp.lines, [])
            self.assertEqual(comp.rects, [])
            self.assertEqual(comp.images, [])
            for t in comp.texts:
                if t.is_circular:
                    assert t.start_angle is not None and t.end_angle is not None
                    _rasterize_curved_text(
                        canvas,
                        t.text,
                        204.0,
                        204.0,
                        181.0,
                        t.start_angle,
                        t.end_angle,
                        float(t.size),
                        t.color,
                    )
                else:
                    _rasterize_straight_text(
                        canvas,
                        t.text,
                        sx + t.x + t.width * 0.5,
                        sy + t.y + t.height * 0.5,
                        float(t.size),
                        t.color,
                    )

        return measure_circular_opr(canvas)

    def test_composited_aod_opr_under_15_percent_across_all_orbital_phases(self) -> None:
        presets = (
            (
                "default_date",
                "SHORT_TEXT",
                {"COMPLICATION.TITLE": "FRI", "COMPLICATION.TEXT": "DEC 18", "COMPLICATION.MONOCHROMATIC_IMAGE": "i"},
                "RANGED_VALUE",
                {"COMPLICATION.TEXT": "84%", "COMPLICATION.MONOCHROMATIC_IMAGE": "i", "COMPLICATION.RANGED_VALUE_VALUE": 84, "COMPLICATION.RANGED_VALUE_MIN": 0, "COMPLICATION.RANGED_VALUE_MAX": 100},
                "SHORT_TEXT",
                {"COMPLICATION.TEXT": "6.4K", "COMPLICATION.MONOCHROMATIC_IMAGE": "i"},
            ),
            (
                "at_a_glance_long_text",
                "LONG_TEXT",
                {"COMPLICATION.TITLE": "3:00 PM", "COMPLICATION.TEXT": "DESIGN REVIEW", "COMPLICATION.MONOCHROMATIC_IMAGE": "i"},
                "RANGED_VALUE",
                {"COMPLICATION.TEXT": "100%", "COMPLICATION.MONOCHROMATIC_IMAGE": "i", "COMPLICATION.RANGED_VALUE_VALUE": 100, "COMPLICATION.RANGED_VALUE_MIN": 0, "COMPLICATION.RANGED_VALUE_MAX": 100},
                "GOAL_PROGRESS",
                {"COMPLICATION.TEXT": "10.8K", "COMPLICATION.MONOCHROMATIC_IMAGE": "i", "COMPLICATION.GOAL_PROGRESS_VALUE": 10800, "COMPLICATION.GOAL_PROGRESS_TARGET_VALUE": 10000},
            ),
        )
        phases = (
            (2, "Occluded Approach"),
            (20, "Circumnavigation"),
            (58, "Razor Sliver"),
            (59, "Clearance Lock"),
        )

        for preset_name, s1_t, s1_e, s2_t, s2_e, s3_t, s3_e in presets:
            for minute, phase_label in phases:
                with self.subTest(preset=preset_name, minute=minute, phase=phase_label):
                    opr_pct, lit_pct = self._composite_aod_frame(
                        hour_24=23,
                        minute=minute,
                        slot1_type=s1_t,
                        slot1_env=s1_e,
                        slot2_type=s2_t,
                        slot2_env=s2_e,
                        slot3_type=s3_t,
                        slot3_env=s3_e,
                    )
                    print(
                        f"  [AOD OPR] {preset_name:<21} :{minute:02d} ({phase_label:<17}) "
                        f"OPR = {opr_pct:.2f}% (lit pixels = {lit_pct:.2f}%)"
                    )
                    self.assertGreater(opr_pct, 0.5, "Composited AOD canvas must not be blank")
                    self.assertLessEqual(
                        opr_pct,
                        15.0,
                        f"AOD OPR {opr_pct:.2f}% exceeded Wear OS 15.0% hard cap at :{minute:02d} ({preset_name})",
                    )


if __name__ == "__main__":
    unittest.main()
