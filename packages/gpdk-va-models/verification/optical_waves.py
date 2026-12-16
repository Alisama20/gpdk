"""Run the optical authoring examples in VACASK, without a Circulox dependency.

Select trusted executables or reuse the exact pinned artifacts from the Circulox
acceptance run. This is bounded native verification, not production admission.
"""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
PHOTONICS = PACK / "src-python/gpdk_va_models/photonics"
SOURCES = PHOTONICS / "examples/wave_helpers"
MODELS = (
    "source",
    "waveguide",
    "attenuator",
    "reflector",
    "rc_source",
    "matched_source",
    "constant_waveguide",
    "asymmetric",
    "coupler",
)


def digest(path):
    """Fingerprint exact source, artifact or executable bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw(path):
    """Read VACASK's real or complex ASCII raw format, including its point count."""
    lines = path.read_text().splitlines()
    variables = lines.index("Variables:") + 1
    values = lines.index("Values:")
    names = [line.split()[1] for line in lines[variables:values]]
    points = int(
        next(line.split(":")[1] for line in lines if line.startswith("No. Points:"))
    )
    data = []
    for line in lines[values + 1 :]:
        if not line.strip():
            continue
        value = line.split()[-1]
        data.append(
            complex(*map(float, value.split(","))) if "," in value else float(value)
        )
    if len(data) != points * len(names):
        raise ValueError(f"{path}: incomplete raw data")
    return {name: data[index :: len(names)] for index, name in enumerate(names)}


def artifacts(args, work):
    """Compile selected examples or validate the shared artifact/source receipt."""
    if args.artifacts:
        root = args.artifacts.resolve(strict=True)
        manifest = json.loads((root / "manifest.json").read_text())
        previous = json.loads((root / "checks.json").read_text())
        if digest(root / "manifest.json") != previous["manifest_sha256"]:
            raise ValueError(
                "artifact manifest differs from the source acceptance receipt"
            )
        if {a["id"]: a["path"] for a in manifest["artifacts"]} != {
            name: f"{name}.osdi" for name in MODELS
        }:
            raise ValueError("expected the complete optical-example artifact inventory")
        for item in manifest["artifacts"]:
            if digest(root / item["path"]) != item["sha256"]:
                raise ValueError(f"changed artifact: {item['path']}")
        # Also prove that the reused artifacts came from these source bytes.
        paths = [
            *SOURCES.glob("*.va"),
            PHOTONICS / "optical_waves.vams",
            PHOTONICS / "optical_math.vams",
        ]
        if previous["sources"] != {p.name: digest(p) for p in paths}:
            raise ValueError(
                "artifact receipt differs from the current GPDK examples/includes"
            )
        if previous["disciplines_sha256"] != digest(
            PHOTONICS / "photonic_disciplines.vams"
        ):
            raise ValueError(
                "artifact receipt differs from the current GPDK disciplines"
            )
        return root
    root = work / "artifacts"
    root.mkdir()
    for name in MODELS:
        run = subprocess.run(
            [
                str(args.openvaf.resolve(strict=True)),
                "-I",
                str(PHOTONICS),
                str(SOURCES / f"{name}.va"),
                "-o",
                str(root / f"{name}.osdi"),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        (root / f"{name}.log").write_text(run.stdout + run.stderr)
        if run.returncode:
            raise RuntimeError(f"compilation failed: {root / f'{name}.log'}")
    return root


def deck(root, model, r0, references=None):
    """Generate ordinary native VACASK syntax with model-scoped parameters."""
    rp, rq = references or (r0, r0)
    right = (0.0, 0.0) if model in {"rc_source", "reflected"} else (-0.07, 0.11)
    dut = (
        "attenuator"
        if model == "reflected"
        else "waveguide"
        if model == "rc_source"
        else model
    )
    left_model = "rc_source" if model == "rc_source" else "source"
    # Ordinary VA parameters in these examples are model-scoped in OpenVAF.
    # Set them on model aliases rather than pretending they are instance knobs.
    lines = ["Generic optical waves: unchanged Verilog-A/OSDI, independent VACASK host"]
    lines += [
        f'load "{root / (name + ".osdi")}"'
        for name in sorted({left_model, "source", dut, "reflector"})
    ]
    lines += [
        f"model left_source helper_{left_model} r0={r0} reference_p={rp} ur=0.3 ui=0.2",
        f"model right_source helper_source r0={r0} reference_p={rq} ur={right[0]} ui={right[1]}",
        f"model device helper_{dut} r0={r0} reference_p={rp} reference_q={rq}"
        + (" ngroup=0" if model == "rc_source" else ""),
        f"model mirror helper_reflector r0={r0} reference_p={rq} rho=0.6",
        "model vs vsource",
        'v (dr 0) vs dc=0 mag=1 type="sine" sinedc=0 ampl=0.04 freq=10G',
        "left (pr pi dr" + ("" if model == "rc_source" else " 0") + ") left_source",
        "right (qr qi) mirror"
        if model == "reflected"
        else "right (qr qi 0 0) right_source",
        "w (pr pi qr qi) device",
        "control",
        "  abort always",
        '  options rawfile="ascii" gmin=0 reltol=1e-10 vntol=1e-12 abstol=1e-14',
        "  save v(pr) v(pi) v(qr) v(qi)",
        "  analysis op1 op",
    ]
    if model != "reflected":
        lines += [
            '  analysis ac1 ac from=1M to=10G mode="lin" points=2',
            "  analysis tran1 tran stop=10p step=20f maxstep=20f",
        ]
    return "\n".join([*lines, "endc", ""])


def references(model):
    """Return independent analytic OP/AC/time oracles for the bounded fixture."""
    left, right = 0.3 + 0.2j, -0.07 + 0.11j
    t = 10 ** (-200 * 100e-6 / 20) * cmath.exp(-2j * math.pi * 2.4 * 100e-6 / 1550e-9)
    if model == "reflected":
        lo, hi = abs(left) ** 2, 2 * abs(left) ** 2
        for _ in range(80):
            p = (lo + hi) / 2
            if (
                p - abs(left) ** 2 * (1 + 0.6**2 * 10 ** (-1 / 10) * math.exp(-2 * p))
                > 0
            ):
                hi = p
            else:
                lo = p
        g = 10 ** (-1 / 20) * math.exp(-(lo + hi) / 2)
        return (left + 0.6 * g * g * left, 1.6 * g * left), None, None
    if model == "rc_source":
        right = 0j
    gain = (
        t
        if model != "attenuator"
        else 10 ** (-1 / 20) * math.exp(-(abs(left) ** 2) - abs(right) ** 2)
    )
    dc = (left + gain * right, right + gain * left)

    def ac(f):
        h = cmath.exp(-2j * math.pi * f * 4 * 100e-6 / 299792458.0)
        if model == "attenuator":
            d0 = 1 - 2 * left.real * gain * right
            d1 = gain * (1 - 2 * left.real * left)
            return (d0.real, d0.imag, d1.real, d1.imag)
        if model == "rc_source":
            h = 1 / (1 + 2j * math.pi * f * 1e-12)
            return (h, 0j, gain.real * h, gain.imag * h)
        return (1.0, 0.0, gain.real * h, gain.imag * h)

    def time(t_s):
        omega = 2 * math.pi * 1e10
        a = left + 0.04 * math.sin(omega * t_s)
        if model == "attenuator":
            g = 10 ** (-1 / 20) * math.exp(-(abs(a) ** 2) - abs(right) ** 2)
            return a + g * right, right + g * a
        if model == "rc_source":
            wtau = omega * 1e-12
            a = left + 0.04 * (
                math.sin(omega * t_s)
                - wtau * math.cos(omega * t_s)
                + wtau * math.exp(-t_s / 1e-12)
            ) / (1 + wtau**2)
            return a, gain * a
        delayed = left + 0.04 * math.sin(
            omega * max(0.0, t_s - 4 * 100e-6 / 299792458.0)
        )
        return a + gain * right, right + gain * delayed

    return dc, ac, time


def scattering_checks(root, work, executable, env, check):
    """Check every I/Q excitation against public fixed scattering conventions."""
    t = 2**-0.5
    cases = [
        ("asymmetric", [[0.1 + 0.2j, 0.3 - 0.4j], [-0.2 + 0.15j, -0.05 - 0.1j]], ""),
        (
            "coupler",
            [
                [0, 0, t, 1j * t],
                [0, 0, 1j * t, t],
                [t, 1j * t, 0, 0],
                [1j * t, t, 0, 0],
            ],
            "",
        ),
        ("reflector", [[1]], "rho=1"),
    ]
    for loss in (0, 1e-12, 1e-6, 1):
        g = 10 ** (-loss / 20)
        cases.append(
            (
                "constant_waveguide",
                [[0, g], [g, 0]],
                f"neff=0 length_m=1 loss_db_per_m={loss}",
            )
        )
    cases.append(("constant_waveguide", [[0, 1], [1, 0]], "length_m=0"))
    for case, (model, matrix, parameters) in enumerate(cases):
        count = len(matrix)
        ports = "pqrs"[:count]
        for explicit in (False, True):
            refs = [(0.25, 50, 4, 2)[i] if explicit else 1 for i in range(count)]
            for excitation in range(2 * count + 1):
                incoming = [
                    complex(0.3, -0.2)
                    if excitation == 2 * count
                    else complex(excitation == 2 * i, excitation == 2 * i + 1)
                    for i in range(count)
                ]
                outgoing = [
                    sum(s * a for s, a in zip(row, incoming, strict=True))
                    for row in matrix
                ]
                run_dir = work / f"scattering-{case}-{int(explicit)}-{excitation}"
                run_dir.mkdir()
                lines = [
                    "Independent ordinary-VA per-port scattering verification",
                    f'load "{root / (model + ".osdi")}"',
                    f'load "{root / "source.osdi"}"',
                    f"model dut helper_{model} {parameters}"
                    + (
                        " "
                        + " ".join(f"reference_{p}={r}" for p, r in zip(ports, refs))
                        if explicit
                        else ""
                    ),
                ]
                for p, r, a in zip(ports, refs, incoming, strict=True):
                    lines += [
                        f"model src_{p} helper_source reference_p={r} ur={a.real} ui={a.imag}",
                        f"source_{p} ({p}r {p}i 0 0) src_{p}",
                    ]
                lines += [
                    "w (" + " ".join(p + q for p in ports for q in "ri") + ") dut",
                    "control",
                    "abort always",
                    'options rawfile="ascii" gmin=0 reltol=1e-10 vntol=1e-12 abstol=1e-14',
                    "save full",
                    "analysis op1 op",
                    "endc",
                    "",
                ]
                (run_dir / "demo.sim").write_text("\n".join(lines))
                run = subprocess.run(
                    [str(executable), "-n", "1", "-b", "1", "-sp", "demo.sim"],
                    cwd=run_dir,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                (run_dir / "process.log").write_text(run.stdout + run.stderr)
                if run.returncode:
                    raise RuntimeError(f"VACASK scattering failed: {run_dir}")
                data = raw(run_dir / "op1.raw")
                label = run_dir.name
                absorbed = []
                for p, r, a, b in zip(ports, refs, incoming, outgoing, strict=True):
                    u = complex(data[p + "r"][0], data[p + "i"][0])
                    actual_a = complex(data[f"w:a{p}[0]"][0], data[f"w:a{p}[1]"][0])
                    # The independent matched boundary gives J into DUT from U and emitted a.
                    j = (2 * a - u / r**0.5) / r**0.5
                    actual_b = (u / r**0.5 - r**0.5 * j) / 2
                    check(f"{label} {p} incident", [actual_a], [a])
                    check(f"{label} {p} outgoing", [actual_b], [b])
                    check(
                        f"{label} {p} U/J", [u, j], [r**0.5 * (a + b), (a - b) / r**0.5]
                    )
                    power = (u * j.conjugate()).real
                    check(f"{label} {p} power", [power], [abs(a) ** 2 - abs(b) ** 2])
                    absorbed.append(power)
                if model in {"coupler", "reflector"}:
                    check(f"{label} lossless balance", [sum(absorbed)], [0])


def main():
    """Run the selected native host and retain its decks, raw data and checks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vacask", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--artifacts", type=Path)
    selection.add_argument("--openvaf", type=Path)
    parser.add_argument(
        "--library-dir", type=Path, help="explicit native runtime dependency directory"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    work = args.output.resolve()
    work.mkdir(parents=True, exist_ok=False)
    root = artifacts(args, work)
    executable = args.vacask.resolve(strict=True)
    env = os.environ.copy()
    if args.library_dir:
        env["LD_LIBRARY_PATH"] = (
            str(args.library_dir.resolve(strict=True))
            + os.pathsep
            + env.get("LD_LIBRARY_PATH", "")
        )
    receipt = {
        "date": "2026-12-16",
        "command": [sys.executable, *sys.argv],
        "scope": "VACASK native OP, physical AC and smooth transient; no Circulox runtime",
        "vacask_sha256": digest(executable),
        "runner_sha256": digest(Path(__file__)),
        "vacask_version": subprocess.check_output(
            [str(executable), "--help"], env=env, text=True
        ).splitlines()[0],
        "artifacts": {name: digest(root / f"{name}.osdi") for name in MODELS},
        "sources": {
            p.name: digest(p)
            for p in [
                *SOURCES.glob("*.va"),
                PHOTONICS / "optical_waves.vams",
                PHOTONICS / "optical_math.vams",
            ]
        },
        "disciplines_sha256": digest(PHOTONICS / "photonic_disciplines.vams"),
        "runtime_models": [name for name in MODELS if name != "matched_source"],
        "checks": [],
    }
    if args.artifacts:
        upstream = json.loads((root / "checks.json").read_text())
        receipt["upstream_manifest_sha256"] = digest(root / "manifest.json")
        receipt["compiler_sha256"] = upstream["compiler_sha256"]
    else:
        receipt["compiler_sha256"] = digest(args.openvaf.resolve(strict=True))

    def check(name, actual, expected, limit=1e-8):
        errors = [abs(a - b) for a, b in zip(actual, expected, strict=True)]
        if not errors or not all(math.isfinite(e) and e <= limit for e in errors):
            raise AssertionError(
                f"{name}: max error {max(errors, default=float('inf'))}, limit {limit}"
            )
        receipt["checks"].append({"name": name, "error": max(errors), "limit": limit})

    for r0, refs in ((0.25, None), (4.0, None), (50.0, None), (1.0, (0.25, 50.0))):
        port_refs = refs or (r0, r0)
        label = f"{r0}" if refs is None else "unequal-0.25-50"
        for model in ("waveguide", "attenuator", "reflected", "rc_source"):
            run_dir = work / f"{model}-{label}"
            run_dir.mkdir()
            (run_dir / "demo.sim").write_text(deck(root, model, r0, refs))
            run = subprocess.run(
                [str(executable), "-n", "1", "-b", "1", "-sp", "demo.sim"],
                cwd=run_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            (run_dir / "process.log").write_text(run.stdout + run.stderr)
            if run.returncode:
                raise RuntimeError(f"VACASK failed: {run_dir / 'process.log'}")
            dc, ac, time = references(model)
            op = raw(run_dir / "op1.raw")
            for port, nodes in enumerate((("pr", "pi"), ("qr", "qi"))):
                check(
                    f"{label} {model} OP port {port}",
                    [
                        complex(op[nodes[0]][0], op[nodes[1]][0])
                        / port_refs[port] ** 0.5
                    ],
                    [dc[port]],
                )
            if ac is None:
                continue
            data = raw(run_dir / "ac1.raw")
            frequencies = [complex(f).real for f in data["frequency"]]
            if (
                len(frequencies) < 2
                or not math.isclose(frequencies[0], 1e6, rel_tol=1e-12)
                or not math.isclose(frequencies[-1], 1e10, rel_tol=1e-12)
                or not all(a < b for a, b in zip(frequencies, frequencies[1:]))
            ):
                raise AssertionError(
                    "VACASK AC did not cover the requested frequency interval"
                )
            for q, node in enumerate(("pr", "pi", "qr", "qi")):
                check(
                    f"{label} {model} AC {node}",
                    [v / port_refs[q // 2] ** 0.5 for v in data[node]],
                    [ac(f)[q] for f in frequencies],
                )
            data = raw(run_dir / "tran1.raw")
            times = data["time"]
            if (
                len(times) < 2
                or times[0] != 0.0
                or not math.isclose(times[-1], 1e-11, rel_tol=1e-12)
                or not all(a < b for a, b in zip(times, times[1:]))
            ):
                raise AssertionError(
                    "VACASK transient did not cover the requested time interval"
                )
            for port, nodes in enumerate((("pr", "pi"), ("qr", "qi"))):
                check(
                    f"{label} {model} transient port {port}",
                    [
                        complex(re, im) / port_refs[port] ** 0.5
                        for re, im in zip(data[nodes[0]], data[nodes[1]], strict=True)
                    ],
                    [time(t)[port] for t in data["time"]],
                    limit=2e-6,
                )
    scattering_checks(root, work, executable, env, check)
    (work / "checks.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{len(receipt['checks'])} VACASK physical checks passed; receipts: {work}")


if __name__ == "__main__":
    main()
