"""Generic PDK for gdsfactory."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache

from gdsfactory.get_factories import get_cells
from gdsfactory.pdk import Pdk
from pdk_schema import MaterialCard
from pydantic import TypeAdapter

from gpdk import (
    _schematic,  # noqa: F401  # registers cell metadata annotations
    cells,
    config,
    models,
    tech,
)
from gpdk.config import PATH
from gpdk.material_cards import MATERIAL_CARDS
from gpdk.models import declarations as _model_declarations  # noqa: F401
from gpdk.routing_strategies import routing_strategies
from gpdk.simulation_settings import materials_index
from gpdk.tech import (
    CONSTANTS,
    LAYER,
    LAYER_CONNECTIVITY,
    LAYER_STACK,
    LAYER_VIEWS,
    cross_sections,
    layer_transitions,
)

__version__ = "0.0.1"

# The cells of ``gpdk.cells.containers``, by leaf name. gdsfactory 10's ``Pdk`` has no
# ``containers`` field and its ``cells`` is a view of every declaration under the
# prefix (container cells included), so the split is made here.
_containers = get_cells([cells.containers])


_material_cards_adapter = TypeAdapter(dict[str, MaterialCard])


@dataclass
class _MaterialCardPdk(Pdk):
    """Declare project material cards and containers on the gdsfactory PDK.

    gdsfactory 10's ``Pdk`` is a dataclass, so the two extra fields are dataclass
    fields. ``material_cards`` is validated on construction.
    """

    containers: Mapping[str, Callable[..., object]] = field(default_factory=dict)
    material_cards: dict[str, MaterialCard] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Build the base PDK, then validate the material cards."""
        super().__post_init__()
        self.material_cards = _material_cards_adapter.validate_python(
            self.material_cards
        )


@lru_cache
def get_pdk() -> _MaterialCardPdk:
    """Return the generic PDK.

    Its ``cells`` are the declarations under the ``gpdk`` prefix (the view gdsfactory
    10 gives a prefixed ``Pdk``); ``containers`` are those of ``gpdk.cells.containers``.
    ``models`` is not a field: gdsfactory 10 declares models with ``@gf.model``, which
    ``gpdk.models.declarations`` does for every model of ``gpdk_py_models``.
    """
    return _MaterialCardPdk(
        name="gpdk",
        version=__version__,
        prefix="gpdk",
        containers=_containers,
        cross_sections=cross_sections,
        layers=LAYER,
        layer_stack=LAYER_STACK,
        layer_views=LAYER_VIEWS,
        layer_transitions=layer_transitions,
        materials_index=materials_index,
        material_cards=MATERIAL_CARDS,
        constants=CONSTANTS,
        connectivity=LAYER_CONNECTIVITY,
        routing_strategies=routing_strategies,
    )


def activate_pdk() -> None:
    """Do nothing: gdsfactory 10 has no PDK activation.

    A build resolves names in its project's context, and ``Pdk.activate()`` is a
    no-op that warns there. The function stays so that code written for gdsfactory 9
    (``gpdk.activate_pdk()``) keeps running; ``gpdk.PDK`` is a plain value.
    """


PDK = get_pdk()

__all__ = [
    "LAYER",
    "LAYER_STACK",
    "LAYER_VIEWS",
    "MATERIAL_CARDS",
    "PATH",
    "PDK",
    "activate_pdk",
    "cells",
    "config",
    "get_pdk",
    "models",
    "tech",
]
