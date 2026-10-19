"""Load a network description from YAML and check it makes sense before drawing it."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEVICE_TYPES = {
    "internet", "router", "firewall", "switch", "server", "hypervisor", "storage",
    "ap", "controller", "printer", "phone", "client",
}
LINK_TYPES = {"trunk", "lag", "access", "wan", "ha", "wireless"}
DEFAULT_TIERS = ["internet", "wan", "security", "core", "access", "servers", "wireless", "endpoints"]


class ValidationError(Exception):
    """Raised with every problem found, so they can all be fixed in one go."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass
class Vlan:
    id: int
    name: str
    subnet: ipaddress.IPv4Network | None = None
    gateway: ipaddress.IPv4Address | None = None


@dataclass
class Device:
    name: str
    type: str
    tier: str
    model: str = ""
    mgmt_ip: ipaddress.IPv4Address | None = None
    mgmt_vlan: int | None = None
    notes: str = ""


@dataclass
class Link:
    a: str
    b: str
    type: str = "access"
    label: str = ""
    vlans: list[int] = field(default_factory=list)
    a_port: str = ""
    b_port: str = ""

    @property
    def key(self) -> frozenset[str]:
        return frozenset((self.a, self.b))


@dataclass
class Network:
    site: str
    tiers: list[str]
    vlans: dict[int, Vlan]
    devices: dict[str, Device]
    links: list[Link]

    def vlan_for_ip(self, ip: ipaddress.IPv4Address) -> Vlan | None:
        return next((v for v in self.vlans.values() if v.subnet and ip in v.subnet), None)


def load(path: str | Path) -> Network:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return parse(data)


def parse(data: dict) -> Network:
    problems: list[str] = []

    site = str(data.get("site") or "Network")
    tiers = list(data.get("tiers") or DEFAULT_TIERS)

    # VLANs
    vlans: dict[int, Vlan] = {}
    for i, raw in enumerate(data.get("vlans") or []):
        where = f"vlans[{i}]"
        try:
            vid = int(raw["id"])
        except (KeyError, TypeError, ValueError):
            problems.append(f"{where}: needs a numeric 'id'")
            continue
        if not 1 <= vid <= 4094:
            problems.append(f"VLAN {vid}: id must be 1-4094")
        if vid in vlans:
            problems.append(f"VLAN {vid}: defined twice")
        vlan = Vlan(id=vid, name=str(raw.get("name") or f"VLAN {vid}"))
        if raw.get("subnet"):
            try:
                vlan.subnet = ipaddress.IPv4Network(str(raw["subnet"]), strict=True)
            except ValueError as e:
                problems.append(f"VLAN {vid}: bad subnet '{raw['subnet']}' ({e})")
        if raw.get("gateway"):
            try:
                vlan.gateway = ipaddress.IPv4Address(str(raw["gateway"]))
                if vlan.subnet and vlan.gateway not in vlan.subnet:
                    problems.append(f"VLAN {vid}: gateway {vlan.gateway} is outside {vlan.subnet}")
            except ValueError:
                problems.append(f"VLAN {vid}: bad gateway '{raw['gateway']}'")
        vlans[vid] = vlan

    with_subnets = [v for v in vlans.values() if v.subnet]
    for i, v1 in enumerate(with_subnets):
        for v2 in with_subnets[i + 1:]:
            if v1.subnet.overlaps(v2.subnet):
                problems.append(f"VLAN {v1.id} ({v1.subnet}) overlaps VLAN {v2.id} ({v2.subnet})")

    # Devices
    devices: dict[str, Device] = {}
    seen_ips: dict[ipaddress.IPv4Address, str] = {}
    for i, raw in enumerate(data.get("devices") or []):
        name = str((raw or {}).get("name") or "").strip()
        if not name:
            problems.append(f"devices[{i}]: needs a 'name'")
            continue
        if name in devices:
            problems.append(f"{name}: device defined twice")
        dtype = str(raw.get("type") or "")
        if dtype not in DEVICE_TYPES:
            problems.append(f"{name}: unknown type '{dtype}' (use one of: {', '.join(sorted(DEVICE_TYPES))})")
        tier = str(raw.get("tier") or "")
        if tier not in tiers:
            problems.append(f"{name}: unknown tier '{tier}' (tiers: {', '.join(tiers)})")
        dev = Device(name=name, type=dtype, tier=tier, model=str(raw.get("model") or ""), notes=str(raw.get("notes") or ""))
        if raw.get("mgmt_vlan") is not None:
            dev.mgmt_vlan = int(raw["mgmt_vlan"])
            if dev.mgmt_vlan not in vlans:
                problems.append(f"{name}: management VLAN {dev.mgmt_vlan} is not defined")
        if raw.get("mgmt_ip"):
            try:
                dev.mgmt_ip = ipaddress.IPv4Address(str(raw["mgmt_ip"]))
            except ValueError:
                problems.append(f"{name}: bad management IP '{raw['mgmt_ip']}'")
        if dev.mgmt_ip:
            if dev.mgmt_ip in seen_ips:
                problems.append(f"{name}: management IP {dev.mgmt_ip} is already used by {seen_ips[dev.mgmt_ip]}")
            seen_ips[dev.mgmt_ip] = name
            mv = vlans.get(dev.mgmt_vlan) if dev.mgmt_vlan else None
            if mv and mv.subnet and dev.mgmt_ip not in mv.subnet:
                problems.append(f"{name}: management IP {dev.mgmt_ip} is outside VLAN {mv.id} ({mv.subnet})")
        devices[name] = dev

    # Links
    links: list[Link] = []
    seen_links: set[frozenset[str]] = set()
    for i, raw in enumerate(data.get("links") or []):
        a, b = str((raw or {}).get("from") or ""), str((raw or {}).get("to") or "")
        where = f"link {a or '?'} - {b or '?'}"
        for end in (a, b):
            if end not in devices:
                problems.append(f"{where}: unknown device '{end}'")
        if a and a == b:
            problems.append(f"{where}: a device can't link to itself")
        ltype = str(raw.get("type") or "access")
        if ltype not in LINK_TYPES:
            problems.append(f"{where}: unknown link type '{ltype}' (use one of: {', '.join(sorted(LINK_TYPES))})")
        link_vlans = [int(v) for v in raw.get("vlans") or []]
        for v in link_vlans:
            if v not in vlans:
                problems.append(f"{where}: VLAN {v} is not defined")
        link = Link(a=a, b=b, type=ltype, label=str(raw.get("label") or ""), vlans=link_vlans,
                    a_port=str(raw.get("from_port") or ""), b_port=str(raw.get("to_port") or ""))
        if link.key in seen_links:
            problems.append(f"{where}: defined twice (use one link with a label like '2x 10G LAG')")
        seen_links.add(link.key)
        links.append(link)

    if not devices:
        problems.append("no devices defined")
    if problems:
        raise ValidationError(problems)
    return Network(site=site, tiers=tiers, vlans=vlans, devices=devices, links=links)
