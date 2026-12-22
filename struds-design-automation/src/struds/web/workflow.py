"""Shared local engineering register. Both HTTP adapters use these same decisions."""
import base64
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from . import workflow_checks as checks

MODES = {
    "fresh": "Fresh design",
    "revision": "Revision",
    "review_revision": "Review + revision",
}
GUIDE = {
    "A": ("Commission", "Record client brief, project, revision, responsible engineer, disciplines, deliverables and exclusions. Fresh design starts from original inputs."),
    "B": ("Freeze sources", "Archive dated drawings, survey, soil report, loads and file register. For revisions preserve the exact previous issue, model, calculations and signed change request."),
    "C": ("Review the submission", "Before editing, independently reproduce the baseline checks. Log each finding with ID, location, severity, evidence, owner and required correction. Record a clean review explicitly."),
    "D": ("Define changes", "Compare baseline and requested scope. Map each change or finding to affected members, load paths, reactions, foundations, sheets and tests. Record reasons for retaining unaffected work."),
    "E": ("Approve design basis", "Record applicable standards and editions, occupancy, materials, durability, units, levels, boundary survey, soil pressure convention, founding datum and hazard inputs. Resolve discrepancies with the engineer."),
    "F": ("Decode geometry and loads", "Reconcile grid, levels, axes, offsets, openings and support marks against drawings. Trace dead, imposed, equipment, earth, water, wind and seismic actions to sources. List service and ultimate combinations."),
    "G": ("Draft model", "Open an attested run per STRUDS-RUNBOOK.md. Attach decoded inputs, preflight and model comparison. Check connectivity, restraints, releases, stiffness, diaphragms, section orientation, units and load transfer."),
    "H": ("Run and verify", "Attach live STRUDWIN analysis and RCC design receipts with run ID, model revision and fresh output inventory. Reconcile equilibrium, drift, stability, reactions and governing combinations. Resolve warnings. Dry runs cannot qualify."),
    "I": ("Allocate components", "List every mark by storey, drawing and supporting member. Compare STRUDWIN coverage to actual results. Assign gaps to STAAD and an engineer. Record exclusions and interfaces. Include all special structures."),
    "J": ("Slabs and roofs", "Check spans, support conditions, openings, action direction, strips, flexure, shear, punching where applicable, deflection, cracking and reinforcement continuity."),
    "K": ("Beams and transfers", "Screen compatible storeys, then verify each member independently. Trace the governing concurrent actions and reanalyse changed sections. Check flexure, shear, torsion, deflection, anchorage, support congestion and transfer paths."),
    "L": ("Columns and joints", "Apply the 4% project steel ceiling or any stricter limit. Check actual bar areas and concurrent actions independently. Verify effective lengths, slenderness, second-order effects, axial and biaxial interaction, joint forces, confinement, laps and continuity to foundations."),
    "M": ("Shear walls and cores", "Confirm wall marks with a reviewer before extracting actions. Check axes, mesh, axial force, interaction, shear, coupling beams, openings, boundary zones and base transfer."),
    "N": ("Lift shaft and pit", "Use supplier reactions and clearances. Check machine supports, guide forces, walls, pit slab, earth and water actions, uplift and waterproofing details."),
    "O": ("Stairs and landings", "Confirm flight geometry, waist and finishes, support model, landing reactions, bending, shear, deflection, anchorage and frame interaction."),
    "P": ("Lintels", "Schedule each opening, supported masonry and concentrated loads. Check bearing, bending, shear, deflection and end development."),
    "Q": ("Sunshades and balconies", "Verify cantilever projection, parapets, finishes, drainage, load reversal, shear, deflection, top steel and anchorage into the supporting member."),
    "R": ("Plinth and tie beams", "Check wall loads, span and soil support assumptions, differential movement, tie forces, flexure, shear and joint detailing."),
    "S": ("Special structures", "List tanks, retaining walls, ramps, equipment supports and remaining items. Check governing operating and construction cases, uplift, stability, crack control and interfaces as applicable."),
    "T": ("Foundations and straps", "Map support reactions to plot limits. Compare isolated, strap, combined, raft or pile options. Check net/gross basis, self-weight, eccentric contact, settlement, sliding, uplift, bending, one-way shear, reduced edge/corner punching, bearing and development. Design straps and connections explicitly."),
    "U": ("Reconcile the whole model", "Return changed sections, masses and reactions to the global model. Repeat affected analysis and design until consistent. Attach final STRUDWIN and STAAD evidence, receipts, run status and aggregate index. Resolve all omissions."),
    "V": ("Coordinate details", "Audit native drawings for every component. Supplement omitted or inaccurate views. For every eccentric footing attach one A4 sheet per mark with 15 mm clear margins, plan, both sections, elevation and reinforcement. Reconcile bar counts, clear cover, spacing, layer order, development, straps and levels with the checked design."),
    "W": ("Close findings", "Attach check register with zero unresolved items. For revisions include before/after comparisons, affected checks and superseded sheets. For review + revision link every finding to correction and retest."),
    "X": ("Independent check", "A different engineer verifies governing cases, model, calculations, constructability and closure. Attach signed check record. Binder preparation may now begin."),
    "Y": ("Verify binder package", "Compare generated Binder A calculations and Binder B drawings and schedules to checked drafts. Attach the package manifest with filenames, hashes and review record. Resolve mismatches before signing."),
    "Z": ("Record signed issue", "Attach engineer-signed issue authorization and transmittal for this exact package. Archive sources, evidence, issue register, superseded copies and project-objective update. Start a new revision for subsequent changes."),
}
COMPONENTS = checks.FAMILIES
LIMIT = 12 * 1024 * 1024


def required(mode):
    return [k for k in GUIDE if not (k == "C" and mode != "review_revision")
            and not (k == "D" and mode == "fresh")]


def database():
    path = Path(os.getenv("STRUDS_WORKFLOW_DB", str(Path.home() / ".struds" / "workflow.sqlite3")))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS jobs (project TEXT, rev TEXT, record TEXT, PRIMARY KEY(project, rev))")
    db.execute("CREATE TABLE IF NOT EXISTS files (digest TEXT PRIMARY KEY, data BLOB)")
    db.execute("CREATE TABLE IF NOT EXISTS run_links (run TEXT PRIMARY KEY, project TEXT, rev TEXT)")
    return db


def field(data, key, minimum=1, limit=120):
    value = data.get(key)
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= limit:
        raise ValueError(f"Provide {key} ({minimum}-{limit} characters).")
    return value.strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def key_for(data):
    return field(data, "project").casefold(), field(data, "rev").casefold()


def read_job(db, key):
    row = db.execute("SELECT record FROM jobs WHERE project=? AND rev=?", key).fetchone()
    return json.loads(row[0]) if row else None


def state(job):
    job.setdefault("binders", {})
    steps = required(job["mode"])
    job["next"] = next((s for s in steps if s not in job["done"]), None)
    job["binder_ready"] = job["next"] == "Y"
    return job


def register(data, basis=""):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    action = field(data, "action")
    with closing(database()) as db, db:
        if action == "list":
            return {"jobs": [{k: j[k] for k in ("project", "rev", "mode", "next")}
                             for (raw,) in db.execute("SELECT record FROM jobs ORDER BY project, rev")
                             for j in [json.loads(raw)]]}
        key = key_for(data)
        db.execute("BEGIN IMMEDIATE")
        job = read_job(db, key)
        if action == "create":
            if job:
                raise ValueError("Revision already exists. Open it or use a new revision.")
            mode = field(data, "mode")
            if mode not in MODES:
                raise ValueError("Select a task type.")
            previous = "" if mode == "fresh" else field(data, "baseline")
            if previous.casefold() == key[1]:
                raise ValueError("Baseline must differ from the new revision.")
            job = dict(project=field(data, "project"), rev=field(data, "rev"), mode=mode,
                       baseline=previous, designer=field(data, "designer"), done={}, history=[])
        elif not job:
            raise ValueError("Open a registered project and revision at /workflow.")
        elif action == "open":
            return state(job)
        elif action == "binder":
            item = job["binders"].get(field(data, "code"))
            if not item:
                raise ValueError("Unknown binder.")
            return {"file": item["file"], "content": base64.b64encode(verified(db, item)).decode()}
        elif action == "download":
            index = data.get("index")
            if type(index) is not int or not 0 <= index < len(job["history"]):
                raise ValueError("Unknown attachment.")
            entry = job["history"][index]
            row = db.execute("SELECT data FROM files WHERE digest=?", (entry.get("digest"),)).fetchone()
            if not row or digest(row[0]) != entry["digest"]:
                raise ValueError("Evidence missing or changed.")
            return {"file": entry["file"], "content": base64.b64encode(row[0]).decode()}
        else:
            update(db, job, data, basis)
        state(job)
        db.execute("INSERT OR REPLACE INTO jobs VALUES (?, ?, ?)", (*key, json.dumps(job)))
        return job


def verified(db, item):
    row = db.execute("SELECT data FROM files WHERE digest=?", (item.get("digest"),)).fetchone()
    if not row or digest(row[0]) != item["digest"]:
        raise ValueError("Evidence missing or changed.")
    return row[0]


def update(db, job, data, basis):
    step = field(data, "step")
    action = data["action"]
    if (type(data.get("version")) is not int or data["version"] != len(job["history"])
            or not job["next"]):
        raise ValueError("Reload the record. Signed revisions are locked.")
    entry = dict(step=step, actor=field(data, "actor"), note=field(data, "note", 10, 2000),
                 action=action, at=datetime.now(UTC).isoformat(timespec="seconds"))
    if action == "block" and step == job["next"]:
        job["blocked"] = entry["note"]
    elif action == "reopen" and step in job["done"]:
        job.pop("blocked", None)
        job["binders"] = {}
        job["done"] = {s: i for s, i in job["done"].items() if s < step}
    elif action in ("pass", "exclude") and step == job["next"]:
        if step == "C":
            entry["findings"] = checks.review_ids(data.get("findings"))
        if step == "G":
            run_id = field(data, "run_id")
            entry.update(run_id=run_id, run_files=checks.snapshot(run_id, 0))
            owner = db.execute("SELECT project, rev FROM run_links WHERE run=?", (run_id,)).fetchone()
            if owner and owner != key_for(job):
                raise ValueError("This desktop run belongs to a different project or revision.")
            db.execute("INSERT OR IGNORE INTO run_links VALUES (?, ?, ?)", (run_id, *key_for(job)))
        if step in ("H", "U"):
            entry["run_files"] = checks.check_run(job, final=step == "U")
        if step == "I":
            entry["scope"] = checks.scope_map(data.get("scope"))
        if step in COMPONENTS:
            scope = checks.current(job, "I").get("scope", {}).get(step)
            if not scope:
                raise ValueError("Reopen I and declare all component schedules.")
            if (scope.casefold() == "n/a") != (action == "exclude"):
                raise ValueError("Decision conflicts with scope. Reopen I if the scope changed.")
            if action == "pass":
                marks = {m.strip().casefold() for m in field(data, "marks", limit=1000).split(",")}
                if marks != {m.strip().casefold() for m in scope.split(",")}:
                    raise ValueError("Cover every mark or schedule declared at I.")
        if step == "W":
            if data.get("open_items") != 0 or type(data.get("open_items")) is not int:
                raise ValueError("Record zero outstanding checks before closure.")
            entry["open_items"] = 0
            if job["mode"] == "review_revision":
                ids = checks.current(job, "C").get("findings")
                closed = data.get("retests")
                if ids is None:
                    raise ValueError("Reopen C to record the independent findings.")
                if not isinstance(closed, dict) or set(closed) != set(ids):
                    raise ValueError("Link every finding to a correction and retest.")
                entry["retests"] = {i: field(closed, i, 3, 500) for i in ids}
        if step in ("X", "Y", "Z"):
            checks.check_run(job, final=True)
            if checks.current(job, "W").get("open_items") != 0:
                raise ValueError("Reopen W to reconcile outstanding checks.")
            if (basis and job["project"].casefold() == "rajat villa"
                    and checks.current(job, "E").get("basis") not in ("", basis)):
                raise ValueError("Project basis changed. Reopen E.")
        if step == "Y" and set(job["binders"]) != {"A", "B"}:
            raise ValueError("Generate both binders for the checked revision first.")
        if step in ("Y", "Z"):
            for item in job["binders"].values():
                verified(db, item)
            for index in job["done"].values():
                verified(db, job["history"][index])
            entry["package"] = job["binders"]
        if step in COMPONENTS and action == "pass":
            entry["marks"] = field(data, "marks", limit=1000)
            entry["solver"] = field(data, "solver")
            if entry["solver"] not in ("STRUDWIN", "STAAD", "STRUDWIN + STAAD"):
                raise ValueError("Identify the design program.")
            entry["case"] = field(data, "case", limit=500)
            entry["sheet"] = field(data, "sheet", limit=500)
        if action == "exclude" and step not in COMPONENTS:
            raise ValueError("Only component groups can be excluded.")
        if step in ("C", "X") and entry["actor"].casefold() == job["designer"].casefold():
            raise ValueError("An independent reviewer is required.")
        if step == "X" and all(job["history"][job["done"][s]]["action"] == "exclude"
                               for s in COMPONENTS):
            raise ValueError("Reopen the applicable component. All groups cannot be excluded.")
        if data.get("confirmed") is not True:
            raise ValueError("Confirm the evidence and decision.")
        raw = base64.b64decode(field(data, "content", 1, LIMIT * 2), validate=True)
        if not raw.strip() or len(raw) > LIMIT:
            raise ValueError("Attach nonempty evidence up to 12 MiB.")
        entry.update(file=field(data, "file", limit=255), digest=digest(raw))
        if step == "V":
            entry["drawing_review"] = field(data, "drawing_review", 10, 1500)
            declared = field(data, "eccentric_marks", limit=1000)
            marks = [] if declared.upper() == "NONE" else [m.strip() for m in declared.split(",")]
            if not all(marks) or len({m.casefold() for m in marks}) != len(marks):
                raise ValueError("Enter each eccentric mark once, in PDF page order.")
            if marks:
                from .footing_views import check_submission
                if checks.current(job, "T")["action"] == "exclude":
                    raise ValueError("Foundations are excluded. Reopen the component scope at I.")
                check_submission(raw, job["project"], job["rev"], marks)
            entry["eccentric_marks"] = marks
        if step == "E":
            entry["basis"] = basis if job["project"].casefold() == "rajat villa" else ""
        if step == "G":
            text = data.get("instructions", "")
            if not isinstance(text, str):
                raise ValueError("Expected instruction text.")
            entry["instructions"] = digest(text.strip().encode()) if text.strip() else ""
        db.execute("INSERT OR IGNORE INTO files VALUES (?, ?)", (entry["digest"], raw))
        job.pop("blocked", None)
        job["done"][step] = len(job["history"])
    else:
        raise ValueError("Complete the current step first.")
    job["history"].append(entry)


def require_binder(project, rev, *, instructions=None, basis=None):
    with closing(database()) as db:
        job = read_job(db, key_for(dict(project=project, rev=rev)))
        if not job or not state(job)["binder_ready"]:
            raise ValueError("Complete independent check X at /workflow before preparing binders.")
        checks.check_run(job, final=True)
        for step, index in job["done"].items():
            entry = job["history"][index]
            row = db.execute("SELECT data FROM files WHERE digest=?", (entry["digest"],)).fetchone()
            if not row or digest(row[0]) != entry["digest"]:
                raise ValueError(f"Reopen {step}. Evidence missing or changed.")
            if step == "E" and basis is not None and (not basis or entry["basis"] != basis):
                raise ValueError("Reopen E in Flask to record the current project basis.")
            if step == "G" and instructions is not None and (
                not instructions.strip() or entry["instructions"] != digest(instructions.strip().encode())
            ):
                raise ValueError("Reopen G with the exact console instruction text.")
        return len(job["history"])


def record_binders(project, rev, version, paths, engine):
    key = key_for(dict(project=project, rev=rev))
    with closing(database()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        job = read_job(db, key)
        if not job or job["next"] != "Y" or len(job["history"]) != version:
            raise ValueError("Workflow changed during generation. Check the revision again.")
        checks.check_run(job, final=True)
        if job.get("engine") != engine:
            job["binders"] = {}
        job["engine"] = engine
        for code, path in paths.items():
            raw = path.read_bytes()
            if not raw.startswith(b"%PDF-"):
                raise ValueError("Invalid binder output.")
            db.execute("INSERT OR IGNORE INTO files VALUES (?, ?)", (digest(raw), raw))
            job["binders"][code] = dict(file=path.name, digest=digest(raw))
        db.execute("UPDATE jobs SET record=? WHERE project=? AND rev=?", (json.dumps(job), *key))

