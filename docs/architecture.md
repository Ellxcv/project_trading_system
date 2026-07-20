# Architecture

```text
CLI -> MT5 connection -> snapshot collector -> schema -> validation -> storage
                                                       |              |
                                                       | invalid      | valid
                                                       v              v
                                                   rejected/      latest + history
```

Phase 1 deliberately has no feature, signal, risk-decision, or execution module.
Those layers will consume accepted snapshots through stable schemas later.

