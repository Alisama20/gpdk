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
supplied by Circulox at simulation time. The same header is used in the VACASK
demonstration.

## Authoring examples

| Example | Behavior |
| --- | --- |
| `waveguide.va` | Reciprocal complex S rows, carrier phase/loss and envelope delay |
| `attenuator.va` | Nonlinear outgoing waves depending on incident power from both directions |
| `source.va` | Independent matched I/Q source with optional electrical modulation |
| `matched_source.va` | Three-terminal form for the present Circulox carrier-SP source role |
| `rc_source.va` | Private electrical node, named branch and capacitor charge driving an optical field |
| `reflector.va` | Reflection used to verify simultaneous nonlinear feedback |
| `constant_waveguide.va` | Constant index, memoryless negative-phase transport |
| `asymmetric.va` | Explicit complex row-major two-port S |
| `coupler.va` | Lossless four-port S with independent port references |

For each quadrature, an independent matched source contributes:

```verilog
OpticalFlow(p) <+ OpticalPotential(p)/r0 - 2*u/sqrt(r0);
```

With `U=sqrt(r0)*(a+b)` and `J=(a-b)/sqrt(r0)`, this enforces `b=u` while absorbing
returns. For complex `u=ur+j*ui`, emitted power is `ur*ur+ui*ui` watts. There is
no special optical-source runtime primitive. Ordinary VA produces F/Q and unknown
Jacobians, which OSDI hosts execute.

The full source guide explains the macro API, normalization, model-scoped
parameters, working syntax and unsupported constructs. Its location in a checkout
is `packages/gpdk-va-models/src-python/gpdk_va_models/photonics/examples/wave_helpers/README.md`.
The measured compiler requires separate real/imaginary planes and literal array
indices. Includes cannot introduce a complex `a[port]` type or new `smatrix`
grammar.

From a checkout, run the examples in experimental VACASK without Circulox:

```sh
python packages/gpdk-va-models/verification/optical_waves.py \
  --openvaf /absolute/trusted/openvaf-r \
  --vacask /absolute/experimental/vacask \
  --output build/NEW-optical-waves-vacask
```

The Linux experimental VACASK `b6155a0` run passed 78 OP/AC/smooth-time checks on
the same binaries used by Circulox's 204-check acceptance run. Wider host/analysis
support, driven optical HB and arbitrary state initialization remain separate
qualification work. Reusable VA authoring is useful independently of adopting a
CMOD frontend.

## Per-port coordinate references

The source catalog now declares `reference_p0,...`, one scalar for each complex
optical mode, defaulting to legacy `r0=1`. Manifest bindings export the actual
ordered names in `optical_port_references`; hosts lower the logical
`port_references` array through that metadata. Example ports `p,q,r,s` use slots
`reference_p,reference_q,reference_r,reference_s`. Each value covers both I/Q
coordinates and must be finite and positive. The host validates conflicts and
connected boundaries. Different ports can have different references without
inserting physical reflection or silently renormalizing S data.

The source examples add a constant-index negative-phase waveguide, an asymmetric
complex two-port and a lossless four-port coupler. Fresh independent verification
is recorded separately in `packages/gpdk-va-models/verification/port-references-20261216.json`.
The catalog's first-order and delayed waveguide remains available. New source
and metadata need newly qualified artifacts; these edits do not publish wheels,
change defaults or establish browser/performance qualification.
