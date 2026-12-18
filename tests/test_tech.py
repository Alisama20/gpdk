"""Tests for PDK technology parity with gdsfactory core's generic PDK."""

import dataclasses

import pytest
from pydantic import ValidationError

import gpdk


def test_pdk_exposes_materials_index():
    """The PDK passes materials_index through to the Pdk."""
    assert gpdk.PDK.materials_index
    assert "Si" in gpdk.PDK.materials_index


def test_pdk_containers_are_the_container_module_cells():
    """``containers`` holds the cells of ``gpdk.cells.containers``, by leaf name.

    gdsfactory 10's ``Pdk.cells`` is a view of every declaration under the prefix, so
    the containers are also in it, by qualified name (docs/adr/0002-gdsfactory-10.md,
    item 3). ``pack_doe`` of gdsfactory 9 is in neither: gdsfactory 10 has no such cell
    (it has ``pack_doe_grid``; item 4).
    """
    assert gpdk.PDK.containers
    assert "pack_doe_grid" in gpdk.PDK.containers
    assert "pack_doe" not in gpdk.PDK.containers
    assert "pack_doe" not in gpdk.PDK.cells
    for name, factory in gpdk.PDK.containers.items():
        assert factory.__module__ == "gpdk.cells.containers", name
        assert f"gpdk.cells.containers.{name}" in gpdk.PDK.cells, name
    assert "straight" not in gpdk.PDK.containers


def test_pdk_exposes_material_cards() -> None:
    """The PDK carries its project material cards for gsim."""
    assert gpdk.PDK.material_cards == gpdk.MATERIAL_CARDS


def test_pdk_material_cards_survive_copy_and_dump() -> None:
    """Cards are declared data, not an unserialized runtime attribute.

    gdsfactory 10's ``Pdk`` is a dataclass, not a pydantic model: a copy is
    ``dataclasses.replace`` and the cards are dumped one by one.
    """
    card = gpdk.MATERIAL_CARDS["Si"]
    copy = dataclasses.replace(gpdk.PDK)
    assert copy is not gpdk.PDK
    assert type(copy) is type(gpdk.PDK)
    for pdk in (gpdk.PDK, copy):
        assert pdk.material_cards["Si"] == card
        dumped = {
            name: value.model_dump() for name, value in pdk.material_cards.items()
        }
        assert dumped["Si"] == card.model_dump()
        assert dumped.keys() == gpdk.MATERIAL_CARDS.keys()


def test_pdk_rejects_invalid_material_card() -> None:
    """Reject invalid cards before publishing the PDK to a simulator."""
    with pytest.raises(ValidationError):
        type(gpdk.PDK)(name="invalid", material_cards={"Si": {"name": "Si"}})
    with pytest.raises(ValidationError):
        dataclasses.replace(gpdk.PDK, material_cards={"Si": {"name": "Si"}})
