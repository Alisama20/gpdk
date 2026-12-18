"""Technology definitions for the generic PDK."""

import functools
from collections.abc import Callable, Sequence
from functools import partial
from typing import Any

import gdsfactory as gf
from gdsfactory.cross_section import cross_sections
from gdsfactory.technology import LayerViews
from gdsfactory.typings import RoutingStrategy

from gpdk.config import PATH
from gpdk.layer_map import LAYER
from gpdk.layer_stack import LAYER_STACK

LAYER_VIEWS = LayerViews.from_yaml(PATH.lyp_yaml)


def support_nets(func: Callable[..., Any]) -> RoutingStrategy:
    """Adapt a ``ports1``/``ports2`` bundle router to the three ways it is called.

    gdsfactory 10's own ``support_nets`` accepts ``(component, nets)`` and
    ``(component, ports1=, ports2=)`` but not the form its ``from_yaml`` uses,
    ``strategy(component, ports1, ports2, **settings)`` with the port lists
    positional: that call raises, and ``from_yaml`` turns the error into a
    "Routing failed" warning and skips the route (docs/adr/0002-gdsfactory-10.md,
    item 8). This adapter accepts all three:

    - ``strategy(component, nets)``, a schematic's list of ``(port1, port2)`` pairs;
    - ``strategy(component, ports1, ports2)``, the YAML reader's form;
    - ``strategy(component, ports1=..., ports2=...)``, the gdsfactory 9 form.

    The router is always called with ``ports1=`` and ``ports2=`` keywords.
    """

    @functools.wraps(func)
    def wrapper(
        component: Any,
        *args: Any,
        ports1: Sequence[Any] | None = None,
        ports2: Sequence[Any] | None = None,
        nets: Sequence[tuple[Any, Any]] | None = None,
        **kwargs: Any,
    ) -> Any:
        if len(args) == 1 and nets is None:
            (nets,) = args
        elif len(args) == 2 and ports1 is None and ports2 is None:
            ports1, ports2 = args
        elif args:
            raise TypeError(
                "expected (component, nets) or (component, ports1, ports2); got "
                f"{len(args)} positional arguments after the component "
                "together with keyword ports or nets"
            )
        if nets is not None:
            ports1 = [net[0] for net in nets]
            ports2 = [net[1] for net in nets]
        return func(component, ports1=ports1, ports2=ports2, **kwargs)

    return wrapper


# Port types by marker / port layer. gdsfactory 10 knows three port domains
# (optical, electrical, unspecified): a port of the old free-form type "dc" gets the
# domain "unspecified" there (plan-gf10/step8_port_types.py), so the metal layers map to
# "electrical". "vertical_te" and "vertical_tm" stay as port-type strings:
# `Component.set_port_type` stores them with no warning and leaves the domain
# "optical" (docs/adr/0002-gdsfactory-10.md, item 11; open question Q5). They stay
# distinct, so `PORT_TYPE_TO_MARKER_LAYER` below is still a one-to-one inverse.
PORT_MARKER_LAYER_TO_TYPE = {
    LAYER.PORT: "optical",
    LAYER.PORTE: "electrical",
    LAYER.TE: "vertical_te",
    LAYER.TM: "vertical_tm",
}

PORT_LAYER_TO_TYPE = {
    LAYER.WG: "optical",
    LAYER.WGN: "optical",
    LAYER.SLAB150: "optical",
    LAYER.M1: "electrical",
    LAYER.M2: "electrical",
    LAYER.M3: "electrical",
    LAYER.TE: "vertical_te",
    LAYER.TM: "vertical_tm",
}

PORT_TYPE_TO_MARKER_LAYER = {v: k for k, v in PORT_MARKER_LAYER_TO_TYPE.items()}

LAYER_CONNECTIVITY = [
    ("NPP", "VIAC", "M1"),
    ("PPP", "VIAC", "M1"),
    ("M1", "VIA1", "M2"),
    ("M2", "VIA2", "M3"),
    ("ACTIVE", "VIAC", "M1"),
    ("POLY", "VIAC", "M1"),
    ("MIM", "VIA2", "M3"),
]


# gdsfactory 10 has no ``Constants`` base class: a PDK carries a plain mapping and
# reads it with ``Pdk.get_constant(name)`` (docs/adr/0002-gdsfactory-10.md, item 3).
CONSTANTS: dict[str, float | tuple[float, float]] = {
    "fiber_input_to_output_spacing": 200.0,
    "metal_spacing": 10.0,
    "pad_pitch": 100.0,
    "pad_size": (80.0, 80.0),
    "wavelength": 1.55,
}


layer_transitions = {
    LAYER.WG: "taper",
    LAYER.WG_ABSTRACT: partial(gf.c.taper, cross_section="rib_with_trenches"),
    (LAYER.WG, LAYER.WGN): "taper_sc_nc",
    (LAYER.WGN, LAYER.WG): "taper_nc_sc",
    LAYER.M3: "taper_electrical",
}

route_bundle = partial(gf.routing.route_bundle, cross_section="strip")

routing_strategies: dict[str, RoutingStrategy] = {
    "route_bundle": support_nets(route_bundle),
    "route_bundle_all_angle": support_nets(
        partial(gf.routing.route_bundle_all_angle, cross_section="strip")
    ),
    "route_bundle_electrical": support_nets(
        partial(gf.routing.route_bundle, cross_section="metal_routing")
    ),
    "route_bundle_nitride": support_nets(
        partial(gf.routing.route_bundle, cross_section="nitride")
    ),
    "route_bundle_rib": support_nets(
        partial(gf.routing.route_bundle, cross_section="rib")
    ),
    "route_bundle_metal1": support_nets(
        partial(gf.routing.route_bundle, cross_section="metal1")
    ),
    "route_bundle_metal2": support_nets(
        partial(gf.routing.route_bundle, cross_section="metal2")
    ),
    "route_bundle_metal3": support_nets(
        partial(gf.routing.route_bundle, cross_section="metal3")
    ),
    "route_bundle_sbend": partial(gf.routing.route_bundle_sbend, cross_section="strip"),
    "route_bundle_sbend_nitride": partial(
        gf.routing.route_bundle_sbend, cross_section="nitride"
    ),
    # `bend_s` ports are `o1`/`o2` in gdsfactory 10 whatever the cross-section, so no
    # `port_name="e1"` (see gpdk/routing_strategies.py).
    "route_bundle_sbend_metal3": partial(
        gf.routing.route_bundle_sbend, cross_section="metal3"
    ),
}

__all__ = [
    "LAYER",
    "LAYER_CONNECTIVITY",
    "LAYER_STACK",
    "LAYER_VIEWS",
    "CONSTANTS",
    "cross_sections",
    "layer_transitions",
    "routing_strategies",
]
