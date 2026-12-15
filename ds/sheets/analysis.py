from ..core.model import *


def drift():
    input_rows = [
        IN("I-01", "Storey height", 3200, "mm", "Uniform assumed", "0"),
        IN("I-02", "Drift limit factor", 0.004, "", "0.004 h — IS 1893 Table 20", "0.0000"),
    ]
    for i in range(1, 15):
        input_rows.append(IN("I-%02d" % (i + 2), "Storey %d drift" % i, round(4.0 + i * 0.4, 1), "mm", "", "0.00"))

    chk_rows = []
    for i in range(1, 15):
        n = "%02d" % i
        ni = "%02d" % (i + 2)
        chk_rows.append(CALC("C-%s" % n, "Storey %d, drift over h" % i,
                             "=@I-%s/@I-01" % ni, "", "Δ / h", "0.00000"))
        chk_rows.append(CHK("D-%s" % n, "Storey %d against the limit" % i,
                            "=@C-%s" % n, "", "Must stay under 0.004",
                            "=@I-02", "max", "0.00000"))

    return SheetSpec(
        key="drift", tab="1F3864",
        title="STORY DRIFT CHECK — IS 1893",
        subtitle="Storey drift against the 0.004 h limit, every storey and every seismic case. mm.",
        headline='="Worst drift "&TEXT(MAX(@C-01,@C-02,@C-03,@C-04,@C-05,@C-06,@C-07,@C-08),"0.00000")&" against "&TEXT(@I-02,"0.0000")',
        sections=[
            S("1 · INPUTS", "input", input_rows),
            S("2 · DRIFT CHECK", "shear", chk_rows),
        ],
        guide={
            "What it does": "Compares each storey drift with the 0.004 h limit of IS 1893 Table 20, one verdict per storey.",
            "The model": "Drift is the relative displacement between consecutive floors divided by the storey height.",
            "Not checked": "The drift from the analysis itself. Torsion. The drift of the foundations.",
            "Codes": "IS 1893:2016 — Table 20, 1893 drift limits.",
        },
    )


def stiffness():
    input_rows = [
        IN("I-%02d" % i, "Storey %d stiffness" % i, 100 + i * 20, "kN/mm", "From the model", "0.0")
        for i in range(1, 15)
    ]
    rows = []
    for i in range(1, 15):
        n = "%02d" % i
        rows.append(CALC("C-%s" % n, "Storey %d stiffness" % i, "=@I-%s" % n, "kN/mm", "", "0.000"))
    for i in range(1, 13):
        n = "%02d" % i
        rows.append(CHK("D-%s" % n, "Storey %d against the one above" % i,
                        "=@C-%s/@C-%02d" % (n, i + 1), "",
                        "Soft storey below 0.7", 0.7, "min", "0.000"))
    for i in range(1, 11):
        n = "%02d" % i
        rows.append(CHK("E-%s" % n, "Storey %d against the three above" % i,
                        "=@C-%s/((@C-%02d+@C-%02d+@C-%02d)/3)" % (n, i + 1, i + 2, i + 3),
                        "", "Below 0.8 is a soft storey", 0.8, "min", "0.000"))

    return SheetSpec(
        key="stiffness", tab="1F3864",
        title="STIFFNESS CHECK — IS 1893 SOFT STOREY",
        subtitle="Each storey against the one above and the three above. kN/mm.",
        headline='="Worst against above "&TEXT(MIN(@D-01,@D-02,@D-03,@D-04,@D-05,@D-06,@D-07,@D-08),"0.000")',
        sections=[
            S("1 · INPUTS — storey stiffness", "input", input_rows),
            S("2 · SOFT STOREY CHECKS", "shear", rows),
        ],
        guide={
            "What it does": "Applies the soft storey test of IS 1893: each storey stiffness against the storey above and against the mean of the three above.",
            "The model": "Two ratios per storey, verdicts at the 0.7 and 0.8 thresholds.",
            "Not checked": "Extreme soft storey and the 0.6 rule. The analysis itself. The stiffness of an infilled bay.",
            "Codes": "IS 1893:2016 — Table 5, soft and extreme soft storey.",
        },
    )


def torsion():
    max_rows = [IN("I-%02d" % i, "Case %d max displacement" % i, 30 + i, "mm", "", "0.0") for i in range(1, 11)]
    min_rows = [IN("J-%02d" % i, "Case %d min displacement" % i, 24 + i, "mm", "", "0.0") for i in range(1, 11)]
    chk_rows = []
    for i in range(1, 11):
        n = "%02d" % i
        chk_rows.append(CALC("C-%s" % n, "Case %d, max displacement" % i, "=@I-%s" % n, "mm", "", "0.000"))
        chk_rows.append(CALC("D-%s" % n, "Case %d, min displacement" % i, "=@J-%s" % n, "mm", "", "0.000"))
        chk_rows.append(CHK("E-%s" % n, "Case %d, torsional irregularity" % i,
                            "=@C-%s/@D-%s" % (n, n), "",
                            "Above 1.2 is irregular", 1.2, "max", "0.000"))

    return SheetSpec(
        key="torsion", tab="1F3864",
        title="TORSION IRREGULARITY CHECK — IS 1893",
        subtitle="Maximum over minimum storey displacement against the 1.2 and 1.4 thresholds. mm.",
        headline='="Worst ratio "&TEXT(MAX(@E-01,@E-02,@E-03,@E-04,@E-05),"0.000")&" · limit 1.2"',
        sections=[
            S("1 · INPUTS — maximum displacements", "input", max_rows),
            S("2 · INPUTS — minimum displacements", "input", min_rows),
            S("3 · RATIOS", "shear", chk_rows),
        ],
        guide={
            "What it does": "Computes max over min displacement for each case and compares with the 1.2 and 1.4 thresholds.",
            "The model": "One ratio per load case. Above 1.2 is a torsional irregularity, above 1.4 an extreme one.",
            "Not checked": "The accidental eccentricity to be added. The analysis. Diaphragm flexibility.",
            "Codes": "IS 1893:2016 — Table 5, torsional irregularity.",
        },
    )


def deflection():
    return SheetSpec(
        key="deflection", tab="1F3864",
        title="BUILDING DEFLECTION CHECK — IS 1893",
        subtitle="Total roof displacement against the H/500 limit. mm.",
        headline='="Sway "&TEXT(@I-02,"0.0")&" / H "&TEXT(@I-01,"0")&" = 1/"&TEXT(@C-03,"0")',
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Total height", 32000, "mm", "", "0"),
                IN("I-02", "Roof displacement, factored", 72, "mm", "From ETABS", "0.0"),
                IN("I-03", "Limit denominator", 500, "", "H / 500", "0"),
            ]),
            S("2 · CHECK", "shear", [
                CALC("C-01", "Allowable sway", "=@I-01/@I-03", "mm", "H / 500"),
                CALC("C-02", "Drift ratio", "=@I-02/@I-01", "", "Δ / H"),
                CALC("C-03", "One in", "=@I-01/@I-02", "", "1 in n"),
                CHK("C-04", "Sway against the limit", "=@C-01/@I-02", "", "Must reach 1", 1, "min"),
            ]),
        ],
        guide={
            "What it does": "Compares the total roof displacement with H/500.",
            "The model": "A single ratio of allowable to actual sway.",
            "Not checked": "Storey drift, which is the separate and usually governing check. The analysis.",
            "Codes": "IS 1893:2016 — 7.11.1, H/500.",
        },
    )


def etabsbeam():
    return SheetSpec(
        key="etabsbeam", tab="3F3151",
        title="ETABS BEAM — MANUAL DESIGN CHECK",
        subtitle="Hand-check an ETABS beam to IS 456 and IS 13920: flexure at both faces, shear, ductile detailing. mm, kN.",
        headline=('="Beam "&TEXT(@I-01,"0")&" x "&TEXT(@I-02,"0")&" · Mu "&TEXT(@C-02,"0.0")'
                  '&" · shear "&TEXT(@C-14,"0.00")'),
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Beam width", 300, "mm", "From the ETABS section", "0"),
                IN("I-02", "Beam depth", 600, "mm", "", "0"),
                IN("I-03", "Sagging moment, factored", 180, "kNm", "From ETABS", "0.0"),
                IN("I-04", "Hogging moment, factored", 240, "kNm", "From ETABS", "0.0"),
                IN("I-05", "Shear, factored", 160, "kN", "From ETABS", "0.0"),
                IN("I-06", "Concrete grade", 30, "N/mm²", "", "0"),
                IN("I-07", "Steel grade", 500, "N/mm²", "", "0"),
                IN("I-08", "Clear cover", 30, "mm", "", "0"),
                IN("I-09", "Bar diameter, main", 20, "mm", "", "0"),
                IN("I-10", "Bars, bottom", 4, "nos", "", "0"),
                IN("I-11", "Bars, top", 4, "nos", "", "0"),
                IN("I-12", "Link diameter", 8, "mm", "", "0"),
                IN("I-13", "Link spacing, ends", 100, "mm", "", "0"),
                IN("I-14", "Plastic hinge length", 600, "mm", "", "0"),
            ]),
            S("2 · FLEXURE", "flexure", [
                CALC("C-01", "Effective depth", "=@I-02-@I-08-@I-12-@I-09/2", "mm", "D less cover less link less half a bar"),
                CALC("C-02", "Limiting moment", "=0.138*@I-06*@I-01*@C-01^2/10^6", "kNm", "0.138 fck b d², Fe 500 needs 0.133"),
                CHK("C-03", "Hogging against the limit", "=@I-04/@C-02", "", "Above 1 is doubly reinforced", 1),
                CALC("C-04", "Steel, sagging", "=0.5*@I-06*@I-01*@C-01/@I-07*(1-SQRT(MAX(0,1-4.6*@I-03*10^6/(@I-06*@I-01*@C-01^2))))", "mm²", "Annex G-1"),
                CALC("C-05", "Steel, hogging", "=0.5*@I-06*@I-01*@C-01/@I-07*(1-SQRT(MAX(0,1-4.6*@I-04*10^6/(@I-06*@I-01*@C-01^2))))", "mm²", "Annex G-1"),
                CALC("C-06", "Minimum steel", "=0.85*@I-01*@C-01/@I-07", "mm²", "26.5.1.1"),
                CALC("C-07", "Maximum steel", "=0.04*@I-01*@I-02", "mm²", "4 % — 26.5.1.1"),
                CALC("C-08", "Provided, bottom", "=@I-10*PI()*@I-09^2/4", "mm²", "Count × bar area"),
                CALC("C-09", "Provided, top", "=@I-11*PI()*@I-09^2/4", "mm²", "Count × bar area"),
                CHK("C-10", "Bottom steel", "=@C-08", "mm²", "Against required or minimum", "=MAX(@C-04,@C-06)", "min"),
                CHK("C-11", "Top steel", "=@C-09", "mm²", "Against required or minimum", "=MAX(@C-05,@C-06)", "min"),
                CHK("C-12", "Maximum steel", "=@C-09", "mm²", "Must stay under 4 %", "=@C-07"),
            ]),
            S("3 · SHEAR", "shear", [
                CALC("C-13", "Design shear at the face", "=@I-05", "kN", "From ETABS"),
                CALC("C-14", "Shear stress", "=@C-13*1000/(@I-01*@C-01)", "N/mm²", "Vu / b d"),
                CALC("C-15", "Table 20 ceiling", "=0.1*@I-06", "N/mm²", "M30 ceiling"),
                CHK("C-16", "Shear stress against the ceiling", "=@C-14", "N/mm²", "Above needs a bigger section", "=@C-15"),
                CALC("C-17", "Steel percentage", "=100*@C-09/(@I-01*@C-01)", "%", ""),
                CALC("C-18", "Tau_c", "=0.5*POWER(@I-06/25,0.15)", "N/mm²", "Table 19 at 0.5 %"),
                CALC("C-19", "Concrete capacity", "=@C-18*@I-01*@C-01/1000", "kN", "tau_c b d"),
                CALC("C-20", "Link capacity", "=0.87*@I-07*2*PI()*@I-12^2/4*@C-01/@I-13/1000", "kN", "0.87 fy Asv d / sv"),
                CALC("C-21", "Total capacity", "=@C-19+@C-20", "kN", "Sum"),
                CHK("C-22", "Capacity against demand", "=@C-21/@C-13", "", "Must reach 1", 1, "min"),
            ]),
            S("4 · IS 13920 DUCTILE DETAILING", "anchorage", [
                CALC("C-23", "Width over depth", "=@I-01/@I-02", "", "Must reach 0.3"),
                CHK("C-24", "Width", "=@C-23", "", "Against 0.3 — 6.1", 0.3, "min"),
                CALC("C-25", "Minimum bottom steel", "=0.5*@C-09", "mm²", "Half the top at a support"),
                CHK("C-26", "Bottom steel at the face", "=@C-08", "mm²", "Against half the top", "=@C-25", "min"),
                CALC("C-27", "Maximum link spacing, d/4", "=@C-01/4", "mm", "6.3.3"),
                CHK("C-28", "Link spacing at the ends", "=@I-13", "mm", "Against d/4", "=@C-27", "min"),
                CALC("C-29", "Maximum spacing, 8 db", "=8*@I-09", "mm", "6.3.3"),
                CHK("C-30", "Spacing against 8 db", "=@I-13", "mm", "Against 8 db", "=@C-29", "min"),
                CALC("C-31", "Hinge zone length", "=2*@I-02", "mm", "6.3.3, 2 D"),
                CHK("C-32", "Hinge zone", "=@C-31", "mm", "Against 2 D entered", "=@I-14", "min"),
            ]),
        ],
        guide={
            "What it does": "Takes the ETABS forces and section and checks flexure at both faces, shear against the Table 20 ceiling, and the IS 13920 ductile rules for width, steel and link spacing.",
            "The model": "The beam is a rectangular section, singly reinforced unless the limiting moment is exceeded. The ductile rules are applied at the ends over 2 D.",
            "Not checked": "The real hinge rotation. The joint. Torsion. The beam as part of the frame. Special confining reinforcement in the joint.",
            "Codes": "IS 456:2000 — 26.5.1.1, 40.2.3, Annex G-1, Table 19, Table 20; IS 13920 — 6.1, 6.3.3.",
        },
    )


def etabscol():
    return SheetSpec(
        key="etabscol", tab="3F3151",
        title="ETABS COLUMN — MANUAL DESIGN CHECK",
        subtitle="Unsupported length, biaxial interaction, confining links, and the capacity the analysis assumed. mm, kN.",
        headline=('="Column "&TEXT(@I-01,"0")&" x "&TEXT(@I-02,"0")&" · interaction "&TEXT(@C-21,"0.00")'
                  '&" · links "&TEXT(@C-27,"0")'),
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Column breadth", 400, "mm", "", "0"),
                IN("I-02", "Column depth", 500, "mm", "", "0"),
                IN("I-03", "Axial load, factored", 2600, "kN", "From ETABS", "0"),
                IN("I-04", "Moment x, factored", 190, "kNm", "From ETABS", "0.0"),
                IN("I-05", "Moment y, factored", 120, "kNm", "From ETABS", "0.0"),
                IN("I-06", "Unsupported length", 3200, "mm", "", "0"),
                IN("I-07", "Concrete grade", 30, "N/mm²", "", "0"),
                IN("I-08", "Steel grade", 500, "N/mm²", "", "0"),
                IN("I-09", "Clear cover", 40, "mm", "", "0"),
                IN("I-10", "Bar diameter", 20, "mm", "", "0"),
                IN("I-11", "Bars, each face", 3, "nos", "", "0"),
                IN("I-12", "Link diameter", 8, "mm", "", "0"),
                IN("I-13", "Link spacing", 100, "mm", "", "0"),
            ]),
            S("2 · SLENDERNESS", "bearing", [
                CALC("C-01", "Least lateral dimension", "=MIN(@I-01,@I-02)", "mm", ""),
                CALC("C-02", "Slenderness", "=@I-06/@C-01", "", "le / b"),
                CHK("C-03", "Slenderness against 12", "=@C-02", "", "Above 12 is slender", 12),
                CALC("C-04", "Minimum eccentricity", "=MAX(20,@C-01/30)", "mm", "20 mm or b/30"),
                CALC("C-05", "Added moment", "=@C-04*@I-03/1000", "kNm", "P × e where slender"),
            ]),
            S("3 · INTERACTION", "flexure", [
                CALC("C-06", "Bars, total", "=2*@I-11", "nos", ""),
                CALC("C-07", "Steel area", "=@C-06*PI()*@I-10^2/4", "mm²", "Count × bar area"),
                CALC("C-08", "Steel percentage", "=100*@C-07/(@I-01*@I-02)", "%", ""),
                CHK("C-09", "Minimum percentage", "=@C-08", "%", "Must reach 0.8", 0.8, "min"),
                CHK("C-10", "Maximum percentage", "=@C-08", "%", "Must stay under 6", 6),
                CALC("C-11", "Axial capacity", "=0.4*@I-07*(@I-01*@I-02-@C-07)/1000+0.67*@I-08*@C-07/1000", "kN", "0.4 fck Ac + 0.67 fy Asc"),
                CALC("C-12", "Axial ratio", "=@I-03/@C-11", "", "P / Pu"),
                CALC("C-13", "Design moment x", "=@I-04+@C-05", "kNm", "Plus the added moment"),
                CALC("C-14", "Design moment y", "=@I-05+@C-05", "kNm", "The same the other way"),
                CALC("C-15", "Lever arm x", "=@I-02-2*@I-09-@I-10", "mm", ""),
                CALC("C-16", "Lever arm y", "=@I-01-2*@I-09-@I-10", "mm", ""),
                CALC("C-17", "Moment capacity x", "=0.87*@I-08*@C-07/2*@C-15/10^6+@C-11*@C-15/2000", "kNm", "Steel plus axial"),
                CALC("C-18", "Moment capacity y", "=0.87*@I-08*@C-07/2*@C-16/10^6+@C-11*@C-16/2000", "kNm", "Steel plus axial"),
                CALC("C-19", "Moment ratio x", "=@C-13/@C-17", "", "Mx / Mux"),
                CALC("C-20", "Moment ratio y", "=@C-14/@C-18", "", "My / Muy"),
                CALC("C-21", "Biaxial sum", "=@C-19+@C-20+@C-12", "", "Below 1 is inside the surface"),
                CHK("C-22", "Interaction", "=@C-21", "", "Must stay under 1", 1),
                CALC("C-23", "Capacity the analysis assumed", "=@C-11", "kN", "Compare with ETABS"),
                CHK("C-24", "Against the ETABS demand", "=@C-23/@I-03", "", "Must reach 1", 1, "min"),
            ]),
            S("4 · CONFINING LINKS", "anchorage", [
                CALC("C-25", "Link diameter required", "=MAX(6,@I-10/4)", "mm", "6 mm or φ/4"),
                CHK("C-26", "Link diameter", "=@I-12", "mm", "Against the requirement", "=@C-25", "min"),
                CALC("C-27", "Spacing, least of the three", "=MIN(@C-01,16*@I-10,300)", "mm", "26.5.3.2"),
                CHK("C-28", "Link spacing", "=@C-27", "mm", "Against the provided", "=@I-13", "min"),
                CALC("C-29", "Confining spacing, D/4", "=@C-01/4", "mm", "IS 13920 8.1"),
                CHK("C-30", "Confining spacing", "=@C-29", "mm", "Against the provided", "=@I-13", "min"),
                CALC("C-31", "Bars in a face", "=@I-11", "nos", ""),
                CALC("C-32", "Clear spacing", "=(@I-01-2*@I-09-2*@I-12-@I-10)/(@I-11-1)", "mm", ""),
                CHK("C-33", "Clear spacing", "=@C-32", "mm", "Must reach the greater of 25 and φ", "=MAX(25,@I-10)", "min"),
            ]),
        ],
        guide={
            "What it does": "Hand-checks an ETABS column: slenderness and the added moment, the axial and biaxial capacities, and the confining link rules.",
            "The model": "The interaction surface is approximated by summing the axial ratio and both moment ratios. It is conservative and does not attempt a true biaxial contour.",
            "Not checked": "The true surface. The joint. The capacity design shear from the beam moments. Special confining reinforcement over the hinge zone.",
            "Codes": "IS 456:2000 — 25.4, 26.5.3.2, 39.6; IS 13920 — 8.1.",
        },
    )


SHEETS = [drift, stiffness, torsion, deflection, etabsbeam, etabscol]
