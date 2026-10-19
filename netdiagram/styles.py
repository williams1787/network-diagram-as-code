"""Colours and line styles shared by the draw.io and SVG writers."""

# type: (fill, stroke)
DEVICE_COLOURS = {
    "internet":   ("#f5f5f5", "#666666"),
    "router":     ("#dae8fc", "#6c8ebf"),
    "firewall":   ("#f8cecc", "#b85450"),
    "switch":     ("#d5e8d4", "#82b366"),
    "server":     ("#fff2cc", "#d6b656"),
    "hypervisor": ("#fff2cc", "#d6b656"),
    "storage":    ("#ffe6cc", "#d79b00"),
    "ap":         ("#e1d5e7", "#9673a6"),
    "controller": ("#e1d5e7", "#9673a6"),
    "printer":    ("#f5f5f5", "#666666"),
    "phone":      ("#f5f5f5", "#666666"),
    "client":     ("#f5f5f5", "#666666"),
}

# type: (stroke colour, width, dash pattern or None)
LINK_STYLES = {
    "trunk":    ("#333333", 2, None),
    "lag":      ("#333333", 4, None),
    "access":   ("#666666", 1, None),
    "wan":      ("#b85450", 2, "6 4"),
    "ha":       ("#b85450", 1, "2 3"),
    "wireless": ("#9673a6", 1, "1 4"),
}

TIER_BAND = "#fafafa"
TIER_TEXT = "#888888"


def device_label_lines(dev) -> list[str]:
    lines = [dev.name]
    if dev.model:
        lines.append(dev.model)
    if dev.mgmt_ip:
        lines.append(str(dev.mgmt_ip))
    return lines


def link_label(link) -> str:
    parts = [link.label] if link.label else []
    if link.vlans:
        parts.append("VLAN " + ",".join(str(v) for v in link.vlans))
    return " | ".join(parts)
