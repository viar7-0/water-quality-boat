"""Lightweight dual-output (SVG + optional Cairo PNG) plotting utility.

Has zero hard external dependencies: always writes clean vector `.svg` files,
and also renders `.png` files when `pycairo` is installed.
"""

from dataclasses import dataclass, field
import html
import os
from typing import List, Optional, Sequence, Tuple

try:
    import cairo  # type: ignore

    HAS_CAIRO = True
except ImportError:
    HAS_CAIRO = False


@dataclass
class Series:
    label: str
    x: Sequence[float]
    y: Sequence[float]
    color: str
    stroke_width: float = 2.0
    dashed: bool = False
    markers: bool = False


@dataclass
class PanelSpec:
    title: str
    x_label: str
    y_label: str
    series: List[Series] = field(default_factory=list)
    equal_aspect: bool = False
    hlines: List[Tuple[float, str]] = field(default_factory=list)


def _compute_bounds(panel: PanelSpec) -> Tuple[float, float, float, float]:
    xs = [v for s in panel.series for v in s.x]
    ys = [v for s in panel.series for v in s.y] + [h[0] for h in panel.hlines]
    if not xs or not ys:
        return 0.0, 1.0, 0.0, 1.0
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    dx = (x_max - x_min) or 1.0
    dy = (y_max - y_min) or 1.0
    return x_min - 0.06 * dx, x_max + 0.06 * dx, y_min - 0.08 * dy, y_max + 0.20 * dy


def _ticks(lo: float, hi: float, count: int = 5) -> List[float]:
    if hi <= lo:
        return [lo]
    step = (hi - lo) / count
    return [lo + i * step for i in range(count + 1)]


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore


def render_panels(
    panels: List[PanelSpec],
    svg_path: str,
    png_path: Optional[str] = None,
    suptitle: str = "",
    cols: int = 2,
    panel_w: int = 560,
    panel_h: int = 400,
) -> None:
    """Render 1 or more line/trajectory panels to SVG (and PNG if pycairo is available)."""
    os.makedirs(os.path.dirname(os.path.abspath(svg_path)), exist_ok=True)
    rows = (len(panels) + cols - 1) // cols
    top_banner = 48 if suptitle else 16
    total_w = cols * panel_w
    total_h = top_banner + rows * panel_h

    svg_parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" '
        f'viewBox="0 0 {total_w} {total_h}" font-family="DejaVu Sans, Arial, sans-serif">',
        f'<rect width="{total_w}" height="{total_h}" fill="#ffffff"/>',
    ]
    if suptitle:
        svg_parts.append(
            f'<text x="{total_w / 2:.1f}" y="30" text-anchor="middle" '
            f'font-size="18" font-weight="bold" fill="#0f2d3c">{html.escape(suptitle)}</text>'
        )

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, total_w, total_h) if (png_path and HAS_CAIRO) else None
    ctx = cairo.Context(surface) if surface else None
    if ctx:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        if suptitle:
            ctx.set_source_rgb(*_hex_to_rgb("#0f2d3c"))
            ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(18)
            ext = ctx.text_extents(suptitle)
            ctx.move_to((total_w - ext.width) / 2, 30)
            ctx.show_text(suptitle)

    pad_l, pad_r, pad_t, pad_b = 68, 26, 42, 58

    for idx, panel in enumerate(panels):
        col_i = idx % cols
        row_i = idx // cols
        ox = col_i * panel_w
        oy = top_banner + row_i * panel_h
        pw = panel_w - pad_l - pad_r
        ph = panel_h - pad_t - pad_b
        px0 = ox + pad_l
        py0 = oy + pad_t

        x_min, x_max, y_min, y_max = _compute_bounds(panel)
        if panel.equal_aspect:
            data_w = x_max - x_min
            data_h = y_max - y_min
            scale = min(pw / data_w, ph / data_h)
            cx = (x_min + x_max) / 2.0
            cy = (y_min + y_max) / 2.0
            x_min = cx - (pw / scale) / 2.0
            x_max = cx + (pw / scale) / 2.0
            y_min = cy - (ph / scale) / 2.0
            y_max = cy + (ph / scale) / 2.0

        def map_x(val: float) -> float:
            return px0 + (val - x_min) / (x_max - x_min) * pw

        def map_y(val: float) -> float:
            return py0 + ph - (val - y_min) / (y_max - y_min) * ph

        # Panel frame & title
        svg_parts.append(
            f'<rect x="{px0}" y="{py0}" width="{pw}" height="{ph}" '
            f'fill="#f9fbfc" stroke="#cbd5e1" stroke-width="1"/>'
        )
        svg_parts.append(
            f'<text x="{px0 + pw / 2:.1f}" y="{oy + 24}" text-anchor="middle" '
            f'font-size="14" font-weight="bold" fill="#0f2d3c">{html.escape(panel.title)}</text>'
        )

        if ctx:
            ctx.set_source_rgb(*_hex_to_rgb("#f9fbfc"))
            ctx.rectangle(px0, py0, pw, ph)
            ctx.fill()
            ctx.set_source_rgb(*_hex_to_rgb("#cbd5e1"))
            ctx.set_line_width(1.0)
            ctx.rectangle(px0, py0, pw, ph)
            ctx.stroke()

            ctx.set_source_rgb(*_hex_to_rgb("#0f2d3c"))
            ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(14)
            ext = ctx.text_extents(panel.title)
            ctx.move_to(px0 + (pw - ext.width) / 2, oy + 24)
            ctx.show_text(panel.title)

        # Gridlines and ticks
        for xv in _ticks(x_min, x_max, 5):
            sx = map_x(xv)
            svg_parts.append(
                f'<line x1="{sx:.1f}" y1="{py0}" x2="{sx:.1f}" y2="{py0 + ph}" '
                f'stroke="#e2e8f0" stroke-width="1"/>'
            )
            lbl = f"{xv:.1f}" if abs(x_max - x_min) < 20 else f"{xv:.0f}"
            svg_parts.append(
                f'<text x="{sx:.1f}" y="{py0 + ph + 16}" text-anchor="middle" '
                f'font-size="11" fill="#475569">{lbl}</text>'
            )
            if ctx:
                ctx.set_source_rgb(*_hex_to_rgb("#e2e8f0"))
                ctx.set_line_width(1.0)
                ctx.move_to(sx, py0)
                ctx.line_to(sx, py0 + ph)
                ctx.stroke()
                ctx.set_source_rgb(*_hex_to_rgb("#475569"))
                ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                ctx.set_font_size(11)
                ext = ctx.text_extents(lbl)
                ctx.move_to(sx - ext.width / 2, py0 + ph + 16)
                ctx.show_text(lbl)

        for yv in _ticks(y_min, y_max, 5):
            sy = map_y(yv)
            svg_parts.append(
                f'<line x1="{px0}" y1="{sy:.1f}" x2="{px0 + pw}" y2="{sy:.1f}" '
                f'stroke="#e2e8f0" stroke-width="1"/>'
            )
            lbl = f"{yv:.1f}" if abs(y_max - y_min) < 20 else f"{yv:.0f}"
            svg_parts.append(
                f'<text x="{px0 - 8}" y="{sy + 4:.1f}" text-anchor="end" '
                f'font-size="11" fill="#475569">{lbl}</text>'
            )
            if ctx:
                ctx.set_source_rgb(*_hex_to_rgb("#e2e8f0"))
                ctx.set_line_width(1.0)
                ctx.move_to(px0, sy)
                ctx.line_to(px0 + pw, sy)
                ctx.stroke()
                ctx.set_source_rgb(*_hex_to_rgb("#475569"))
                ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                ctx.set_font_size(11)
                ext = ctx.text_extents(lbl)
                ctx.move_to(px0 - 8 - ext.width, sy + 4)
                ctx.show_text(lbl)

        # Reference horizontal lines
        for hval, hcolor in panel.hlines:
            sy = map_y(hval)
            svg_parts.append(
                f'<line x1="{px0}" y1="{sy:.1f}" x2="{px0 + pw}" y2="{sy:.1f}" '
                f'stroke="{hcolor}" stroke-width="1.2" stroke-dasharray="4,4"/>'
            )
            if ctx:
                ctx.save()
                ctx.set_source_rgb(*_hex_to_rgb(hcolor))
                ctx.set_line_width(1.2)
                ctx.set_dash([4.0, 4.0])
                ctx.move_to(px0, sy)
                ctx.line_to(px0 + pw, sy)
                ctx.stroke()
                ctx.restore()

        # Plot series
        for s in panel.series:
            if not s.x or not s.y:
                continue
            pts = [(map_x(xv), map_y(yv)) for xv, yv in zip(s.x, s.y)]
            pt_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
            dash_attr = ' stroke-dasharray="6,4"' if s.dashed else ""
            svg_parts.append(
                f'<polyline fill="none" stroke="{s.color}" stroke-width="{s.stroke_width}" '
                f'points="{pt_str}"{dash_attr}/>'
            )
            if s.markers:
                for px, py in pts:
                    svg_parts.append(
                        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="{s.color}"/>'
                    )
            if ctx:
                ctx.save()
                ctx.set_source_rgb(*_hex_to_rgb(s.color))
                ctx.set_line_width(s.stroke_width)
                if s.dashed:
                    ctx.set_dash([6.0, 4.0])
                ctx.move_to(pts[0][0], pts[0][1])
                for px, py in pts[1:]:
                    ctx.line_to(px, py)
                ctx.stroke()
                if s.markers:
                    ctx.set_dash([])
                    for px, py in pts:
                        ctx.arc(px, py, 3.5, 0, 6.283185)
                        ctx.fill()
                ctx.restore()

        # Axis labels
        svg_parts.append(
            f'<text x="{px0 + pw / 2:.1f}" y="{py0 + ph + 38}" text-anchor="middle" '
            f'font-size="12" fill="#1e293b">{html.escape(panel.x_label)}</text>'
        )
        svg_parts.append(
            f'<text x="{ox + 18}" y="{py0 + ph / 2:.1f}" text-anchor="middle" '
            f'font-size="12" fill="#1e293b" '
            f'transform="rotate(-90 {ox + 18} {py0 + ph / 2:.1f})">{html.escape(panel.y_label)}</text>'
        )
        if ctx:
            ctx.set_source_rgb(*_hex_to_rgb("#1e293b"))
            ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            ctx.set_font_size(12)
            ext = ctx.text_extents(panel.x_label)
            ctx.move_to(px0 + (pw - ext.width) / 2, py0 + ph + 38)
            ctx.show_text(panel.x_label)

            ctx.save()
            ctx.translate(ox + 18, py0 + ph / 2)
            ctx.rotate(-1.5707963)
            ext_y = ctx.text_extents(panel.y_label)
            ctx.move_to(-ext_y.width / 2, 0)
            ctx.show_text(panel.y_label)
            ctx.restore()

        # Legend (top-left inside panel with subtle white backdrop)
        leg_x = px0 + 10
        leg_y = py0 + 14
        if panel.series:
            max_lbl = max(len(s.label) for s in panel.series)
            box_w = 34 + max_lbl * 6.5
            box_h = 8 + 16 * len(panel.series)
            svg_parts.append(
                f'<rect x="{leg_x - 5}" y="{leg_y - 10}" width="{box_w:.1f}" height="{box_h}" '
                f'rx="4" fill="#ffffff" fill-opacity="0.88" stroke="#e2e8f0" stroke-width="1"/>'
            )
            if ctx:
                ctx.set_source_rgba(1, 1, 1, 0.88)
                ctx.rectangle(leg_x - 5, leg_y - 10, box_w, box_h)
                ctx.fill()
                ctx.set_source_rgb(*_hex_to_rgb("#e2e8f0"))
                ctx.set_line_width(1.0)
                ctx.rectangle(leg_x - 5, leg_y - 10, box_w, box_h)
                ctx.stroke()
        for s in panel.series:
            svg_parts.append(
                f'<line x1="{leg_x}" y1="{leg_y}" x2="{leg_x + 18}" y2="{leg_y}" '
                f'stroke="{s.color}" stroke-width="2.5"'
                + (' stroke-dasharray="4,3"' if s.dashed else "")
                + "/>"
            )
            svg_parts.append(
                f'<text x="{leg_x + 24}" y="{leg_y + 4}" font-size="11" fill="#0f2d3c">'
                f'{html.escape(s.label)}</text>'
            )
            if ctx:
                ctx.save()
                ctx.set_source_rgb(*_hex_to_rgb(s.color))
                ctx.set_line_width(2.5)
                if s.dashed:
                    ctx.set_dash([4.0, 3.0])
                ctx.move_to(leg_x, leg_y)
                ctx.line_to(leg_x + 18, leg_y)
                ctx.stroke()
                ctx.restore()
                ctx.set_source_rgb(*_hex_to_rgb("#0f2d3c"))
                ctx.set_font_size(11)
                ctx.move_to(leg_x + 24, leg_y + 4)
                ctx.show_text(s.label)
            leg_y += 16

    svg_parts.append("</svg>")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg_parts))

    if surface and png_path:
        os.makedirs(os.path.dirname(os.path.abspath(png_path)), exist_ok=True)
        surface.write_to_png(png_path)
