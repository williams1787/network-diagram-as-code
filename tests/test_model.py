import copy

import pytest

from netdiagram.model import ValidationError, load, parse

BASE = {
    "site": "Test",
    "tiers": ["core", "access"],
    "vlans": [
        {"id": 10, "name": "Staff", "subnet": "10.10.0.0/24", "gateway": "10.10.0.1"},
        {"id": 99, "name": "Mgmt", "subnet": "10.99.0.0/24"},
    ],
    "devices": [
        {"name": "core01", "type": "switch", "tier": "core", "mgmt_vlan": 99, "mgmt_ip": "10.99.0.11"},
        {"name": "sw01", "type": "switch", "tier": "access", "mgmt_vlan": 99, "mgmt_ip": "10.99.0.21"},
    ],
    "links": [{"from": "core01", "to": "sw01", "type": "trunk", "vlans": [10, 99]}],
}


def problems_for(change):
    data = copy.deepcopy(BASE)
    change(data)
    with pytest.raises(ValidationError) as e:
        parse(data)
    return e.value.problems


def test_valid_network_loads():
    net = parse(copy.deepcopy(BASE))
    assert list(net.devices) == ["core01", "sw01"]
    assert net.links[0].vlans == [10, 99]
    assert str(net.vlans[10].subnet) == "10.10.0.0/24"


def test_example_network_is_valid(example_yaml):
    net = load(example_yaml)
    assert len(net.devices) > 10


def test_link_to_unknown_device():
    p = problems_for(lambda d: d["links"].append({"from": "sw01", "to": "sw99"}))
    assert any("unknown device 'sw99'" in x for x in p)


def test_management_ip_outside_its_vlan():
    p = problems_for(lambda d: d["devices"][1].update(mgmt_ip="10.10.0.50"))
    assert any("outside VLAN 99" in x for x in p)


def test_duplicate_management_ip():
    p = problems_for(lambda d: d["devices"][1].update(mgmt_ip="10.99.0.11"))
    assert any("already used by core01" in x for x in p)


def test_overlapping_subnets():
    p = problems_for(lambda d: d["vlans"].append({"id": 20, "name": "Overlap", "subnet": "10.10.0.128/25"}))
    assert any("overlaps" in x for x in p)


def test_gateway_outside_subnet():
    p = problems_for(lambda d: d["vlans"][0].update(gateway="10.11.0.1"))
    assert any("gateway 10.11.0.1 is outside" in x for x in p)


def test_undefined_vlan_on_link():
    p = problems_for(lambda d: d["links"][0].update(vlans=[10, 30]))
    assert any("VLAN 30 is not defined" in x for x in p)


def test_duplicate_device_and_link():
    def change(d):
        d["devices"].append({"name": "sw01", "type": "switch", "tier": "access"})
        d["links"].append({"from": "sw01", "to": "core01"})
    p = problems_for(change)
    assert any("device defined twice" in x for x in p)
    assert any("defined twice (use one link" in x for x in p)


def test_unknown_type_and_tier():
    p = problems_for(lambda d: d["devices"][1].update(type="toaster", tier="roof"))
    assert any("unknown type 'toaster'" in x for x in p)
    assert any("unknown tier 'roof'" in x for x in p)


def test_reports_every_problem_at_once():
    def change(d):
        d["devices"][1].update(type="toaster")
        d["links"].append({"from": "sw01", "to": "sw99"})
    assert len(problems_for(change)) == 2
