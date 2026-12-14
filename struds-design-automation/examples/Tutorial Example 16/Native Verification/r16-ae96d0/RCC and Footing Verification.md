# Tutorial 16 RCC and footing verification

- A second isolated copy opened in native RCC Design after the runner acknowledged the exact legacy Excel ODBC error 126 on 2026-12-14.
- The live menus identified Design All as command 40207 and Design Parameters as 40191. The repo runner now uses those IDs.
- Design All regenerated slab design files in the first sandbox. The existing 1.50 DL + 1.50 LL selection was retained for the sandbox. Native beam design asked for revised stirrup detailing at B12 and again at a subsequent beam. No final member detailing was selected.
- In the second sandbox, Footing New showed a native tension bond-check error for FG1. The dialog displayed **752.188 mm required** and **560 mm actual** development length. The check was left active.
- The second sandbox footing design file matches the pre-run copy by SHA-256. No fresh native plan, longitudinal section or cross-section was verified. The native menu has footing plan/elevation and DXF drafting commands. Successful strap export capability remains undetermined.
