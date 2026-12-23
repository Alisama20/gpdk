"""Exercise wheel installation, migration and removal with the ordinary pip resolver."""

import argparse
import subprocess
import sys
import tempfile
import tomllib
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def run(*command):
    """Run a command and propagate any failed acceptance check."""
    subprocess.run([str(part) for part in command], check=True)


def main():
    """Build clean consumer environments without touching the invoking environment."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument(
        "--previous", help="Test the documented migration from this monolithic version"
    )
    args = parser.parse_args()
    wheels = args.wheels.resolve()
    with tempfile.TemporaryDirectory(prefix="gpdk-wheel-contract-") as temporary:
        for name in ("light", "sources", "full"):
            environment = Path(temporary) / name
            venv.EnvBuilder(with_pip=True).create(environment)
            python = environment / (
                "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
            )
            pip = (python, "-m", "pip")
            if name == "full" and args.previous:
                run(*pip, "install", f"gpdk=={args.previous}")
                run(*pip, "uninstall", "-y", "gpdk")
            packages = [f"gpdk-core=={VERSION}", f"gpdk-va-models=={VERSION}"]
            if name == "full":
                packages = [f"gpdk[active,verilog-a]=={VERSION}"]
            elif name == "sources":
                packages.append(f"gpdk-py-models=={VERSION}")
            run(*pip, "install", "--find-links", wheels, *packages)
            run(*pip, "check")
            flags = {
                "light": ("--va",),
                "sources": ("--sources", "--va"),
                "full": ("--full", "--va"),
            }[name]
            run(python, "-I", ROOT / "tools/packaging/check_install.py", *flags)
            if name == "full":
                run(
                    python,
                    "-I",
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    ROOT / "packages/gpdk-py-models/tests",
                    "-v",
                )
                run(
                    *pip,
                    "install",
                    "--upgrade",
                    "--find-links",
                    wheels,
                    f"gpdk=={VERSION}",
                    f"gpdk-core=={VERSION}",
                )
                run(*pip, "uninstall", "-y", "gpdk")
                run(python, "-I", ROOT / "tools/packaging/check_install.py", *flags)
                run(*pip, "check")


if __name__ == "__main__":
    main()
