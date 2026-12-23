"""Exercise installed analytical sources through the optional Frosdi consumer."""

import importlib.util
import shutil
import subprocess
import sys
import textwrap
import unittest


@unittest.skipUnless(
    importlib.util.find_spec("frosdi"), "requires CircuitSim authoring"
)
@unittest.skipUnless(shutil.which("cc"), "requires a native C compiler")
class FrosdiSources(unittest.TestCase):
    """Keep the source-capture route independent of installed JAX/SAX libraries."""

    def test_capture_compile_and_evaluate(self):
        """Execute real compiled F/Q and Jacobians with JAX/SAX imports blocked."""
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                textwrap.dedent("""
                import importlib.abc
                import importlib.metadata as md
                import sys
                import tempfile
                import numpy as np

                class NoJax(importlib.abc.MetaPathFinder):
                    def find_spec(self, fullname, *args):
                        if fullname.split('.')[0] in {'jax', 'jaxlib', 'sax', 'circulax'}:
                            raise AssertionError(f'forbidden runtime import: {fullname}')

                sys.meta_path.insert(0, NoJax())
                from frosdi.numpy_trace.sax import sax_file

                root = md.distribution('gpdk-py-models').locate_file('gpdk_py_models')
                assert (root / 'LICENSE-SAX').is_file()
                cases = {
                    '_sax_models.py': ('straight', 'mmi1x2', 'mmi2x2',
                                       'crossing_ideal', 'grating_coupler'),
                    'waveguides.py': ('straight_strip', 'straight_rib'),
                    'passive.py': ('mmi1x2_strip', 'mmi2x2_strip',
                                   'grating_coupler_elliptical', 'crossing'),
                    'gc.py': ('gc',),
                }
                for filename, names in cases.items():
                    for name in names:
                        device = sax_file(root / filename, name, name='gpdk_' + name)
                        program = device.program()
                        count = len(device.layout.unknowns)
                        # Nonzero coordinates expose coefficient and port-order errors.
                        state = np.linspace(-0.2, 0.3, count)
                        parameters = np.tile([p.default for p in device.layout.parameters], (3, 1)).T
                        parameters[1] = [1510.0, 1550.0, 1590.0]
                        expected = np.column_stack([device.resist(state, p) for p in parameters.T])
                        with tempfile.TemporaryDirectory() as output:
                            native = program.compile(output)
                            result = native(*state, *parameters, n=3)
                            actual = np.array(result['residual']['F'])
                            np.testing.assert_allclose(actual, expected, rtol=2e-11, atol=2e-12)
                            np.testing.assert_allclose(result['residual']['Q'], 0, atol=0)
                            jacobian = program.dense_jacobian(result)[:count]
                            step = 1e-6
                            numerical = np.stack([
                                np.column_stack([
                                    (device.resist(state + delta, p)
                                     - device.resist(state - delta, p)) / (2 * step)
                                    for delta in step * np.eye(count)
                                ]) for p in parameters.T
                            ], axis=-1)
                            np.testing.assert_allclose(jacobian, numerical, rtol=2e-8, atol=2e-10)
                assert not {'jax', 'jaxlib', 'sax', 'circulax'} & sys.modules.keys()
                print('12 installed GPDK models: native F/Q and Jacobians pass without JAX/SAX')
            """),
            ],
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
