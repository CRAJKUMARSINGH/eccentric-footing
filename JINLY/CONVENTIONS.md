# CONVENTIONS
- Names: JINLY<n>.<ext>, rev 0 = as-found frozen (read-only), rev N = derived.
- Extensions: .STD staad input | .BLD job params | .SEC sections | .LOD loads | .DEF definitions | .JNL change rationale | .REV.json verdict | .IR.json intermediate representation.
- Units: meter / kN in artifacts; imperial only where source demands.
- Determinism: no wall-clock in artifacts except generated_at; seeded RNG crc32(job_id+rev).
- Every file: UTF-8, LF ok, CRLF tolerated on read.
- Confidence < 0.85 on geometry/loads blocks binding (blocks OK verdict).
