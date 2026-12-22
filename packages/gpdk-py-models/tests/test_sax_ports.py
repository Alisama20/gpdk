"""Compare GPDK-owned analytical laws against the pinned SAX reference."""

import unittest
from functools import partial

import jax
import jax.numpy as jnp
import numpy as np
import sax
import sax.models
from gpdk_py_models import _sax_models as models


def _coefficient(model, parameter, ports, value):
    return jnp.real(model(wl=1.55, **{parameter: value})[ports])


class PortedModels(unittest.TestCase):
    """Preserve complex coefficients, port pairs and differentiability."""

    def test_sax_parity(self):
        """Keep default/nondefault scalar and vector behavior for all five ports."""
        sax.set_port_naming_strategy("optical")
        cases = {
            "straight": {"neff": 2.4, "ng": 4.1, "length": 43.0, "loss_dB_cm": 4.0},
            "mmi1x2": {"wl0": 1.54, "fwhm": 0.18, "loss_dB": 0.8},
            "mmi2x2": {
                "wl0": 1.54,
                "fwhm": 0.18,
                "loss_dB": 0.8,
                "shift": 0.005,
                "loss_dB_cross": 1.2,
                "loss_dB_thru": 0.0,
                "splitting_ratio_cross": 0.4,
                "splitting_ratio_thru": 0.6,
            },
            "grating_coupler": {
                "wl0": 1.54,
                "loss": 4.0,
                "reflection": 0.12,
                "reflection_fiber": 0.08,
                "bandwidth": 0.035,
            },
            "crossing_ideal": {},
        }
        with jax.enable_x64():
            for name, settings in cases.items():
                for parameters in ({}, settings):
                    for wavelength in (1.55, 1.57, jnp.linspace(1.50, 1.60, 11)):
                        with self.subTest(
                            model=name, settings=parameters, wl=wavelength
                        ):
                            actual = getattr(models, name)(wl=wavelength, **parameters)
                            # SAX's optional MMI loss overrides use Python
                            # truthiness; compare their eager numerical law.
                            with jax.disable_jit():
                                expected = getattr(sax.models, name)(
                                    wl=wavelength, **parameters
                                )
                            self.assertEqual(set(actual), set(expected))
                            for ports in expected:
                                np.testing.assert_allclose(
                                    actual[ports],
                                    expected[ports],
                                    rtol=2e-12,
                                    atol=2e-12,
                                )

    def test_jit_and_derivatives(self):
        """Porting removes helper imports without losing ordinary JAX execution."""
        sax.set_port_naming_strategy("optical")
        cases = (
            ("straight", "length", 25.0, ("o1", "o2")),
            ("mmi1x2", "loss_dB", 0.8, ("o1", "o2")),
            ("mmi2x2", "loss_dB", 0.8, ("o1", "o3")),
            ("grating_coupler", "loss", 4.0, ("o1", "o2")),
        )
        with jax.enable_x64():
            for name, parameter, value, ports in cases:
                with self.subTest(model=name):
                    actual = partial(
                        _coefficient, getattr(models, name), parameter, ports
                    )
                    reference = partial(
                        _coefficient, getattr(sax.models, name), parameter, ports
                    )

                    np.testing.assert_allclose(
                        jax.jit(actual)(value), reference(value), rtol=2e-12
                    )
                    np.testing.assert_allclose(
                        jax.grad(actual)(value),
                        jax.grad(reference)(value),
                        rtol=2e-12,
                        atol=2e-12,
                    )


if __name__ == "__main__":
    unittest.main()
