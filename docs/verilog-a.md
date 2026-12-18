# Verilog-A models

`gpdk[verilog-a]` installs the optional `gpdk-va-models` package. It contains
Verilog-A sources, shared includes and qualified OSDI binaries; installation does
not compile models. See the [package guide](https://github.com/gdsfactory/gpdk/tree/main/packages/gpdk-va-models).

The source package now also contains optical authoring examples under
`gpdk_va_models/photonics/examples/wave_helpers/`, with shared
`optical_waves.vams`, `optical_math.vams` and `photonic_disciplines.vams` alongside
the photonic catalog. These are source examples with bounded local verification;
they do not extend the published 35-model binary inventory automatically.

## Natures and disciplines

`photonic_disciplines.vams` is the shared source of optical quantity definitions:

| Discipline | Potential nature / accessor | Flow or residual nature / accessor |
| --- | --- | --- |
| `optical` | `cl_optical_potential` / `OpticalPotential`, `sqrt(W*Ohm)` | `cl_optical_flow` / `OpticalFlow`, `sqrt(W/Ohm)` |
| `optical_amplitude` | `cl_wave_amplitude` / `OpticalAmplitude`, `sqrt(W)` | `cl_wave_residual` / `OpticalResidual`, `W^0.5` |
| `cl_current_state` | `cl_current_value` / `StateCurrent`, `A` | `cl_current_residual` / `CurrentResidual`, `ampere` |

The file includes tolerances and an include guard. `optical_waves.vams` includes
it, so authored models share one definition. The equivalent unit spellings on
state/residual pairs are intentional compiler-compatibility choices. These
natures are source declarations compiled into OSDI metadata, not definitions
supplied by Circulax at simulation time.

## Authoring examples

| Example | Behavior |
| --- | --- |
| `waveguide.va` | Reciprocal complex S rows, carrier phase/loss and envelope delay |
| `attenuator.va` | Nonlinear outgoing waves depending on incident power from both directions |
| `source.va` | Independent matched I/Q source with optional electrical modulation |
| `matched_source.va` | Three-terminal form for the present Circulax carrier-SP source role |
| `rc_source.va` | Private electrical node, named branch and capacitor charge driving an optical field |
| `reflector.va` | Reflection used to verify simultaneous nonlinear feedback |
| `constant_waveguide.va` | Constant index, memoryless negative-phase transport |
| `asymmetric.va` | Explicit complex row-major two-port S |
| `coupler.va` | Lossless four-port S with independent port references |

For each quadrature, an independent matched source contributes:

```verilog
OpticalFlow(p) <+ OpticalPotential(p)/reference_p - 2*u/sqrt(reference_p);
```

With `U=sqrt(reference_p)*(a+b)` and `J=(a-b)/sqrt(reference_p)`, this enforces
`b=u` while absorbing returns. For complex `u=ur+j*ui`, emitted power is `ur*ur+ui*ui` watts. There is
no special optical-source runtime primitive. Ordinary VA produces F/Q and unknown
Jacobians, which OSDI hosts execute.

The full source guide explains the macro API, normalization, model-scoped
parameters, working syntax and unsupported constructs. Its location in a checkout
is `packages/gpdk-va-models/src-python/gpdk_va_models/photonics/examples/wave_helpers/README.md`.
The measured compiler requires separate real/imaginary planes and literal array
indices. Includes cannot introduce a complex `a[port]` type or new `smatrix`
grammar.

`SROWN(br, bi, terms)` expands a statically authored row of any length. Nested
`SROW_TERM(br, bi, sr, si, ar, ai)` calls list its nonzero complex products;
omitted columns are zero. The row resets both outputs on every evaluation.
`SROW2`, `SROW3` and `SROW4` are two-, three- and four-term convenience wrappers
over the same implementation. This gives sparse equation
generation without runtime matrix indexing or implicit array initialization.

Circulax is the verification host for these examples. Wider host/analysis
support, driven optical HB and arbitrary state initialization remain separate
qualification work. Reusable VA authoring is useful independently of adopting a
CMOD frontend.

The separate `photonics/examples/inline_table/` experiment retains direct
S-row authoring and adds optional inline 1D data tables. Hz/kHz/MHz/GHz and
RI/MA/DB rows convert to Hz/RI before linear interpolation. Data stays in the
authored VA source; no file I/O or runtime parser is needed. See its `README.md`
for explicit units, degrees, strict bounds and the fixed-carrier limitation.
The file-backed Touchstone prototype remains separate pending upstream compiler
support and host qualification. These examples do not extend the published
binary catalog or establish general Touchstone support.

## Per-port coordinate references

The source catalog now declares `reference_p0,...`, one scalar for each complex
optical mode, defaulting directly to `GPDK_OPTICAL_REFERENCE`. The shared
`photonic_disciplines.vams` defines this macro as `1.0` Ohm unless overridden
before inclusion, for example with `` `define GPDK_OPTICAL_REFERENCE 50.0 ``
in a wrapper that includes the model source.
There is no shared `r0` parameter or reference circuit input. This alpha API
change intentionally removes scalar-reference broadcasting. Manifest bindings
for native and browser targets export the actual ordered names in
`optical_port_references`; hosts lower the logical
`port_references` array through that metadata. Example ports `p,q,r,s` use slots
`reference_p,reference_q,reference_r,reference_s`. Each value covers both I/Q
coordinates and must be finite and positive. The host validates conflicts and
connected boundaries. Different ports can have different references without
inserting physical reflection or silently renormalizing S data.

The source examples add a constant-index negative-phase waveguide, an asymmetric
complex two-port and a lossless four-port coupler. The catalog's first-order and delayed waveguide remains available. New source
and metadata need newly qualified artifacts; these edits do not publish wheels,
establish browser/performance qualification or change already published artifacts.
