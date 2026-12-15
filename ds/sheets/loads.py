from ..core.model import *


def windstatic():
    level_rows = []
    for i in range(1, 16):
        n = "%02d" % i
        level_rows.append(CALC("C-%s" % n, "Level %d k2" % i, "=@I-03", "", "Terrain factor", "0.000"))
        level_rows.append(CALC("D-%s" % n, "Level %d Vz" % i, "=@I-01*@I-02*@C-%s*@I-04*@I-05" % n, "m/s", "Vb k1 k2 k3 k4", "0.00"))
        level_rows.append(CALC("E-%s" % n, "Level %d pz" % i, "=0.6*@D-%s^2" % n, "N/m²", "0.6 Vz²", "0.00"))
        level_rows.append(CALC("F-%s" % n, "Level %d force" % i, "=@E-%s*@I-06*@I-07/1000" % n, "kN", "pz × tributary × Ka", "0.00"))

    return SheetSpec(
        key="windstatic", tab="7F6000",
        title="STATIC WIND FORCES — IS 875 PART 3",
        subtitle="k1 to k4, terrain, topography, area averaging, and the force at every level. m, m/s, kN.",
        headline='="Base shear "&TEXT(SUM(@F-01,@F-02,@F-03,@F-04,@F-05,@F-06,@F-07,@F-08,@F-09,@F-10),"0.0")&" kN over "&TEXT(@I-08,"0")&" levels"',
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Basic wind speed Vb", 44, "m/s", "IS 875 Fig 1", "0"),
                IN("I-02", "k1, probability", 1.0, "", "50-year return", "0.00"),
                IN("I-03", "k2, terrain", 1.0, "", "Category 3, from Table 2", "0.00"),
                IN("I-04", "k3, topography", 1.0, "", "Table 3", "0.00"),
                IN("I-05", "k4, importance", 1.0, "", "Table 4", "0.00"),
                IN("I-06", "Width normal to the wind", 20, "m", "", "0.0"),
                IN("I-07", "Area averaging Ka", 1.0, "", "Above 20 m²", "0.00"),
                IN("I-08", "Levels", 10, "nos", "", "0"),
                IN("I-09", "Storey height", 3200, "mm", "", "0"),
            ]),
            S("2 · FORCE AT EACH LEVEL", "bearing", level_rows),
        ],
        guide={
            "What it does": "Applies the IS 875 Part 3 static method: Vz from the basic speed and the four k factors, pz from 0.6 Vz², and the force at each level.",
            "The model": "One row per level with the k2 from the terrain table entered as a single factor.",
            "Not checked": "The dynamic method, which is the separate sheet. Pressure coefficients on the actual shape. Internal pressure.",
            "Codes": "IS 875 Part 3 — 6.2, 6.3, 7, Table 2, Table 3, Table 4.",
        },
    )


def floordead():
    layers = [
        ("Floor finish tiles", 15, 20.0),
        ("Mortar bed", 30, 20.0),
        ("Levelling PCC", 50, 24.0),
        ("Soffit plaster", 12, 20.0),
    ]
    rows = []
    for i, (name, t, d) in enumerate(layers, start=1):
        n = "%02d" % i
        rows.append(IN("I-%s" % n, name + ", thickness", t, "mm", "Layer thickness", "0.0"))
        rows.append(IN("J-%s" % n, name + ", density", d, "kN/m³", "IS 875 Part 1", "0.0"))
        rows.append(CALC("C-%s" % n, name, "=@I-%s/1000*@J-%s" % (n, n), "kN/m²", "t × density"))

    return SheetSpec(
        key="floordead", tab="7F6000",
        title="FLOOR ACTUAL DEAD LOAD",
        subtitle="Layer by layer build-up: tiles, mortar, levelling PCC and soffit plaster. Slab self weight excluded. mm, kN/m².",
        headline='="Super-imposed dead "&TEXT(@C-05,"0.00")&" kN/m²"',
        sections=[
            S("1 · LAYERS", "input", rows),
            S("2 · RESULT", "bearing", [
                CALC("C-05", "Total super-imposed dead", "=@C-01+@C-02+@C-03+@C-04", "kN/m²", "Sum of the layers"),
                CALC("C-06", "With a 10 % allowance", "=@C-05*1.1", "kN/m²", "Wet trades tolerance"),
                NOTE("Slab self weight is deliberately excluded — the analysis adds it from the section. These layers are the super-imposed load only."),
            ]),
        ],
        guide={
            "What it does": "Sums a real floor build-up layer by layer from thickness and density.",
            "The model": "t × density per layer, summed. Densities from IS 875 Part 1.",
            "Not checked": "Slab self weight, which is added separately. Services. Partitions, which are a separate line load.",
            "Codes": "IS 875 Part 1 — unit weights of building materials.",
        },
    )


def sunken():
    layers = [
        ("Floor finish tiles", 15, 20.0),
        ("Mortar bed", 30, 20.0),
        ("Waterproofing", 5, 12.0),
        ("Broken brick fill", 300, 18.0),
        ("Levelling PCC", 50, 24.0),
        ("Soffit plaster", 12, 20.0),
    ]
    rows = []
    for i, (name, t, d) in enumerate(layers, start=1):
        n = "%02d" % i
        rows.append(IN("I-%s" % n, name + ", mm", t, "mm", "", "0.0"))
        rows.append(IN("J-%s" % n, name + ", kN/m³", d, "kN/m³", "IS 875 Part 1", "0.0"))
        rows.append(CALC("C-%s" % n, name, "=@I-%s/1000*@J-%s" % (n, n), "kN/m²", "t × density"))

    return SheetSpec(
        key="sunken", tab="7F6000",
        title="SUNKEN SLAB ACTUAL DEAD LOAD",
        subtitle="The same build-up with the broken brick fill that makes a toilet slab heavy. mm, kN/m².",
        headline='="Sunken dead "&TEXT(@C-07,"0.00")&" kN/m²"',
        sections=[
            S("1 · LAYERS", "input", rows),
            S("2 · RESULT", "bearing", [
                CALC("C-07", "Total", "=@C-01+@C-02+@C-03+@C-04+@C-05+@C-06", "kN/m²", "Sum of the layers"),
                CALC("C-08", "With a 10 % allowance", "=@C-07*1.1", "kN/m²", "Wet trades tolerance"),
                NOTE("The brick fill dominates. At 300 mm it alone is 5.4 kN/m² — more than the whole of a normal floor build-up. Check the slab depth against it."),
            ]),
        ],
        guide={
            "What it does": "Sums a sunken slab build-up including the brick fill.",
            "The model": "t × density per layer.",
            "Not checked": "The sunken well edges. Waterproofing membrane continuity. Slab self weight.",
            "Codes": "IS 875 Part 1.",
        },
    )


def liftload():
    return SheetSpec(
        key="liftload", tab="7F6000",
        title="LIFT DYNAMIC LOAD ON STRUCTURES",
        subtitle="F = m (a + g) at full acceleration: cabin, passengers, counterweight, motor. kN, kN/m².",
        headline='="Dynamic factor "&TEXT(@C-03,"0.00")&" · pressure "&TEXT(@C-09,"0.00")&" kN/m²"',
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Rated load, persons", 8, "nos", "", "0"),
                IN("I-02", "Mass per person", 75, "kg", "", "0"),
                IN("I-03", "Cabin mass", 900, "kg", "", "0"),
                IN("I-04", "Counterweight", 1400, "kg", "", "0"),
                IN("I-05", "Motor and sheave", 350, "kg", "", "0"),
                IN("I-06", "Acceleration", 1.0, "m/s²", "Typical 0.8 to 1.2", "0.00"),
                IN("I-07", "Machine room slab area", 12, "m²", "", "0.0"),
            ]),
            S("2 · LOAD", "bearing", [
                CALC("C-01", "Person load", "=@I-01*@I-02", "kg", "nos × mass"),
                CALC("C-02", "Total suspended mass", "=@C-01+@I-03+@I-04", "kg", "Cabin, people, counterweight"),
                CALC("C-03", "Dynamic factor", "=(@I-06+9.81)/9.81", "", "(a + g) / g"),
                CALC("C-04", "Dynamic load", "=@C-02*9.81*@C-03/1000", "kN", "m (a + g)"),
                CALC("C-05", "Motor load", "=@I-05*9.81*@C-03/1000", "kN", "Motor at the same factor"),
                CALC("C-06", "Total on the slab", "=@C-04+@C-05", "kN", "Suspended plus motor"),
                CALC("C-07", "Equivalent mass", "=@C-02+@I-05", "kg", "For the record"),
                CALC("C-08", "Static pressure for comparison", "=(@C-02+@I-05)*9.81/1000/@I-07", "kN/m²", "Without acceleration"),
                CALC("C-09", "Pressure on the slab", "=@C-06/@I-07", "kN/m²", "Total / area"),
                CHK("C-10", "Pressure against 10 kN/m²", "=@C-09", "kN/m²", "Above needs a thicker slab", 10),
                CALC("C-11", "Dynamic over static", "=@C-09/@C-08", "", "The uplift the acceleration buys"),
            ]),
        ],
        guide={
            "What it does": "Converts the lift masses and the acceleration into a dynamic pressure on the machine room slab.",
            "The model": "F = m (a + g) on the suspended mass and the motor, over the slab area.",
            "Not checked": "The buffer load. The guide rails. The slab design itself. Vibration isolation.",
            "Codes": "IS 875 Part 2, lift manufacturer data.",
        },
    )


def stairload():
    return SheetSpec(
        key="stairload", tab="7F6000",
        title="LOAD ON STAIRCASE",
        subtitle="Inclined waist slab from the real step geometry, tread and riser finishes counted separately. mm, kN/m².",
        headline='="Waist "&TEXT(@I-02,"0")&" on "&TEXT(@I-01,"0")&"/"&TEXT(@I-03,"0")&" · load "&TEXT(@C-08,"0.00")',
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Riser", 160, "mm", "", "0"),
                IN("I-02", "Tread", 280, "mm", "", "0"),
                IN("I-03", "Waist thickness", 150, "mm", "", "0"),
                IN("I-04", "Riser finish, kN/m² of riser", 0.6, "kN/m²", "", "0.00"),
                IN("I-05", "Tread finish, kN/m² of tread", 0.6, "kN/m²", "", "0.00"),
                IN("I-06", "Live load", 3, "kN/m²", "", "0.0"),
            ]),
            S("2 · BUILD-UP", "bearing", [
                CALC("C-01", "Pitch", "=DEGREES(ATAN(@I-01/@I-02))", "°", "atan(rise / tread)"),
                CALC("C-02", "Waist on the slope", "=@I-03/COS(RADIANS(@C-01))", "mm", "t / cos θ"),
                CALC("C-03", "Waist weight", "=@C-02*25/1000", "kN/m²", "On the slope"),
                CALC("C-04", "Steps", "=@I-01*25/2000", "kN/m²", "Riser × 25 / 2"),
                CALC("C-05", "Riser finish", "=@I-04*@I-01/@I-02", "kN/m²", "Per unit going"),
                CALC("C-06", "Tread finish", "=@I-05", "kN/m²", "Direct"),
                CALC("C-07", "Total dead", "=@C-03+@C-04+@C-05+@C-06", "kN/m²", "Sum"),
                CALC("C-08", "Total with live", "=@C-07+@I-06", "kN/m²", "For the slab design"),
                CHK("C-09", "Pitch against 38°", "=@C-01", "°", "Steeper is harder to build", 38),
                NOTE("The load is on the slope. The slab sheet takes it as horizontal — carry the cosine through there if the pitch is above about 25°."),
            ]),
        ],
        guide={
            "What it does": "Builds the stair load from the real step geometry rather than a flat allowance.",
            "The model": "Waist measured on the slope, step and finishes counted per unit going.",
            "Not checked": "The slab design itself. Landing loads. Handrail.",
            "Codes": "IS 875 Part 1 and Part 2.",
        },
    )


def tankcap():
    return SheetSpec(
        key="tankcap", tab="7F6000",
        title="WATER TANK CAPACITY AND HEIGHT",
        subtitle="From the people served to litres a head a day, then the height needed for the slab area you have. mm, litres.",
        headline='="Demand "&TEXT(@C-04,"0")&" L · volume "&TEXT(@C-10,"0")&" L"',
        sections=[
            S("1 · INPUTS", "input", [
                IN("I-01", "Flats", 40, "nos", "", "0"),
                IN("I-02", "Persons per flat", 4.5, "nos", "IS 1172 occupancy", "0.0"),
                IN("I-03", "Litres per head per day", 135, "l", "IS 1172", "0"),
                IN("I-04", "Days of storage", 1, "days", "", "0.0"),
                IN("I-05", "Available slab area", 20, "m²", "", "0.0"),
                IN("I-06", "Maximum practical depth", 2500, "mm", "Above this, raise the tank", "0"),
            ]),
            S("2 · DEMAND", "bearing", [
                CALC("C-01", "Persons", "=@I-01*@I-02", "nos", "Flats × persons"),
                CALC("C-02", "Daily demand", "=@C-01*@I-03", "l", "Persons × litres"),
                CALC("C-03", "Storage days", "=@I-04", "days", ""),
                CALC("C-04", "Volume required", "=@C-02*@C-03", "l", "Demand × days"),
                CALC("C-05", "Volume in m³", "=@C-04/1000", "m³", "Litres / 1000"),
            ]),
            S("3 · HEIGHT NEEDED", "shear", [
                CALC("C-06", "Area available", "=@I-05", "m²", ""),
                CALC("C-07", "Depth required", "=@C-05/@C-06*1000", "mm", "Volume / area"),
                CHK("C-08", "Depth against the practical limit", "=@C-07", "mm", "Must stay under", "=@I-06"),
                CALC("C-09", "Actual depth to use", "=MIN(@C-07,@I-06)", "mm", "Capped"),
                CALC("C-10", "Volume provided", "=@I-05*@C-09/1000", "l", "Area × depth"),
                CHK("C-11", "Volume provided over required", "=@C-10/@C-04", "", "Must reach 1", 1, "min"),
            ]),
        ],
        guide={
            "What it does": "Works back from the occupancy to daily demand, checks storage and finds the depth needed for a given slab footprint.",
            "The model": "IS 1172 occupancy per flat and litres per head per day.",
            "Not checked": "Fire-fighting reserve. Roof and podium drainage. Pump duty cycle.",
            "Codes": "IS 1172, IS 875 Part 2.",
        },
    )


SHEETS = [windstatic, floordead, sunken, liftload, stairload, tankcap]
