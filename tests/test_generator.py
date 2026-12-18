"""Unit tests for the cell generator."""

import importlib.util
import inspect
import pathlib
import sys

import pytest

SPEC_PATH = pathlib.Path(__file__).parent.parent / ".github" / "generate_cells.py"
_spec = importlib.util.spec_from_file_location("generate_cells", SPEC_PATH)
generate_cells = importlib.util.module_from_spec(_spec)
# Register before exec: generate_cells.py declares a @dataclass in a module that uses
# `from __future__ import annotations`. On Python 3.12, dataclasses' ClassVar/InitVar
# detection for string-annotated fields looks the defining module up via
# sys.modules[cls.__module__] and crashes with AttributeError on None if it isn't
# registered yet — which module_from_spec() alone does not do.
sys.modules[_spec.name] = generate_cells
_spec.loader.exec_module(generate_cells)


@pytest.fixture(scope="module")
def specs():
    """All collected cell specs, keyed by cell name."""
    return generate_cells.collect_cells()


def test_collects_every_registered_cell(specs):
    """The generator sees every cell the generic PDK registers.

    Asserted against the registry, not a literal: the count is 359 on
    gdsfactory 10.0.0rc3, and a pin bump moving it is the DESIGNED trigger for
    `make cells-regen`. Hard-coding 359 would make every bump produce two
    failures where only one is signal, which teaches people to edit tests.

    gdsfactory 10 has no `gdsfactory.containers` module, so the registry is
    `gdsfactory.components` alone (docs/adr/0002-gdsfactory-10.md, item 4).
    """
    import gdsfactory as gf
    from gdsfactory.get_factories import get_cells

    expected = set(get_cells([gf.components]))
    assert set(specs) == expected


def test_calls_dispatch_to_the_importable_module(specs):
    """Every wrapper calls the cell through `gdsfactory.components`.

    gdsfactory 10 has no `gdsfactory.containers`; its container cells are
    `gdsfactory.components.containers.*` and are reachable from `gf.components`.
    """
    assert {s.registry_module for s in specs.values()} == {"gdsfactory.components"}

    waveguides = [s for s in specs.values() if s.category == "waveguides"]
    src = generate_cells.render_module("waveguides", waveguides)
    assert "from gdsfactory import components as _components" in src
    assert "return _components.straight(" in src
    # Scoped to the generator's own emitted dispatch lines, not the whole module text:
    # upstream docstrings are copied verbatim (by design) and some legitimately contain
    # `gf.c.<name>(...)` inside an `Example:` block documenting an unrelated cell (e.g.
    # add_pads_bot/add_pads_top reference `gf.c.nxn(...)`). That's documentation text,
    # not a dispatch call, so it must not trip this check.
    call_lines = [
        line for line in src.splitlines() if line.strip().startswith("return ")
    ]
    assert all("gf.c." not in line for line in call_lines)


def test_categories_match_gdsfactory_component_dirs(specs):
    """Cells map to a category module named after their gdsfactory subpackage."""
    assert specs["bend_euler"].category == "bends"
    assert specs["mmi1x2"].category == "mmis"
    assert specs["straight"].category == "waveguides"


def test_cells_outside_components_land_in_functions():
    """A cell defined outside gdsfactory.components goes to cells/functions.py.

    No registered cell does on gdsfactory 10 (`rotate90`, `extract`,
    `add_fiber_array` and the others are plain functions there), so the rule is
    checked on a stand-in for a function defined elsewhere.
    """

    class _Elsewhere:
        __module__ = "gdsfactory.routing.add_fiber_array"

    class _Inside:
        __module__ = "gdsfactory.components.bends.bend_euler"

    assert generate_cells._category(_Elsewhere) == "functions"
    assert generate_cells._category(_Inside) == "bends"


def test_partial_signature_is_resolved(specs):
    """A partial's bound kwargs become defaults in the wrapper signature."""
    sig = specs["bend_euler180"].signature
    assert sig.parameters["angle"].default == 180


def test_tags_are_read_from_the_decorator_source(tmp_path):
    """`tags=` in a cell's own decorator is carried through, sorted.

    gdsfactory 10 has no `gf.kcl.factories` registry and none of its cells names
    `tags=` (docs/adr/0002-gdsfactory-10.md, item 6), so the mechanism is checked on a
    function defined in a scratch module whose decorator is a plain call.
    """
    path = tmp_path / "tagged_cells.py"
    path.write_text(
        "def mark(**kwargs):\n"
        "    return lambda func: func\n\n\n"
        "@mark(tags=['b', 'a'])\n"
        "def tagged():\n"
        "    return None\n\n\n"
        "def untagged():\n"
        "    return None\n",
        encoding="utf-8",
    )
    spec = importlib.util.spec_from_file_location("tagged_cells", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert generate_cells._tags_for(module.tagged) == ("a", "b")
    assert generate_cells._tags_for(module.untagged) == ()


def test_decorators_carry_no_arguments_gdsfactory_10_dropped(specs):
    """No wrapper names `schematic_function=`, `check_instances=` or kfactory."""
    for category in ("bends", "waveguides", "containers"):
        group = [s for s in specs.values() if s.category == category]
        src = generate_cells.render_module(category, group)
        assert "schematic_function" not in src
        assert "check_instances" not in src
        assert "kfactory" not in src
        assert "gf.vcell" not in src
        assert "ComponentAllAngle" not in src


def test_every_category_renders_valid_python(specs):
    """Every category module compiles, including cells without parameters."""
    by_category: dict[str, list] = {}
    for spec in specs.values():
        by_category.setdefault(spec.category, []).append(spec)
    for category, group in by_category.items():
        compile(generate_cells.render_module(category, group), f"{category}.py", "exec")


def test_docstring_normalisation():
    """A wrapped summary becomes one line; an empty `Args:` section is dropped."""
    normalize = generate_cells._normalize_docstring
    assert normalize("First half\nsecond half.\n\nArgs:\n") == "First half second half."
    assert (
        normalize("Summary.\nArgs:\n    x: the x.")
        == "Summary.\n\nArgs:\n    x: the x."
    )
    assert normalize("Summary.\n\nArgs:\n    x: the x.") == (
        "Summary.\n\nArgs:\n    x: the x."
    )


def test_docstring_args_need_a_description():
    """A bare `name:` entry, or an undocumented `**kwargs`, counts as missing."""

    def signature(text: str) -> inspect.Signature:
        namespace: dict = {}
        exec(text, namespace)
        return inspect.signature(namespace["f"])

    sig = signature("def f(a, b=1, **kwargs): pass")
    missing = generate_cells._docstring_missing_params
    assert missing("S.\n\nArgs:\n    a: A.\n    b: B.\n    **kwargs: K.", sig) == []
    assert missing("S.\n\nArgs:\n    a: A.\n    b:\n    **kwargs: K.", sig) == ["b"]
    assert missing("S.\n\nArgs:\n    a: A.\n    b: B.", sig) == ["kwargs"]


def test_annotations_are_emitted_as_source_not_repr(specs):
    """Gdsfactory uses postponed annotations, so annotations arrive as strings.

    Rendering them with repr() would emit `x: 'CrossSectionSpec'` — a string
    literal annotation, not a type reference.
    """
    bends = [s for s in specs.values() if s.category == "bends"]
    src = generate_cells.render_module("bends", bends)
    assert ": 'CrossSectionSpec" not in src
    assert ': "CrossSectionSpec' not in src


def test_non_literal_defaults_are_emitted_as_source(specs):
    """Defaults like LAYER.WG or partial(...) are emitted verbatim with an import."""
    non_literal = [
        s
        for s in specs.values()
        if any(
            p.default is not inspect.Parameter.empty
            and not generate_cells._is_literal(p.default)
            for p in s.signature.parameters.values()
        )
    ]
    assert non_literal, "expected at least one cell with a non-literal default"
    by_category = {}
    for spec in non_literal:
        by_category.setdefault(spec.category, []).append(spec)
    category, group = next(iter(by_category.items()))
    src = generate_cells.render_module(
        category, [s for s in specs.values() if s.category == category]
    )
    compile(src, f"{category}.py", "exec")
    assert "<function" not in src
    assert "<functools.partial" not in src


def test_rendered_module_is_valid_python_with_docstrings(specs):
    """Rendered modules compile and every wrapper has an Args: section."""
    bends = [s for s in specs.values() if s.category == "bends"]
    src = generate_cells.render_module("bends", bends)
    compile(src, "bends.py", "exec")
    assert "@gf.cell(" in src
    assert "Args:" in src


def test_render_is_deterministic(specs):
    """Rendering twice produces byte-identical output."""
    bends = [s for s in specs.values() if s.category == "bends"]
    assert generate_cells.render_module("bends", bends) == generate_cells.render_module(
        "bends", bends
    )


def test_no_var_args_in_generated_signatures(specs):
    """Signatures are explicit, except for **kwargs forwarding, which is safe.

    *args (VAR_POSITIONAL) is banned outright: no registered cell has ever used it, so it
    stays a fail-loud tripwire in the generator rather than unused handling for a case
    that doesn't exist.

    **kwargs (VAR_KEYWORD) is explicitly allowed and re-emitted verbatim. This is a
    legitimate, common gdsfactory forwarding pattern (e.g. `container()`-style wrappers).
    Verified empirically: wrapping a `**kwargs`-taking cell (`gf.c.rectangles`) in a
    `@gf.cell`-decorated function with explicit params plus `**kwargs: Any`, then calling
    it twice with different values passed only via kwargs (e.g. `port_type="optical"` vs
    `port_type="electrical"`), produces two DIFFERENT cell names. kfactory's naming/caching
    hashes forwarded kwarg values correctly, so there is no @gf.cell name-collision risk
    from forwarding **kwargs.
    """
    for spec in specs.values():
        kinds = {p.kind for p in spec.signature.parameters.values()}
        assert inspect.Parameter.VAR_POSITIONAL not in kinds, spec.name
