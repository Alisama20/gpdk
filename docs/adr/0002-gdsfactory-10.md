# GPDK moves from gdsfactory 9.51 to gdsfactory 10

Status: proposed. This record is filled in as the port on branch `ali/gf10-port` advances: Step 6 wrote this version, later steps add what they settle. A line marked **waiting for Qn** needs an answer from the gdsfactory maintainers (the questions are listed at the end). The section numbers in "Decisions" are the probe item numbers.

gdsfactory 10 is a rewrite on a Rust core with a content-addressed store. It keeps the package tree and most names of gdsfactory 9, but kfactory and KLayout are gone and a `Pdk` is a value, not a global. GPDK ships a generated copy of gdsfactory's cells, a layer map, a layer stack, a `Pdk` subclass with material cards, routing strategies and schematic metadata for the cells that have a SAX model, so the move touches most of it. Before changing the dependency, `tools/gf10_port/probe_gf10.py` asked gdsfactory 10 the questions the plan marked unverified. This record keeps the answers and the decisions that follow from them.

## What was probed

| | |
|---|---|
| gdsfactory 10 | version string `10.0.0rc3`, built from commit `1e14e40dd0f0a7bb7c3ea1a12c158743fa5c8dc0` (read from the wheel's `direct_url.json`) |
| Python | 3.12.10, Windows 11 |
| gdsfactory 9 baseline | 9.51.0 (`build/gf10/baseline-9.51`: 350 cells and 16 containers built, 0 errors) |
| Probe | `python tools/gf10_port/probe_gf10.py`, with the interpreter of an environment that holds only gdsfactory 10 |

The probe writes a throwaway project (its own `pyproject.toml`, layer map and cells) into a temporary directory and runs there, because gdsfactory 10 resolves layers, cells and its store from the project that starts the build. It turns `GdsfDivergenceWarning` into an error inside the script (`warnings.simplefilter("error", gf.GdsfDivergenceWarning)`), which is the same filter as `-W error::gdsfactory.GdsfDivergenceWarning`; a check that wants to see a warning records it instead.

The `.venv-gf10` environment has gdsfactory 10 and its own dependencies only. `pydantic`, `pdk_schema`, `gpdk_py_models`, `kfactory`, `klayout`, `doroutes`, `playdough`, `gplugins`, `gsim`, `sax`, `gflvs`, `kfnetlist` and `pytest` are not installed there. GPDK imports `pydantic` and `pdk_schema` (`gpdk/__init__.py`); `pyproject.toml:25` lists `pdk-schema`, which I expect to bring `pydantic`, but I did not resolve that.

## Probe results

PASS means gdsfactory 10 supports what GPDK does today in the form the port needs. FAIL means the port needs a decision. Items 14 to 17 are extra evidence, not in the plan.

| # | Item | Result | Decision |
|---|---|---|---|
| 1 | `LayerMap` declaration | FAIL on one point | Change `gpdk/layer_map.py` to `class LAYER(LayerMap)`. Iteration changes in `test_drift`. |
| 2 | `LogicalLayer` operators, stack | FAIL on one point | `gpdk/layer_stack.py` stays unchanged. `test_layer_stack.py` stops using `model_dump()`. |
| 3 | `gf.Pdk` | FAIL | Subclass the dataclass. No `containers=` or `models=`. **waiting for Q2** on the shape. |
| 4 | `gdsfactory.containers` | FAIL | Does not exist. Use `get_cells([gf.components])`. 18 names have no cell. **waiting for Q7, Q8** |
| 5 | `cell(check_instances=, tags=)` | PASS | Drop `CheckInstances`. Drop `schematic_function=`. |
| 6 | Generator inputs | PASS | Source and decorator AST are readable. Tags must come from elsewhere. |
| 7 | Bare-name lookup | PASS | `gf.get_component("straight")` finds the GPDK wrapper. Step 12's name change is not needed. |
| 8 | `from_yaml` with a strategy dict | FAIL | `support_nets` strategies fail silently. Replace with a positional adapter. |
| 9 | Wrapper cells | PASS | The generated-wrapper design works. |
| 10 | Scratch components | FAIL on one point | Keep polygons, not instances. |
| 11 | Port types | FAIL | Keep the strings with `set_port_type`. **waiting for Q5** |
| 12 | `gf.kcl.metadata_for` | FAIL | Local registry (`CELL_METADATA`). **waiting for Q4** |
| 13 | Database unit | PASS | 1 nm, as the references. |
| 14 | `@gf.model` | INFO | Accepts `engine="sax"`. |
| 15 | Packages | INFO | See above. |
| 16 | 9.51 names and port types | INFO | See item 4 and item 11. |
| 17 | Anonymous top component | INFO | Fails to write when it places a library cell. |

The full output, line by line, is `build/gf10/reports/probe.txt` (5 PASS and 8 FAIL for items 1 to 13).

## Decisions

### 1. Layer map

The class form works and gives the same table: `class LAYER(LayerMap)` with annotated `NAME: Layer = (a, b)` entries returns a gdsfactory 10 `LayerMap` value. Two names for one pair are kept (`M3` and `MTOP`, `PORT` and `WG_PIN`); a reverse lookup of the pair returns the first name (`M3`, `PORT`). A name only the project's map knows (`CUSTOM`) resolves inside a project cell. `LAYER.WG` equals `(1, 0)`, hashes like it, and a dict keyed by `LAYER.PORT` is found with the tuple.

The one difference: iterating a gdsfactory 10 map yields names (strings), not members with `.name`, `.layer` and `.datatype`. `tests/test_drift.py:46-47` must read `LAYER.items()` instead. `.items()` gives name to pair on gdsfactory 10; I did not check it on 9.51.

**Decision.** `gpdk/layer_map.py` becomes `class LAYER(gf.technology.LayerMap)` with the `layout = gf.constant(gf.kcl.layout)` line removed. The same file works on both versions:

- gdsfactory 9.51: 57 members (59 with the two aliases), same names, same `(layer, datatype)` and same integer index as the committed class; `pytest` over `tests/test_pdk.py`, `test_electrical_cells.py`, `test_tech.py`, `test_layer_stack.py`, `test_drift.py`, `test_smoke.py` and `test_schematics.py` gives 1712 passed, 3 skipped, with the new file substituted in memory; the `straight or mmi1x2` subset of `test_pdk.py` gives 103 passed.
- gdsfactory 10: it loads and `items()` equals the source table (59 names, no differences).

Core's own 49 layers are all in GPDK with identical pairs; GPDK adds 10 (`ACTIVE`, `CAP_MK`, `M1_RES`, `M2_RES`, `M3_RES`, `MIM`, `NWELL`, `POLY`, `RES_MK`, `SAB`). **Q1** is answered by this evidence for the declaration form and aliases; whether the form is the recommended one is unconfirmed.

### 2. Layer stack

`LogicalLayer` supports `-`, `&` and `|` (results are `DerivedLayer` with operation `not`, `and`, `or`), chained and nested. `LayerLevel(... sidewall_angle, width_to_z, derived_layer, info)` and `LayerStack(layers=...)` build. `Anneal`, `Etch`, `Grow`, `ImplantPhysical`, `Planarize` and `ProcessStep` import from `gdsfactory.technology.processes`.

I executed the real `gpdk/layer_stack.py` against the proposed layer map on gdsfactory 10: it runs unchanged, gives 28 levels (the test expects 28) with `core` Si, `box` SiO2 and `nitride` SiN, and `get_process()` gives 15 steps of which 5 have `.material` (the test expects 5).

`LayerStack` has no `model_dump()`. It has `to_dict()`, `to_json()` and `to_source()`. `to_dict()` is keyed by level name, with no `"layers"` wrapper.

**Decision.** `gpdk/layer_stack.py` is not edited. `tests/test_layer_stack.py:48` reads `get_layer_stack().to_dict()` and indexes the level name directly.

### 3. `Pdk`

`gf.Pdk` is a dataclass (fields: `name`, `version`, `prefix`, `layers`, `cross_sections`, `cells`, `layer_stack`, `layer_views`, `constants`, `materials_index`, `routing_strategies`, `port_cross_sections`, `layer_transitions`, `connectivity`, `dbu`). It is not a pydantic model: `model_copy` and `model_dump` do not exist.

- `cells=`, `constants=`, `layer_transitions=`, `connectivity=`, `routing_strategies=`, `materials_index=`, `port_cross_sections=` and `prefix=` are accepted with no warning.
- `containers=` and `models=` raise `TypeError: Pdk.__init__() got an unexpected keyword argument`.
- A subclass can add a field, both as a `@dataclass` subclass and as a plain subclass with its own `__init__` (the shape GPDK has today). `dataclasses.replace` keeps the added field. `dataclasses.asdict` fails (`cannot pickle 'builtins.LayerMap' object`).
- `Pdk(prefix="p").cells` is a view over the store: the declarations under `p`, read when asked. `cells["straight"]` resolves a bare name when it is unique under the prefix. With no prefix the view covers every declaration the process has loaded.
- `Pdk(constants={...}).get_constant("wavelength")` works with a plain dict.
- Files in gdsfactory 10 that mention `layer_transitions`: `_context.py`, `gpdk/_generic.py`, `routing/add_electrical_pads_top_dc.py`, `routing/add_fiber_array.py`, `routing/add_fiber_single.py`, `routing/add_pads.py`, `routing/auto_taper.py`, `routing/route_bundle.py` (first 8 listed by the probe). I did not check whether any of them reads the `Pdk` field. For `connectivity` the probe lists `_component.py`, `_context.py`, `_materializers.py`, `_routes.py`, `_show.py` among others, with the same caveat.

**Decision (default until Q2 and Q6 are answered).** `_MaterialCardPdk` stays a subclass of `gf.Pdk`, as a `@dataclass`, with `material_cards` and `containers` as extra fields. `cells=` is not passed; `prefix="gpdk"` is, and the split between cells and containers is made by a name filter in GPDK. `constants` becomes a plain dict with the five values of `GenericConstants`. `layer_transitions` and `connectivity` are passed as data. `models=` is dropped (see item 14). `tests/test_tech.py` replaces `model_copy`, `model_dump` and `ValidationError` with `dataclasses.replace`, a manual dump of the one field, and validation in `__post_init__` (pydantic validation of the cards stays, through `TypeAdapter`). **waiting for Q2, Q6**

### 4. `gdsfactory.containers`

`import gdsfactory.containers` raises `ModuleNotFoundError`. gdsfactory 10 has 359 cells under `get_cells([gf.components])`, including the cells in `gdsfactory.components.containers`.

Comparing the 366 names in the 9.51 GPDK registry (350 cells and 16 containers) with those 359:

- 341 names are present.
- 25 are not present: 7 are GPDK's own hand-written cells (`cmim`, `cmom`, `nch`, `pch`, `res_metal`, `res_poly`, `straight_pn_ribbed`); 8 are plain functions in `gf.routing` (`add_electrical_pads_shortest`, `add_electrical_pads_top`, `add_electrical_pads_top_dc`, `add_fiber_array`, `add_fiber_single`, `add_pads_bot`, `add_pads_top`, `fanout2x2`); 6 are in `gf.functions` (`extract`, `move_port_to_zero`, `rotate90`, `rotate180`, `rotate270`, `trim`; `rotate90` is a `functools.partial`, not a cell); 4 are in neither (`add_padding_to_size`, `add_padding_to_size_container`, `pack_doe`, `text_klayout`).
- gdsfactory 10 has 18 names the 9.51 registry lacks: `bend_s_mode_converter`, `bendu_double`, `coupler_bent_half`, `crossing_arm`, `free_propagation_region_input`, `free_propagation_region_output`, `grating_coupler_dual_pol_unit_cell`, `mzi1x2_2x2_heater`, `polarization_splitter_rotator_bend`, `resistance_meander_net`, `resistance_meander_row`, `straight_double`, `taper_meander_arc`, `taper_meander_section`, `taper_terminator`, `transformer_concentric_secondary`, `via_stack_heater_meander_doped`, `via_stack_heater_ring_pn`.

`pack_doe` and `text_klayout` are the review stubs listed in the name index; gdsfactory 10 has `pack_doe_grid` instead.

**Decision (default until Q7 and Q8 are answered).** The generator reads `get_cells([gf.components])` only. The 18 gdsfactory 9 names that gdsfactory 10 does not register as cells (8 routing functions, 6 functions, 4 others) are not emitted; the Step 7 count check explains the difference with this list. `tests/test_generator.py:40-57` and `tests/test_drift.py:91,182` lose their `gf.containers` half. `PDK.containers` stays the cells of GPDK's own `gpdk.cells.containers` module, as today. **waiting for Q7, Q8**

### 5. `@gf.cell` arguments

- `tags=` is accepted, readable as `cell.tags`, and `gf.factories_by_tag("probe")` finds the cell.
- `check_instances="ignore"` and `check_instances=True` are accepted with no warning. The gdsfactory docstring says the argument is accepted and ignored. `kfactory` is not importable, so the generated `from kfactory.conf import CheckInstances` cannot stay.
- `schematic_function=` raises `GdsfDivergenceWarning` ("gdsfactory10's schematic is a circuit file (`schematic=`), not a function").
- `symbol=` and `schematic=` are accepted.

**Decision.** The generator stops emitting `schematic_function=` and the `CheckInstances` import. It emits `check_instances=` nowhere (the value is ignored). The plan counted 145 generated cells that carry `schematic_function=` (not re-counted here); they lose it, and `gpdk/cells/_schematic.py` is deleted.

### 6. Generator inputs

`inspect.getsourcefile` finds a `.py` file and the decorator AST is readable for 359 of 359 core cells (`gf.cell(symbol='bend')` for `bend_euler`). `inspect.unwrap(cell) is not cell`, so the chain behaves as the generator expects. The category read from the module path (`gdsfactory.components.bends.bend_euler` gives `bends`) works.

No core cell carries tags: 0 of 359 name `tags=` in the decorator and 0 have a non-empty `.tags`. No core cell uses `schematic_function` or `check_instances` in its decorator. The generator's `_tags_for` reads `gf.kcl.factories` first and the decorator source second; the first does not exist in gdsfactory 10 and the second finds nothing, so every generated cell would lose its tags.

**Decision.** `_tags_for` drops the `gf.kcl.factories` branch. Whether to derive tags from the category is left to Step 7; the current tags are in the committed generated modules for comparison.

### 7. Bare-name lookup

With a project cell `straight` and core's `straight` both declared, `gf.get_component("straight")` and `gf.get_cell("straight")` return the project's cell. `gf.get_component("bend_euler")` (no project definition) returns core's. Qualified names work for both. `Pdk(prefix=...).cells["straight"]` is unambiguous. I did not test two project definitions of the same leaf (I expect an ambiguity error, from the documented rule).

**Decision.** The plan's Step 12 change of `gf.get_component(name)` to `all_cells[name]()` is not needed. R3 is lower than the plan assumed.

### 8. `from_yaml` and routing strategies

Source reading: `_run_routes` looks a bundle's strategy up in the `routing_strategies` argument, then in the context's generic PDK strategies (empty: `gf.get_active_pdk().routing_strategies` is `[]`), then in `gdsfactory.routing`. A project `Pdk` value is not consulted. It calls `strategy(component, ports1, ports2, **settings)` with the two port lists as positional arguments. A strategy that raises is turned into a `UserWarning` ("Routing failed for ...") and the route is skipped.

Observed:

- `routing_strategy: route_bundle` (a `gdsfactory.routing` name) with no dict: the route is built (6 instances).
- A plain `functools.partial(gf.routing.route_bundle, cross_section="strip")` in the dict: built (6 instances).
- The same partial wrapped by `gf.routing.factories.support_nets`, which is the form GPDK uses for most strategies: **2 instances** and the warning `Routing failed for 'r1': support_nets.<locals>.wrapper() takes from 1 to 2 positional arguments but 3 were given`. `support_nets` accepts `(component, nets=None, *, ports1, ports2)`; `from_yaml` passes the ports positionally.
- A local adapter `wrapper(component, ports1, ports2, **kwargs)` calling the strategy with keywords: built (6 instances).
- A name that is in no source: `Routing failed ... no attribute`, again only a warning.

`tests/test_samples.py:46` asserts `component.insts or component.get_polygons()`. A skipped route still leaves instances, so that test passes with the routes missing.

**Decision.** `gpdk/routing_strategies.py` and `gpdk/tech.py` wrap strategies with a local positional adapter instead of `support_nets`. `tests/test_samples.py` passes `routing_strategies=gpdk.PDK.routing_strategies` and fails on any warning containing `Routing failed`. The mismatch between `support_nets` and `from_yaml` is a gdsfactory issue to report (**Q10**). The adapter must also accept the schematic form `(component, nets)` if anything still calls it; I did not look for such a caller.

### 9. Wrapper cells

A `@gf.cell` that returns the core cell's component, and one that places it with `<<` and re-exports its ports with `add_ports`, both build with no warning and keep ports (`o1`, `o2`) and area (3.5 um^2 against 3.5 for the inner `straight(length=7)`). The wrapper's cell name is built from the leaf name and the wrapper's own parameters (`straight_L7_W0p5`).

When core's `straight` and a wrapper with the same leaf and the same signature (every generated GPDK wrapper) are placed in one cell and the GDS is written, the file keeps two cells, named `straight_L10_N2_CSstrip_WNone_PTNone$0` and `...$1`, even though the drawings differ. Nothing is merged.

**Decision.** The generated-wrapper design stays. R4 does not materialise.

### 10. Scratch components

A throwaway `gf.Component()` inside a cell body is accepted. Reading its polygons back (`get_polygons_points`) and adding them with `add_polygon` works (2.0 um^2 in the probe). Combining two with `gf.boolean(...)` works, but placing the result with `c << merged` raises `GdsfDivergenceWarning: placing an anonymous component "boolean"`; keeping only its polygons works.

**Decision.** Step 5's `mos.py` (rectangles drawn with `add_polygon`) needs no change. Any code that combines scratch components keeps the polygons, not the component.

### 11. Port types

- `grating_coupler_elliptical` ports: `o1` optical, `o2` unspecified. 9.51 reports a `vertical_te` port; `grating_coupler_rectangular` still does, with a `UserWarning` from gdsfactory itself.
- `add_port(..., port_type="dc")` (also `vertical_te`, `vertical_tm`, `edge_coupler`) stores the string and warns `UserWarning: Port type ... not in ["optical", "electrical", "placement"]`. That is not a `GdsfDivergenceWarning`, so the strict filter does not raise.
- `set_port_type("o1", "dc")` and `"vertical_te"` store the string with no warning; the port's `domain` stays `optical`.
- `CrossSection(port_type="vertical_te")` gives `domain='optical'`; `port_type="electrical"` gives `domain='electrical'`.
- Over the 340 shared cells built with default arguments, 297 have the same port names and port types as 9.51 and 43 differ. Counted per port on those 43 cells: `electrical` to `pad` 148, `optical` to `unspecified` 45, `vertical_te` to `unspecified` 21, `optical` to `electrical` 14, `electrical` to `unspecified` 7, `electrical` to `optical` 4, `vertical_tm` to `unspecified` 2, and 4 `optical` ports missing. The probe's own table also counts the unchanged ports of those cells (`electrical` to `electrical` 3, `optical` to `optical` 17).

**Decision (default until Q5 is answered).** `dc` maps to the `electrical` domain in `PORT_LAYER_TO_TYPE`. Hand-written code that needs `vertical_te`, `vertical_tm` or `edge_coupler` calls `set_port_type`, which does not warn. GPDK reports what gdsfactory 10's core cells report for the cells it re-exports. Step 8 compares the ports and lists the 43 cells. **waiting for Q5**

### 12. Schematic metadata

`gf.kcl.metadata_for` exists. Used as a decorator keyed by a qualified name it works and returns a function, but it raises `GdsfDivergenceWarning`: "gdsfactory.kcl.metadata_for(...) is a compatibility shim gdsfactory10 only partially understands and runs with; declare `tags` as `@gf.cell(tags=[...])`, the symbol as a native anchored symbol" (the probe prints that much; the message may continue). `gf.kcl.factories` does not exist (`hasattr` is false). Reading `gdsfactory/kcl.py` shows that only `dbu`, `to_dbu` and `to_um` are carried over from the kfactory layout; I did not run that module's fallback. I found no way to read the registered metadata back.

gdsfactory 10 has `@gf.cell(symbol=..., schematic=..., tags=...)`, `gf.definition(name)`, `gf.definitions`, `gf.factories_by_tag`, `Component.get_circuit()` and `@gf.model(...)`. Whether any of them carries Mosaic's device type, ports and model links is not known.

**Decision.** `gpdk/_schematic.py` keeps the metadata as data in a local registry (`CELL_METADATA`, filled by a local `_register(target)` decorator); `tests/test_schematics.py` reads it. **waiting for Q4**

### 13. Database unit

A written GDS has UNITS (0.001, 1e-9): 1 nm, the unit of `tests/gds_ref`. `gf.kcl.dbu` and `gf.Pdk().dbu` are 0.001.

### 14. `@gf.model` (Step 10 input)

`@gf.model(engine="sax", cells=["probepkg.cells.straight"])` is accepted, `gf.models()` lists it, and the function is returned unchanged. Only the call form was tested; whether `engine="sax"` is the right engine name for GPDK's models is not known (**Q16**).

### 17. Anonymous top component

An anonymous `gf.Component()` created outside a cell, into which a library cell (`gf.components.straight()`) is placed, fails in `write_gds` with `ValueError: reference "gdsfactory.components.waveguides.straight.straight$..." is not in the store`. It fails with the cell built before or built for the first time, and also inside `with gf.build():`. The same pattern inside a `@gf.cell` works, and so does an anonymous top that places a cell defined in the project (both checked in a scratch script, not in the probe). I did not find the cause (the library and the project appear to use different stores); this needs a report to the maintainers. Any sample that builds a top-level `gf.Component()` and places gdsfactory library cells in it will hit this.

## Other consequences for the plan

- `GdsfDivergenceWarning` is raised for only 1 of 340 core cells built with default arguments (`add_fiber_array_optical_south_electrical_north`, "placing an anonymous component"). 566 `UserWarning`s ("CrossSection created without `domain=`") come from gdsfactory's own code and are not GPDK's.
- `component_sequence` needs a positional argument and raised, as in `tests/test_pdk.py` (`skip_test`).
- Step 7 counts: GPDK has 359 core names to cover (366 in the 9.51 registry minus the 7 hand-written cells); gdsfactory 10 supplies 341 of them.

## Not verified

- Resolving `gdsfactory>=10.0.0rc3,<11` with the git source in `[tool.uv.sources]`, and whether `exclude-newer` filters a git source. I did not run `uv`.
- Whether a Rust toolchain is needed on Windows to build the wheel. The environment I used was already built.
- Whether any gdsfactory 10 code reads `Pdk.layer_transitions` or `Pdk.connectivity` (the probe lists files that mention the names).
- How two project definitions with the same leaf name behave under a bare-name lookup.
- Whether the gdsfactory demo project, which the plan says is almost GPDK, agrees with these findings. I did not read it.
- Everything in doroutes, playdough, gplugins, gflvs, gsim and gdsfactoryplus on gdsfactory 10. None of them is installed in the probe environment.
- Anything that needs the cloud. Step 19 is unchanged: no cloud jobs.

## Questions still open

Q1 (layer map form: answered by evidence, not confirmed); Q2 (`Pdk` shape, `prefix`, `containers`); Q3 (wrappers or direct declarations; item 9 says wrappers work); Q4 (`metadata_for` replacement); Q5 (port types beyond the three domains); Q6 (`layer_transitions`, `connectivity`); Q7 (review stubs `pack_doe`, `text_klayout`); Q8 (`gdsfactory.containers`; where `rotate90`, `add_fiber_array` and the others live); Q10 (`from_yaml` calls strategies positionally while `support_nets` takes `nets`); Q16 (`@gf.model` engine name for SAX). New from the probe: the anonymous top component that cannot write a library cell (item 17).
