"""Every shipped sample schematic builds through gdsfactory's YAML reader.

The ``*.pic.yml`` files under ``gpdk/samples/`` are the demo circuits that
accompany the PDK (LVS, routing, transceivers, packing). They are not PDK cells,
so ``make test`` only covers them through this module; it builds each one and
requires non-empty geometry so an empty schematic cannot pass.

gdsfactory 10's ``from_yaml`` turns a routing strategy that raises (or that it cannot
find) into a ``UserWarning`` "Routing failed for ..." and skips the route, so a
schematic whose routes are all missing still yields instances. The test therefore
passes the PDK's strategies in explicitly (a ``Pdk`` value is not consulted for them)
and fails on any such warning (docs/adr/0002-gdsfactory-10.md, item 8).
"""

from __future__ import annotations

import importlib.util
import pathlib
import warnings

import gdsfactory as gf
import pytest
import yaml

import gpdk

SAMPLES = pathlib.Path(__file__).resolve().parent.parent / "gpdk" / "samples"
SCHEMATICS = sorted(SAMPLES.rglob("*.pic.yml"))

# Optional packages a routing strategy imports on first call. A schematic that names
# one of these strategies is skipped (with the reason) when the package is missing.
STRATEGY_REQUIRES = {
    "route_astar": ("doroutes",),
    "route_astar_metal3": ("doroutes",),
    "route_bundle_3d": ("doroutes", "kfactory"),
    "route_bundle_playdough": ("playdough",),
}

# Schematics that do not build on gdsfactory 10 yet. Each is a strict xfail: when the
# cause is fixed the test reports XPASS as a failure, and the entry must be removed.
KNOWN_FAILURES = {
    "sample_pack_doe.pic.yml": (
        "pack_doe is a review stub in gdsfactory 10 and GPDK registers no cell of that "
        "name (docs/adr/0002-gdsfactory-10.md, item 4; open question Q7)"
    ),
    # The ports of the pads and via stacks have another cross-section than the routing
    # strategy's `metal3`. gdsfactory 9 inserted a taper from `layer_transitions`;
    # gdsfactory 10's route raises "the route changes cross-section but the config has
    # no transition" (`gdsfactory/_routes.py`), which `from_yaml` reports as a skipped
    # route. GPDK keeps `layer_transitions` as inert data (plan, inventory row 10; Q6).
    "lvs_pass2.pic.yml": (
        "route changes cross-section, no transition in gdsfactory 10 (Q6)"
    ),
    "sample_transceiver.pic.yml": (
        "route changes cross-section, no transition in gdsfactory 10 (Q6)"
    ),
}


def _declares_instances(path: pathlib.Path) -> bool:
    """True if the schematic places at least one instance."""
    return bool(
        (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("instances")
    )


def _strategies_named(node: object) -> set[str]:
    """Every ``routing_strategy`` value found anywhere in a parsed schematic."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "routing_strategy" and isinstance(value, str):
                found.add(value)
            else:
                found |= _strategies_named(value)
    elif isinstance(node, list):
        for value in node:
            found |= _strategies_named(value)
    return found


def _strategies_in(path: pathlib.Path) -> set[str]:
    """The routing strategies a schematic names."""
    return _strategies_named(yaml.safe_load(path.read_text(encoding="utf-8")))


def _param(path: pathlib.Path):
    marks = []
    if path.name in KNOWN_FAILURES:
        marks.append(pytest.mark.xfail(strict=True, reason=KNOWN_FAILURES[path.name]))
    return pytest.param(path, id=path.name, marks=marks)


def test_sample_schematics_are_discovered() -> None:
    """The discovery finds the shipped schematics (guards an empty glob)."""
    assert SCHEMATICS, f"no *.pic.yml found under {SAMPLES}"


def test_known_failures_name_existing_schematics() -> None:
    """A stale entry of ``KNOWN_FAILURES`` must not outlive its file."""
    assert set(KNOWN_FAILURES) <= {path.name for path in SCHEMATICS}


@pytest.mark.parametrize("path", [_param(path) for path in SCHEMATICS])
def test_sample_schematic_builds(path: pathlib.Path) -> None:
    """A shipped schematic builds with every route; one with instances has geometry.

    A blank canvas (no instances) legitimately builds to an empty component, so
    the geometry assertion only applies to schematics that place something.
    """
    strategies = _strategies_in(path)
    for strategy in sorted(strategies & set(STRATEGY_REQUIRES)):
        missing = [
            module
            for module in STRATEGY_REQUIRES[strategy]
            if importlib.util.find_spec(module) is None
        ]
        if missing:
            pytest.skip(
                f"{', '.join(missing)} is not installed: the routing strategy "
                f"{strategy!r} named in {path.name} needs it"
            )
    unknown = strategies - set(gpdk.PDK.routing_strategies)
    assert not unknown, f"{path.name} names routing strategies the PDK lacks: {unknown}"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        component = gf.read.from_yaml(
            str(path), routing_strategies=gpdk.PDK.routing_strategies
        )
    failed = [str(w.message) for w in caught if "Routing failed" in str(w.message)]
    assert not failed, f"{path.name}: routes were skipped: {failed}"

    if _declares_instances(path):
        assert component.insts or component.get_polygons(), (
            f"{path.name} built no nested references or polygons"
        )


# Size (width, height in um) of the two transceiver samples as built on gdsfactory 10.
# The 9.51 GDS of ``transceiver_rings`` has the same box (7963.846 x 5035.5). The 9.51
# ``transceiver_mzi`` was built with its M3 fill on and is 9969.75 x 5890.0; the fill
# is off here (open question Q15), and the height is not asserted against that value.
TRANSCEIVER_SIZES = {
    "transceiver_rings": (7963.846, 5035.5),
    "transceiver_mzi": (9969.75, 5753.0),
}


@pytest.mark.parametrize("name", sorted(TRANSCEIVER_SIZES))
def test_transceiver_sample_builds(name: str) -> None:
    """The ported transceiver samples build, with every route, to the expected size."""
    module = importlib.import_module(f"gpdk.samples.{name}")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        component = getattr(module, name)()
    failed = [str(w.message) for w in caught if "fail" in str(w.message).lower()]
    assert not failed, f"{name}: a route or placement failed: {failed}"
    assert len(component.insts) > 500
    width, height = TRANSCEIVER_SIZES[name]
    assert component.xsize == pytest.approx(width, abs=0.01)
    assert component.ysize == pytest.approx(height, abs=0.01)


@pytest.mark.parametrize("name", sorted(TRANSCEIVER_SIZES))
def test_transceiver_fill_is_off_by_default(name: str) -> None:
    """``fill=True`` needs ``kfactory.utils.fill_tiled``; it raises until Q15 is decided."""
    module = importlib.import_module(f"gpdk.samples.{name}")
    with pytest.raises(NotImplementedError, match="fill_tiled"):
        getattr(module, name)(fill=True)
