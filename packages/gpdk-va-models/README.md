# Generic Verilog-A models

GPDK owns the Verilog-A sources, catalog, licenses, compiler pins and model
wheel build. The sources live in `src-python/gpdk_va_models/electronics/` and
`src-python/gpdk_va_models/photonics/`. The installed package preserves that
same `electronics/` and `photonics/` layout.

Installing `gpdk[verilog-a]` adds the matching `gpdk-va-models` platform wheel.
Simulator users can install `gpdk-va-models` alone, without layout dependencies.
The companion has no Python runtime dependencies and never compiles or downloads
models during installation. Its `manifest()` function returns the installed
manifest path and the SHA-256 identity pinned when the wheel was built:

```python
import gpdk_va_models

path, sha256 = gpdk_va_models.manifest()
```

The installed sources are accessible with Python's resource API:

```python
from importlib.resources import files

resistor = files("gpdk_va_models") / "electronics" / "resistor.va"
waveguide = files("gpdk_va_models") / "photonics" / "waveguide.va"
```

The reusable [optical wave includes and authoring examples](src-python/gpdk_va_models/photonics/examples/wave_helpers/README.md)
cover complex S rows, nonlinear outgoing waves, independent matched sources and
ordinary electrical branches/charge. Shared includes live in `photonics/`; the
nine examples live in `photonics/examples/wave_helpers/`. They are packaged as
source examples outside the production binary catalog. Circulax is the
verification host for them. Adding sources/includes changes the source-closure pin; published artifact wheels
still require fresh qualification against that closure.

The manifest describes each OSDI 0.5 binary, its descriptor, terminals,
parameters, target and checksum. A simulator can load these files directly.
Descriptor names remain stable; the pack identity is
`gpdk-generic-models@0.2.0`. The pack schema version is independent of the Python
package version. GPDK and both model packages use matching release versions.

## Waveguide carrier dispersion

`cl_waveguide` takes `neff` at the fixed reference `center_wavelength_nm`
(default 1550 nm). `wavelength_nm` is the operating carrier and can be swept
independently. The first-order law is
`n(lambda) = neff + (neff - n_group) * (lambda - center) / center`.
It preserves the original phase at the reference and gives constant group index
`n - lambda * dn/dlambda = n_group`, so interferometer fringe spacing follows
`n_group`. This is a local dispersion approximation, not a broadband material fit.

The existing envelope delay remains `length_um * 1e-6 * n_group / c`;
AC modulation adds that delay to the carrier phase. Carrier and modulation
frequencies are distinct. Previously the carrier phase used constant `neff`,
so old artifacts give incorrect fringe spacing when `neff != n_group`.
Rebuild and approve a new manifest pin to use this correction. For a fitted
index at another reference, set `center_wavelength_nm` explicitly; do not bind
it to the swept carrier. Caller requirements include a positive reference
wavelength and nonnegative group delay; artifact domain enforcement is unqualified.

## Supported artifact platforms

| Platform | Model-wheel requirement |
| --- | --- |
| Linux | x86_64 with glibc 2.34 or newer |
| macOS | arm64 or x86_64, macOS 13 or newer |
| Windows | x86_64, Windows 10 / Server 2022 or newer |

Linux ARM, Alpine/musl, Windows ARM and older runtimes do not currently have
model wheels. Python dependency markers cannot distinguish glibc versions or
musl, so marking only an operating system and CPU would not solve that limit.
The audit checks actual GLIBC symbol versions before assigning the Linux wheel
tag. Source builds never silently fall back to compiling models at install time.
Use `uv sync` for development before the matching companion has been published;
a plain `pip install -e .` needs the matching Python model wheel. Installing
`gpdk[verilog-a]` additionally requires a supported VA wheel.

Users on other hosts can download the Verilog-A sources and compile them
explicitly with an OpenVAF-r build for their platform, then load the resulting
OSDI files in their simulator. For example, from a source checkout:

```sh
openvaf-r --target_cpu generic packages/gpdk-va-models/src-python/gpdk_va_models/electronics/resistor.va -o resistor.osdi
```

Keep the shared `.vams` includes alongside the photonic sources. The supplied
pack builder and wheel verification cover only the supported targets above;
other builds require their own toolchain and verification. The companion is an optional dependency within the supported distribution scope.

## Producer verification

CI builds the pinned `cdaunt/OpenVAF` fork with its locked compiler toolchain,
compiles all 35 models for a generic CPU, and loads every binary to check its
OSDI ABI, descriptor name and terminal count. Native binary architecture and
SHA-256 checks precede loading. Each wheel contains these exact verified files.

On Linux, CI uses Circulax with its OSDI/BOSDI integration to load every model
explicitly as OSDI 0.5 and check a resistor divider, diode DC current, RC AC
transfer and RC transient decay against analytic values. The verification
versions and dependencies are pinned in `tools/model-verification/uv.lock`.
The numerical results must pass before publishing Linux artifacts. Circulax is
a verification dependency; the model wheel itself has no runtime dependencies.

macOS and Windows currently receive descriptor/load checks. `qualification.json`
describes the bounded coverage; broader photonic, delay, parameter-domain, noise
and nonlinear dynamic verification remains future work. This is basic producer
verification, not full qualification.

The native dependency audit rejects non-system libraries and checks the declared
minimum runtime versions (glibc 2.34, macOS 13, Windows x86_64). Distribution uses
platform wheels independent of Python's extension ABI. Native archives and
checksums are also attached to GPDK releases.

## Local reproduction

Select an explicit OpenVAF-r executable built from `compiler.json`. It is a
build prerequisite, not an installed-package dependency:

```sh
python packages/gpdk-va-models/build.py --openvaf /path/to/openvaf-r --output build/models
uv sync --locked --project tools/model-verification
uv run --locked --project tools/model-verification python packages/gpdk-va-models/qualify.py --pack build/models/manifest.json --evidence build/models/qualification.json --circulax
python packages/gpdk-va-models/distribute.py --manifest build/models/manifest.json --qualification build/models/qualification.json --release-tag gpdk-candidate --output build/audited
```

Extract the audited archive into a fresh directory, set `GPDK_VA_MODELS_PACK` to
that directory, then run `python -m build --wheel packages/gpdk-va-models`.
The wheel builder rejects absent verification, mismatched source/catalog/builder
hashes, incomplete inventories, wrong architectures and changed binaries.
Companion build output is stored outside the GPDK package tree.

For source development, `uv` explicitly selects the local editable companion
through GPDK's source override. This contains sources only; calling `manifest()`
requires an installed artifact wheel and gives a clear error otherwise.
Tag release workflows publish companion wheels before the main package and
support retrying an existing tag. Package publication follows the repository's
normal version-bump and release process.

## Per-port coordinate references

Photonic catalog sources declare one `reference_p0,...` parameter per ordered
complex optical mode. Each defaults directly to `GPDK_OPTICAL_REFERENCE`, defined
as `1.0` Ohm in `photonic_disciplines.vams`. There is no shared `r0` parameter.
Set an individual reference through its declared parameter, or define the macro
before inclusion to change the common compile-time default, for example with
`` `define GPDK_OPTICAL_REFERENCE 50.0 `` in a wrapper that includes the model
source. All references must be finite and
positive; callers must use compatible references at connected boundaries.
Changing a coordinate reference does not renormalize authored S data.

Native and browser manifest model bindings export the ordered
`optical_port_references` parameter names. Logical host APIs may bind an array
through that metadata; there are no reference circuit inputs or extra matrix
unknowns. Controls, quadratures and internal incident unknowns do not increase
the reference-array cardinality. Array validation, connection compatibility and
retained preparation belong to the host.

This is a breaking source API change during alpha. Hosts must bind the declared
per-port parameters; scalar-reference broadcasting is no longer supported by
these sources. Rebuild and qualify artifacts and refresh manifest pins before
release. A custom compile-time default also requires matching catalog defaults
and qualification for that build. The catalog's `canonical_contract` remains a
historical law comparison; the current parameter interface is recorded at each
model entry's top level. Browser transport and analysis require qualification
with the new per-port interface; native checks do not establish browser support.
