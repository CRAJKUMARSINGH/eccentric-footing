# Trace format

One JSON object per line, UTF-8, LF. Field order is fixed for readable diffs.

| Field | Type | Meaning |
|---|---|---|
| `seq` | int | Monotone from 0. Ordering authority. |
| `t_ms` | int | Milliseconds since trace start. Latency only. |
| `event` | `transition` \| `recover` | `recover` re-enters the current state. |
| `state` | string | Target state (`State` value). For `recover`, the state recovered at. |
| `title` | string | Dialog title, redacted. Empty only where the state has no dialog. |
| `controls` | string[] | Control ids touched, in order. |
| `action` | string | What the shim should do. For `recover`, must equal `RECOVERY[state][1]`. |
| `note` | string | Free text, optional. |

`title` is required for every state from `open` to `export` inclusive.
`seq` must be contiguous from 0. `t_ms` may go backwards — the recorder uses a
monotone clock, but a replayed trace must not depend on it.

## Redaction
Applied at record time, never at commit time: absolute paths become
`<abs>/<basename>`, the machine name becomes `<host>`, and any string matching
`CUSTOMER_RE` is replaced with `<customer>`.
