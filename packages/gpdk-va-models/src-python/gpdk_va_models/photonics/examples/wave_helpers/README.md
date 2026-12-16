# Optical wave authoring examples

These are source examples for reusable optical Verilog-A authoring without CMOD.
The shared [wave helpers](../../optical_waves.vams) and
[module-local math functions](../../optical_math.vams) live beside GPDK's
[photonic disciplines](../../photonic_disciplines.vams). They are packaged with
the sources. The examples are outside the 35-model production artifact catalog;
their bounded local checks do not promote them into published binary inventory.

The helper names are PDK-neutral: `READ_WAVE`, `WAVE_PORT`, `SOURCE`, and
`SROW2`. `READ_WAVE(re, im, wave)` expands to reading
`OpticalAmplitude(wave[0])` and `OpticalAmplitude(wave[1])`; it does not perform
a solve or update history. Scalar math functions are `wave_power`,
`complex_mul_re` and `complex_mul_im`. Other PDKs can use the same headers;
GPDK owns their distribution, not a simulator-specific API. Optical disciplines are `optical` and `optical_amplitude`. Nature names and
compiled model descriptors retain their established identities.

| Source | Author writes | Verified native scope |
| --- | --- | --- |
| [waveguide.va](waveguide.va) | Reciprocal complex S rows, loss, carrier phase, envelope delay | Circulox DC/SP/AC/time; VACASK OP/AC/time |
| [attenuator.va](attenuator.va) | Reciprocal outgoing waves with gain depending on both incident powers | DC/OP, biased AC, smooth time; reflected nonlinear DC in both hosts |
| [source.va](source.va) | Independent outgoing I/Q field and optional electrical modulation | Emission and return absorption in both hosts |
| [matched_source.va](matched_source.va) | Narrower matched boundary with one electrical drive | Grounded three-terminal Circulox carrier-SP role |
| [rc_source.va](rc_source.va) | Private electrical node, named branch, `ddt(C*V)` and outgoing field | DC/OP, RC AC and smooth charge evolution in both hosts |
| [reflector.va](reflector.va) | `b=rho*a` | Reflected nonlinear operating-point reference |
| [constant_waveguide.va](constant_waveguide.va) | Nondispersive, memoryless negative-phase transport | Independent OP zero-length/loss-to-zero limits |
| [asymmetric.va](asymmetric.va) | Complex row-major two-port S | Every I/Q basis and coherent input |
| [coupler.va](coupler.va) | Lossless four-port S | Every I/Q basis, coherent input and power balance |

## A source is an ordinary contribution law

There is no optical-source keyword. For each quadrature, the macro expands to:

```verilog
OpticalFlow(p) <+ OpticalPotential(p)/r0 - 2*u/sqrt(r0);
```

With flow entering the device and positive real reference `r0`,
`U=sqrt(r0)*(a+b)` and `J=(a-b)/sqrt(r0)`. Substitution gives **`b=u`**, independently
of the returning wave `a`. The source emits `u_re+j*u_im` in `sqrt(W)` and absorbs
returns. Its emitted power is `u_re*u_re+u_im*u_im` watts, with no factor of one
half. Net power into any port is `Re(U*conj(J))=|a|^2-|b|^2`.
This matched outgoing-wave source differs from an ideal total-field source
fixing `U/sqrt(r0)`.

The actual source's entire analog block is:

```verilog
analog begin
    `SOURCE(p,ur+V(drive_re),ui+V(drive_im),r0)
end
```

Ground the drives for an independent CW source, or connect ordinary electrical
signals for controlled modulation. The example's fixed transduction is
`1 sqrt(W)/V`. A VACASK source and matched load can be written as:

```text
load "source.osdi"
model emitter helper_source r0=4 ur=0.3 ui=0.2
model absorber helper_source r0=4 ur=0 ui=0
s (pr pi 0 0) emitter
t (pr pi 0 0) absorber
```

These unannotated VA parameters are model-scoped in the measured OpenVAF build;
set them on VACASK `model` aliases. Declaring a parameter as instance-scoped is a
separate authoring choice, and would require recompiling the artifact.

## Shared optical natures and disciplines

The definitions belong to GPDK's [photonic_disciplines.vams](../../photonic_disciplines.vams),
which `optical_waves.vams` includes. Both files are source package data. Models
should include that shared header rather than redeclaring the same names.

| Nature | Accessor | Units | Absolute tolerance |
| --- | --- | --- | --- |
| `cl_optical_potential` | `OpticalPotential` | `sqrt(W*Ohm)` | `1e-12` |
| `cl_optical_flow` | `OpticalFlow` | `sqrt(W/Ohm)` | `1e-13` |
| `cl_wave_amplitude` | `OpticalAmplitude` | `sqrt(W)` | `1e-12` |
| `cl_wave_residual` | `OpticalResidual` | `W^0.5` | `1e-12` |
| `cl_current_value` | `StateCurrent` | `A` | `1e-13` |
| `cl_current_residual` | `CurrentResidual` | `ampere` | `1e-13` |

The conservative port declaration is ordinary Verilog-A:

```verilog
nature cl_optical_potential;
    units = "sqrt(W*Ohm)";
    access = OpticalPotential;
    abstol = 1e-12;
endnature
nature cl_optical_flow;
    units = "sqrt(W/Ohm)";
    access = OpticalFlow;
    abstol = 1e-13;
endnature
discipline optical;
    potential cl_optical_potential;
    flow cl_optical_flow;
enddiscipline
```

`optical_amplitude` pairs the wave-amplitude potential with a wave-residual
flow for internal algebraic unknowns. `cl_current_state` pairs the current-valued
natures for physical detector state equations. Equivalent unit spellings
(`sqrt(W)`/`W^0.5`, `A`/`ampere`) are intentional: they avoid an accessor-resolution
ambiguity in the measured compiler. Do not normalize these strings mechanically.
The RC source demonstrates ordinary electrical charge using standard `electrical`
nodes; it does not turn a wave-amplitude unknown into accepted temporal storage.

The compiler emits nature/discipline metadata through OSDI. The same declarations
run in the tested VACASK branch and Circulox. Custom author-defined natures can
still require explicit host quantity/output support; changing names does not
automatically establish optical-result or analysis capabilities.

## Linear and nonlinear outgoing waves

The waveguide uses flattened `smatrix_re`/`smatrix_im` arrays and explicit
`SROW2` calls. `WAVE_PORT` contributes the conservative port flow and the
algebraic incident-wave constraint. Its scalar core `WAVE_QUAD` works without
array syntax. Declare physical incident nodes separately from arithmetic scratch:

```verilog
optical_amplitude [1:0] ap, aq;
real [0:1] a_re, a_im, b_re, b_im;
real power_w, gain;
`include "optical_math.vams"
analog begin
    `READ_WAVE(a_re[0],a_im[0],ap)
    `READ_WAVE(a_re[1],a_im[1],aq)
    power_w=wave_power(a_re[0],a_im[0])+wave_power(a_re[1],a_im[1]);
    gain=exp(-2.302585092994046*loss_db/20-gamma*power_w/2);
    b_re[0]=gain*a_re[1]; b_im[0]=gain*a_im[1];
    b_re[1]=gain*a_re[0]; b_im[1]=gain*a_im[0];
    `WAVE_PORT(p,ap,b_re[0],b_im[0],reference_p)
    `WAVE_PORT(q,aq,b_re[1],b_im[1],reference_q)
end
```

The simulator solves both directions and nonlinear feedback simultaneously through
ordinary F/Q and compiler-generated unknown Jacobians. It does not evaluate an
optical chain in a directional order. Electrical branches and capacitor charge
remain ordinary Verilog-A; accepted integration/delay history belongs to the host.

## Compiler and analysis limits

The measured GPDK-pinned OpenVAF build accepts module variables using
`real [range] name` and literal indices. Includes cannot introduce a complex
`a[port]` type or an unadorned `smatrix` declaration. Multidimensional arrays,
variable/parameter/expression indices, the tested genvar loop and array-valued
function arguments reject. Scalar functions and macro-expanded contributions
compile. This is fork-specific syntax evidence, not a portability promise for
all VA compilers. `initial_step` is syntax-probed only; `cross` events reject.

Connect matching mode/frame/reference conventions. The waveguide has negative
carrier phase for `exp(+j*omega_c*t)` and delays each real envelope coordinate
once. Its constant index and separately specified group delay are a local carrier
approximation. The logical reference input is ordered per complex port; declared scalar slots
lower it without VA array parameters. Native host capability still requires
its own binding and analysis qualification.
Opaque OSDI provides unknown Jacobians, not parameter AD or generated batch SIMD.

Circulox's nonlinear carrier SP, positive optical-delay HB, and RC hard-event
cases reject explicitly. Constant-envelope memoryless H2 HB passes only a bounded
`1e-5` absolute check; driven nonlinear periodic behavior is unqualified here.
VACASK's own capability limits are separate; the local cross-host run qualifies
only the named OP/AC/smooth-time cases. Browser and noise coverage remain open.

## Run independently in VACASK

From the GPDK repository, select trusted executables explicitly:

```sh
python packages/gpdk-va-models/verification/optical_waves.py \
  --openvaf /absolute/trusted/openvaf-r \
  --vacask /absolute/experimental/vacask \
  --output build/NEW-optical-waves-vacask
```

For a compiler invocation on one example, pass the shared include directory:

```sh
openvaf-r -I packages/gpdk-va-models/src-python/gpdk_va_models/photonics \
  packages/gpdk-va-models/src-python/gpdk_va_models/photonics/examples/wave_helpers/source.va \
  -o source.osdi
```

The checker uses only Python's standard library and VACASK, with no Circulox
runtime dependency. `--library-dir` can select an explicit directory of native
VACASK dependencies. `--artifacts` instead of `--openvaf` reuses a pinned Circulox
acceptance directory, checks artifact/source/include identities and loads those
exact same binaries. It leaves plain `.sim` decks, raw outputs and `checks.json`.

On Linux x86_64 on 16 December 2026, experimental VACASK
`0.3.4-105-gb6155a0` passed **78 checks** on the exact OSDI artifacts used by the
Circulox acceptance run. The latter passed 204 checks and 16 compiler probes,
with 15 expected capability rejections, at `r0=0.25,4,50`. References are analytic
wave transport and normalization, nonlinear loss/derivatives, a reflected-power
root, and the RC initial-value solution. This is host-independent model evidence,
not an alternate simulation backend for Circulox applications.

VACASK compiles and fingerprints `matched_source.va` but does not instantiate it
in these checks; its narrow carrier-SP role is exercised only through Circulox.
The standalone `--openvaf` route also passed the same 78 VACASK checks.

## Per-port references (16 December 2026)

The provider-independent logical input is `port_references`, one finite positive
real per complex optical mode. In these examples, `p,q,r,s` correspond in order
to `reference_p,reference_q,reference_r,reference_s`; each parameter defaults to
legacy `r0`, which defaults to one. Each scalar applies to both I/Q terminals.
The catalog instead names slots `reference_p0,...` after its `p0_re,p0_im,...`
pairs. The generated native pack binding exports `optical_port_references`, the ordered
actual parameter names. Empty metadata is the legacy scalar-r0 compatibility
contract; a host must not infer this list from a spelling convention.

For each port, `U_i=sqrt(R_i)*(a_i+b_i)` and `J_i=(a_i-b_i)/sqrt(R_i)`.
These are coordinate references, distinct from physical modal impedance and the
normalization of supplied S data. Changing a reference does not infer a taper
reflection. Connected boundaries must use compatible declared conventions and
references, or an explicitly qualified conversion. The examples insert none.
Hosts own array cardinality/finite/positive validation, compatibility conflicts,
connected-endpoint checks, prepared binding and observation invalidation. An
explicit logical array conflicting with an explicitly supplied legacy scalar or
scalar slot must reject; direct raw-VA parameter assignment does not implement
that host policy. The examples retain model-scoped parameters; catalog parameters
are instance-scoped. No OSDI ABI change or array parameter is required.

`constant_waveguide.va` is the bounded nondispersive, memoryless negative-phase
law, derived from the existing public Apache-2.0 GPDK waveguide example. It does
not replace the catalog first-order-index/delay waveguide. `asymmetric.va` supplies
an explicit complex two-port matrix to expose transposition and quadrature errors.
`coupler.va` supplies a lossless four-port with literal indices and independent
references. All remain source examples outside the production binary catalog.

The independent VACASK checker now compiles all nine examples. It verifies
legacy scalar references and unequal two-port references `(0.25,50)` for the
nonlinear, delayed and RC cases, plus every I/Q basis and coherent input for
asymmetric S, the coupler, perfect reflection and constant-waveguide zero-length
and loss-to-zero limits. It checks incident internal coordinates, outgoing waves,
U/J and net power against independent analytic expectations, with matching
boundaries. Current receipts are separate from the historical 78-check result;
see `verification/port-references-20261216.json`. No production default, browser,
noise, performance or general catalog numerical qualification follows from it.
