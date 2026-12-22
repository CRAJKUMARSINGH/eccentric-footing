# Beam grouping API

The Flask app exposes a read-only endpoint at `/project/beam-groups`. It uses the configured RAJAT fixed deck. The reusable Python entry point is `beam_grouping.screen(path, request=None)` for the same Y-up STRUDS export dialect with UNIT METER KNS. It does not edit a model, launch an analysis or approve a design.

## First pass

GET returns the model SHA-256, member count, candidate groups, elevations, directed plan endpoints, depth and width, and excluded IDs. It compares explicit per-member UNI and TRAP lines with start and end distances. It does not reconstruct other load sources or detect every unsupported STAAD command. Treat the result as a shortlist only. The displayed STAAD member IDs need a verified mapping before using STRUDS beam marks.

## Second pass

POST a JSON object with the model hash from GET. Supply verified data for every proposed member. The following is a synthetic record showing the schema. Replace all example values, include at least two members and supply all governing combinations and a shared set of critical stations. Missing members are excluded. A response can contain no groups.

~~~json
{
  "model_sha256": "replace-with-current-hash",
  "tolerance_percent": 5,
  "combinations": ["ULS-01"],
  "stations": [0, 0.5, 1],
  "members": {
    "1": {
      "regular": true,
      "support": "column-column",
      "continuity": "continuous-both-ends",
      "material": "M20-Fe415",
      "detailing": "common-cover-and-end-zones",
      "role": "regular-floor",
      "load_path": "two-way-slab-no-transfer",
      "actions": {"ULS-01": [[0,40,0,0,0,-36],[0,0,0,0,0,22],[0,-40,0,0,0,-36]]}
    }
  }
}
~~~

Use local [N, Vy, Vz, T, My, Mz] in kN and kN·m, with identical local axes, signs and normalized station order. Each combination has one six-value row per station. The caller must verify the combination list against the approved model, include all end and interior critical locations and confirm the context labels. No automatic solver result import is implied. Use regular=false for special members. Matching context strings alone cannot establish compatibility.

The deterministic screen sorts member IDs, compares each member against every existing group member, then assigns it to the first compatible group. This is a conservative partition, not an optimization for the minimum number of groups. The optional tolerance ranges from 0 to 10 percent for screening. A zero value permits only numerical roundoff. The response identifies the signed extrema with their original concurrent vectors. It never averages loads or provides an approval. See the [review procedure](RCC-MEMBER-REVISION.md).

## Grouping instruction

The one-line grouping rule lives in the request, not in the code. An optional `criteria` object refines it, and the response echoes the resolved instruction so a result can be reproduced against its `model_sha256`.

~~~json
{
  "criteria": {
    "match": ["orientation", "span", "section", "shape", "context"],
    "storey": "distinct"
  }
}
~~~

- `match` lists the fields that must be equal before members share a bucket. It is an ordered, duplicate-free subset of `plan`, `orientation`, `span`, `section`, `shape`, `context`. The default is `["orientation", "span", "section", "shape", "context"]`.
- `orientation` and `span` are the default key: parallel beams that are identical in section, load shape and context, with near-identical loading, group once and are applied consistently across storeys — including parallel beams that are not stacked. `orientation` is the dominant plan axis with its sense; `span` is the rounded plan length in mm. Confirm separate bays, reversed connectivity, offsets and continuity as section 8 of the review standard requires.
- Swap in `plan` for the stricter stacked-only screen: `["plan", "section", "shape", "context"]` groups only beams on the same directed grid segment, stacked across storeys.
- `storey` is `distinct` (the default) to require one member per elevation, or `any` to drop that requirement. Every other object field is rejected, and an empty, unknown or repeated `match` value, or an unknown `storey` value, returns HTTP 422.

A wider `match` is not a stronger design. It only widens a candidate bucket, and the response still returns `approved` false. The engine records the instruction it used; a grouping result never authorises a bulk redesign.
