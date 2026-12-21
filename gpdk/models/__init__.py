"""Compatibility exports for gpdk_py_models."""

from gpdk._optional import require_module

try:
    from gpdk_py_models import *  # noqa: F403
except ModuleNotFoundError as error:
    if error.name == "gpdk_py_models":
        require_module("gpdk_py_models", extra="models")
    raise
