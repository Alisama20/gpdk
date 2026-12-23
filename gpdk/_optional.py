"""Installation guidance for optional integrations."""

from importlib import import_module
from types import ModuleType


def require_module(name: str, *, extra: str) -> ModuleType:
    """Import an optional dependency without hiding broken installations."""
    try:
        return import_module(name)
    except ModuleNotFoundError as error:
        if error.name != name.split(".")[0]:
            raise
        raise ModuleNotFoundError(
            f"This feature requires {name}. Install 'gpdk-core[{extra}]' "
            "or the full 'gpdk' distribution.",
            name=error.name,
        ) from error
