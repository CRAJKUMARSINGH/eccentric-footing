// Shared variable guide: documents every key accepted by the TXT design brief.
// Used by the in-app guide and mirrored in README.md.

export interface VarSpec {
  key: string
  meaning: string
  unit: string
  appliesTo: string
}

export interface VarSection {
  section: string
  entries: VarSpec[]
}

export const VAR_GUIDE: VarSection[] = [
  {
    section: 'Routing',
    entries: [
      { key: 'PROJECT', meaning: 'Design title stored with the run', unit: 'text', appliesTo: 'all' },
      { key: 'MODULE', meaning: 'Target module: isolated | combined | strap | shear-wall | lift-core | stair | sunshade | slab', unit: 'keyword', appliesTo: 'all (required)' },
      { key: 'AUTO', meaning: 'Auto-size the section after applying: on/off', unit: 'on/off', appliesTo: 'isolated, combined' },
      { key: 'KERN', meaning: 'Keep resultant within the middle third during auto-size', unit: 'on/off', appliesTo: 'isolated, combined' },
      { key: 'MATERIALS', meaning: 'Auto-select concrete grade / steel / bar diameter', unit: 'on/off', appliesTo: 'isolated' },
    ],
  },
  {
    section: 'Footing — isolated (MODULE: isolated)',
    entries: [
      { key: 'FOOTING', meaning: 'Footing size L×B×H (comma list, H in mm)', unit: 'm, m, mm', appliesTo: 'isolated, combined' },
      { key: 'COLUMN', meaning: 'Column size along L × along B (mm)', unit: 'mm, mm', appliesTo: 'isolated' },
      { key: 'OFFSET', meaning: 'Column centre offset from footing centre, along L then B (+ toward high-pressure side)', unit: 'mm', appliesTo: 'isolated' },
      { key: 'DL', meaning: 'Service dead load', unit: 'kN', appliesTo: 'isolated, combined, strap' },
      { key: 'LL', meaning: 'Service live load', unit: 'kN', appliesTo: 'isolated, combined, strap' },
      { key: 'WL', meaning: 'Wind / special axial load', unit: 'kN', appliesTo: 'isolated' },
      { key: 'ML', meaning: 'Service moment → eccentricity along L', unit: 'kN·m', appliesTo: 'isolated' },
      { key: 'MB', meaning: 'Service moment → eccentricity along B', unit: 'kN·m', appliesTo: 'isolated' },
      { key: 'SBC', meaning: 'Net allowable bearing pressure', unit: 'kPa', appliesTo: 'all footings' },
      { key: 'GAMMA_SOIL', meaning: 'Soil unit weight (informational)', unit: 'kN/m³', appliesTo: 'all footings' },
      { key: 'DEPTH', meaning: 'Founding depth below grade', unit: 'm', appliesTo: 'all footings' },
    ],
  },
  {
    section: 'Materials & factors (all modules)',
    entries: [
      { key: 'FCK', meaning: 'Concrete characteristic strength (cube)', unit: 'MPa', appliesTo: 'all' },
      { key: 'FY', meaning: 'Steel yield strength', unit: 'MPa', appliesTo: 'all' },
      { key: 'COVER', meaning: 'Clear cover to bottom reinforcement', unit: 'mm', appliesTo: 'all' },
      { key: 'BAR', meaning: 'Main bar diameter', unit: 'mm', appliesTo: 'all' },
      { key: 'GD', meaning: 'Partial safety factor, dead', unit: '—', appliesTo: 'all' },
      { key: 'GL', meaning: 'Partial safety factor, live', unit: '—', appliesTo: 'all' },
      { key: 'GW', meaning: 'Partial safety factor, wind', unit: '—', appliesTo: 'all' },
    ],
  },
  {
    section: 'Combined footing (MODULE: combined)',
    entries: [
      { key: 'C1', meaning: 'Column 1: DL,LL,X,LEN,WID — loads kN, X from left edge mm, sizes mm', unit: 'list', appliesTo: 'combined' },
      { key: 'C2', meaning: 'Column 2: DL,LL,X,LEN,WID', unit: 'list', appliesTo: 'combined' },
    ],
  },
  {
    section: 'Strap footing (MODULE: strap)',
    entries: [
      { key: 'F1', meaning: 'Exterior footing: L,B,H(mm),E1(mm offset to property line),COLL,COLB', unit: 'list', appliesTo: 'strap' },
      { key: 'F2', meaning: 'Interior footing: L,B,H(mm)', unit: 'list', appliesTo: 'strap' },
      { key: 'P1', meaning: 'Exterior column DL,LL (kN)', unit: 'list', appliesTo: 'strap' },
      { key: 'P2', meaning: 'Interior column DL,LL (kN)', unit: 'list', appliesTo: 'strap' },
      { key: 'BEAM', meaning: 'Strap beam: width,depth(mm),span(mm centre-to-centre)', unit: 'list', appliesTo: 'strap' },
    ],
  },
  {
    section: 'STAAD generators (MODULE: shear-wall | lift-core | stair | sunshade)',
    entries: [
      { key: 'WALL', meaning: 'LEN,HT,TH(mm),MESH(nx×nz),DL(kN/m),LL(kN/m),H(kN lateral)', unit: 'list', appliesTo: 'shear-wall' },
      { key: 'CORE', meaning: 'LEN,WID,TH(mm),STOREY(m),DL(kN),LL(kN),H(kN)', unit: 'list', appliesTo: 'lift-core' },
      { key: 'STAIR', meaning: 'WAIST(mm),WID(m),BL(m),TL(m),RISE(mm),TREAD(mm),STEPS,FIN(kN/m²),LL(kN/m²)', unit: 'list', appliesTo: 'stair' },
      { key: 'SHADE', meaning: 'LEN(m),PROJ(m),TH(mm),SPACING(m),COL(mm),BEAMW(mm),BEAMD(mm),STUB(m),FF(kN/m²)', unit: 'list', appliesTo: 'sunshade' },
      { key: 'SLAB', meaning: 'TH(mm),FIN(kN/m²),LL(kN/m²) — used with an attached node table (CSV/TXT)', unit: 'list', appliesTo: 'slab' },
    ],
  },
]

/** Flat list of example variable lines for the UI hint. */
export const VAR_EXAMPLE = `PROJECT: PL column F2
MODULE: isolated
FOOTING: L=4.0, B=2.5, H=600
COLUMN: L=400, B=300
OFFSET: 200, 0
DL=600 LL=300 ML=30
SBC=150
MATERIAL: FCK=20, FY=415, COVER=50, BAR=12
AUTO: SIZE=on, KERN=off`
