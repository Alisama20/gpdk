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

Source installation does not establish Frosdi capture support. The adapter must
support the selected module's imports and operations, including `sax.models`
for the waveguides and table interpolation for the couplers. Unsupported models
must fail explicitly rather than substitute another law.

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
