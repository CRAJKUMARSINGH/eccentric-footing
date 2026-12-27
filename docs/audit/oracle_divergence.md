# Oracle divergence register

An entry that vanishes without a code change is a bug in the register.

| # | Area | Oracle | Production | Why it stands | Decided |
|---|---|---|---|---|---|
| 1 | Development length | 0.67 hook factor | straight-bar `Ld` | ADR 0001: the check is conservative on purpose | 15 Mar |
| 2 | Loads | working load only | `P_total` incl. pad, pcc, soil | oracle is a pressure model, not a foundation | 15 Mar |
| 3 | Section checks | none | full ULS | oracle covers bearing only | 15 Mar |

Because of 2 and 3 the differential is restricted to the pressure field. The
oracle is not a second design engine and must not be grown into one.
