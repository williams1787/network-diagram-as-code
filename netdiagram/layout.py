"""Place devices in horizontal tiers (internet at the top, endpoints at the bottom)."""

from __future__ import annotations

from dataclasses import dataclass

from .model import Network

NODE_W, NODE_H = 150, 64
H_GAP, ROW_GAP = 40, 70
MARGIN_LEFT, MARGIN_TOP = 130, 70  # room for tier labels and the title
LEGEND_GAP, LEGEND_W = 60, 260


@dataclass
class Box:
    x: float
    y: float
    w: float = NODE_W
    h: float = NODE_H

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass
class Layout:
    boxes: dict[str, Box]
    rows: list[tuple[str, float]]  # (tier, y of the row)
    width: float
    height: float
    legend: Box


def compute(net: Network) -> Layout:
    rows = [(t, [d for d in net.devices.values() if d.tier == t]) for t in net.tiers]
    rows = [(t, devs) for t, devs in rows if devs]

    neighbours: dict[str, set[str]] = {n: set() for n in net.devices}
    for link in net.links:
        neighbours[link.a].add(link.b)
        neighbours[link.b].add(link.a)

    widest = max(len(devs) for _, devs in rows)
    content_w = widest * NODE_W + (widest - 1) * H_GAP

    boxes: dict[str, Box] = {}
    row_ys: list[tuple[str, float]] = []
    for r, (tier, devs) in enumerate(rows):
        # Order each row under the devices it connects to above, to cut down crossing lines.
        # Devices with no links above keep their YAML order.
        # Devices linked to each other in the same row (an HA pair, say) share one position so they
        # end up side by side instead of with a line running behind other boxes.
        def anchor_of(names):
            placed = [boxes[n].cx for name in names for n in neighbours[name] if n in boxes]
            return sum(placed) / len(placed) if placed else float("inf")

        row_names = {d.name for d in devs}
        group_of: dict[str, frozenset[str]] = {}
        for d in devs:
            if d.name in group_of:
                continue
            group, todo = set(), [d.name]
            while todo:
                n = todo.pop()
                if n not in group:
                    group.add(n)
                    todo.extend(m for m in neighbours[n] if m in row_names)
            for n in group:
                group_of[n] = frozenset(group)

        if r == 0:
            ordered = devs
        else:
            first_idx = {}
            for i, d in enumerate(devs):
                first_idx.setdefault(group_of[d.name], i)
            ordered = sorted(devs, key=lambda d: (anchor_of(group_of[d.name]), first_idx[group_of[d.name]],
                                                  devs.index(d)))
        row_w = len(ordered) * NODE_W + (len(ordered) - 1) * H_GAP
        x0 = MARGIN_LEFT + (content_w - row_w) / 2
        y = MARGIN_TOP + r * (NODE_H + ROW_GAP)
        row_ys.append((tier, y))
        for i, d in enumerate(ordered):
            boxes[d.name] = Box(x=x0 + i * (NODE_W + H_GAP), y=y)

    legend_rows = len(net.vlans) + 1
    legend = Box(x=MARGIN_LEFT + content_w + LEGEND_GAP, y=MARGIN_TOP, w=LEGEND_W, h=30 + legend_rows * 20)
    height = max(MARGIN_TOP + len(rows) * (NODE_H + ROW_GAP), legend.y + legend.h + 40)
    return Layout(boxes=boxes, rows=row_ys, width=legend.x + legend.w + 40, height=height, legend=legend)
