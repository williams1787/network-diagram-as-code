"""Command line: python -m netdiagram network.yaml -o network.drawio --svg network.svg"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import drawio, layout, lldp, svg
from .model import ValidationError, load


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="netdiagram", description="Build a draw.io network diagram from a YAML file.")
    p.add_argument("yaml", type=Path, help="network description (see examples/contoso/network.yaml)")
    p.add_argument("-o", "--output", type=Path, help="draw.io file to write (default: next to the YAML)")
    p.add_argument("--svg", type=Path, help="also write an SVG preview")
    p.add_argument("--lldp", type=Path, help="LLDP neighbour CSV to fill in ports and check for drift")
    p.add_argument("--check", action="store_true", help="only validate the YAML, don't draw anything")
    args = p.parse_args(argv)

    try:
        net = load(args.yaml)
    except FileNotFoundError:
        print(f"error: {args.yaml} not found", file=sys.stderr)
        return 2
    except ValidationError as e:
        print(f"{args.yaml}: {len(e.problems)} problem(s):", file=sys.stderr)
        for problem in e.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1

    drift = False
    if args.lldp:
        report = lldp.merge(net, lldp.read_neighbours(args.lldp))
        print(f"LLDP: filled {report.ports_filled} port(s), added {len(report.links_added)} link(s)")
        for added in report.links_added:
            print(f"  + link not in YAML: {added}")
        for unknown in report.unknown_devices:
            print(f"  ! device seen by LLDP but not in YAML: {unknown}")
        drift = bool(report.links_added or report.unknown_devices)

    print(f"{args.yaml}: OK ({len(net.devices)} devices, {len(net.links)} links, {len(net.vlans)} VLANs)")
    if args.check:
        return 3 if drift else 0

    lay = layout.compute(net)
    out = args.output or args.yaml.with_suffix(".drawio")
    out.write_text(drawio.render(net, lay), encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    if args.svg:
        args.svg.write_text(svg.render(net, lay), encoding="utf-8", newline="\n")
        print(f"wrote {args.svg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
