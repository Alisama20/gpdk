# GPDK Python models

Install `gpdk-py-models[jax]` to execute the GPDK SAX models without layout tools:

```python
import gpdk_py_models as models

scattering = models.straight(wl=1.55, length=100.0)
registry = models.get_models()
```

The base `gpdk-py-models` distribution installs model sources and lookup data
without JAX/JAXlib, SAX, jaxtyping or Circulax. It is intended for authoring
consumers such as Frosdi that intercept supported imports while capturing source.
It does not replace JAX globally or make ordinary `import gpdk_py_models` work
without an execution adapter. The `[jax]` extra supplies ordinary SAX execution;
`[active]` includes that extra plus Circulax.

To locate installed sources without importing the JAX-dependent package:

```python
from importlib.metadata import distribution

package = distribution("gpdk-py-models")
waveguides = package.locate_file("gpdk_py_models/waveguides.py")
source = waveguides.read_text()
```

GPDK owns the analytical straight, 1×2/2×2 MMI, grating and crossing laws in
`_sax_models.py`, ported from SAX 0.18.2 with its Apache-2.0 attribution in
`LICENSE-SAX`. Numerical code imports no `sax.models`. `waveguides.py`,
`passive.py` and `gc.py` call those local laws; the package root retains the
same public model names and registry.

For capture without installing JAX or SAX, install CircuitSim's authoring
support separately, then load the installed source file through Frosdi:

```python
from frosdi.numpy_trace.sax import sax_file

device = sax_file(waveguides, "straight_strip", name="gpdk_straight")
program = device.program()  # F/Q and local Jacobians
# Explicitly compile into a fresh caller-owned artifact directory when needed:
# native = program.compile("/path/to/new/artifact")
```

This path uses Frosdi's bounded JAX/SAX import adaptation; it does not import
the package initializer. Twelve analytical source entry points are tested with
real JAX/JAXlib/SAX/Circulax imports blocked, native C evaluation at three
wavelengths, and finite-difference checks of the local state Jacobians.

The MMI port retains SAX 0.18.2's normalization over the supplied wavelength
array, including normalization to itself for a scalar wavelength. Frosdi's
scalar capture maps that scalar law independently across lanes; it does not
turn a batch into a single vector-normalized spectrum. Full vector parity is
checked separately using the ordinary JAX execution path.

Table-based directional/ring couplers and Circulax active models have separate
capture requirements; these analytical tests do not qualify them or browser
execution. Unsupported models must fail explicitly rather than substitute
another law. See [CircuitSim #464](https://github.com/doplaydo/gdsf-circuitsim/issues/464).

The wheel includes the wavelength/geometry lookup data used by the couplers.
Install `gpdk-py-models[active]` for the Circulax models in
`gpdk_py_models.active`, including photodetectors, thermal heaters and ring
modulators. Importing ordinary SAX models does not require Circulax.

Model functions, parameter defaults, ports and aliases preserve their existing
GPDK behaviour. This is a Python source distribution: installation and imports
perform no model compilation or downloads. Callers own model preparation and
artifact management. Supported source capture depends on the selected tools;
this package does not claim that every Python model can already be compiled or
captured as a graph. The SAX, Circulax and Verilog-A device families may describe
different physics despite similar names.
