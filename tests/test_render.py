import xml.etree.ElementTree as ET

from netdiagram import drawio, layout, lldp, svg
from netdiagram.cli import main
from netdiagram.model import load


def build(example_yaml, example_lldp=None):
    net = load(example_yaml)
    if example_lldp:
        lldp.merge(net, lldp.read_neighbours(example_lldp))
    return net, layout.compute(net)


def test_no_boxes_overlap(example_yaml):
    _, lay = build(example_yaml)
    boxes = list(lay.boxes.values())
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y


def test_tiers_run_top_to_bottom(example_yaml):
    net, lay = build(example_yaml)
    ys = [y for _, y in lay.rows]
    assert ys == sorted(ys)
    assert lay.boxes["isp-a"].y < lay.boxes["core01"].y < lay.boxes["printers"].y


def test_same_row_pairs_sit_together(example_yaml):
    _, lay = build(example_yaml)
    gap = abs(lay.boxes["hv01"].x - lay.boxes["hv02"].x)
    assert gap == layout.NODE_W + layout.H_GAP


def test_children_sit_under_their_switch(example_yaml):
    _, lay = build(example_yaml)
    # The library APs should be closer to the library switch than to the far switch
    lib = lay.boxes["ap-library"].cx
    assert abs(lib - lay.boxes["sw-library"].cx) < abs(lib - lay.boxes["sw-block-b"].cx)


def test_drawio_has_every_device_and_link(example_yaml):
    net, lay = build(example_yaml)
    root = ET.fromstring(drawio.render(net, lay))
    cells = root.findall(".//mxCell")
    ids = {c.get("id") for c in cells}
    for name in net.devices:
        assert f"dev-{name}" in ids
    edges = [c for c in cells if c.get("edge") == "1"]
    assert len(edges) == len(net.links)
    for e in edges:
        assert e.get("source") in ids and e.get("target") in ids


def test_drawio_output_is_stable(example_yaml):
    net, lay = build(example_yaml)
    assert drawio.render(net, lay) == drawio.render(net, lay)


def test_svg_is_valid_and_labelled(example_yaml):
    net, lay = build(example_yaml)
    text = svg.render(net, lay)
    ET.fromstring(text)
    for name in net.devices:
        assert f">{name}<" in text


def test_lldp_fills_ports_adds_links_and_reports_unknowns(example_yaml, example_lldp):
    net = load(example_yaml)
    before = len(net.links)
    report = lldp.merge(net, lldp.read_neighbours(example_lldp))
    link = next(lk for lk in net.links if lk.key == frozenset(("core01", "sw-block-a")))
    assert (link.a_port, link.b_port) == ("1/1/1", "1/2/1")
    assert len(net.links) == before + 1
    assert report.links_added == ["sw-library 1/2/2 - core02 1/1/3"]
    assert report.unknown_devices == ["sw-sports-hall"]


def test_check_mode_exit_codes(example_yaml, example_lldp, tmp_path, capsys):
    assert main([str(example_yaml), "--check"]) == 0
    assert main([str(example_yaml), "--check", "--lldp", str(example_lldp)]) == 3  # drift found
    bad = tmp_path / "bad.yaml"
    bad.write_text("devices:\n  - {name: a, type: toaster, tier: core}\n")
    assert main([str(bad), "--check"]) == 1
    assert "unknown type 'toaster'" in capsys.readouterr().err
    assert main([str(tmp_path / "missing.yaml")]) == 2


def test_committed_example_is_up_to_date(example_dir, tmp_path):
    """The diagrams in examples/ must match what the current code produces from the YAML."""
    out, out_svg = tmp_path / "n.drawio", tmp_path / "n.svg"
    assert main([str(example_dir / "network.yaml"), "--lldp", str(example_dir / "lldp-neighbours.csv"),
                 "-o", str(out), "--svg", str(out_svg)]) == 0
    assert out.read_text(encoding="utf-8") == (example_dir / "network.drawio").read_text(encoding="utf-8")
    assert out_svg.read_text(encoding="utf-8") == (example_dir / "network.svg").read_text(encoding="utf-8")
