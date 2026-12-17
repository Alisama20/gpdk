# Inline optical table experiment

This is an uncommitted authoring experiment, outside the production catalog and
the package-data inventory. It proposes no public GPDK API or publication.

`device.va` contains its own synthetic optical S data at the top. It includes the
reusable `s2p_table.vams` and existing power-wave helpers, then expands the data
into ordinary Verilog-A. There is no `.s2p` parser, table generator, runtime file
access, SAX dependency or custom language syntax.

Direct static equations with `SROWN`/`SROW_TERM` (and `SROW2/3/4`) remain a
separate authoring option; see the adjacent `wave_helpers` examples. The inline
1D table is optional. File-backed Touchstone helpers remain separate experimental
work, deferred here until the required compiler file I/O is merged upstream and
the selected host is compatible. Neither of the current authoring options needs
that compiler extension or the original `.sNp` file at runtime.

```verilog
`define INLINE_DEVICE_TABLE \
    `S2P_FIRST(193.4e12, 0.1,0.2, -0.2,0.15, 0.3,-0.4, -0.05,-0.1) \
    `S2P_POINT(193.5e12, 0.2,-0.1, 0.4,-0.2, -0.1,0.25, 0.05,0.15) \
    `S2P_POINT(193.7e12, -0.1,0.05, 0.2,0.3, 0.1,-0.2, 0.15,-0.05)
```

Each row is absolute optical frequency in **Hz**, followed by **S11, S21, S12,
S22**, each as a real/imaginary pair. These synthetic coefficients explicitly
represent optical root-power waves under `exp(+j*omega*t)`. No modal basis,
phase conversion or reference renormalization is inferred.

The model declares `S2P_DECLARE` once and evaluates:

```verilog
`S2P_EVAL(299792458.0/wavelength,`INLINE_DEVICE_TABLE,outside)
```

The example's `wavelength` is in metres. `outside=1` errors, the explicit example
default; `outside=0` clamps. The table bounds are its first/last rows, here
193.4–193.7 THz inclusive. There is no extrapolation. Each scalar coefficient
interpolates linearly in real/imaginary parts against Hz on adjacent intervals;
exact knots and endpoint clamps assign the stored coefficients directly.
`SROW2` consumes the scalar outputs and the existing wave macros stamp F/Q.

## Explicit units and pair encodings

The original `S2P_FIRST`/`S2P_POINT` Hz/RI rows remain supported unchanged.
`S2P_FIRST_FORMAT` and `S2P_POINT_FORMAT` additionally take a frequency unit and
pair encoding before the eight coefficient values:

```verilog
`define PHASE_TABLE \
    `S2P_FIRST_FORMAT(193400,`S2P_GHZ,`S2P_MA, 0,0, 0.9,-170, 0.9,-170, 0,0) \
    `S2P_POINT_FORMAT(193700,`S2P_GHZ,`S2P_MA, 0,0, 0.8,170, 0.8,170, 0,0)
```

Supported frequency selectors are `S2P_HZ`, `S2P_KHZ`, `S2P_MHZ` and `S2P_GHZ`.
The pairs still follow two-port order S11, S21, S12, S22:

| Selector | Pair meaning |
| --- | --- |
| `S2P_RI` | Real and imaginary |
| `S2P_MA` | Nonnegative magnitude and phase in degrees |
| `S2P_DB` | Amplitude in dB and phase in degrees; magnitude is `10^(dB/20)` |

Each sample converts to absolute Hz and RI **before** the existing interpolation.
There is no interpolation of dB or phase and no phase unwrapping. For example,
the midpoint of equal-magnitude +170/-170 degree samples stays near the negative
real axis rather than rotating through zero degrees. Unit/encoding selectors
are numeric macros, not parsed strings or a Touchstone option line. Unknown
selectors and negative MA magnitudes reject. Authored data, converted Hz and
converted RI values must all be finite; these exploratory wrappers do not provide
general overflow/finiteness validation of arbitrary expressions.

The ordinary `S2P_EVAL` query remains in Hz. To give query units explicitly:

```verilog
`S2P_EVAL_UNITS(193550,`S2P_GHZ,`PHASE_TABLE,outside)
```

Query units are independent of row units. Bounds compare converted binary64 Hz
strictly: scaling decimal values or converting wavelength to frequency can move
an otherwise equivalent endpoint by one ulp. No tolerance or extrapolation is
inserted. These helpers do not infer file reference impedance, change modal
normalization or renormalize S.

The helper uses a fixed expansion of scalar comparisons/arithmetic, not a
runtime array interpreter. Every evaluation resets coefficient and previous-row
scratch. The previous row is arithmetic scratch within one evaluation, never
accepted temporal history. The caller must supply finite literal data, one
`S2P_FIRST` followed by at least one strictly increasing `S2P_POINT`. Guards
reject missing/extra first rows, nonincreasing frequencies, too few rows and
invalid policy. They do not validate finiteness of arbitrary macro expressions.

There is **one table context per module**. The `s2p_*` variables and
`s11r/s11i/.../s22r/s22i` destinations are reserved. Coefficients and query must
not alias this scratch. No claim is made for all compilers; the exact pinned
OpenVAF-r build and installed Circulox host are identified in the receipt.

From Circulox, choose fresh output and explicit source/compiler paths:

```sh
pixi run python tools/inline_optical_table.py \
  --openvaf /path/to/pinned/openvaf-r \
  --compiler-source-root /path/to/its/source \
  --sources /path/to/photonics/examples/inline_table \
  --photonics /path/to/photonics \
  --work build/NEW_INLINE_TABLE --evidence build/NEW_INLINE_TABLE.json
```

The main source is compiled unchanged. Python builds the trusted manifest,
authors equivalent unit/encoding test fixtures and drives public analysis tests.
It supplies no simulation implementation. The consumer needs OSDI
binaries/metadata; it needs neither this source/include tree nor Python to
evaluate the compiled model.

The bounded native proof passes 294 comparisons and seven expected setup
rejections: nonuniform carrier-SP interpolation, complex reflection/transmission
ordering, both bounds policies, coherent DC and power normalization at
`r0=0.25,7,50`, retained nonmonotone rebinding, two compatible lanes, I/Q AC and
smooth time, plus malformed-row and policy failures. The Circulox receipt is
`specs/evidence/inline-optical-table-20261216.json`; its recorded study is
`examples/studies/touchstone_va.ipynb`.

The additive 17 December format proof retains those cases and checks all twelve
frequency-unit/encoding combinations through public carrier SP, including
nonmonotone rebinding, exact knots, interior points and both bounds policies.
It also checks mixed row/query units and a +170/-170 degree phase-wrap fixture
with zero reflection. It passes 1,138 comparisons and 37 expected rejections,
including invalid unit/encoding selectors and negative MA magnitude. The separate receipt is
`specs/evidence/inline-optical-table-formats-20261217.json` in Circulox. This does
not admit the separate file reader or extend the two-port table to N ports.

A separate rebuild of the latest local `mb-experimental-gdsf` at `7bd62267`
compiles all 25 fixtures. The currently installed Circulox host rejects the newer
artifact metadata before numerical evaluation; see Circulox issue #416 and
`specs/evidence/inline-optical-table-latest-compiler-20261217.json`. The successful
format receipt above uses the older pinned compiler, not this new binary. No
artifact flags or host admission checks were altered to make the fixtures run.

The model is deliberately **memoryless at a fixed carrier**. Physical AC/time
checks exercise that interpretation; optical spectral dispersion, group delay,
both physical modulation sidebands and causal broadband realization remain
separate gates. The scalar OSDI adapter gives unknown Jacobians, not native D56
batch arithmetic/SIMD or parameter AD. There is no new engine/provider admission.
