#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
StructCalc local server  —  Flask, localhost:5000, offline only.

Architecture (see ARCHITECTURE.md):
  Layer 1: React 19.1 footing pressure calculator   → GET /app/ → dist/
  Layer 2: StructCalc SPA (plain HTML/JS)            → GET /
  Layer 3: STRUDS console (FastAPI)                  → localhost:8000 (separate)

Endpoints:
  GET  /                      Landing page
  GET  /app/                  React footing calculator (built dist/)
  GET  /app/<path>            React static assets
  POST /parse                 Validate instruction.txt via Lark grammar
  GET  /design/               Component designer page
  GET  /components            Registered component names + descriptions
  POST /component/<name>      Run one component design
  POST /generate/binder_a     Build RAJAT VILLA Binder A (dated filename)
  POST /generate/binder_b     Build RAJAT VILLA Binder B
  POST /generate/both         Build both binders
  GET  /download/<filename>   Download a dated PDF
  GET  /status                List existing PDFs with sizes
  GET  /deploy-pack           Offline deploy pack page (copy make_pack.py)
  GET  /api/deploy-pack       Deploy-pack files (make_pack.py first) as JSON

Page geometry enforced in generate_final_binder.py:
  A4 landscape 297×210 mm | 15 mm margins | B&W vector
  Drawing fit: actual content extents, keep_proportion=True
"""
import csv
import html
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from rajat_project import hold_reason, project_review
from tools.project_paths import project_output_dir, project_root

try:
    from flask import (Flask, Response, jsonify, redirect, request, send_file,
                       send_from_directory)
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "flask", "-q"])
    from flask import (Flask, Response, jsonify, redirect, request, send_file,
                       send_from_directory)

BASE    = Path(__file__).parent
OUT_DIR = project_output_dir() / "FOOTING DESIGN"
DIST    = BASE / "dist"           # React build output
SRC_DIR = BASE / "src"            # React src/ for reference
TUTORIALS_DIR = BASE / "docs" / "tutorials"   # how-to guides, served as plain text
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Base directory for the Phase G new-building pipeline (monkeypatch target for tests).
NEW_BUILDING_OUT_DIR = project_output_dir() / "new_building"

# ── Module-level names patchable by tests ─────────────────────────────────────
OUT         = OUT_DIR          # monkeypatch target for tests
FOOTING_HOLD = ""              # set to a non-empty string to hold generation
COLLECTIONS = BASE / "output" / "STRUDS Collections"

# Published collection filenames; GET /collections/<name> only serves these.
COLLECTION_FILENAMES = frozenset({
    "STRUDS DXF Print Binder.pdf",
    "STRUDS HTML Collection.pdf",
    "STRUDS DXF Drawing Collection.zip",
})

# Add src/ so the struds grammar is importable
_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from struds.web import workflow

app = Flask(__name__, static_folder=None)


# ── Layer 2: Landing page ──────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(str(BASE), "structcalc_landing.html")


@app.get("/api/peb/examples")
@app.get("/api/peb/examples/<name>.<fmt>")
def peb_examples(name=None, fmt=None):
    """Preview bundled portal frames or export one input without launching STAAD."""
    from peb.generator import build_std, geometry
    from peb.schema import to_dict
    from peb.staad_inputs import collect_inputs, load_example

    examples = []
    for path in collect_inputs():
        try:
            model = load_example(path)
            if name is None:
                title = json.loads(Path(path).read_text(encoding="utf-8-sig")).get("title")
                examples.append(dict(name=model.name, title=title or model.name,
                                     span=model.span, eave=model.eave_height,
                                     rise=geometry(model)["rise"], bays=model.n_bays,
                                     spacing=model.bay_spacing, code=model.design_code))
            elif model.name == name and fmt in ("std", "json"):
                text = build_std(model) if fmt == "std" else json.dumps(to_dict(model), indent=2)
                return send_file(io.BytesIO(text.encode("utf-8")), as_attachment=True,
                                 download_name=f"{name}.{fmt}", mimetype="application/octet-stream")
        except (OSError, ValueError):
            app.logger.warning("Unavailable PEB example %s", Path(path).name)
    if name is not None:
        return jsonify(error="Unknown PEB example or format"), 404
    return jsonify(examples)


@app.get("/peb/drawings")
@app.get("/peb-drawings")
@app.get("/peb_drawings.html")
def peb_drawings_page():
    """PEB detailed drawing sheets page."""
    return send_from_directory(str(BASE), "peb_drawings.html")


@app.get("/api/peb/drawings/<name>")
@app.get("/api/peb/drawings/<name>.<fmt>")
def peb_drawings_api(name, fmt=None):
    """Return PEB drawing sheets as JSON, or export PDF / DXF zip."""
    import zipfile

    from peb.drawings import all_sheets, pdf_bytes, sheet_records, svg_to_dxf_bytes
    from peb.staad_inputs import collect_inputs, load_example

    if fmt is None and "." in name:
        name, _, fmt = name.rpartition(".")
    model = None
    for path in collect_inputs():
        try:
            m = load_example(path)
            if m.name == name:
                model = m
                break
        except (OSError, ValueError):
            pass
    if model is None:
        return jsonify(error=f"Unknown PEB example: {name!r}"), 404

    try:
        selection = request.args.get("selection") or "all"
        if fmt is None:
            sheets = all_sheets(model, selection)
            return jsonify(project=model.name, n_sheets=len(sheets),
                           selection=selection,
                           warning="SCREENING DRAWINGS - VERIFY IN STAAD BEFORE CONSTRUCTION.",
                           sheets=[{"title": s["title"], "svg": s["svg"], "slug": s["slug"]}
                                   for s in sheets])
        records, _report = sheet_records(model, selection)
        if fmt == "pdf":
            return send_file(io.BytesIO(pdf_bytes(records, model.name)),
                             mimetype="application/pdf", as_attachment=True,
                             download_name=f"{model.name}_DRAWINGS.pdf")
        if fmt == "dxf":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for rec in records:
                    z.writestr(f"{model.name}_{rec['slug']}.dxf",
                               svg_to_dxf_bytes(rec["svg"], rec["title"]))
            buf.seek(0)
            return send_file(buf, mimetype="application/zip", as_attachment=True,
                             download_name=f"{model.name}_DRAWINGS_DXF.zip")
        return jsonify(error="Unknown PEB drawing format"), 404
    except ImportError as exc:
        return jsonify(error=f"Drawing export dependency unavailable: {exc}"), 503
    except Exception as exc:
        app.logger.exception("PEB drawings error for %s", name)
        return jsonify(error=str(exc)), 500


@app.get("/api/peb/drawings/catalog")
def peb_drawing_catalog():
    """Catalogue of selectable drawings: tiers, groups and applicability gates."""
    from peb.drawing_catalog import catalog_json
    return jsonify(catalog_json())


@app.post("/api/peb/drawings")
def peb_drawings():
    """Render the requested drawing selection and write the export set."""
    from peb.drawing_catalog import resolve_selection
    from peb.drawings import _safe_name, write_exports
    from peb.schema import validate

    body = request.get_json(force=True) or {}
    try:
        p = validate(body.get("input") or {})
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    selection = body.get("selection") or "core"
    unknown = resolve_selection(p, selection)[2]
    if unknown:
        return jsonify({"ok": False, "error": "unknown drawing slug(s)",
                        "unknown": unknown}), 400
    out = os.path.join(NEW_BUILDING_OUT_DIR, _safe_name(p.name), "07_drawings")
    try:
        index = write_exports(p, out, selection)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:                          # noqa: BLE001 - report to caller
        app.logger.exception("PEB drawings export error for %s", p.name)
        return jsonify({"ok": False, "error": str(exc)}), 500
    return jsonify({"ok": True, "index": index,
                    "skipped": index["selection"]["skipped"]})


@app.post("/api/peb/drawings/preview")
def peb_drawings_preview():
    """Resolve a selection into a manifest; write nothing."""
    from peb.drawing_catalog import resolve_selection
    from peb.schema import validate
    from peb.svgprobe import thumb_svg

    body = request.get_json(force=True) or {}
    try:
        p = validate(body.get("input") or {})
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    selection = body.get("selection") or "core"
    chosen, skipped, unknown = resolve_selection(p, selection)
    if unknown:
        return jsonify({"ok": False, "error": "unknown drawing slug(s)",
                        "unknown": unknown}), 400
    if not chosen:
        return jsonify({"ok": False, "error": "selection resolved to no sheets"}), 400

    manifest = {
        "ok": True,
        "count": len(chosen),
        "core_count": sum(d.tier == "core" for d in chosen),
        "sheets": [{"index": i, "slug": d.slug, "title": d.title,
                    "group": d.group, "tier": d.tier}
                   for i, d in enumerate(chosen, 1)],
        "skipped": skipped,
    }
    if body.get("include_svg"):
        wanted = list(body.get("inline") or []) or [d.slug for d in chosen]
        limit = min(int(body.get("svg_limit") or 6), 12)
        rendered, dropped = {}, []
        for d in chosen:
            if d.slug not in wanted:
                continue
            if len(rendered) >= limit:
                dropped.append(d.slug)
                continue
            if d.needs_records:
                rendered[d.slug] = ""
                continue
            try:
                rendered[d.slug] = thumb_svg(d.fn(p))
            except Exception as exc:                  # noqa: BLE001 - preview degrades
                rendered[d.slug] = ""
                manifest.setdefault("render_errors", {})[d.slug] = str(exc)
        manifest["svg"] = rendered
        manifest["svg_dropped"] = dropped
    return jsonify(manifest)


@app.get("/api/peb/drawings/file/<path:name>")
def peb_drawing_file(name):
    """Serve a generated drawing or PDF beneath the new-building output root."""
    root = os.path.abspath(str(NEW_BUILDING_OUT_DIR))
    target = os.path.abspath(os.path.join(root, *name.split("/")))
    try:
        inside = os.path.commonpath([root, target]) == root
    except ValueError:                                # different drive on Windows
        inside = False
    if not inside or not os.path.isfile(target):
        return jsonify({"ok": False, "error": "not found"}), 404
    return send_file(target)


@app.get("/api/peb/optimize/<name>")
@app.get("/api/peb/optimize/<name>.<fmt>")
def peb_optimize_api(name, fmt=None):
    """One-click PEB optimisation: lightest candidate passing the screening check."""
    from peb.optimize import COLS, optimize
    from peb.staad_inputs import collect_inputs, load_example

    if fmt is None and "." in name:
        name, _, fmt = name.rpartition(".")
    model = None
    for path in collect_inputs():
        try:
            m = load_example(path)
            if m.name == name:
                model = m
                break
        except (OSError, ValueError):
            pass
    if model is None:
        return jsonify(error=f"Unknown PEB example: {name!r}"), 404

    try:
        res = optimize(model)
    except Exception as exc:
        app.logger.exception("PEB optimisation error for %s", name)
        return jsonify(error=str(exc)), 500

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(COLS)
        for r in res["ranked"]:
            w.writerow([r[c] for c in COLS])
        return send_file(io.BytesIO(buf.getvalue().encode("utf-8")), mimetype="text/csv",
                         as_attachment=True, download_name=f"{model.name}_candidates_ranked.csv")
    if fmt is not None:
        return jsonify(error="Unknown PEB optimisation format"), 404

    best = {k: v for k, v in res["best"].items() if k != "_p"}
    return jsonify(project=model.name, best=best,
                   ranked=[{c: r[c] for c in COLS} for r in res["ranked"]],
                   n_candidates=res["n_candidates"], n_passing=res["n_passing"],
                   utilization_limit=model.optimization.utilization_limit,
                   disclaimer=res["disclaimer"])


@app.get("/api/peb/purlins")
def peb_purlins_api():
    """Ranked SHS vs cold-formed Z purlin screening (IS 800 / IS 801).

    Query params (all optional): model (portfolio preset fills span / loads),
    span, spacing, dead, live, wind, fy_shs, fy_z, gm0, deflection_ratio, cost.
    """
    from peb.purlins import compare
    from peb.generator import wind_pressure
    from peb.staad_inputs import collect_inputs, load_example

    args = request.args
    model = None
    if args.get("model"):
        for path in collect_inputs():
            try:
                m = load_example(path)
            except (OSError, ValueError):
                continue
            if m.name == args["model"]:
                model = m
                break
        if model is None:
            return jsonify(error=f"Unknown PEB example: {args['model']!r}"), 404

    if model is not None:
        L = model.loads
        pz = wind_pressure(model)["pz"]
        d_span, d_dead = model.bay_spacing, L.dead
        d_live = L.live
        d_wind = pz * abs(L.cpe_roof - L.cpi)
    else:
        d_span, d_dead, d_live, d_wind = 6.0, 0.15, 0.57, 1.0

    def _num(key, default):
        raw = args.get(key)
        if raw in (None, ""):
            return default
        return float(raw)

    try:
        inputs = dict(
            span_m=_num("span", d_span), spacing_m=_num("spacing", 1.5),
            roof_dead_kpa=_num("dead", d_dead), roof_live_kpa=_num("live", d_live),
            wind_roof_kpa=_num("wind", d_wind),
            fy_shs_mpa=_num("fy_shs", 250.0), fy_z_mpa=_num("fy_z", 250.0),
            gm0=_num("gm0", 1.10), deflection_ratio=_num("deflection_ratio", 180.0),
            cost_rate_per_kg=_num("cost", 0.0),
        )
    except ValueError:
        return jsonify(error="Purlin inputs must be numeric"), 400

    for k in ("span_m", "spacing_m"):
        if inputs[k] <= 0:
            return jsonify(error="span and spacing must be positive"), 400

    res = compare(**inputs)
    res["project"] = model.name if model is not None else None
    return jsonify(res)


# ── Layer 1: React footing calculator ─────────────────────────────────────────
@app.route("/app/")
@app.route("/app/<path:subpath>")
def react_app(subpath="index.html"):
    """Serve the Vite-built React calculator from dist/."""
    dist = DIST
    if not dist.exists():
        return (
            "<h2>React calculator not built yet.</h2>"
            "<p>Run: <code>pnpm build</code> in the repo root, then reload.</p>"
            "<p>Or run <code>pnpm dev</code> to use port 5173 directly.</p>",
            200,
        )
    # Route everything to index.html for client-side routing
    target = dist / subpath
    if not target.exists() or target.is_dir():
        target = dist / "index.html"
    return send_from_directory(str(dist), target.relative_to(dist).as_posix())


# ── POST /parse — Lark grammar validation ─────────────────────────────────────
@app.route("/calculator")
def calculator_alias():
    """Short public name — sends users to the React calculator at /app/."""
    return redirect("/app/")


@app.route("/api/basis")
def api_basis():
    """Canonical design basis for landing cards and external tools.

    Gen.txt / Gg11.txt: single source of truth endpoint.
    """
    from project_basis import basis_dict
    return jsonify(basis_dict())


@app.route("/api/struds/sections")
def api_struds_sections():
    """Read-only section inventory from RAJAT.std (no STRUDS process needed).

    Gen.txt / Gg11.txt: preflight card feed.
    """
    from tools.project_paths import project_root
    from tools.std_sections import dims_in_std, sections_in_std
    std = project_root() / "RAJAT.std"
    if not std.exists():
        return jsonify(ok=False, error="RAJAT.std not found", sections=[], dims=[])
    try:
        found = sorted(''.join(t) for t in sections_in_std(str(std)))
        dims = sorted(list(pair) for pair in dims_in_std(str(std)))
        return jsonify(ok=True, path=str(std), sections=found, dims=dims)
    except Exception as exc:
        return jsonify(ok=False, error=str(exc), sections=[], dims=[])


@app.get("/new-project")
def new_project():
    return send_from_directory(BASE, "new_project.html")


@app.post("/new-project")
def import_project():
    from project_intake import prepare_project

    limit = 20 * 1024 * 1024
    if request.content_length and request.content_length > limit + 1024 * 1024:
        return jsonify(error="Upload a workbook no larger than 20 MiB."), 413
    workbook = request.files.get("workbook")
    if workbook is None or Path(workbook.filename or "").suffix.lower() != ".xlsx":
        return jsonify(error="Choose an .xlsx workbook."), 400
    upload = workbook.read(limit + 1)
    if len(upload) > limit:
        return jsonify(error="Upload a workbook no larger than 20 MiB."), 413
    try:
        return jsonify(prepare_project(upload, request.form))
    except ImportError:
        return jsonify(error="Install workbook support with pip install -e .[collections]."), 503
    except ValueError as exc:
        return jsonify(error=str(exc)), 422


# ── Phase G: new-building intake (brief -> model/schedules/foundation/report) ──
_ZONE_FACTOR = {"II": 0.10, "III": 0.16, "IV": 0.24, "V": 0.36}


class _BriefError(ValueError):
    """A submitted form value that cannot be turned into a design brief."""


def _coords(text, label):
    tokens = str(text or "").replace(",", " ").split()
    try:
        values = [float(t) for t in tokens]
    except ValueError:
        raise _BriefError(f"{label}: could not read numbers from {text!r}.")
    if len(values) < 2:
        raise _BriefError(f"{label}: expected at least two coordinates.")
    return values


def _value(text, label, minimum=None):
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise _BriefError(f"{label}: {text!r} is not a number.")
    if minimum is not None and value < minimum:
        raise _BriefError(f"{label}: must be at least {minimum:g}.")
    return value


def _brief_from_form(form):
    """Turn the /new-building form into (brief, params) for the pipeline."""
    name = (form.get("name") or "").strip() or "building"
    grid_x = _coords(form.get("grid_x"), "Grid X")
    grid_z = _coords(form.get("grid_z"), "Grid Z")
    storeys = int(_value(form.get("storeys"), "Storeys", minimum=1))
    storey_height = _value(form.get("storey_height"), "Storey height", minimum=1e-6)
    plinth = _value(form.get("plinth_height") or "0", "Plinth height", minimum=0.0)

    # A plinth adds one short storey between the support and the uniform storeys.
    levels = [0.0]
    base = 0.0
    if plinth > 0:
        levels.append(plinth)
        base = plinth
    levels.extend(base + k * storey_height for k in range(1, storeys + 1))

    brief = {
        "name": name,
        "grid_x": grid_x,
        "grid_z": grid_z,
        "levels": levels,
        "storeys": len(levels) - 1,
        "column": {"yd": _value(form.get("column_yd"), "Column yd", minimum=1e-6),
                   "zd": _value(form.get("column_zd"), "Column zd", minimum=1e-6)},
        "beam": {"yd": _value(form.get("beam_yd"), "Beam yd", minimum=1e-6),
                 "zd": _value(form.get("beam_zd"), "Beam zd", minimum=1e-6)},
    }

    floor_ll = _value(form.get("floor_ll"), "Floor live load", minimum=0.0)
    params = {
        "floor_ll_kpa": floor_ll,
        "ll_kpa": floor_ll,                      # schedules name the same load ll_kpa
        "floor_finish_kpa": _value(form.get("floor_finish"), "Floor finish", minimum=0.0),
        "partition_kpa": _value(form.get("partition"), "Partition load", minimum=0.0),
        "storey_height_m": storey_height,
        "sbc_net_kpa": _value(form.get("sbc_net"), "Net SBC", minimum=0.0),
        "founding_depth_m": _value(form.get("founding_depth"), "Founding depth", minimum=0.0),
        "seismic_zone_z": _ZONE_FACTOR.get((form.get("seismic_zone") or "III").upper(), 0.16),
        "seismic_r": _value(form.get("seismic_r"), "Response reduction factor R", minimum=1e-6),
        "seismic_i": _value(form.get("seismic_i"), "Importance factor I", minimum=1e-6),
    }
    return brief, params


def _render_new_building(block: str) -> str:
    page = (BASE / "new_building.html").read_text(encoding="utf-8")
    return page.replace("<!--NEW-BUILDING-ERROR-->", block)


def _error_block(message: str) -> str:
    return ('<div class="error"><strong>Could not run the design.</strong> '
            f'<span>{html.escape(message)}</span></div>')


def _success_block(summary: dict) -> str:
    model = summary.get("model", {}) or {}
    items = [
        ("Deck", summary.get("deck", "")),
        ("Report", summary.get("report", "")),
        ("Joints / members / supports",
         f'{model.get("joints")} / {model.get("members")} / {model.get("supports")}'),
        ("Beams / columns / slabs",
         f'{summary.get("beams")} / {summary.get("columns")} / {summary.get("slabs")}'),
        ("Footings OK / total",
         f'{summary.get("footings_ok")} / {summary.get("footings")}'),
    ]
    rows = "".join(
        f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
        for k, v in items)
    return ('<section><h2>Design complete</h2>'
            f'<table>{rows}</table></section>')


@app.get("/new-building")
def new_building_form():
    return _render_new_building("")


@app.post("/new-building")
def new_building_run():
    try:
        brief, params = _brief_from_form(request.form)
        from scripts.generate_building_design import run as run_building
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,59}", brief["name"]):
            raise _BriefError("Name: use up to 60 letters, digits, spaces, dots, "
                              "underscores or hyphens.")
        outdir = Path(NEW_BUILDING_OUT_DIR) / brief["name"]
        summary = run_building(brief, outdir, params=params)
    except _BriefError as exc:
        return _render_new_building(_error_block(str(exc)))
    except Exception as exc:            # report the failure, never leak a traceback
        return _render_new_building(_error_block(f"{type(exc).__name__}: {exc}"))
    return _render_new_building(_success_block(summary))


@app.route("/parse", methods=["POST"])
def parse_instruction():
    """
    Validate instruction text through the Lark grammar.
    Accepts: JSON {'text': '...'} | raw body | file upload.
    Returns:  {'ok', 'nodes', 'errors', 'warnings'}

    This wires the grammar (1.txt architecture) to the web UI
    so engineers see parse errors before clicking Generate.
    """
    if request.is_json:
        payload = request.get_json(silent=True)
        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str):
            return jsonify({"ok": False, "nodes": 0,
                            "errors": ["text must be a string"], "warnings": []}), 400
    elif "file" in request.files:
        text = request.files["file"].read().decode("utf-8", errors="replace")
    else:
        text = request.get_data(as_text=True)

    if not text.strip():
        return jsonify({"ok": False, "nodes": 0, "errors": ["Empty input"], "warnings": []})

    try:
        from struds.ir import Codes
        from struds.parser import ParseError, parse, validate
        from struds.resolve import resolve

        try:
            nodes = parse(text)
        except ParseError as exc:
            diag = exc.diag
            message = str(diag)
            diagnostic = {"code": diag.code, "severity": diag.sev.name,
                          "line": diag.line if diag.line > 0 else len(text.splitlines()),
                          "message": diag.msg,
                          "suggestion": "Check the command and key=value fields against the sample."}
            return jsonify(ok=False, nodes=0, errors=[message], warnings=[], diagnostics=[diagnostic])

        diags = validate(nodes) + resolve(nodes)
        suggestions = {
            Codes.DIM_ORDER: "Check the section orientation before swapping width and depth.",
            Codes.LEVEL_ORDER: "Set the top level above the bottom level using the project datum.",
            Codes.SBC: "Check the value and units against the geotechnical report.",
            Codes.SPAN_RATIO: "Verify the span, slab thickness and support arrangement against the structural model.",
        }
        diagnostics = [
            {"code": d.code, "severity": d.sev.name, "line": d.line, "message": d.msg,
             "suggestion": getattr(d, "fix", "") or suggestions.get(d.code, "")}
            for d in diags
        ]
        errors = [str(d) for d in diags if d.sev.name == "ERROR"]
        warnings = [str(d) for d in diags if d.sev.name == "WARN"]
        return jsonify(ok=not errors, nodes=len(nodes), errors=errors, warnings=warnings,
                       diagnostics=diagnostics)
    except ImportError:
        app.logger.exception("instruction checker unavailable")
        return jsonify(ok=False, nodes=0, warnings=[],
                       errors=["Instruction checker unavailable. "
                                "Nothing was validated."]), 503
    except Exception as exc:
        return jsonify({"ok": False, "nodes": 0, "errors": [str(exc)], "warnings": []})


@app.post("/statements/correct")
def statements_correct():
    """Run the starter statement correction loop and return repairable text."""
    if request.is_json:
        payload = request.get_json(silent=True)
        text = payload.get("text") if isinstance(payload, dict) else None
    elif "file" in request.files:
        text = request.files["file"].read().decode("utf-8", errors="replace")
    else:
        text = request.get_data(as_text=True)
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="Supply statement text."), 400
    try:
        from scripts.statements_grammar import correct
    except ImportError as exc:
        return jsonify(error=str(exc)), 503
    try:
        statements, diagnostics, status = correct(text)
    except Exception as exc:
        return jsonify(error=str(exc)), 422
    return jsonify(
        ok=status != "HOLD",
        status=status,
        statements=[statement.text() for statement in statements],
        corrected="\n".join(statement.text() for statement in statements),
        diagnostics=[
            {"code": d.code, "severity": d.severity, "line": d.line_no,
             "message": d.message, "hint": d.hint}
            for d in diagnostics
        ],
    )


# ── Component designer ────────────────────────────────────────────────────────
@app.route("/design/")
def design_page():
    return send_from_directory(str(BASE), "components.html")


@app.route("/tutorials")
@app.route("/tutorials/")
def tutorials_page():
    return send_from_directory(str(BASE), "tutorials.html")


@app.route("/tutorials/<path:name>")
def tutorial_doc(name):
    """Serve one guide from docs/tutorials/ as readable plain text."""
    return send_from_directory(TUTORIALS_DIR, name, mimetype="text/plain")


@app.route("/components")
def component_list():
    from struds.components import describe
    return jsonify(describe())


@app.route("/component/<name>", methods=["POST"])
def component_run(name):
    """Dispatch one design. A rejected pad returns 422 with the last attempt
    in ``result`` so the page can show which check failed and by how much."""
    from struds.components import REGISTRY
    from struds.errors import BdError, CodeViolation, InputError

    if name not in REGISTRY:
        return jsonify({"error": f"unknown component {name!r}"}), 404
    fn = REGISTRY[name][0]

    body = request.get_json(silent=True) or {}
    try:
        result = fn(**body)
    except CodeViolation as exc:
        return jsonify({"error": exc.why, "field": exc.field,
                        "governing": exc.field, "result": exc.result}), 422
    except InputError as exc:          # includes GeometryError
        return jsonify({"error": exc.why, "field": exc.field}), 400
    except BdError as exc:
        return jsonify({"error": exc.why, "field": exc.field}), 500
    except TypeError as exc:
        return jsonify({"error": f"bad input: {exc}"}), 400
    except Exception as exc:
        app.logger.exception("component %s failed", name)
        return jsonify({"error": str(exc)}), 500
    return jsonify(result)


# ── PDF generation ─────────────────────────────────────────────────────────────
def _hold():
    """Active construction hold reason, or None."""
    return FOOTING_HOLD or hold_reason()


_WORKFLOW_WEB = Path(workflow.__file__).parent
_BINDER_LOCK = threading.Lock()


def _workflow_basis():
    source = project_root() / "project_basis.json"
    return workflow.digest(source.read_bytes()) if source.is_file() else ""


@app.get("/workflow")
def workflow_page():
    return send_from_directory(str(_WORKFLOW_WEB / "static"), "workflow.html")


@app.get("/drafting/eccentric")
def eccentric_page():
    return send_from_directory(str(_WORKFLOW_WEB / "static"), "eccentric.html")


@app.get("/api/eccentric/rajat")
def eccentric_rajat():
    from eccentric_sheets import current
    try:
        return jsonify(current())
    except (ValueError, RuntimeError) as exc:
        return jsonify(error=str(exc)), 422


@app.post("/api/eccentric/<fmt>")
def eccentric_export(fmt):
    from struds.web.footing_views import render
    if fmt not in ("pdf", "zip"):
        return jsonify(error="Choose pdf or zip."), 400
    try:
        data = render(request.get_json(), package=fmt == "zip")
    except ImportError:
        return jsonify(error="Install PyMuPDF for PDF and ezdxf for the CAD package."), 503
    except ValueError as exc:
        return jsonify(error=str(exc)), 422
    return send_file(io.BytesIO(data), mimetype="application/" + fmt, as_attachment=True,
                     download_name="ECCENTRIC-A4." + fmt)


@app.route("/api/workflow", methods=["GET", "POST"])
def workflow_api():
    if request.method == "GET":
        return jsonify(guide=workflow.GUIDE, modes=workflow.MODES,
                       components=workflow.COMPONENTS, engine="flask")
    try:
        return jsonify(workflow.register(request.get_json(), _workflow_basis()))
    except ValueError as exc:
        return jsonify(error=str(exc)), 409


@app.post("/generate/<selection>")
def generate_checked(selection):
    codes = {"binder_a": "A", "binder_b": "B", "both": "AB"}.get(selection)
    if not codes:
        return jsonify(error="Unknown binder"), 404
    reason = _hold()
    if reason:
        return jsonify(status="held", reason=reason), 423
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"project", "rev"} or data.get("project") != "design-projects/rajat-villa/input":
        return jsonify(status="held", error="Use /workflow with RAJAT VILLA and its revision."), 409
    with _BINDER_LOCK:
        try:
            version = workflow.require_binder(**data, basis=_workflow_basis())
            paths = {}
            for code in codes:
                prefix = "BINDER_A_CALCULATIONS" if code == "A" else "BINDER_B_SCHEDULES_DRAWINGS"
                before = {p: p.stat().st_mtime_ns for p in OUT.glob(prefix + "_*.pdf")}
                result = _run(f"generate_binder_{code}.py")
                fresh = [p for p in OUT.glob(prefix + "_*.pdf")
                         if p.stat().st_mtime_ns > before.get(p, 0)]
                if not result["ok"] or not fresh:
                    return jsonify(status="error", error="No fresh binder " + code,
                                   log=result["log"]), 500
                paths[code] = max(fresh, key=lambda p: p.stat().st_mtime_ns)
            workflow.record_binders(**data, version=version, paths=paths, engine="flask")
        except ValueError as exc:
            return jsonify(status="held", error=str(exc)), 409
        return jsonify(status="draft", binders={c: p.name for c, p in paths.items()})



# ── Download & status ──────────────────────────────────────────────────────────
@app.get("/calculator/")
def calculator():
    return send_from_directory(str(BASE), "footing_calculator.html")


@app.get("/drafting")
def drafting():
    return send_from_directory(BASE, "pdf_drafting.html")


@app.get("/drafting/sample")
def drafting_sample():
    return send_from_directory(BASE / "fixtures", "verma_first_floor_draft.txt", mimetype="text/plain")


@app.post("/drafting")
def draft_pdf():
    from io import BytesIO
    from pdf_drafting import draft

    if request.content_length and request.content_length > 21 * 1024 * 1024:
        return jsonify(error="Upload a drawing no larger than 20 MiB."), 413
    file = request.files.get("drawing")
    if file is None:
        file = request.files.get("pdf")
    if file is None:
        return jsonify(error="Choose a drawing."), 400
    upload = file.read(20 * 1024 * 1024 + 1)
    if len(upload) > 20 * 1024 * 1024:
        return jsonify(error="Upload a drawing no larger than 20 MiB."), 413
    try:
        import pymupdf
    except ImportError:
        return jsonify(error="Install drafting support with pip install -e .[collections]."), 503
    action = request.form.get("action", "preview")
    if action not in {"preview", "export", "handoff"}:
        return jsonify(error="Choose preview, DXF export or geometry handoff."), 400
    export = action == "export"
    try:
        result = draft(upload, int(request.form.get("page", "1")),
                       request.form.get("instructions", ""), export, handoff=action == "handoff")
    except (ValueError, RuntimeError, pymupdf.FileDataError) as exc:
        return jsonify(error=str(exc)), 422
    except ImportError:
        return jsonify(error="Install drafting support with pip install -e .[collections]."), 503
    if export:
        return send_file(BytesIO(result), mimetype="application/dxf", as_attachment=True,
                         download_name="pdf-drafting-review.dxf")
    response = jsonify(result)
    if action == "handoff":
        response.headers["Content-Disposition"] = 'attachment; filename="struds-geometry-handoff.json"'
    return response


@app.get("/project")
def project():
    try:
        return jsonify(project_review())
    except (OSError, ValueError) as exc:
        return jsonify(error=str(exc)), 422


@app.route("/project/beam-groups", methods=["GET", "POST"])
def project_beam_groups():
    """Read-only screening. Never assign a common design to the model."""
    from beam_grouping import screen
    from rajat_project import FIXED_MODEL

    payload = None
    if request.method == "POST":
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Expected a JSON object"), 422
    try:
        return jsonify(screen(FIXED_MODEL, payload))
    except (OSError, ValueError, OverflowError) as exc:
        return jsonify(error=str(exc)), 422


@app.get("/project/components")
def project_components_list():
    from project_components import read
    return jsonify(read(OUT.parent / "project_state.json"))


@app.post("/project/components")
def project_component_add():
    from project_components import add
    from struds.components import REGISTRY
    from struds.errors import BdError, CodeViolation
    import re

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a project component object."), 400
    kind, mark, inputs = (data.get(key) for key in ("kind", "mark", "inputs"))
    if not isinstance(kind, str) or not isinstance(mark, str) or not isinstance(inputs, dict):
        return jsonify(error="Provide kind, mark and design inputs."), 400
    mark = mark.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}", mark):
        return jsonify(error="Use a mark of at most 40 letters, digits, dots, underscores or hyphens."), 400
    if kind not in REGISTRY:
        return jsonify(error="Unknown component."), 404
    try:
        result = REGISTRY[kind][0](**inputs)
    except CodeViolation as exc:
        if exc.result is None:
            return jsonify(error=str(exc)), 422
        result = exc.result
    except (TypeError, ValueError, BdError) as exc:
        return jsonify(error=str(exc)), 422
    try:
        saved = add(OUT.parent / "project_state.json", kind, mark, inputs, result)
    except ValueError as exc:
        return jsonify(error=str(exc)), 422
    if saved is None:
        return jsonify(error="This component mark already exists for this kind."), 409
    return jsonify(component=saved), 201


@app.delete("/project/components/<identifier>")
def project_component_delete(identifier):
    from project_components import remove
    if not remove(OUT.parent / "project_state.json", identifier):
        return jsonify(error="Unknown component."), 404
    return "", 204


@app.post("/project/components/<identifier>/binder")
def project_component_binder(identifier):
    from project_components import LOCK, draft_binder, read
    from tempfile import NamedTemporaryFile

    payload = request.get_json(silent=True)
    codes = payload.get("binders") if isinstance(payload, dict) else None
    if (not isinstance(codes, list) or not codes
            or any(code not in ("A", "B") for code in codes)):
        return jsonify(error="Choose binder A, B or both."), 400
    OUT.mkdir(parents=True, exist_ok=True)
    with LOCK:
        entries = read(OUT.parent / "project_state.json")["components"]
        if not any(item["id"] == identifier for item in entries):
            return jsonify(error="Unknown component."), 404
        files = {}
        for code in dict.fromkeys(codes):
            name = f"DRAFT_COMPONENT_REGISTER_{code}.pdf"
            with NamedTemporaryFile(dir=OUT, suffix=".pdf", delete=False) as stream:
                temporary = Path(stream.name)
            try:
                draft_binder(entries, code, temporary)
                temporary.replace(OUT / name)
            finally:
                temporary.unlink(missing_ok=True)
            files[code] = {"file": name, "size": (OUT / name).stat().st_size}
    return jsonify(files=files)


@app.get("/lift")
def lift():
    """RAJAT VILLA lift — stored design, schedule and sketch (generated by lift_design)."""
    page = OUT.parent / "LIFT DESIGN" / "RAJAT_VILLA_LIFT_SKETCH.html"
    if not page.is_file():
        return jsonify(error="Run `python lift_design.py` to generate the lift design."), 404
    return send_file(str(page))


@app.post("/api/struds/preflight")
def struds_preflight_api():
    """Read-only STRUDS setup and pin check for the landing page."""
    import solver_status
    from tools.preflight import report as preflight_report

    machine = preflight_report()
    verdict = solver_status.availability()
    state = verdict.get("state", "UNAVAILABLE")
    reasons = list(dict.fromkeys([
        *(machine.get("blocking_reasons") or []),
        *(verdict.get("reasons") or []),
    ]))
    warnings = list(dict.fromkeys([
        *(machine.get("warnings") or []),
        *(verdict.get("warnings") or []),
    ]))
    lines = [
        f"STRUDWIN executable: {machine.get('struds_exe') or 'not found'}",
        f"Windows preflight: {'ready' if machine.get('live_ready') else 'blocked'}",
        f"STRUDS solver state: {state}",
    ]
    lines.extend(f"Blocked: {reason}" for reason in reasons)
    lines.extend(f"Warning: {warning}" for warning in warnings)
    return jsonify(status=state, log="\n".join(lines),
                   preflight=machine, solver=verdict)


# ── STRUDS automation dashboard (Ec chat.txt §J) ───────────────────────────────
@app.get("/automation")
@app.get("/automation/")
def automation_dashboard():
    """Execution-stage dashboard: stage indicator, live log, recovery panel."""
    return send_from_directory(str(BASE), "automation.html")


@app.get("/api/automation/state")
def api_automation_state():
    """One read-only automation snapshot (never touches the desktop)."""
    import automation_state
    return jsonify(automation_state.snapshot())


@app.get("/api/automation/diagnostics")
def api_automation_diagnostics():
    """Download the run log, pipeline log, debug dumps and revision manifest."""
    import automation_state
    payload = automation_state.diagnostics_zip()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return send_file(
        io.BytesIO(payload), mimetype="application/zip", as_attachment=True,
        download_name=f"struds_diagnostics_{stamp}.zip",
    )


@app.get("/staad")
def staad():
    """Offline OpenSTAAD preflight: STAAD install + model summary (no COM)."""
    from struds.staad_openstaad import preflight
    from rajat_project import FIXED_MODEL
    report = preflight(FIXED_MODEL)
    import solver_status
    report["readiness"] = solver_status.staad_availability()
    return jsonify(report)


@app.get("/sample-instructions")
def sample_instructions():
    return send_from_directory(BASE / "fixtures", "sample_valid.txt", mimetype="text/plain")


@app.get("/collections/<filename>")
def download_collection(filename):
    if filename not in COLLECTION_FILENAMES:
        return jsonify(error="Collection not found"), 404
    return send_from_directory(COLLECTIONS, filename, as_attachment=True)


ARTIFACT_ROOTS = (BASE / "output", OUT, COLLECTIONS)


@app.post("/calculator/dxf")
def calculator_dxf():
    from footing_dxf import rectangle_candidates

    drawing = request.files.get("drawing")
    if drawing is None:
        return jsonify(error="Choose a DXF drawing."), 400
    limit = 20 * 1024 * 1024
    payload = drawing.read(limit + 1)
    if len(payload) > limit:
        return jsonify(error="Upload a drawing no larger than 20 MiB."), 413
    try:
        return jsonify(rectangles=rectangle_candidates(payload))
    except ValueError as exc:
        return jsonify(error=str(exc)), 422


@app.get("/staad/generators")
def staad_generators():
    from struds.staad_generators import GENERATORS
    return jsonify({name: function.__doc__ for name, function in GENERATORS.items()})


@app.post("/staad/generate/<kind>")
def staad_generate(kind):
    from struds.staad_generators import GENERATORS

    generator = GENERATORS.get(kind)
    if generator is None:
        return jsonify(error="Unknown STAAD generator."), 404
    inputs = request.get_json(silent=True)
    if not isinstance(inputs, dict):
        return jsonify(error="Expected a JSON object."), 400
    try:
        return jsonify(generator(**inputs).as_dict())
    except (TypeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400


@app.post("/staad/slab")
def staad_slab():
    from struds.staad_generators import generate_slab, parse_node_table

    inputs = request.get_json(silent=True)
    if not isinstance(inputs, dict) or not isinstance(inputs.get("table"), str):
        return jsonify(error="Supply a node table as text."), 400
    try:
        nodes, warnings, delimiter = parse_node_table(inputs["table"])
        result = generate_slab(nodes, inputs.get("thickness", 150),
                               inputs.get("finish", 1.5), inputs.get("live", 3.0),
                               inputs.get("fck", 25.0), inputs.get("support_type", "FIXED"))
    except (TypeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400
    return jsonify({**result, "delimiter": delimiter, "warnings": warnings + result["warnings"]})


@app.post("/staad/slab-sheet")
def staad_slab_sheet():
    """Build a STAAD plate model from the frozen node + rect-slab sheets."""
    from scripts import excel_nodes
    from struds.staad_generators import generate_rect_slabs

    inputs = request.get_json(silent=True)
    if not isinstance(inputs, dict):
        return jsonify(error="Expected a JSON object."), 400
    nodes_text = inputs.get("nodes")
    slabs_text = inputs.get("slabs")
    if not isinstance(nodes_text, str) or not isinstance(slabs_text, str):
        return jsonify(error="Supply node and rectangular-slab sheets as text."), 400
    nodes, node_warnings = excel_nodes.parse_node_sheet(nodes_text)
    slabs, slab_warnings = excel_nodes.parse_rect_slab_sheet(slabs_text)
    warnings = node_warnings + slab_warnings
    if not nodes or not slabs:
        return jsonify(error="Both sheets must contain usable rows.",
                       warnings=warnings), 422
    try:
        result = generate_rect_slabs(
            nodes, slabs, inputs.get("support_type", "FIXED"))
    except (TypeError, ValueError) as exc:
        return jsonify(error=str(exc), warnings=warnings), 400
    return jsonify({**result, "warnings": warnings + result["warnings"]})


@app.route("/download/<filename>")
def download(filename):
    safe = Path(filename).name
    path = OUT / safe
    if path.exists() and path.suffix == ".pdf":
        return send_file(str(path), as_attachment=True, download_name=safe)
    return jsonify({"error": "not found"}), 404


# ── Artifact preview (CODE-JUNCTION patch 012, gap C2) ────────────────────────
# The browser never parses DXF. This renders a DXF to SVG server-side (or streams
# a stored SVG through) so the SPA viewers and the console artifact tab can show
# a drawing without a download step. Results are cached by mtime.
#
# ezdxf is an *optional* dependency -- /healthz already reports it as such. When
# it is absent the endpoint answers 503 with a typed code and the views fall back
# to a download link, exactly as /api/peb/drawings/<name>.<fmt> degrades.
_PREVIEW_CACHE: dict = {}          # abs-path -> (mtime, svg)
_PREVIEW_CACHE_MAX = 32
_PREVIEW_CACHE_LOCK = threading.Lock()     # patch 012a: the dev server is threaded
_PREVIEW_TYPES = (".svg", ".dxf", ".pdf", ".png")
_PREVIEW_MAX_BYTES = 25 * 1024 * 1024      # patch 012a: refuse to render a huge DXF
# patch 012a: an SVG is active content. Served inline it must not be able to run
# script or pull anything from another origin, and must not be type-sniffed.
_PREVIEW_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}


def _preview_roots():
    """Directories an artifact path may resolve under (path-traversal guard)."""
    return tuple(Path(root).resolve() for root in ARTIFACT_ROOTS)


def _resolve_artifact(rel):
    name = (rel or "").replace("\\", "/")
    if Path(name).is_absolute() or ".." in Path(name).parts:
        return None
    if not name:
        return None
    for root in _preview_roots():
        root = Path(root).resolve()
        # Accept both root-relative and repository-relative deliverable names,
        # but each candidate must still resolve inside an allowed output root.
        for candidate in (root / name, BASE / name):
            cand = candidate.resolve()
            if root in cand.parents and cand.is_file():
                return cand
    return None


def _dxf_to_svg(path):
    import ezdxf
    from ezdxf.addons.drawing import Frontend, RenderContext, layout
    from ezdxf.addons.drawing.svg import SVGBackend

    doc = ezdxf.readfile(str(path))
    backend = SVGBackend()
    Frontend(RenderContext(doc), backend).draw_layout(
        doc.modelspace(), finalize=True)
    # patch 012a: get_string() needs the output page. A 0 x 0 page tells ezdxf to
    # size the sheet to the drawing's own extents. (The 012 call passed nothing
    # and raised TypeError on every real DXF; only the mocked paths were tested.)
    return backend.get_string(layout.Page(0, 0, layout.Units.mm))


def _svg_response(body):
    response = Response(body, mimetype="image/svg+xml")
    response.headers.update(_PREVIEW_HEADERS)
    return response


@app.get("/preview/<path:artifact>")
def preview_artifact(artifact):
    """Render a DXF (or pass an SVG) to SVG for in-browser preview."""
    # patch 012a: decide the type from the *requested name* before touching the
    # disk, so the endpoint cannot be used to probe which other files exist.
    if Path(artifact).is_absolute() or ".." in Path(artifact.replace("\\", "/")).parts:
        return jsonify(error="Artifact is outside the allowed output roots.", code="OUTSIDE_ROOT"), 400
    suffix = Path(artifact).suffix.lower()
    if suffix not in _PREVIEW_TYPES:
        return jsonify({"error": f"unsupported artifact type {suffix!r}",
                        "code": "UNSUPPORTED"}), 415
    path = _resolve_artifact(artifact)
    if path is None:
        return jsonify({"error": "artifact not found", "code": "NOT_FOUND"}), 404
    if suffix in (".svg", ".pdf", ".png"):
        mime = {".svg": "image/svg+xml", ".pdf": "application/pdf", ".png": "image/png"}[suffix]
        response = send_file(str(path), mimetype=mime)
        response.headers.update(_PREVIEW_HEADERS)
        return response

    key = str(path)
    stat = path.stat()
    mtime = stat.st_mtime
    with _PREVIEW_CACHE_LOCK:
        hit = _PREVIEW_CACHE.get(key)
    if hit and hit[0] == mtime:
        return _svg_response(hit[1])
    if stat.st_size > _PREVIEW_MAX_BYTES:
        return jsonify({"error": "drawing is too large to preview; download it instead",
                        "code": "TOO_LARGE"}), 413
    try:
        svg = _dxf_to_svg(path)
    except ImportError as exc:
        return jsonify({"error": f"DXF preview dependency unavailable: {exc}",
                        "code": "EZ_DXF_UNAVAILABLE"}), 503
    except Exception as exc:
        app.logger.exception("preview failed for %s", path)
        return jsonify({"error": str(exc), "code": "RENDER_FAILED"}), 500
    with _PREVIEW_CACHE_LOCK:
        if key not in _PREVIEW_CACHE and len(_PREVIEW_CACHE) >= _PREVIEW_CACHE_MAX:
            _PREVIEW_CACHE.pop(next(iter(_PREVIEW_CACHE)), None)
        _PREVIEW_CACHE[key] = (mtime, svg)
    return _svg_response(svg)


@app.route("/status")
def status():
    pdfs = {
        f.name: f.stat().st_size
        for f in sorted(OUT.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]
    }
    return jsonify({"status": "running", "pdfs": pdfs})


@app.get("/binder")
def binder():
    """Component binder PDFs generated from /project/components/<id>/binder."""
    files = [
        {"file": f.name, "size": f.stat().st_size}
        for f in sorted(OUT.glob("DRAFT_COMPONENT_REGISTER_*.pdf"),
                        key=lambda p: p.stat().st_mtime, reverse=True)
    ]
    return jsonify({"binders": files,
                    "hint": "Generate one with POST /project/components/<id>/binder"})


@app.get("/healthz")
def healthz():
    """Optional-dependency and output-writability report."""
    import importlib.util

    optional = {name: importlib.util.find_spec(name) is not None
                for name in ("reportlab", "fitz", "pymupdf", "ezdxf",
                             "openpyxl", "lark")}
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        probe = OUT / ".healthz"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        writable = True
    except OSError:
        writable = False
    ok = writable
    return jsonify({"ok": ok, "output_writable": writable,
                    "optional_dependencies": optional}), 200 if ok else 503


@app.get("/api/solver")
def api_solver():
    """Can this PC run a live STRUDS phase? Read-only; never touches the desktop."""
    from tools.preflight import report
    import solver_status
    data = report()
    # Patch 011 E5: ``status``/``reasons`` keep their meaning (platform,
    # modules, executable).  ``state`` is the full verdict a live run needs:
    # READY | BUSY | UNPINNED | UNAVAILABLE, with the typed code and remedy.
    verdict = solver_status.availability()
    return jsonify(status="ready" if data["live_ready"] else "unavailable",
                   reasons=data["blocking_reasons"], struds_exe=data["struds_exe"],
                   state=verdict["state"], staad=verdict["staad"], code=verdict["code"],
                   code_name=verdict["code_name"],
                   remediation=verdict["remediation"], lock=verdict["lock"],
                   last_receipt=verdict["last_receipt"])


# ── Offline deploy pack ────────────────────────────────────────────────────────
@app.route("/deploy-pack")
def deploy_pack_page():
    """Offline, self-contained deploy pack: copy make_pack.py and run it."""
    return send_from_directory(str(BASE), "deploy_pack.html")


@app.route("/api/deploy-pack")
def deploy_pack_index():
    """List the deploy-pack files (make_pack.py first) with their full text.

    The page copies text straight from this JSON, so no download is needed —
    the browser iframe download route is never used.
    """
    try:
        import make_pack

        order = ["make_pack.py", "README.md"] + \
            list(make_pack.PACK_DOCS) + list(make_pack.DEPLOY_FILES) + \
            list(make_pack.STARTER_FILES)
        zip_name = make_pack.ZIP_NAME
    except Exception as exc:  # pragma: no cover - defensive
        return jsonify({"error": f"make_pack unavailable: {exc}"}), 500

    files = []
    for name in order:
        path = BASE / name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            files.append({"name": name,
                          "bytes": len(text.encode("utf-8")),
                          "text": text})
    return jsonify({
        "zip_name": zip_name,
        "count": len(files),
        "total_bytes": sum(item["bytes"] for item in files),
        "files": files,
    })


# ── Helpers ────────────────────────────────────────────────────────────────────
def _run(script: str) -> dict:
    candidates = [BASE / script, BASE / "scripts" / script]
    p = next((path for path in candidates if path.exists()), candidates[0])
    if not p.exists():
        return {"ok": False, "log": f"{script} not found"}
    try:
        r = subprocess.run(
            [sys.executable, "-B", str(p)],
            capture_output=True, text=True, cwd=str(BASE), timeout=180,
        )
        return {"ok": r.returncode == 0, "log": (r.stdout + r.stderr).strip() or "OK"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "log": "Timeout after 180 s"}
    except Exception as exc:
        return {"ok": False, "log": str(exc)}


def _latest(prefix: str) -> str:
    hits = sorted(OUT.glob(f"{prefix}*.pdf"), key=lambda p: p.stat().st_mtime)
    return hits[-1].name if hits else f"{prefix}.pdf"


def _size(name: str) -> int:
    p = OUT / name
    return p.stat().st_size if p.exists() else 0


def _patch(data: dict) -> None:
    if not data:
        return
    with open(BASE / "_project_override.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ── ECC Console ───────────────────────────────────────────────────────────────
@app.get("/console")
@app.get("/console/")
def ecc_console():
    """ECC Console — unified 5-tab SPA: Calculator, Pipeline, Components, Review, Artifacts."""
    return send_from_directory(str(BASE), "ecc_console.html")


# ── ECC Console API: review data ───────────────────────────────────────────────
@app.get("/api/review")
def api_review():
    """Latest Jinalaya review JSON (from design-projects/rajat-villa/jinalaya/jinly_review.json if present)."""
    jinly = BASE / "design-projects/rajat-villa/jinalaya" / "jinly_review.json"
    if jinly.exists():
        try:
            return jsonify(json.loads(jinly.read_text(encoding="utf-8")))
        except Exception:
            pass
    # fall back to project_review() from rajat_project
    try:
        from rajat_project import project_review
        return jsonify(project_review())
    except Exception as exc:
        return jsonify({"error": str(exc), "status": "UNKNOWN"}), 500


# ── ECC Console API: run list ──────────────────────────────────────────────────
@app.get("/api/runs")
def api_runs():
    """List runs from output/runs/ as JSON, newest first."""
    runs_dir = BASE / "output" / "runs"
    if not runs_dir.exists():
        return jsonify([])
    result = []
    for run_path in sorted(runs_dir.iterdir(), reverse=True):
        if not run_path.is_dir():
            continue
        agent_file = run_path / "AGENT.json"
        try:
            agent = json.loads(agent_file.read_text(encoding="utf-8")) if agent_file.exists() else {}
        except Exception:
            agent = {}
        receipts = []
        receipts_dir = run_path / "receipts"
        if receipts_dir.exists():
            for rf in sorted(receipts_dir.glob("*.json")):
                try:
                    rd = json.loads(rf.read_text(encoding="utf-8"))
                    receipts.append(rd)
                except Exception:
                    receipts.append({"stage": rf.stem})
        # collect evidence from design receipt if present
        evidence = []
        for rec in receipts:
            if isinstance(rec.get("evidence"), list):
                evidence.extend(rec["evidence"])
        # derive status
        stage_names = {r.get("stage") for r in receipts}
        if "aggregate" in stage_names:
            status = "complete"
        elif stage_names:
            status = "open"
        else:
            status = "open"
        result.append({
            "id": run_path.name,
            "agent": agent.get("agent", "—"),
            "opened": agent.get("opened", ""),
            "runbook_version": agent.get("runbook_version", ""),
            "status": status,
            "receipts": receipts,
            "evidence": evidence[:20],  # first 20 to keep payload small
        })
    return jsonify(result)


# ── ECC Console API: pipeline trigger ─────────────────────────────────────────
#: The one trigger process this server started (Patch 011 E4).  The tool has a
#: single operator; a second click while the first is still running is refused
#: rather than queued or raced.
_TRIGGER = {"proc": None}


def _intake_path(raw):
    """A ``.json`` intake inside the repository, or None.  No path escapes."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        path = (BASE / raw).resolve()
        path.relative_to(BASE.resolve())
    except (OSError, ValueError):
        return None
    return path if path.suffix.lower() == ".json" and path.is_file() else None


@app.post("/api/pipeline/run")
def api_pipeline_run():
    """Non-blocking pipeline trigger. Opens a run record; actual STRUDS phases
    require the elevated desktop session and are gated by tools/run_state.py."""
    import subprocess as _sp
    body = request.get_json(silent=True) or {}
    chain = body.get("chain", "dry")
    running = _TRIGGER["proc"]
    if running is not None and running.poll() is None:
        return jsonify({"error": f"a pipeline trigger is still running "
                                 f"(pid {running.pid}); wait for it to finish",
                        "busy": True, "chain": chain}), 409
    if chain in ("shadow", "delegated"):
        # The contract lane (pipeline.run + select_driver). "shadow" is
        # preflight-only (no desktop contact); "delegated" drives phases and
        # needs the elevated desktop session the docstring above names.
        env = {**os.environ, "ECC_LANE": chain}
        flag = "--preflight-only" if chain == "shadow" else "--execute"
        args = [sys.executable, "-B", str(BASE / "tools" / "lane_entry.py"), flag]
        if chain == "delegated":
            # Refuse here, with the reason, instead of spawning a child that
            # exits unseen (its output used to go to DEVNULL).
            import solver_status
            verdict = solver_status.availability()
            if not verdict["ready"]:
                return jsonify({"error": f"solver not ready: {verdict['state']}",
                                "solver": verdict, "chain": chain}), 409
            intake = _intake_path(body.get("intake"))
            if intake is None:
                return jsonify({"error": "the delegated lane needs \"intake\": a "
                                         ".json payload path inside the repository",
                                "chain": chain}), 400
            args += ["--intake", str(intake)]
    else:
        env = None
        args = [sys.executable, "-B", str(BASE / "run_aggregator.py"), "--latest"]
    try:
        try:        # keep the child's own words; DEVNULL hid every refusal
            (BASE / "output").mkdir(parents=True, exist_ok=True)
            sink = (BASE / "output" / "pipeline_trigger.log").open("ab")
        except OSError:
            sink = None
        try:
            proc = _sp.Popen(args, cwd=str(BASE), env=env,
                             stdout=sink or _sp.DEVNULL,
                             stderr=_sp.STDOUT if sink else _sp.DEVNULL)
        finally:
            if sink is not None:
                sink.close()
        _TRIGGER["proc"] = proc
        return jsonify({
            "message": f"Pipeline trigger started (pid {proc.pid}, lane {chain}). "
                       "Refresh Pipeline tab in a few seconds.",
            "run_id": "pending",
            "chain": chain,
            "lane": chain,
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


# ── Launch ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    import socket

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--reload", action="store_true",
                        help="Werkzeug reloader; imports the app twice")
    parser.add_argument("--force", action="store_true",
                        help="bind anyway when the port answers")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    with socket.socket() as probe:
        probe.settimeout(0.4)
        held = probe.connect_ex(("127.0.0.1", args.port)) == 0
    if held and not args.force:
        print(f"port {args.port} is already answering — a stale server is "
              f"serving old code.\n"
              f"  find it:  netstat -ano | findstr :{args.port}\n"
              f"  or run:   python app_server.py --port {args.port + 1}\n"
              f"  override: --force")
        raise SystemExit(2)
    if held:
        print(f"warning: binding {args.port} with another process answering")

    print("StructCalc — http://localhost:%d" % args.port)
    print("  /            -> landing page")
    print("  /app/        -> React footing calculator (needs: pnpm build)")
    print("  /parse       -> Lark grammar validation")
    print("  /generate/*  -> PDF binders")
    print("  /status      -> list PDFs")
    print("  /binder      -> component binder PDFs")
    print("  /tutorials   -> how-to guides for each job")
    print("  /healthz     -> dependency and output check")
    print("  /deploy-pack -> offline deploy pack (copy make_pack.py, run it)")
    print()
    print("STRUDS engine  -> start separately: uvicorn struds.web.app:app --port 8000")
    print()
    if not args.no_browser:
        threading.Thread(
            target=lambda: (time.sleep(1.2), webbrowser.open(f"http://localhost:{args.port}")),
            daemon=True,
        ).start()
    app.run(host="127.0.0.1", port=args.port, debug=args.debug,
            use_reloader=args.reload)
