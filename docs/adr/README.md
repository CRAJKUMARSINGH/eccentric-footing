# Decision records

One file per decision that keeps being re-litigated. An ADR is not a plan; it is
the cheapest way to stop the next agent rediscovering a trade-off.

| # | Decision | Status |
|---|---|---|
| 0001 | `dev_ok` convention for known-red tests | accepted |
| 0002 | Partial-contact soil pressure under eccentric loading | accepted |
| 0003 | Iterative pad growth order, steps and caps | accepted |
| 0004 | Engineering hold philosophy | accepted |
| 0005 | `Qty` at the boundary only | accepted |
| 0006 | Public design API surface (frozen types) | accepted |
| 0007 | Oracles over parallel calculators | accepted |
| 0008 | PEB engineering hold system | accepted |
| 0009 | Offline distribution is Flask-served, not serverless | accepted |
| 0010 | Retain legacy pages and freeze further React cutover | accepted |

Superseding: copy the file to the next number, set `Status: supersedes NNNN`,
and leave the original in place. Do not edit an accepted ADR.

New ADRs copy `TEMPLATE.md`, take the next free number, and link the code and
tests they govern.
