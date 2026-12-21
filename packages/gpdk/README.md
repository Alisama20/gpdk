# GPDK full installation

Install `gpdk` for the layout PDK, SAX/JAX models and routing integrations.
The matching `gpdk-core` distribution exclusively owns the `gpdk` import package.
`gpdk[active]` adds Circulax models; `gpdk[verilog-a]` adds compiled model packs.
For layout and compiled-model consumers without JAX, install `gpdk-core` and
`gpdk-va-models` instead. See the repository README for supported contracts.
