"""GPDK-owned analytical models ported from SAX 0.18.2.

Copyright 2025 Floris Laporte. Licensed under Apache-2.0; see LICENSE-SAX.
Modified for GPDK: fixed optical port names, no SAX imports/decorators, and an
explicit scalar normalization branch for source capture. Numerical laws and
parameter defaults are retained from sax/models/{straight,mmis,crossings,couplers}.py.
"""

from __future__ import annotations

import jax.numpy as jnp


def _reciprocal(scattering):
    return {**scattering, **{(b, a): value for (a, b), value in scattering.items()}}


def straight(*, wl=1.55, wl0=1.55, neff=2.34, ng=3.4, length=10.0, loss_dB_cm=0.0):
    """Return dispersive two-port transmission; wavelengths and length are in µm."""
    wl = jnp.asarray(wl)
    effective_index = neff - (wl - wl0) * (ng - neff) / wl0
    phase = 2 * jnp.pi * effective_index * length / wl
    amplitude = jnp.asarray(10 ** (-1e-4 * loss_dB_cm * length / 20), dtype=complex)
    return _reciprocal({("o1", "o2"): amplitude * jnp.exp(1j * phase)})


def _mmi_amp(wl=1.55, wl0=1.55, fwhm=0.2, loss_dB=0.3):
    maximum = 10 ** (-abs(loss_dB) / 20)
    frequency = 1 / jnp.asarray(wl)
    center = 1 / wl0
    width = 1 / (wl0 - fwhm / 2) - 1 / (wl0 + fwhm / 2)
    sigma = width / (2 * jnp.sqrt(2 * jnp.log(2)))
    response = jnp.exp(-((frequency - center) ** 2) / (2 * sigma**2))
    # SAX normalizes over the supplied wavelength array. For a scalar, its
    # maximum is itself; retain this behavior rather than change the spectrum.
    peak = response if response.ndim == 0 else response.max()
    return jnp.asarray(maximum * response / peak)


def mmi1x2(wl=1.55, wl0=1.55, fwhm=0.2, loss_dB=0.3):
    """Return the reciprocal dispersive 1x2 MMI scattering dictionary."""
    transmission = _mmi_amp(wl, wl0, fwhm, loss_dB) / 2**0.5
    return _reciprocal({("o1", "o2"): transmission, ("o1", "o3"): transmission})


def mmi2x2(
    wl=1.55,
    wl0=1.55,
    fwhm=0.2,
    loss_dB=0.3,
    shift=0.0,
    loss_dB_cross=None,
    loss_dB_thru=None,
    splitting_ratio_cross=0.5,
    splitting_ratio_thru=0.5,
):
    """Return the reciprocal 2x2 MMI with SAX's through/cross port ordering."""
    thru = _mmi_amp(wl, wl0, fwhm, loss_dB_thru or loss_dB) * splitting_ratio_thru**0.5
    cross = (
        1j
        * _mmi_amp(wl, wl0 + shift, fwhm, loss_dB_cross or loss_dB)
        * splitting_ratio_cross**0.5
    )
    return _reciprocal(
        {
            ("o1", "o3"): thru,
            ("o1", "o4"): cross,
            ("o2", "o3"): cross,
            ("o2", "o4"): thru,
        }
    )


def crossing_ideal(wl=1.55):
    """Return unity crossing transmission with the existing optical port pairs."""
    one = jnp.ones_like(jnp.asarray(wl))
    return _reciprocal({("o1", "o3"): one, ("o2", "o4"): one})


def grating_coupler(
    *, wl=1.55, wl0=1.55, loss=0.0, reflection=0.0, reflection_fiber=0.0, bandwidth=0.04
):
    """Return Gaussian fiber-chip coupling, retaining both reflection coefficients."""
    wl = jnp.asarray(wl)
    one = jnp.ones_like(wl)
    amplitude = jnp.asarray(10 ** (-loss / 20)) * one
    sigma = jnp.asarray(bandwidth / (2 * jnp.sqrt(2 * jnp.log(2)))) * one
    transmission = amplitude * jnp.exp(-((wl - wl0 * one) ** 2) / (4 * sigma**2))
    return _reciprocal(
        {
            ("o1", "o1"): jnp.asarray(reflection) * one,
            ("o1", "o2"): transmission,
            ("o2", "o2"): jnp.asarray(reflection_fiber) * one,
        }
    )
