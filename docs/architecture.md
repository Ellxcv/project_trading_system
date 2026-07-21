# Architecture

```text
MT5 -> collector -> UTC normalization -> validation -> accepted snapshot
                                                       |
                                                       v
identity + volatility + structure + momentum + trend health
                                                       |
                                                       v
directional score -> early warning -> confirmation -> state classifier
                                                       |
                                                       v
                                      persistent hysteresis + explainable output
```

Collection, features, classification, and persistence remain separate. The final execution
object explicitly reports `analysis_only=true` and cannot send an order.

The optional ChatGPT Web handoff consumes the validated analysis output through a focused,
deterministic projection. It is downstream-only: browser availability and ChatGPT output cannot
modify collection, validation, stored market state, warning, confirmation, or execution flags.
