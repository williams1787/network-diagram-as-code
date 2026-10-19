"""Compare the YAML with what the switches actually see (an LLDP neighbour export).

Most switches can export LLDP neighbours (for example `show lldp neighbors detail` saved and
converted to CSV). The CSV needs these columns:

    local_device,local_port,remote_device,remote_port

This fills in port numbers on links that are already in the YAML, adds links the YAML is missing,
and lists devices the switches can see that aren't in the YAML at all: a quick drift check.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .model import Link, Network


@dataclass
class MergeReport:
    ports_filled: int = 0
    links_added: list[str] = field(default_factory=list)
    unknown_devices: list[str] = field(default_factory=list)


def read_neighbours(path: str | Path) -> list[tuple[str, str, str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    needed = {"local_device", "local_port", "remote_device", "remote_port"}
    if rows and not needed <= set(rows[0]):
        raise ValueError(f"{path}: needs columns {', '.join(sorted(needed))}")
    return [(r["local_device"].strip(), r["local_port"].strip(), r["remote_device"].strip(), r["remote_port"].strip())
            for r in rows]


def merge(net: Network, neighbours: list[tuple[str, str, str, str]]) -> MergeReport:
    report = MergeReport()
    by_key = {link.key: link for link in net.links}
    unknown: set[str] = set()

    for local, lport, remote, rport in neighbours:
        missing = [d for d in (local, remote) if d not in net.devices]
        if missing:
            unknown.update(missing)
            continue
        key = frozenset((local, remote))
        link = by_key.get(key)
        if link is None:
            link = Link(a=local, b=remote, type="access", label="found by LLDP", a_port=lport, b_port=rport)
            net.links.append(link)
            by_key[key] = link
            report.links_added.append(f"{local} {lport} - {remote} {rport}")
            continue
        # LLDP is seen from both ends; fill whichever side is blank
        for dev, port in ((local, lport), (remote, rport)):
            if dev == link.a and not link.a_port:
                link.a_port, report.ports_filled = port, report.ports_filled + 1
            elif dev == link.b and not link.b_port:
                link.b_port, report.ports_filled = port, report.ports_filled + 1

    report.unknown_devices = sorted(unknown)
    return report
