# Binder Specification — A4 landscape, black & white

Applies to every binder the toolchain emits: **Binder A** (Design & Detailing
Set) and **Binder B** (Construction Issue Set). The frame is enforced centrally
in `design_pdf.py` and consumed by `scripts/generate_final_binder.py` and
`scripts/generate_binder_B.py`.

## 1. Page discipline

| Rule | Value |
| --- | --- |
| Page size | A4 **landscape** only — 297 × 210 mm, whole page, no mixed orientation |
| Margins | **15 mm** on all four sides, no exceptions |
| Colour | **Black & white only** — vector line work; no fills that hide hatching, no grey backgrounds |
| Hatching | Must remain visible over any fill (a white fill over a hatched zone is a defect) |
| Footers | Per-page `Sheet n / m`; never repeat "Sheet 1" on later pages |

## 2. Drawing fit — the ≥ 70 % scale rule

A drawing must occupy at least **70 %** of the usable frame in its chosen
orientation. A drawing better shown in landscape but sitting in half the page is
almost always a wrong auto-detection — re-fit it (or move it to the opposite
orientation) instead of padding a half-empty sheet.

- Fit to the **actual content extents**, `keep_proportion=True`.
- Never scale a plan up to fill the width if that overflows the 15 mm margin box.
- Two small views may share one landscape sheet; a single view filling only half
  the sheet is a fit error, not a layout choice.

## 3. Binder contents

| Binder | Contents | Purpose |
| --- | --- | --- |
| **A — Design & Detailing Set** | calculations + all sheets (schedules, plans, sections, details) | internal QA / submission |
| **B — Construction Issue Set** | sheets only, no calculation pages | site issue |

Both binders use the same 15 mm / landscape / B&W frame; the only difference is
the page filter (calcs in vs. out).

## 4. DSL

Binder builds are driven by the `@BINDER` verb (see `docs/instruction-spec.md`
and `src/struds/grammar/instruction.lark`):

```
@BINDER BUILD A project=P-1042 rev=R1 title="Design and Detailing Set" pdfa=2b sign=false
@BINDER BUILD B project=P-1042 rev=R1 title="Construction Issue Set" sign=false
```

`pdfa=2b` requests PDF/A-2b output, `sign=true` applies the digital signature and
`sha256=true` appends the checksum manifest. (PDF/A-2b, signing and the manifest
land in later weeks of the plan — see `5-WEEK-PLAN.md`.)

## 5. Verification checklist

- [ ] Every page is A4 landscape.
- [ ] Margins measure 15 mm on all four sides.
- [ ] Output is monochrome — no colour pixels.
- [ ] No drawing occupies less than 70 % of its frame.
- [ ] Hatching is not hidden by a white fill.
- [ ] Binder B contains no calculation pages.

## Related inputs

Verb spec: `docs/instruction-spec.md` · Frame helpers: `design_pdf.py` ·
Builders: `scripts/generate_final_binder.py`, `scripts/generate_binder_B.py`.
