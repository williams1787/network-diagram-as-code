# Network diagram as code

[![test](https://github.com/williams1787/network-diagram-as-code/actions/workflows/test.yml/badge.svg)](https://github.com/williams1787/network-diagram-as-code/actions/workflows/test.yml)

**What it does:** turns a short YAML file describing a network (devices, links, VLANs) into a
[draw.io](https://www.drawio.com/) diagram you can open and edit, plus an SVG preview. It checks
the YAML first: a management IP in the wrong subnet, overlapping VLANs or a link to a device
that doesn't exist all stop the build. It can also read an LLDP export from the switches to fill
in port numbers and spot anything that has drifted from the YAML.

**Why I built it:** hand-drawn network diagrams go out of date the day after someone draws them.
Keeping the network in a text file means a change is a one-line edit, it's reviewed like code,
and the diagram is always rebuilt from the same source.

**What it shows:** network design (VLANs, VRRP, firewall HA, LAGs), Python, testing, documentation as code.

---

![Example diagram of the fictional Contoso network](examples/contoso/network.svg)

*Generated from [`examples/contoso/network.yaml`](examples/contoso/network.yaml), a made-up network.
Open [`network.drawio`](examples/contoso/network.drawio) in draw.io to edit it; the draw.io version also shows switch ports.*

## How to use it

```bash
pip install .
netdiagram examples/contoso/network.yaml --svg examples/contoso/network.svg
```

Describe the network in YAML:

```yaml
site: Contoso head office
tiers: [internet, wan, security, core, access, edge]   # diagram rows, top to bottom

vlans:
  - { id: 99, name: Management, subnet: 10.99.0.0/24, gateway: 10.99.0.1 }

devices:
  - { name: core01, type: switch, tier: core, model: Core switch, mgmt_vlan: 99, mgmt_ip: 10.99.0.11 }
  - { name: sw-block-a, type: switch, tier: access, mgmt_vlan: 99, mgmt_ip: 10.99.0.31 }

links:
  - { from: core01, to: sw-block-a, type: lag, label: 2x 10G }
```

Device types: `internet router firewall switch server hypervisor storage ap controller printer phone client`.
Link types: `trunk lag access wan ha wireless` (each has its own line style).

## Checks

`--check` validates without drawing. Every problem is listed in one go:

```text
$ netdiagram network.yaml --check
network.yaml: 2 problem(s):
  - sw-block-a: management IP 10.10.0.50 is outside VLAN 99 (10.99.0.0/24)
  - link sw-block-a - sw-99: unknown device 'sw-99'
```

## Drift check with LLDP

Export LLDP neighbours from the switches as a CSV (`local_device,local_port,remote_device,remote_port`)
and pass it in:

```text
$ netdiagram examples/contoso/network.yaml --lldp examples/contoso/lldp-neighbours.csv --check
LLDP: filled 10 port(s), added 1 link(s)
  + link not in YAML: sw-library 1/2/2 - core02 1/1/3
  ! device seen by LLDP but not in YAML: sw-sports-hall
```

`--check` exits with code 3 when it finds drift, so it can run on a schedule and alert someone.

| Exit code | Meaning |
| --- | --- |
| 0 | OK |
| 1 | The YAML has problems |
| 2 | File not found |
| 3 | `--check` with `--lldp` found drift |

## Tests

```bash
pip install .[test]
pytest
```

The tests cover the validation rules and the layout (no overlapping boxes, related devices kept
together), and check that the committed example diagrams still match what the code generates.

## Notes

- The layout is deliberately simple: one row per tier, with each device placed under what it
  connects to. For a large site, split it into one YAML file per building.
- Everything in `examples/` is fictional.
- Written with help from [Claude Code](https://claude.com/claude-code). The data model and the
  checks are based on how I document real school and office networks.

MIT licence.
