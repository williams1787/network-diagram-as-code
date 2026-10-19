"""Write an SVG preview from the same layout, so the diagram shows on GitHub without draw.io."""

from __future__ import annotations

from xml.sax.saxutils import escape

from .layout import Layout
from .model import Network
from .styles import DEVICE_COLOURS, LINK_STYLES, TIER_BAND, TIER_TEXT, device_label_lines, link_label

FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


def _text(x, y, s, size=11, weight="normal", anchor="middle", fill="#222222"):
    return (f"<text x='{x:g}' y='{y:g}' {FONT} font-size='{size}' font-weight='{weight}' "
            f"text-anchor='{anchor}' fill='{fill}'>{escape(s)}</text>")


def render(net: Network, lay: Layout) -> str:
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{lay.width:g}' height='{lay.height:g}' "
           f"viewBox='0 0 {lay.width:g} {lay.height:g}'>",
           f"<rect width='100%' height='100%' fill='#ffffff'/>",
           _text(20, 38, net.site, size=18, weight="bold", anchor="start")]

    band_w = lay.legend.x - 40
    for tier, y in lay.rows:
        out.append(f"<rect x='20' y='{y - 15:g}' width='{band_w:g}' height='94' fill='{TIER_BAND}'/>")
        out.append(_text(30, y + 36, tier.upper(), size=11, weight="bold", anchor="start", fill=TIER_TEXT))

    # Links first, so boxes sit on top of them
    for link in net.links:
        a, b = lay.boxes[link.a], lay.boxes[link.b]
        colour, width, dash = LINK_STYLES[link.type]
        dash_attr = f" stroke-dasharray='{dash}'" if dash else ""
        out.append(f"<line x1='{a.cx:g}' y1='{a.cy:g}' x2='{b.cx:g}' y2='{b.cy:g}' stroke='{colour}' "
                   f"stroke-width='{width}'{dash_attr}/>")

    for dev in net.devices.values():
        b = lay.boxes[dev.name]
        fill, stroke = DEVICE_COLOURS[dev.type]
        if dev.type == "internet":
            out.append(f"<ellipse cx='{b.cx:g}' cy='{b.cy:g}' rx='{b.w / 2:g}' ry='{b.h / 2:g}' fill='{fill}' stroke='{stroke}'/>")
        else:
            out.append(f"<rect x='{b.x:g}' y='{b.y:g}' width='{b.w:g}' height='{b.h:g}' rx='8' fill='{fill}' stroke='{stroke}'/>")
        lines = device_label_lines(dev)
        top = b.cy - (len(lines) - 1) * 7 + 4
        for i, line in enumerate(lines):
            out.append(_text(b.cx, top + i * 14, line, size=11 if i else 12, weight="bold" if i == 0 else "normal"))

    # Link labels last, on a white background so lines don't run through them
    for link in net.links:
        label = link_label(link)
        if not label:
            continue
        a, b = lay.boxes[link.a], lay.boxes[link.b]
        mx, my = (a.cx + b.cx) / 2, (a.cy + b.cy) / 2
        w = 6 * len(label) + 8
        out.append(f"<rect x='{mx - w / 2:g}' y='{my - 9:g}' width='{w:g}' height='16' fill='#ffffff' opacity='0.9'/>")
        out.append(_text(mx, my + 3, label, size=10, fill="#444444"))

    lg = lay.legend
    out.append(f"<rect x='{lg.x:g}' y='{lg.y:g}' width='{lg.w:g}' height='{lg.h:g}' fill='#ffffff' stroke='#999999'/>")
    out.append(_text(lg.x + 10, lg.y + 20, "VLANs", size=12, weight="bold", anchor="start"))
    for i, v in enumerate(sorted(net.vlans.values(), key=lambda v: v.id)):
        y = lg.y + 42 + i * 20
        out.append(_text(lg.x + 10, y, str(v.id), size=10, anchor="start"))
        out.append(_text(lg.x + 45, y, v.name, size=10, anchor="start"))
        out.append(_text(lg.x + 150, y, str(v.subnet or ""), size=10, anchor="start"))

    out.append("</svg>")
    return "\n".join(out) + "\n"
