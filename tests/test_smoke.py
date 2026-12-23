"""Smoke tests for the package skeleton."""

import warnings
from importlib.metadata import version

import pytest

import gpdk


def test_version_matches_distribution():
    """The package exposes the installed distribution version."""
    assert isinstance(gpdk.__version__, str)
    assert gpdk.__version__ == version("gpdk-core")


def test_paths_point_inside_the_package():
    """PATH.module points at the installed gpdk package directory."""
    assert gpdk.PATH.module.name == "gpdk"
    assert gpdk.PATH.repo == gpdk.PATH.module.parent


@pytest.mark.parametrize("missing", ["gpdk_py_models", "jax", "sax", "jaxtyping"])
def test_optional_model_registration(monkeypatch, missing):
    """Source-only and partial installs retain layout with actionable guidance."""
    monkeypatch.setattr(
        gpdk, "find_spec", lambda name: None if name == missing else object()
    )
    monkeypatch.setattr(
        gpdk, "get_models", lambda: pytest.fail("Incomplete models loaded")
    )
    gpdk.get_pdk.cache_clear()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            pdk = gpdk.get_pdk()
        assert not pdk.models
        assert callable(pdk.cells["straight"])
        messages = [str(warning.message) for warning in caught]
        if missing == "gpdk_py_models":
            assert not messages
        else:
            assert len(messages) == 1
            assert missing in messages[0]
            assert "gpdk-py-models[jax]" in messages[0]
    finally:
        gpdk.get_pdk.cache_clear()
