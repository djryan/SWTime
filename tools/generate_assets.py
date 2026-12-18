#!/usr/bin/env python3
"""Reproducible zero-dependency 408px Variant A asset & BitmapFont generator.

Renders every pixel-exact Active/AOD PNG layer, cropped actor sprite, preview.png,
and 1977 Overbridge forward-slanted slashed-zero (Ø) <BitmapFont> glyph into
app/src/main/res/drawable/ using only Python 3.12 standard library modules
(zlib, struct, math, os, pathlib).
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import Callable, Iterable

# =============================================================================
# SINGLE SOURCE OF TRUTH — VARIANT A GEOMETRY & COLOR CONSTANTS
# (Matches spec.md Sections 3 & 4.1 and watch-face-prototype.html Variant A)
# =============================================================================
CANVAS_SIZE = 408
DIAL_CX = 204
DIAL_CY = 204
RP = 48
RO = 158
R_DS = RP * 1.42        # 68.16 px
R_Y4 = RO * 0.785       # 124.03 px
A_Y4_DEG = 20.0         # +20 deg (screen trig: 0=3:00, +90=6:00)
A_SAFE_TOP_DEG = -2.0
WEDGE_SPREAD_DEG = 44.0

A_DS_START_DEG = 212.0   # :00 Occluded Approach start
A_DS_EMERGE_DEG = 192.0  # :05 Circumnavigation emergence (reference orientation)

# 17 asymmetric dark-crimson crenellated border blocks (startDeg, endDeg, rIn, rOut)
CRENELLATION_BLOCKS: tuple[tuple[int, int, int, int], ...] = (
    (-34, -24, 186, 198),
    (-21, -8, 182, 198),
    (-5, 4, 189, 198),
    (7, 22, 183, 198),
    (25, 34, 187, 198),
    (37, 52, 182, 198),
    (55, 63, 190, 198),
    (66, 84, 184, 198),
    (87, 94, 189, 198),
    (97, 115, 182, 198),
    (118, 127, 188, 198),
    (130, 146, 183, 198),
    (149, 158, 190, 198),
    (161, 177, 182, 198),
    (180, 190, 188, 198),
    (193, 210, 183, 198),
    (213, 214, 187, 198),
)

# 1977 Overbridge 7-segment + diagonal slashed-zero definitions
GLYPH_SEGMENTS: dict[str, tuple[str, ...]] = {
    "0": ("a", "b", "c", "d", "e", "f", "slash"),
    "1": ("b", "c"),
    "2": ("a", "b", "g", "e", "d"),
    "3": ("a", "b", "g", "c", "d"),
    "4": ("f", "g", "b", "c"),
    "5": ("a", "f", "g", "c", "d"),
    "6": ("a", "f", "g", "e", "c", "d"),
    "7": ("a", "b", "c"),
    "8": ("a", "b", "c", "d", "e", "f", "g"),
    "9": ("a", "b", "c", "d", "f", "g"),
}

GLYPH_SLANT = -0.24  # ~13.5 deg forward italic slant

# Exact layer crop offsets (dial coordinates)
ORBITAL_BOX_X = 46
ORBITAL_BOX_Y = 46
ORBITAL_BOX_SIZE = 316  # 2 * RO

CLEARANCE_BOX_X = 140
CLEARANCE_BOX_Y = 210
CLEARANCE_BOX_W = 220
CLEARANCE_BOX_H = 80

YAVIN_PRIME_BOX_X = 152
YAVIN_PRIME_BOX_Y = 152
YAVIN_PRIME_BOX_SIZE = 104

YAVIN_4_BOX_X = 299
YAVIN_4_BOX_Y = 224
YAVIN_4_BOX_SIZE = 44

DEATH_STAR_BOX_SIZE = 24


# =============================================================================
# ORBITAL CYCLE TANGENT-OCCLUSION GEOMETRY
# =============================================================================
def ray_circle_hit(
    px: float,
    py: float,
    dx: float,
    dy: float,
    cx: float,
    cy: float,
    radius: float,
) -> tuple[float, float, float]:
    """Intersect ray (P + t * dir, t >= 0) with circle (cx, cy, radius)."""
    ox = px - cx
    oy = py - cy
    b = 2.0 * (ox * dx + oy * dy)
    c = ox * ox + oy * oy - radius * radius
    disc = max(0.0, b * b - 4.0 * c)
    t = (-b + math.sqrt(disc)) * 0.5
    hx = px + dx * t
    hy = py + dy * t
    return hx, hy, math.atan2(hy - cy, hx - cx)


def compute_orbital_geometry(
    minute: int,
    cx: float = DIAL_CX,
    cy: float = DIAL_CY,
    rp: float = RP,
    ro: float = RO,
) -> dict[str, object]:
    """Compute exact Variant A orbital geometry for a given minute (0..59)."""
    r_ds = rp * 1.42
    r_y4 = ro * 0.785
    a_y4 = math.radians(A_Y4_DEG)
    y4 = (cx + r_y4 * math.cos(a_y4), cy + r_y4 * math.sin(a_y4))

    delta_ds = math.acos(rp / r_ds)
    delta_y4 = math.acos(rp / r_y4)
    a_tan_clear = a_y4 + delta_y4
    a_ds_clear = a_tan_clear + delta_ds

    a_ds_start = math.radians(A_DS_START_DEG)
    a_ds_emerge = math.radians(A_DS_EMERGE_DEG)
    a_ds_sliver = a_ds_clear + math.radians(6.5)

    if minute < 5:
        phase = "Occluded Approach"
        a_ds = a_ds_start + (a_ds_emerge - a_ds_start) * (minute / 5.0)
    elif minute == 59:
        phase = "Clearance Lock"
        a_ds = a_ds_clear
    else:
        phase = "Circumnavigation"
        t_sweep = (minute - 5) / 53.0
        a_ds = a_ds_emerge + (a_ds_sliver - a_ds_emerge) * t_sweep

    ds = (cx + r_ds * math.cos(a_ds), cy + r_ds * math.sin(a_ds))
    a_tan = a_ds - delta_ds
    tan_pt = (cx + rp * math.cos(a_tan), cy + rp * math.sin(a_tan))

    dir_tan = a_tan - math.pi * 0.5
    tan_outer_x, tan_outer_y, tan_outer_angle = ray_circle_hit(
        ds[0], ds[1], math.cos(dir_tan), math.sin(dir_tan), cx, cy, ro
    )

    dir_left = dir_tan + math.radians(WEDGE_SPREAD_DEG)
    left_outer_x, left_outer_y, left_outer_angle = ray_circle_hit(
        ds[0], ds[1], math.cos(dir_left), math.sin(dir_left), cx, cy, ro
    )

    return {
        "minute": minute,
        "phase": phase,
        "cx": cx,
        "cy": cy,
        "rp": rp,
        "ro": ro,
        "r_ds": r_ds,
        "r_y4": r_y4,
        "a_y4": a_y4,
        "y4": y4,
        "a_ds": a_ds,
        "ds": ds,
        "delta_ds": delta_ds,
        "a_tan": a_tan,
        "tan_pt": tan_pt,
        "dir_tan": dir_tan,
        "tan_outer": (tan_outer_x, tan_outer_y),
        "tan_outer_angle": tan_outer_angle,
        "dir_left": dir_left,
        "left_outer": (left_outer_x, left_outer_y),
        "left_outer_angle": left_outer_angle,
        "a_safe_top": math.radians(A_SAFE_TOP_DEG),
    }


# =============================================================================
# DETERMINISTIC PURE-STDLIB PNG ENCODER (8-BIT RGBA, FILTER 0)
# =============================================================================
def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def encode_png_rgba(width: int, height: int, rgba: bytes | bytearray) -> bytes:
    """Deterministically encode an RGBA buffer to PNG bytes (stdlib zlib+struct)."""
    stride = width * 4
    raw_rows = bytearray(height * (1 + stride))
    for y in range(height):
        dst = y * (1 + stride)
        raw_rows[dst] = 0  # filter type None
        src = y * stride
        raw_rows[dst + 1 : dst + 1 + stride] = rgba[src : src + stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def write_png(path: Path, width: int, height: int, rgba: bytes | bytearray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_png_rgba(width, height, rgba))


# =============================================================================
# FAST BOUNDING-BOX 4x4 SUPERSAMPLED ANTI-ALIASED CANVAS
# =============================================================================
_SUBPIXEL_OFFSETS_4X: tuple[tuple[float, float], ...] = tuple(
    ((i + 0.5) * 0.25, (j + 0.5) * 0.25) for j in range(4) for i in range(4)
)
_SS_BAND = 0.60  # > 0.375 * sqrt(2) = 0.5303 (exact 4x4 boundary guarantee)


def parse_color(color: str | tuple[int, int, int, float]) -> tuple[int, int, int, float]:
    """Accept '#RRGGBB', '#AARRGGBB', or (r, g, b, alpha_0_to_1)."""
    if isinstance(color, tuple):
        return color
    s = color.lstrip("#")
    if len(s) == 6:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 1.0
    if len(s) == 8:
        a = int(s[0:2], 16) / 255.0
        return int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16), a
    raise ValueError(f"Unsupported color: {color!r}")


def _angle_in_cw_arc(ang: float, start: float, span: float) -> bool:
    """Return True if ang lies within [start, start + span] mod 2*pi (span >= 0)."""
    diff = (ang - start) % (2.0 * math.pi)
    return diff <= span


def _point_seg_dist(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _oriented_box_sdf(
    px: float,
    py: float,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    half_w: float,
    cap: str = "butt",
) -> float:
    """Exact 1-Lipschitz SDF to a line segment with butt, square, or round cap."""
    dx = x2 - x1
    dy = y2 - y1
    length = math.hypot(dx, dy)
    if length <= 1e-12:
        return math.hypot(px - x1, py - y1) - half_w
    if cap == "round":
        return _point_seg_dist(px, py, x1, y1, x2, y2) - half_w
    ux = dx / length
    uy = dy / length
    mx = (x1 + x2) * 0.5
    my = (y1 + y2) * 0.5
    rx = px - mx
    ry = py - my
    along = abs(rx * ux + ry * uy)
    perp = abs(-rx * uy + ry * ux)
    half_len = length * 0.5 + (half_w if cap == "square" else 0.0)
    qx = along - half_len
    qy = perp - half_w
    if qx > 0.0 and qy > 0.0:
        return math.hypot(qx, qy)
    return max(qx, qy)


def _arc_stroke_sdf(
    px: float,
    py: float,
    cx: float,
    cy: float,
    radius: float,
    a1: float,
    a2: float,
    half_w: float,
) -> float:
    """Conservative 1-Lipschitz SDF for a butt-capped CW arc from a1 to a2."""
    rx = px - cx
    ry = py - cy
    dist = math.hypot(rx, ry)
    span = (a2 - a1) % (2.0 * math.pi)
    if span == 0.0 and abs(a2 - a1) > 1e-6:
        return abs(dist - radius) - half_w
    ang = math.atan2(ry, rx)
    if _angle_in_cw_arc(ang, a1, span):
        return abs(dist - radius) - half_w
    # Distance to radial end-cap segments at a1 and a2
    r_in = max(0.0, radius - half_w)
    r_out = radius + half_w
    c1, s1 = math.cos(a1), math.sin(a1)
    c2, s2 = math.cos(a2), math.sin(a2)
    d1 = _point_seg_dist(px, py, cx + r_in * c1, cy + r_in * s1, cx + r_out * c1, cy + r_out * s1)
    d2 = _point_seg_dist(px, py, cx + r_in * c2, cy + r_in * s2, cx + r_out * c2, cy + r_out * s2)
    return min(d1, d2)


class Canvas:
    """Straight-alpha 8-bit RGBA canvas with bounding-box 4x4 supersampling."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.buf = bytearray(width * height * 4)

    def fill_solid(self, color: str | tuple[int, int, int, float]) -> None:
        sr, sg, sb, sa = parse_color(color)
        a_byte = int(round(sa * 255))
        pixel = bytes((sr, sg, sb, a_byte))
        self.buf[:] = pixel * (self.width * self.height)

    def blend_pixel(
        self, x: int, y: int, sr: int, sg: int, sb: int, sa: float
    ) -> None:
        if sa <= 0.0:
            return
        idx = (y * self.width + x) * 4
        buf = self.buf
        da_byte = buf[idx + 3]
        if sa >= 0.9999 or da_byte == 0:
            buf[idx] = sr
            buf[idx + 1] = sg
            buf[idx + 2] = sb
            buf[idx + 3] = int(round(min(1.0, sa) * 255.0))
            return
        da = da_byte / 255.0
        inv_sa = 1.0 - sa
        out_a = sa + da * inv_sa
        inv_out = 1.0 / out_a
        buf[idx] = int(round((sr * sa + buf[idx] * da * inv_sa) * inv_out))
        buf[idx + 1] = int(round((sg * sa + buf[idx + 1] * da * inv_sa) * inv_out))
        buf[idx + 2] = int(round((sb * sa + buf[idx + 2] * da * inv_sa) * inv_out))
        buf[idx + 3] = int(round(out_a * 255.0))

    def rasterize_sdf(
        self,
        sdf: Callable[[float, float], float],
        color: str | tuple[int, int, int, float],
        bbox: tuple[float, float, float, float] | None = None,
    ) -> None:
        """Rasterize any 1-Lipschitz SDF with exact 4x4 supersampling on boundary pixels."""
        sr, sg, sb, alpha = parse_color(color)
        if alpha <= 0.0:
            return
        w, h = self.width, self.height
        if bbox is None:
            x0, y0, x1, y1 = 0, 0, w - 1, h - 1
        else:
            x0 = max(0, int(math.floor(bbox[0])) - 1)
            y0 = max(0, int(math.floor(bbox[1])) - 1)
            x1 = min(w - 1, int(math.ceil(bbox[2])) + 1)
            y1 = min(h - 1, int(math.ceil(bbox[3])) + 1)
        if x0 > x1 or y0 > y1:
            return

        blend = self.blend_pixel
        offsets = _SUBPIXEL_OFFSETS_4X
        band = _SS_BAND
        for py in range(y0, y1 + 1):
            cy = py + 0.5
            for px in range(x0, x1 + 1):
                d = sdf(px + 0.5, cy)
                if d >= band:
                    continue
                if d <= -band:
                    blend(px, py, sr, sg, sb, alpha)
                    continue
                hits = 0
                for ox, oy in offsets:
                    if sdf(px + ox, py + oy) <= 0.0:
                        hits += 1
                if hits:
                    blend(px, py, sr, sg, sb, alpha * (hits * 0.0625))

    def draw_circle_fill(
        self, cx: float, cy: float, radius: float, color: str | tuple[int, int, int, float]
    ) -> None:
        bbox = (cx - radius, cy - radius, cx + radius, cy + radius)
        self.rasterize_sdf(lambda x, y: math.hypot(x - cx, y - cy) - radius, color, bbox)

    def draw_circle_stroke(
        self,
        cx: float,
        cy: float,
        radius: float,
        width: float,
        color: str | tuple[int, int, int, float],
    ) -> None:
        hw = width * 0.5
        outer = radius + hw
        bbox = (cx - outer, cy - outer, cx + outer, cy + outer)
        self.rasterize_sdf(
            lambda x, y: abs(math.hypot(x - cx, y - cy) - radius) - hw, color, bbox
        )

    def draw_arc_stroke(
        self,
        cx: float,
        cy: float,
        radius: float,
        a1: float,
        a2: float,
        width: float,
        color: str | tuple[int, int, int, float],
    ) -> None:
        hw = width * 0.5
        outer = radius + hw
        bbox = (cx - outer, cy - outer, cx + outer, cy + outer)
        self.rasterize_sdf(
            lambda x, y: _arc_stroke_sdf(x, y, cx, cy, radius, a1, a2, hw), color, bbox
        )

    def draw_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        width: float,
        color: str | tuple[int, int, int, float],
        cap: str = "butt",
    ) -> None:
        hw = width * 0.5
        pad = hw + 1.0
        bbox = (
            min(x1, x2) - pad,
            min(y1, y2) - pad,
            max(x1, x2) + pad,
            max(y1, y2) + pad,
        )
        self.rasterize_sdf(
            lambda x, y: _oriented_box_sdf(x, y, x1, y1, x2, y2, hw, cap), color, bbox
        )

    def draw_polygon_fill(
        self,
        pts: Iterable[tuple[float, float]],
        color: str | tuple[int, int, int, float],
    ) -> None:
        poly = list(pts)
        n = len(poly)
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        bbox = (min(xs), min(ys), max(xs), max(ys))

        def sdf(px: float, py: float) -> float:
            inside = False
            min_d = 1e9
            j = n - 1
            for i in range(n):
                xi, yi = poly[i]
                xj, yj = poly[j]
                d = _point_seg_dist(px, py, xj, yj, xi, yi)
                if d < min_d:
                    min_d = d
                if ((yi > py) != (yj > py)) and (
                    px < (xj - xi) * (py - yi) / (yj - yi) + xi
                ):
                    inside = not inside
                j = i
            return -min_d if inside else min_d

        self.rasterize_sdf(sdf, color, bbox)

    def composite_over(self, src: "Canvas", dx: int = 0, dy: int = 0) -> None:
        """Composite src canvas over self at integer offset (dx, dy)."""
        sw, sh = src.width, src.height
        sbuf = src.buf
        x0 = max(0, -dx)
        y0 = max(0, -dy)
        x1 = min(sw, self.width - dx)
        y1 = min(sh, self.height - dy)
        blend = self.blend_pixel
        for sy in range(y0, y1):
            ty = sy + dy
            row_off = sy * sw * 4
            for sx in range(x0, x1):
                si = row_off + sx * 4
                sa = sbuf[si + 3]
                if sa:
                    blend(sx + dx, ty, sbuf[si], sbuf[si + 1], sbuf[si + 2], sa / 255.0)

    def clip_circle(self, cx: float, cy: float, radius: float) -> None:
        """Soft-AA clip canvas alpha outside circle (cx, cy, radius)."""
        buf = self.buf
        w, h = self.width, self.height
        offsets = _SUBPIXEL_OFFSETS_4X
        for py in range(h):
            dy = py + 0.5 - cy
            for px in range(w):
                d = math.hypot(px + 0.5 - cx, dy) - radius
                if d <= -_SS_BAND:
                    continue
                idx = (py * w + px) * 4 + 3
                if d >= _SS_BAND:
                    buf[idx] = 0
                else:
                    hits = 0
                    for ox, oy in offsets:
                        if math.hypot(px + ox - cx, py + oy - cy) <= radius:
                            hits += 1
                    buf[idx] = int(round(buf[idx] * (hits * 0.0625)))

    def save_png(self, path: Path) -> None:
        write_png(path, self.width, self.height, self.buf)


# =============================================================================
# SCENE LAYER & CROPPED ACTOR RENDERERS (VARIANT A)
# =============================================================================
def _annular_sector_bbox(
    cx: float, cy: float, a1: float, a2: float, r_in: float, r_out: float, pad: float = 2.0
) -> tuple[float, float, float, float]:
    span = (a2 - a1) % (2.0 * math.pi)
    angles = [a1, a2]
    for card in (0.0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        if _angle_in_cw_arc(card, a1, span):
            angles.append(card)
    xs: list[float] = []
    ys: list[float] = []
    for ang in angles:
        ca, sa = math.cos(ang), math.sin(ang)
        xs.append(cx + r_in * ca)
        ys.append(cy + r_in * sa)
        xs.append(cx + r_out * ca)
        ys.append(cy + r_out * sa)
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def _annular_sector_sdf(
    px: float,
    py: float,
    cx: float,
    cy: float,
    a1: float,
    a2: float,
    r_in: float,
    r_out: float,
) -> float:
    span = (a2 - a1) % (2.0 * math.pi)
    rx = px - cx
    ry = py - cy
    dist = math.hypot(rx, ry)
    ang = math.atan2(ry, rx)
    in_arc = _angle_in_cw_arc(ang, a1, span)
    inside = in_arc and (r_in <= dist <= r_out)

    c1, s1 = math.cos(a1), math.sin(a1)
    c2, s2 = math.cos(a2), math.sin(a2)
    d_rad1 = _point_seg_dist(
        px, py, cx + r_in * c1, cy + r_in * s1, cx + r_out * c1, cy + r_out * s1
    )
    d_rad2 = _point_seg_dist(
        px, py, cx + r_in * c2, cy + r_in * s2, cx + r_out * c2, cy + r_out * s2
    )
    if in_arc:
        d_boundary = min(abs(dist - r_in), abs(dist - r_out), d_rad1, d_rad2)
    else:
        d_boundary = min(d_rad1, d_rad2)
    return -d_boundary if inside else d_boundary


def render_dial_chrome(aod: bool) -> Canvas:
    """Render 408x408 static outer dial chrome (crenellated ring + orbital hairline arcs)."""
    canvas = Canvas(CANVAS_SIZE, CANVAS_SIZE)
    cx, cy = float(DIAL_CX), float(DIAL_CY)

    for a1_deg, a2_deg, r_in, r_out in CRENELLATION_BLOCKS:
        a1 = math.radians(a1_deg)
        a2 = math.radians(a2_deg)
        bbox = _annular_sector_bbox(cx, cy, a1, a2, r_in, r_out, pad=2.5)
        if aod:
            canvas.rasterize_sdf(
                lambda x, y, _a1=a1, _a2=a2, _ri=r_in, _ro=r_out: abs(
                    _annular_sector_sdf(x, y, cx, cy, _a1, _a2, _ri, _ro)
                )
                - 0.9,
                (210, 56, 58, 0.90),
                bbox,
            )
        else:
            canvas.rasterize_sdf(
                lambda x, y, _a1=a1, _a2=a2, _ri=r_in, _ro=r_out: _annular_sector_sdf(
                    x, y, cx, cy, _a1, _a2, _ri, _ro
                ),
                "#841B20",
                bbox,
            )

    # Subtle radial notch end-caps framing the recessed Top Bezel Arc (-142 deg and -38 deg)
    if not aod:
        for deg in (-142.0, -38.0):
            a = math.radians(deg)
            ca, sa = math.cos(a), math.sin(a)
            canvas.draw_line(
                cx + 174.0 * ca,
                cy + 174.0 * sa,
                cx + 198.0 * ca,
                cy + 198.0 * sa,
                1.6,
                "#B42B30",
            )

    # Outer orbital range arc (Ro = 158)
    canvas.draw_circle_stroke(
        cx,
        cy,
        float(RO),
        1.6 if aod else 1.2,
        (120, 140, 165, 0.65) if aod else (92, 108, 128, 0.38),
    )

    if not aod:
        # Subtle inner drafting arc & horizontal midline rail ticks
        inner_r = (RP + RO) * 0.52
        canvas.draw_arc_stroke(
            cx, cy, inner_r, 0.15, math.pi - 0.15, 1.0, (92, 108, 128, 0.18)
        )
        canvas.draw_line(
            cx - RO, cy, cx - RP - 4.0, cy, 1.0, (92, 108, 128, 0.18)
        )
        canvas.draw_line(
            cx + RP + 4.0, cy, cx + RO, cy, 1.0, (92, 108, 128, 0.18)
        )

    return canvas


def render_safe_sector_active(minute: int = 0) -> Canvas:
    """Render 316x316 translucent emerald Safe Sector (default minute=0 maximum sweep)."""
    canvas = Canvas(ORBITAL_BOX_SIZE, ORBITAL_BOX_SIZE)
    cx = cy = float(RO)
    geom = compute_orbital_geometry(minute, cx=cx, cy=cy)
    a_safe_top: float = geom["a_safe_top"]
    a_tan: float = geom["a_tan"]
    tan_pt: tuple[float, float] = geom["tan_pt"]
    tan_outer: tuple[float, float] = geom["tan_outer"]
    tan_outer_angle: float = geom["tan_outer_angle"]

    ux, uy = math.cos(a_tan), math.sin(a_tan)
    ct, st = math.cos(a_safe_top), math.sin(a_safe_top)
    top_in = (cx + RP * ct, cy + RP * st)
    top_out = (cx + RO * ct, cy + RO * st)
    span_total = (a_tan - a_safe_top) % (2.0 * math.pi)
    span_outer = (tan_outer_angle - a_safe_top) % (2.0 * math.pi)

    def sector_sdf(px: float, py: float, r_outer: float) -> float:
        rx = px - cx
        ry = py - cy
        dist = math.hypot(rx, ry)
        ang = math.atan2(ry, rx)
        in_ang = _angle_in_cw_arc(ang, a_safe_top, span_total)
        on_ccw_side = (rx * ux + ry * uy) <= RP
        inside = in_ang and on_ccw_side and (RP <= dist <= r_outer)

        d_top = _point_seg_dist(px, py, top_in[0], top_in[1], top_out[0], top_out[1])
        d_tan = _point_seg_dist(px, py, tan_pt[0], tan_pt[1], tan_outer[0], tan_outer[1])
        d_min = min(d_top, d_tan)
        if _angle_in_cw_arc(ang, a_safe_top, span_outer):
            d_out = abs(dist - r_outer)
            if d_out < d_min:
                d_min = d_out
        if in_ang:
            d_in = abs(dist - RP)
            if d_in < d_min:
                d_min = d_in
        return -d_min if inside else d_min

    # Tight bbox for lower/right Safe Sector
    bbox = (
        min(tan_pt[0], tan_outer[0], top_in[0], cx - RP) - 4.0,
        min(top_out[1], top_in[1], tan_pt[1]) - 4.0,
        ORBITAL_BOX_SIZE,
        ORBITAL_BOX_SIZE,
    )

    # Translucent emerald fill
    canvas.rasterize_sdf(lambda x, y: sector_sdf(x, y, float(RO)), (48, 186, 74, 0.44), bbox)

    # Crisp 1.2px emerald rim (inset 0.6px at Ro so zero clipping at 316px edge)
    r_rim = RO - 0.6
    top_out_rim = (cx + r_rim * ct, cy + r_rim * st)

    def rim_sdf(px: float, py: float) -> float:
        d_outer = _arc_stroke_sdf(px, py, cx, cy, r_rim, a_safe_top, tan_outer_angle, 0.6)
        d_top = _oriented_box_sdf(
            px, py, top_in[0], top_in[1], top_out_rim[0], top_out_rim[1], 0.6
        )
        d_inner = _arc_stroke_sdf(px, py, cx, cy, float(RP), a_safe_top, a_tan, 0.6)
        return min(d_outer, d_top, d_inner)

    canvas.rasterize_sdf(rim_sdf, (72, 220, 100, 0.80), bbox)
    return canvas


def render_safe_sector_mask() -> Canvas:
    """Render 316x316 opaque #FFFFFFFF mask in :05 reference orientation.

    In (n_coord, t_coord) aligned to the :05 radial vector u=(cos a_tan, sin a_tan)
    and tangent vector t=(cos dir_tan, sin dir_tan), the mask is the exact quarter-plane
    {n_coord <= RP and t_coord >= 0}:
      - Straight edge along the :05 Tangent Sightline (n_coord = RP, t_coord >= 0).
      - Covers the entire CCW side enclosing Yavin 4 for all minutes :00..:58.
      - Strictly excludes the swept region behind tanPt (t_coord < 0) so rotating
        the mask to :58 never leaks behind Yavin Prime.
    """
    canvas = Canvas(ORBITAL_BOX_SIZE, ORBITAL_BOX_SIZE)
    cx = cy = float(RO)
    g05 = compute_orbital_geometry(5, cx=cx, cy=cy)
    a_tan: float = g05["a_tan"]
    dir_tan: float = g05["dir_tan"]
    ux, uy = math.cos(a_tan), math.sin(a_tan)
    tx, ty = math.cos(dir_tan), math.sin(dir_tan)

    def mask_sdf(px: float, py: float) -> float:
        rx = px - cx
        ry = py - cy
        dn = (rx * ux + ry * uy) - RP
        dt = -(rx * tx + ry * ty)
        if dn > 0.0 and dt > 0.0:
            return math.hypot(dn, dt)
        return dn if dn > dt else dt

    canvas.rasterize_sdf(mask_sdf, "#FFFFFFFF")
    return canvas


def render_firing_wedge(aod: bool, minute: int = 5) -> Canvas:
    """Render 316x316 44-deg Firing Wedge + Tangent Sightline (default :05 reference)."""
    canvas = Canvas(ORBITAL_BOX_SIZE, ORBITAL_BOX_SIZE)
    cx = cy = float(RO)
    geom = compute_orbital_geometry(minute, cx=cx, cy=cy)
    dsx, dsy = geom["ds"]
    tox, toy = geom["tan_outer"]
    lox, loy = geom["left_outer"]
    dir_tan: float = geom["dir_tan"]
    dir_left: float = geom["dir_left"]
    tan_outer_angle: float = geom["tan_outer_angle"]
    left_outer_angle: float = geom["left_outer_angle"]

    # Inward unit normals for the two rays bounding the 44-deg convex cone
    n1x, n1y = -math.sin(dir_tan), math.cos(dir_tan)
    n2x, n2y = math.sin(dir_left), -math.cos(dir_left)
    outer_span = (left_outer_angle - tan_outer_angle) % (2.0 * math.pi)

    r_lim = RO - (1.1 if aod else 0.6)

    def wedge_sdf(px: float, py: float, r_outer: float) -> float:
        rx = px - cx
        ry = py - cy
        dist = math.hypot(rx, ry)
        vx = px - dsx
        vy = py - dsy
        inside = (dist <= r_outer) and ((vx * n1x + vy * n1y) >= 0.0) and ((vx * n2x + vy * n2y) >= 0.0)

        d1 = _point_seg_dist(px, py, dsx, dsy, tox, toy)
        d2 = _point_seg_dist(px, py, dsx, dsy, lox, loy)
        d_min = d1 if d1 < d2 else d2
        ang = math.atan2(ry, rx)
        if _angle_in_cw_arc(ang, tan_outer_angle, outer_span):
            d_arc = abs(dist - r_outer)
            if d_arc < d_min:
                d_min = d_arc
        return -d_min if inside else d_min

    # Tight bbox around wedge apex + outer arc endpoints (plus 6 o'clock if spanned)
    xs = [dsx, tox, lox]
    ys = [dsy, toy, loy]
    for card in (0.0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        if _angle_in_cw_arc(card, tan_outer_angle, outer_span):
            xs.append(cx + RO * math.cos(card))
            ys.append(cy + RO * math.sin(card))
    bbox = (min(xs) - 3.0, min(ys) - 3.0, max(xs) + 3.0, max(ys) + 3.0)

    if aod:
        canvas.rasterize_sdf(
            lambda x, y: abs(wedge_sdf(x, y, r_lim)) - 1.1,
            (255, 78, 62, 0.95),
            bbox,
        )
        canvas.draw_line(dsx, dsy, tox, toy, 2.0, (255, 215, 160, 0.95))
    else:
        canvas.rasterize_sdf(
            lambda x, y: wedge_sdf(x, y, float(RO)),
            (226, 46, 36, 0.56),
            bbox,
        )
        canvas.rasterize_sdf(
            lambda x, y: abs(wedge_sdf(x, y, r_lim)) - 0.6,
            (255, 92, 76, 0.85),
            bbox,
        )
        canvas.draw_line(dsx, dsy, tox, toy, 1.5, (255, 224, 180, 0.85))

    return canvas


def render_tangent_line(aod: bool, minute: int = 5) -> Canvas:
    """Render 316x316 Tangent Sightline only (default :05 reference orientation)."""
    canvas = Canvas(ORBITAL_BOX_SIZE, ORBITAL_BOX_SIZE)
    geom = compute_orbital_geometry(minute, cx=float(RO), cy=float(RO))
    dsx, dsy = geom["ds"]
    tox, toy = geom["tan_outer"]
    if aod:
        canvas.draw_line(dsx, dsy, tox, toy, 2.0, (255, 215, 160, 0.95))
    else:
        canvas.draw_line(dsx, dsy, tox, toy, 1.5, (255, 224, 180, 0.85))
    return canvas


def render_clearance_beam(aod: bool) -> Canvas:
    """Render 220x80 cropped (:59) Clearance Lock beam + 4-tick target-lock reticle."""
    canvas = Canvas(CLEARANCE_BOX_W, CLEARANCE_BOX_H)
    g59 = compute_orbital_geometry(59)
    dsx = g59["ds"][0] - CLEARANCE_BOX_X
    dsy = g59["ds"][1] - CLEARANCE_BOX_Y
    y4x = g59["y4"][0] - CLEARANCE_BOX_X
    y4y = g59["y4"][1] - CLEARANCE_BOX_Y

    if not aod:
        # Outer beam halo (9px, Active only)
        canvas.draw_line(dsx, dsy, y4x, y4y, 9.0, (255, 72, 34, 0.38), cap="butt")
        # Core firing beam (2.6px)
        canvas.draw_line(dsx, dsy, y4x, y4y, 2.6, "#FF7A30", cap="butt")
        lock_r = 21.0
        reticle_color: str | tuple[int, int, int, float] = "#FF4C2C"
    else:
        # Crisp static core beam (2.6px, no halo)
        canvas.draw_line(dsx, dsy, y4x, y4y, 2.6, (255, 96, 54, 0.95), cap="butt")
        lock_r = 19.0
        reticle_color = (255, 96, 54, 0.92)

    # Target-lock reticle circle + 4 cardinal ticks (combined SDF avoids overlap hotspots)
    tick_segs: list[tuple[float, float, float, float]] = []
    for k in range(4):
        ka = k * math.pi * 0.5
        ca, sa = math.cos(ka), math.sin(ka)
        tick_segs.append(
            (
                y4x + (lock_r - 3.0) * ca,
                y4y + (lock_r - 3.0) * sa,
                y4x + (lock_r + 5.0) * ca,
                y4y + (lock_r + 5.0) * sa,
            )
        )
    hw = 1.1 if aod else 0.8
    r_pad = lock_r + 6.0
    bbox = (y4x - r_pad, y4y - r_pad, y4x + r_pad, y4y + r_pad)

    def reticle_sdf(px: float, py: float) -> float:
        d = abs(math.hypot(px - y4x, py - y4y) - lock_r) - hw
        for x1, y1, x2, y2 in tick_segs:
            dt = _oriented_box_sdf(px, py, x1, y1, x2, y2, hw, "butt")
            if dt < d:
                d = dt
        return d

    canvas.rasterize_sdf(reticle_sdf, reticle_color, bbox)
    return canvas


def render_yavin_prime(aod: bool) -> Canvas:
    """Render 104x104 Yavin Prime disc (center 52,52) + 4 inward T-notches."""
    canvas = Canvas(YAVIN_PRIME_BOX_SIZE, YAVIN_PRIME_BOX_SIZE)
    cx = cy = YAVIN_PRIME_BOX_SIZE * 0.5

    if aod:
        canvas.draw_circle_fill(cx, cy, float(RP), "#000000")
        canvas.draw_circle_stroke(cx, cy, float(RP), 2.6, "#D43B32")
        notch_color = "#B52F28"
    else:
        canvas.draw_circle_fill(cx, cy, float(RP), "#681713")
        canvas.draw_circle_stroke(cx, cy, float(RP), 1.6, "#9C251F")
        notch_color = "#08090C"

    # 4 inward T-notches at 12, 3, 6, 9 o'clock (2.4px, depth 9px, crossbar 10px)
    r_inner = RP - 9.0
    hw = 1.2
    for k in range(4):
        na = k * math.pi * 0.5
        ca, sa = math.cos(na), math.sin(na)
        px_v, py_v = -sa, ca
        sx1, sy1 = cx + RP * ca, cy + RP * sa
        sx2, sy2 = cx + r_inner * ca, cy + r_inner * sa
        bx1, by1 = sx2 - px_v * 5.0, sy2 - py_v * 5.0
        bx2, by2 = sx2 + px_v * 5.0, sy2 + py_v * 5.0
        bbox = (
            min(sx1, sx2, bx1, bx2) - 2.0,
            min(sy1, sy2, by1, by2) - 2.0,
            max(sx1, sx2, bx1, bx2) + 2.0,
            max(sy1, sy2, by1, by2) + 2.0,
        )
        canvas.rasterize_sdf(
            lambda x, y, _sx1=sx1, _sy1=sy1, _sx2=sx2, _sy2=sy2, _bx1=bx1, _by1=by1, _bx2=bx2, _by2=by2: min(
                _oriented_box_sdf(x, y, _sx1, _sy1, _sx2, _sy2, hw, "butt"),
                _oriented_box_sdf(x, y, _bx1, _by1, _bx2, _by2, hw, "butt"),
            ),
            notch_color,
            bbox,
        )

    return canvas


def render_yavin_4(aod: bool) -> Canvas:
    """Render 44x44 stationary cobalt-blue Yavin 4 emblem (sub-pixel aligned to crop 299,224)."""
    canvas = Canvas(YAVIN_4_BOX_SIZE, YAVIN_4_BOX_SIZE)
    a_y4 = math.radians(A_Y4_DEG)
    cx = DIAL_CX + R_Y4 * math.cos(a_y4) - YAVIN_4_BOX_X
    cy = DIAL_CY + R_Y4 * math.sin(a_y4) - YAVIN_4_BOX_Y
    r_icon = max(11.0, RO * 0.088)  # 13.904 px

    if aod:
        canvas.draw_circle_stroke(cx, cy, r_icon, 2.6, "#4CA6FF")
    else:
        canvas.draw_circle_fill(cx, cy, r_icon, "#2F8AE6")
        canvas.draw_circle_fill(cx, cy, r_icon * 0.44, "#07090D")
        canvas.draw_arc_stroke(
            cx,
            cy,
            r_icon + 2.5,
            -math.pi * 0.35,
            math.pi * 0.88,
            1.8,
            "#8AC4FF",
        )
    return canvas


def render_death_star(aod: bool, dir_tan: float | None = None) -> Canvas:
    """Render 24x24 Death Star sprite (chevron aligned to :05 dir_tan = 56.77 deg)."""
    canvas = Canvas(DEATH_STAR_BOX_SIZE, DEATH_STAR_BOX_SIZE)
    cx = cy = DEATH_STAR_BOX_SIZE * 0.5
    r_icon = max(8.0, RO * 0.056)  # 8.848 px

    if aod:
        canvas.draw_circle_fill(cx, cy, r_icon, "#000000")
        canvas.draw_circle_stroke(cx, cy, r_icon, 2.4, "#FF943D")
        return canvas

    if dir_tan is None:
        dir_tan = compute_orbital_geometry(5)["dir_tan"]

    canvas.draw_circle_fill(cx, cy, r_icon, "#F0802A")
    canvas.draw_circle_stroke(cx, cy, r_icon, 1.2, "#120C08")

    # Directional chevron pointing along dir_tan
    local_pts = (
        (r_icon * 0.55, 0.0),
        (-r_icon * 0.35, -r_icon * 0.46),
        (-r_icon * 0.12, 0.0),
        (-r_icon * 0.35, r_icon * 0.46),
    )
    ca, sa = math.cos(dir_tan), math.sin(dir_tan)
    rot_pts = [(cx + lx * ca - ly * sa, cy + lx * sa + ly * ca) for lx, ly in local_pts]
    canvas.draw_polygon_fill(rot_pts, "#101216")
    return canvas


def generate_scene_and_actor_assets(out_dir: Path) -> list[Path]:
    """Generate all 16 Active & AOD scene layer and cropped actor PNGs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[tuple[str, Canvas]] = [
        ("dial_chrome_active.png", render_dial_chrome(aod=False)),
        ("dial_chrome_aod.png", render_dial_chrome(aod=True)),
        ("safe_sector_active.png", render_safe_sector_active(minute=0)),
        ("safe_sector_mask.png", render_safe_sector_mask()),
        ("firing_wedge_active.png", render_firing_wedge(aod=False, minute=5)),
        ("firing_wedge_aod.png", render_firing_wedge(aod=True, minute=5)),
        ("tangent_line_active.png", render_tangent_line(aod=False, minute=5)),
        ("tangent_line_aod.png", render_tangent_line(aod=True, minute=5)),
        ("clearance_beam_active.png", render_clearance_beam(aod=False)),
        ("clearance_beam_aod.png", render_clearance_beam(aod=True)),
        ("yavin_prime_active.png", render_yavin_prime(aod=False)),
        ("yavin_prime_aod.png", render_yavin_prime(aod=True)),
        ("yavin_4_active.png", render_yavin_4(aod=False)),
        ("yavin_4_aod.png", render_yavin_4(aod=True)),
        ("death_star_active.png", render_death_star(aod=False)),
        ("death_star_aod.png", render_death_star(aod=True)),
    ]
    written: list[Path] = []
    for name, canvas in outputs:
        p = out_dir / name
        canvas.save_png(p)
        written.append(p)
    return written


# =============================================================================
# 1977 OVERBRIDGE FORWARD-SLANTED SLASHED-ZERO (Ø) <BitmapFont> GLYPHS
# =============================================================================
FONT_VARIANTS: tuple[dict[str, object], ...] = (
    {
        "prefix": "bf_clock_active",
        "cap_h": 42.0,
        "digit_w": 36,
        "colon_w": 18,
        "canvas_h": 48,
        "weight": 0.14,
        "color": "#F5EBD8",
        "glow": (245, 235, 216, 0.25),
        "glow_sigma": 2.0,
    },
    {
        "prefix": "bf_clock_aod",
        "cap_h": 42.0,
        "digit_w": 36,
        "colon_w": 18,
        "canvas_h": 48,
        "weight": 0.11,
        "color": "#9A9488",
        "glow": None,
        "glow_sigma": 0.0,
    },
    {
        "prefix": "bf_cd_active",
        "cap_h": 17.0,
        "digit_w": 16,
        "colon_w": 8,
        "canvas_h": 22,
        "weight": 0.135,
        "color": "#FF3F20",
        "glow": (255, 59, 31, 0.55),
        "glow_sigma": 1.6,
    },
    {
        "prefix": "bf_cd_aod",
        "cap_h": 17.0,
        "digit_w": 16,
        "colon_w": 8,
        "canvas_h": 22,
        "weight": 0.135,
        "color": "#E84D2C",
        "glow": None,
        "glow_sigma": 0.0,
    },
)


def render_glyph(ch: str, spec: dict[str, object]) -> Canvas:
    """Render a single 1977 Overbridge forward-slanted glyph ('0'..'9' or ':')."""
    cap_h: float = spec["cap_h"]
    weight: float = spec["weight"]
    canvas_w: int = spec["colon_w"] if ch == ":" else spec["digit_w"]
    canvas_h: int = spec["canvas_h"]
    color: str = spec["color"]
    glow = spec["glow"]
    glow_sigma: float = spec["glow_sigma"]

    canvas = Canvas(canvas_w, canvas_h)
    cx = canvas_w * 0.5
    cy = canvas_h * 0.5

    stroke_w = max(1.6, cap_h * weight)
    hw = stroke_w * 0.5
    glyph_w = cap_h * 0.54
    pad = stroke_w * 0.55

    # Build unslanted segment primitives centered around (0, 0)
    # Each entry: (x1, y1, x2, y2, half_width, cap)
    segs: list[tuple[float, float, float, float, float, str]] = []
    if ch == ":":
        rc = stroke_w * 0.62
        y_top = -cap_h * 0.5 + cap_h * 0.27
        y_bot = -cap_h * 0.5 + cap_h * 0.73
        segs.append((0.0, y_top, 0.0, y_top, rc, "square"))
        segs.append((0.0, y_bot, 0.0, y_bot, rc, "square"))
    else:
        left = -glyph_w * 0.5 + pad
        right = glyph_w * 0.5 - pad
        top = -cap_h * 0.5 + pad
        mid = 0.0
        bot = cap_h * 0.5 - pad
        active = GLYPH_SEGMENTS[ch]
        if "a" in active:
            segs.append((left, top, right, top, hw, "square"))
        if "b" in active:
            segs.append((right, top, right, mid, hw, "square"))
        if "c" in active:
            segs.append((right, mid, right, bot, hw, "square"))
        if "d" in active:
            segs.append((left, bot, right, bot, hw, "square"))
        if "e" in active:
            segs.append((left, mid, left, bot, hw, "square"))
        if "f" in active:
            segs.append((left, top, left, mid, hw, "square"))
        if "g" in active:
            segs.append((left, mid, right, mid, hw, "square"))
        if "slash" in active:
            slash_hw = max(1.2, stroke_w * 0.75) * 0.5
            inset = stroke_w * 0.35
            segs.append(
                (left + inset, bot - inset, right - inset, top + inset, slash_hw, "square")
            )

    def glyph_sdf(px: float, py: float) -> float:
        # Inverse slant transform: (u, v) = ((x - cx) - slant * (y - cy), y - cy)
        v = py - cy
        u = (px - cx) - GLYPH_SLANT * v
        best = 1e9
        for x1, y1, x2, y2, shw, cap in segs:
            if x1 == x2 and y1 == y2:
                # Axis-aligned square dot (colon)
                qx = abs(u - x1) - shw
                qy = abs(v - y1) - shw
                d = math.hypot(qx, qy) if (qx > 0.0 and qy > 0.0) else max(qx, qy)
            else:
                d = _oriented_box_sdf(u, v, x1, y1, x2, y2, shw, cap)
            if d < best:
                best = d
        # Conservative 1-Lipschitz scaling under shear (1 / sqrt(1 + slant^2) ~ 0.972)
        return best * 0.95

    # Subtle phosphor glow pass (Active only)
    if glow is not None and glow_sigma > 0.0:
        gr, gg, gb, ga = glow
        inv_2s2 = 0.5 / (glow_sigma * glow_sigma)
        max_d = glow_sigma * 2.8
        for py in range(canvas_h):
            cy_p = py + 0.5
            for px in range(canvas_w):
                d = glyph_sdf(px + 0.5, cy_p)
                if d < max_d:
                    d_pos = 0.0 if d < 0.0 else d
                    intensity = math.exp(-d_pos * d_pos * inv_2s2)
                    canvas.blend_pixel(px, py, gr, gg, gb, ga * intensity)

    # Crisp 4x4 supersampled glyph core
    canvas.rasterize_sdf(glyph_sdf, color)
    return canvas


def generate_bitmap_font_assets(
    out_dir: Path,
) -> tuple[list[Path], dict[str, dict[str, Canvas]]]:
    """Generate all 44 <BitmapFont> glyph PNGs across 4 variants (Active/AOD × 42px/17px)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    glyph_cache: dict[str, dict[str, Canvas]] = {}

    for spec in FONT_VARIANTS:
        prefix: str = spec["prefix"]
        glyph_cache[prefix] = {}
        for ch in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", ":"):
            suffix = "colon" if ch == ":" else ch
            canvas = render_glyph(ch, spec)
            glyph_cache[prefix][ch] = canvas
            p = out_dir / f"{prefix}_{suffix}.png"
            canvas.save_png(p)
            written.append(p)

    return written, glyph_cache


def _composite_bitmap_string(
    dst: Canvas,
    text: str,
    glyphs: dict[str, Canvas],
    center_x: int,
    center_y: int,
    kerning: int = -4,
) -> None:
    """Composite a string of pre-rendered BitmapFont glyphs centered at (center_x, center_y)."""
    total_w = sum(glyphs[ch].width for ch in text) + kerning * max(0, len(text) - 1)
    x = int(round(center_x - total_w * 0.5))
    for ch in text:
        g = glyphs[ch]
        y = int(round(center_y - g.height * 0.5))
        dst.composite_over(g, x, y)
        x += g.width + kerning


def render_preview(glyph_cache: dict[str, dict[str, Canvas]]) -> Canvas:
    """Render 408x408 representative :24 Active composite preview for watch face picker."""
    canvas = Canvas(CANVAS_SIZE, CANVAS_SIZE)
    canvas.fill_solid("#000000")

    # Layer 1: Dial chrome
    canvas.composite_over(render_dial_chrome(aod=False), 0, 0)

    # Layer 2 & 3: :24 Circumnavigation Safe Sector + Firing Wedge + Tangent Sightline
    canvas.composite_over(
        render_safe_sector_active(minute=24), ORBITAL_BOX_X, ORBITAL_BOX_Y
    )
    canvas.composite_over(
        render_firing_wedge(aod=False, minute=24), ORBITAL_BOX_X, ORBITAL_BOX_Y
    )

    # Layer 6: Celestial bodies
    canvas.composite_over(
        render_yavin_prime(aod=False), YAVIN_PRIME_BOX_X, YAVIN_PRIME_BOX_Y
    )
    canvas.composite_over(render_yavin_4(aod=False), YAVIN_4_BOX_X, YAVIN_4_BOX_Y)

    g24 = compute_orbital_geometry(24)
    ds24 = render_death_star(aod=False, dir_tan=g24["dir_tan"])
    ds_dx = int(round(g24["ds"][0] - DEATH_STAR_BOX_SIZE * 0.5))
    ds_dy = int(round(g24["ds"][1] - DEATH_STAR_BOX_SIZE * 0.5))
    canvas.composite_over(ds24, ds_dx, ds_dy)

    # Layer 7: Primary Clock (2:24) & Countdown Readout (00:35:44)
    _composite_bitmap_string(
        canvas, "2:24", glyph_cache["bf_clock_active"], DIAL_CX, 91, kerning=-5
    )
    _composite_bitmap_string(
        canvas, "00:35:44", glyph_cache["bf_cd_active"], DIAL_CX, 130, kerning=-2
    )

    # Layer 8 hints: subtle top bezel hairline arc & flank tactical brackets + gauges
    canvas.draw_arc_stroke(
        float(DIAL_CX),
        float(DIAL_CY),
        169.0,
        math.radians(-116.0),
        math.radians(-64.0),
        1.1,
        (175, 148, 118, 0.36),
    )
    bracket_col = (180, 145, 110, 0.45)
    for side, bx_c in (("left", 84), ("right", 324)):
        bx0, by0, bw, bh = bx_c - 36, 151 - 25, 72, 50
        if side == "left":
            canvas.draw_line(bx0 + 12, by0, bx0, by0, 1.3, bracket_col)
            canvas.draw_line(bx0, by0, bx0, by0 + bh, 1.3, bracket_col)
            canvas.draw_line(bx0, by0 + bh, bx0 + 12, by0 + bh, 1.3, bracket_col)
            bar_col = "#F0802A"
            pct = 0.84
        else:
            canvas.draw_line(bx0 + bw - 12, by0, bx0 + bw, by0, 1.3, bracket_col)
            canvas.draw_line(bx0 + bw, by0, bx0 + bw, by0 + bh, 1.3, bracket_col)
            canvas.draw_line(bx0 + bw, by0 + bh, bx0 + bw - 12, by0 + bh, 1.3, bracket_col)
            bar_col = "#30BA4A"
            pct = 0.64
        # Tactical progress bar
        bar_x0 = bx_c - 27
        bar_y = 151 + 19
        canvas.draw_line(bar_x0, bar_y, bar_x0 + 54, bar_y, 4.0, (120, 130, 145, 0.25))
        canvas.draw_line(bar_x0, bar_y, bar_x0 + 54 * pct, bar_y, 4.0, bar_col)

    canvas.clip_circle(float(DIAL_CX), float(DIAL_CY), float(DIAL_CX))
    return canvas


def generate_all(out_dir: Path | None = None) -> dict[str, object]:
    """Generate all 61 Variant A PNG assets into out_dir and return manifest metrics."""
    if out_dir is None:
        out_dir = Path(__file__).resolve().parent.parent / "app/src/main/res/drawable"
    out_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    written.extend(generate_scene_and_actor_assets(out_dir))
    glyph_paths, glyph_cache = generate_bitmap_font_assets(out_dir)
    written.extend(glyph_paths)

    preview_path = out_dir / "preview.png"
    render_preview(glyph_cache).save_png(preview_path)
    written.append(preview_path)

    # Compute decoded ARGB_8888 RAM budgets (width * height * 4)
    active_bytes = 0
    aod_bytes = 0
    for p in written:
        raw = p.read_bytes()
        w, h = struct.unpack(">II", raw[16:24])
        decoded = w * h * 4
        if p.name == "preview.png":
            continue
        if "_aod" in p.stem:
            aod_bytes += decoded
        else:
            active_bytes += decoded

    return {
        "count": len(written),
        "paths": written,
        "active_ram_bytes": active_bytes,
        "aod_ram_bytes": aod_bytes,
    }


def main() -> None:
    import time

    t0 = time.monotonic()
    info = generate_all()
    dt = time.monotonic() - t0
    print(
        f"Generated {info['count']} PNG assets in {dt:.2f}s | "
        f"Active RAM: {info['active_ram_bytes'] / 1_000_000:.2f} MB | "
        f"AOD RAM: {info['aod_ram_bytes'] / 1_000_000:.2f} MB"
    )


if __name__ == "__main__":
    main()
