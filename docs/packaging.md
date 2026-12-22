# Installation and release boundaries

The root project builds `gpdk-core`; `packages/gpdk` builds the backward
compatible full aggregate. Both carry version 0.0.4, aligned exactly with
`gpdk-py-models` and optional `gpdk-va-models`. No Python implementation file is
shared between distributions. Development installs use `uv sync --locked`;
the dev dependency group includes the full local aggregate.

The selected dependency graph was audited from `uv.lock` and independently
resolved wheel installations. Core requires gdsfactory 9.51, pdk-schema 0.3
and pytz. gdsfactory's base closure does not require JAX. gplugins 2.1.5 has
no base JAX dependency but is an optional solver integration. doroutes 1.6.1
requires kfactory, kwasm, NumPy and Shapely; it is loaded only on routing
requests. playdough 0.6.6 in the development lock requires JAX and belongs only to optional routing or
the full aggregate. No dependency suppression flags or resolver overrides
are part of the supported installation.

## Python sources without JAX

`gpdk-py-models` base dependencies are NumPy, xarray and SciPy. JAX, SAX and
jaxtyping belong to its `[jax]` extra; `[active]` includes that execution stack
and Circulax. The full `gpdk` aggregate and `gpdk-core[models]` explicitly select
`gpdk-py-models[jax]`, preserving ordinary model execution and registration.

For source capture alongside layout and compiled models, install:

```sh
python -m pip install gpdk-core==0.0.4 gpdk-va-models==0.0.4 gpdk-py-models==0.0.4
python -m pip check
python -I tools/packaging/check_install.py --sources --va
```

The core PDK stays usable with an empty Python model registry when source models
are present without JAX/SAX. Frosdi consumers locate sources through distribution
metadata without importing `gpdk_py_models`; see the
[model package guide](../packages/gpdk-py-models/README.md). GPDK does not depend
on Frosdi or install a JAX shim. Capture support is qualified separately against
the consuming adapter; installation alone makes no capture or simulation claim.

## Build and verify

```sh
make build
uv build packages/gpdk-py-models --out-dir dist
GPDK_VA_MODELS_PACK=/absolute/qualified-pack uv build packages/gpdk-va-models --wheel --out-dir dist
python -m venv /tmp/gpdk-light
/tmp/gpdk-light/bin/pip install --find-links dist gpdk-core==0.0.4 gpdk-va-models==0.0.4
/tmp/gpdk-light/bin/pip check
/tmp/gpdk-light/bin/python -I tools/packaging/check_install.py --va
python -m venv /tmp/gpdk-full
/tmp/gpdk-full/bin/pip install --find-links dist 'gpdk[active,verilog-a]==0.0.4'
/tmp/gpdk-full/bin/pip check
/tmp/gpdk-full/bin/python -I tools/packaging/check_install.py --full --va
/tmp/gpdk-full/bin/python -I -m unittest discover -s packages/gpdk-py-models/tests -v
```

The VA build requires an existing audited qualification receipt for exact
manifest bytes. Moving wheel ownership does not change model sources,
compiler pins, canonical `osdi-0.5`, or array-valued `port_references`.
The artifact pack's own version and hashes remain independent of distribution
version. Never edit a qualification receipt to relabel an artifact.

## Release order and gates

Build and check all companion wheels first, including each supported native
platform, then publish Python models and VA companions, core, and finally the
full aggregate. The aggregate's extras pin matching companions. A complete
release must make every exact companion dependency available before users
select the aggregate. BOSDI separately releases `bosdi-runtime` before its
matching full adapter; core has no BOSDI dependency.

Release CI checks installed wheels in isolation. Record wheel SHA-256 values,
VA manifest and artifact hashes, checked native library hash, compiler pin,
provider selection and native in-process transport for public-facade DC and
unequal-reference optical SP acceptance. Test the monolithic-to-split upgrade,
co-installation and removing either aggregate while retaining its core/runtime.
Independent simplify review and rerunning affected checks are release gates.
Building a Linux candidate does not qualify macOS, Windows or browser execution.
Package publication and merging require separate authorization.

## One-time migration from the monolithic distribution

Versions through `gpdk==0.0.3` owned the `gpdk/` implementation files.
Pip's dependency installation order installs new core before uninstalling the
old monolith, deleting files that have just changed owner. A direct
`pip install --upgrade gpdk` across this boundary is unsupported.
Before installing the split cohort, remove only the old `gpdk` distribution:

```sh
python -m pip uninstall gpdk
python -m pip install gpdk==0.0.4
python -m pip check
```

This is a one-time ownership migration. It neither removes JAX dependencies
nor creates the lightweight contract by modifying a full environment. Use a
fresh environment for a JAX-free installation. Once on the split cohort,
normal aggregate/core co-installation, upgrades and removal preserve ownership.
If a direct upgrade already damaged core, reinstall `gpdk-core==0.0.4` with
`python -m pip install --force-reinstall gpdk-core==0.0.4`, then run `pip check`.
The analogous BOSDI ownership transfer requires removing old `bosdi` before
installing `bosdi==0.1.13`; its numerical JAX bounds are unchanged.

## Frosdi trial, 22 December 2026

Clean Python 3.12.14 Linux installs of the patched core and Python-source wheels
resolve without JAX/JAXlib, SAX, jaxtyping or Circulax. Installed layout builds,
source/data discovery and dependency checks pass. CircuitSim's authoring-only
wheel at `8fc7dfc6fca9d6411c38e15e3365a3dfc5c2e7bd` also installs without these
packages, and a bounded JAX/SAX source-capture control succeeds.

GPDK now owns the five analytical model functions previously imported from
`sax.models`, with the upstream Apache-2.0 license and attribution preserved.
The waveguide, passive-component and grating source modules load those local
laws without importing the registry/lookup-table package initializer.

The installed-wheel Frosdi regression captures and compiles twelve analytical
entry points, evaluates their native F/Q at three wavelengths, and checks their
local state Jacobians against finite differences. Actual JAX/JAXlib/SAX/Circulax
imports are blocked throughout. Separate reference tests compare all five
ported laws against SAX 0.18.2 for scalar/vector inputs and nondefault settings,
and check ordinary JAX JIT/derivative behavior. The scalar MMI normalization
is deliberately retained; see the [model guide](../packages/gpdk-py-models/README.md).

These are native Linux Frosdi model-expression checks, not a new whole-circuit
CircuitSim or browser qualification. Table-based couplers and active-model
capture remain separately tracked in
[CircuitSim #464](https://github.com/doplaydo/gdsf-circuitsim/issues/464).
