# LFM3 recorded call reconstruction v1 report

## Finding and limits

Benchmark impact: replay or regrade only. No model inference, production behavior or historical grades changed.

All 253 delivered tool calls from the 32 diagnostic v1 and 16 sampling-control v1 sessions survived reconstruction with the exact pinned llama.cpp b11960 template/parser, both with observed argument order and with required parameters first (506/506 round trips). Saved assistant text contained no unparsed tool-call markup. The Python collector independently reproduced the same record set.

This does not replay the model's original raw output: those runs retained parsed calls and assistant text, not pre-parser tokens. It therefore cannot count calls dropped before delivery or establish that the previously demonstrated synthetic argument-order limitation never occurred. It gives no evidence that argument ordering explains the observed failed edits. Do not call this a parser exoneration or causal attribution.

The evidence is bench/results/lfm3_recorded_call_reconstruction_v1_20261115.json; the reproduction sidecar pins generator, probe binary and runtime source archive. Reproduce with bench/lfm3_recorded_call_reconstruction.py and the CPU-only bench/lfm3_recorded_call_probe.cpp linked against the pinned runtime common library. This applies to the delivered-call population in the two named pools, not the older smoke pool.

The next adapter comparison retains each outgoing request, wire response, rendered prompt and raw completed generation from the exclusive server slot before another inference starts. This closes the observation gap prospectively. Existing historical claims remain scoped to their original runs.
