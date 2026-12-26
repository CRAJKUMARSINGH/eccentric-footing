# Free2-style single-file calculator — teaching reference only

A one-file eccentric-footing calculator is a good way to *learn* the problem
and a bad way to *run* it. Keep it out of the production path.

## What it teaches
- The whole bearing problem fits in one screen: kern, contact fraction, the
  three acceptance tests. Nothing is hidden.
- A reader can follow it start to finish in ten minutes, which no modular
  engine allows.

## What it does not do
- No partial-contact biaxial solve (uniaxial closed form only, per axis).
- No growth search: you size by hand.
- No ULS: no punching, one-way shear, flexure, development length.
- No provenance, no gate, no receipt.

## Where it belongs
`tests/oracles/` with the ORACLE header, or `docs/examples/` as prose. Never
`src/struds/components/` — that is the production namespace and it already has
one engine.

## The rule
An oracle may be wrong in ways the engine is not. That is why the differential
test exists: it uses the oracle to catch shared bugs, not to define behaviour.
