"""Write a .drawio file that opens in diagrams.net / draw.io and can be edited by hand."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

from .layout import Layout
from .model import Network
from .styles import DEVICE_COLOURS, LINK_STYLES, TIER_BAND, TIER_TEXT, device_label_lines, link_label


def _id(prefix: str, name: str) -> str:
    # Stable ids, so regenerating the diagram gives a small, readable git diff
    return f"{prefix}-{re.sub(r'[^A-Za-z0-9_-]', '_', name)}"


def _style(**kv) -> str:
    return "".join(f"{k}={v};" if v is not True else f"{k};" for k, v in kv.items())


def _cell(root, cid, value="", style="", vertex=False, edge=False, source=None, target=None, geo=None):
    attrs = {"id": cid, "value": value, "style": style, "parent": "1"}
    if vertex:
        attrs["vertex"] = "1"
    if edge:
        attrs["edge"] = "1"
        attrs["source"], attrs["target"] = source, target
    cell = ET.SubElement(root, "mxCell", attrs)
    g = ET.SubElement(cell, "mxGeometry", {"as": "geometry"})
    if geo:
        x, y, w, h = geo
        g.attrib.update({"x": f"{x:g}", "y": f"{y:g}", "width": f"{w:g}", "height": f"{h:g}"})
    else:
        g.set("relative", "1")
    return cell


def render(net: Network, lay: Layout) -> str:
    mxfile = ET.Element("mxfile", {"host": "netdiagram"})
    diagram = ET.SubElement(mxfile, "diagram", {"id": _id("site", net.site), "name": net.site})
    model = ET.SubElement(diagram, "mxGraphModel", {
        "grid": "1", "gridSize": "10", "guides": "1", "page": "1",
        "pageWidth": f"{lay.width:g}", "pageHeight": f"{lay.height:g}",
    })
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

    _cell(root, "title", net.site, _style(text=True, html=1, fontSize=18, fontStyle=1, align="left", verticalAlign="middle"),
          vertex=True, geo=(20, 15, 600, 30))

    # Tier bands behind each row
    band_w = lay.legend.x - 40
    for tier, y in lay.rows:
        _cell(root, _id("tier", tier), tier.upper(),
              _style(rounded=0, html=1, fillColor=TIER_BAND, strokeColor="none", align="left", spacingLeft=10,
                     fontColor=TIER_TEXT, fontSize=11, fontStyle=1),
              vertex=True, geo=(20, y - 15, band_w, 94))

    for dev in net.devices.values():
        fill, stroke = DEVICE_COLOURS[dev.type]
        lines = device_label_lines(dev)
        value = f"<b>{html.escape(lines[0])}</b>" + "".join(f"<br>{html.escape(line)}" for line in lines[1:])
        shape = {"ellipse": True, "shape": "cloud"} if dev.type == "internet" else {"rounded": 1}
        b = lay.boxes[dev.name]
        _cell(root, _id("dev", dev.name), value,
              _style(**shape, whiteSpace="wrap", html=1, fillColor=fill, strokeColor=stroke, fontSize=11),
              vertex=True, geo=(b.x, b.y, b.w, b.h))

    for i, link in enumerate(net.links):
        colour, width, dash = LINK_STYLES[link.type]
        style = {"endArrow": "none", "html": 1, "rounded": 0, "strokeColor": colour, "strokeWidth": width,
                 "fontSize": 10, "labelBackgroundColor": "#ffffff"}
        if dash:
            style.update(dashed=1, dashPattern=dash)
        value = html.escape(link_label(link))
        if link.a_port or link.b_port:
            # Ports go on a second line in draw.io only; the SVG preview stays uncluttered
            ports = f"{link.a} {link.a_port or '?'} - {link.b} {link.b_port or '?'}"
            value = f"{value}<br><i>{html.escape(ports)}</i>" if value else f"<i>{html.escape(ports)}</i>"
        _cell(root, f"link-{i}", value, _style(**style), edge=True,
              source=_id("dev", link.a), target=_id("dev", link.b))

    rows = "".join(
        f"<tr><td>{v.id}</td><td>{html.escape(v.name)}</td><td>{v.subnet or ''}</td></tr>"
        for v in sorted(net.vlans.values(), key=lambda v: v.id))
    legend = (f"<b>VLANs</b><table style='font-size:10px;width:100%'>"
              f"<tr><th align='left'>ID</th><th align='left'>Name</th><th align='left'>Subnet</th></tr>{rows}</table>")
    lg = lay.legend
    _cell(root, "legend", legend,
          _style(rounded=0, whiteSpace="wrap", html=1, align="left", verticalAlign="top", spacing=8,
                 fillColor="#ffffff", strokeColor="#999999", fontSize=11),
          vertex=True, geo=(lg.x, lg.y, lg.w, lg.h))

    ET.indent(mxfile)
    return ET.tostring(mxfile, encoding="unicode") + "\n"
