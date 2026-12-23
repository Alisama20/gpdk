"""SAX models for Sparameter circuit simulations."""

import inspect
from collections.abc import Callable

import sax

from .couplers import *
from .passive import *
from .waveguides import *

try:
    import circulax  # noqa: F401
except ModuleNotFoundError as error:
    if error.name != "circulax":
        raise
else:
    from .active import *

################
# Models Dict
################


def get_models() -> dict[str, Callable[..., sax.SDict]]:
    """Return a dictionary of all models in this module."""
    models = {}
    for name, func in list(globals().items()):
        # Skip get_models itself and private functions
        if name == "get_models" or name.startswith("_"):
            continue
        if not callable(func):
            continue
        try:
            sig = inspect.signature(func)
        except (ValueError, TypeError):
            continue
        # Check for sax.SDict return type: either the evaluated alias object
        # (`-> sax.SDict` without `from __future__ import annotations`) or a
        # string annotation containing "sdict" (case-insensitive).
        return_anno = sig.return_annotation
        if return_anno == sax.SDict or "sdict" in str(return_anno).lower():
            models[name] = func
    return models
