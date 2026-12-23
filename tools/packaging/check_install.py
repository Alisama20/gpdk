"""Check real installed wheels from an isolated interpreter (python -I)."""

import argparse
import hashlib
import importlib.metadata as md
import json
import sys
import warnings
from importlib import import_module
from pathlib import Path


def main():
    """Verify layout, optional boundaries, discovery and exclusive file ownership."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--va", action="store_true")
    parser.add_argument(
        "--sources", action="store_true", help="Check JAX-free Python model sources"
    )
    args = parser.parse_args()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        import gpdk
    model_warnings = [w for w in caught if "PDK.models is empty" in str(w.message)]
    if args.sources:
        assert len(model_warnings) == 1
        assert "gpdk-py-models[jax]" in str(model_warnings[0].message)
    else:
        assert not model_warnings
    from gpdk.routing_strategies import add_bundle_astar

    assert Path(gpdk.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert gpdk.__version__ == md.version("gpdk-core")
    gpdk.activate_pdk()
    assert gpdk.LAYER_STACK.layers and gpdk.LAYER_VIEWS.layer_views
    assert len(gpdk.PDK.cells) > 100
    for name in ("straight", "bend_euler", "mmi1x2"):
        assert len(gpdk.PDK.cells[name]().ports) >= 2
    forbidden = {"jax", "jaxlib", "jaxtyping", "sax", "circulax"}
    installed = {d.metadata["Name"].lower() for d in md.distributions()}
    if args.full:
        import gpdk_py_models

        import gpdk.models as models
        from gpdk.models.waveguides import straight

        assert models.straight is gpdk_py_models.straight is straight
        assert models.get_models() and gpdk.PDK.models
        assert straight(length=10)
    else:
        assert not forbidden & installed
        assert not gpdk.PDK.models
        if args.sources:
            distribution = md.distribution("gpdk-py-models")
            sources = {str(file): file for file in distribution.files or []}
            for name in (
                "__init__.py",
                "waveguides.py",
                "_sax_models.py",
                "passive.py",
                "LICENSE-SAX",
                "couplers.py",
                "active.py",
                "directional_coupler_strip.nc",
                "coupler_racetrack_strip.nc",
            ):
                file = sources[f"gpdk_py_models/{name}"]
                assert file.locate().is_file(), name
                assert file.locate().stat().st_size, name
        assert not (forbidden | {"gpdk_py_models", "gpdk.models"}) & sys.modules.keys()
        samples = [
            import_module(f"gpdk.samples.{name}")
            for name in (
                "sample_mzi_tree",
                "sample_routing_playdough_obstacles",
                "sample_routing_ai_path_length_finetune",
            )
        ]
        for name in (
            "sample_routing_array",
            "sample_routing_astar",
            "sample_routing_astar_bundle",
            "sample_routing_bundle_comparison",
            "sample_routing_bundle_from_corners",
            "sample_routing_circuit_from_netlist",
            "sample_routing_corners",
            "sample_routing_discretization",
            "sample_routing_fan_in",
            "sample_routing_fan_in_out",
            "sample_routing_gf_route_bundle",
            "sample_routing_steps",
            "test_1x16_switch",
        ):
            import_module(f"gpdk.samples.{name}")
        assert not {"doroutes", "playdough", "jax"} & sys.modules.keys()
        for feature in (
            gpdk.get_models,
            add_bundle_astar,
            *(s._ensure_configured for s in samples),
        ):
            try:
                feature()
            except ModuleNotFoundError as error:
                assert "gpdk-core[" in str(error), str(error)
            else:
                raise AssertionError("absent optional feature did not fail actionably")
    if args.va:
        import gpdk_va_models

        path, pin = gpdk_va_models.manifest()
        manifest = json.loads(path.read_bytes())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == pin
        for artifact in manifest["artifacts"]:
            assert artifact["abi"] == "osdi-0.5"
            assert (
                hashlib.sha256(
                    (path.parent / artifact["path"]).read_bytes()
                ).hexdigest()
                == artifact["sha256"]
            )
        print(f"manifest={path}; sha256={pin}; artifacts={len(manifest['artifacts'])}")
    gpdk_root = Path(gpdk.__file__).resolve().parent
    owners = {}
    for name in ("gpdk-core", "gpdk", "gpdk-py-models", "gpdk-va-models"):
        if name not in installed:
            continue
        distribution = md.distribution(name)
        for file in distribution.files or []:
            if file.suffix == ".pyc" or ".dist-info/" in str(file):
                continue
            path = file.locate().resolve()
            assert path not in owners, (path, name, owners.get(path))
            owners[path] = name
            assert path.is_file(), (name, path)
            if path.is_relative_to(gpdk_root) and path.suffix == ".py":
                assert name == "gpdk-core", (name, path)
    print(
        f"GPDK {gpdk.__version__}: {'full' if args.full else 'core'} installed checks passed"
    )


if __name__ == "__main__":
    main()
