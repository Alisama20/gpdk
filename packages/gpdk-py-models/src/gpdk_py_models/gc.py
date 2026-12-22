"""SAX model for the fiber-chip grating coupler."""

import sax

from . import _sax_models as sm


def gc(
    wl=1.55, wl0=1.55, loss=3.0, reflection=0.1, reflection_fiber=0.1, bandwidth=0.04
) -> sax.SType:
    """Grating coupler model for fiber-chip coupling."""
    return sm.grating_coupler(
        wl=wl,
        wl0=wl0,
        loss=loss,
        reflection=reflection,
        reflection_fiber=reflection_fiber,
        bandwidth=bandwidth,
    )
