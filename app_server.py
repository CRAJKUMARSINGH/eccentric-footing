#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app_server.py  —  Local Flask server for StructCalc PDF Generator
Serves the landing page and handles PDF generation requests.
Run: python app_server.py  → opens http://localhost:5000

1.txt connections wired here (3 of 3):
  POST /parse    — validates instruction.txt via Lark grammar before generation
  /generate/*   — reports the footing issue hold
  /status        — lists all dated PDFs with sizes
"""
import sys, threading, webbrowser, time
from pathlib import Path

from flask import Flask, request, jsonify, send_file, send_from_directory

from rajat_project import ISSUE_HOLD, project_review

BASE = Path(__file__).resolve().parent
OUT  = BASE / 'RAJAT VILLA' / 'FOOTING DESIGN'
COLLECTIONS = BASE / "output" / "STRUDS Collections"
COLLECTION_FILENAMES = {
    "STRUDS HTML Collection.pdf",
    "STRUDS DXF Drawing Collection.zip",
    "STRUDS DXF Print Binder.pdf",
}


# Add src/ so the struds package is importable at server start
_src = str(BASE / 'src')
if _src not in sys.path:
    sys.path.insert(0, _src)

app = Flask(__name__, static_folder=None)
app.json.sort_keys = False
FOOTING_HOLD = ISSUE_HOLD

# ── Landing page ──────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory(str(BASE), 'structcalc_landing.html')


@app.get("/calculator/")
def calculator():
    return send_from_directory(str(BASE), "footing_calculator.html")


@app.get("/design/")
def design():
    return send_from_directory(str(BASE), "components.html")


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


@app.get("/new-project")
def new_project():
    return send_from_directory(BASE, "new_project.html")


@app.post("/new-project")
def import_project():
    from project_intake import prepare_project

    if request.content_length and request.content_length > 21 * 1024 * 1024:
        return jsonify(error="Upload a workbook no larger than 20 MiB."), 413
    workbook = request.files.get("workbook")
    if workbook is None or Path(workbook.filename).suffix.lower() != ".xlsx":
        return jsonify(error="Choose an .xlsx workbook."), 400
    upload = workbook.read(20 * 1024 * 1024 + 1)
    if len(upload) > 20 * 1024 * 1024:
        return jsonify(error="Upload a workbook no larger than 20 MiB."), 413
    try:
        return jsonify(prepare_project(upload, request.form))
    except ImportError:
        return jsonify(error="Install workbook support with pip install -e .[collections]."), 503
    except ValueError as exc:
        return jsonify(error=str(exc)), 422


@app.get("/project")
def project():
    try:
        return jsonify(project_review())
    except (OSError, ValueError) as exc:
        return jsonify(error=str(exc)), 422


@app.get("/staad")
def staad():
    """Offline OpenSTAAD preflight: STAAD install + model summary (no COM)."""
    from struds.staad_openstaad import preflight
    from rajat_project import FIXED_MODEL
    return jsonify(preflight(FIXED_MODEL))


@app.get("/components")
def components():
    """List the available component designers (name -> description)."""
    from struds.components import REGISTRY
    return jsonify({name: desc for name, (_fn, desc) in REGISTRY.items()})


@app.post("/component/<name>")
def component(name):
    """Design component ``name`` from a JSON body of parameters."""
    from struds.components import REGISTRY
    if name not in REGISTRY:
        return jsonify(error=f"Unknown component {name!r}", available=sorted(REGISTRY)), 404
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = {}
    try:
        return jsonify(REGISTRY[name][0](**payload))
    except TypeError as exc:
        return jsonify(error=str(exc)), 400
    except ValueError as exc:
        return jsonify(error=str(exc)), 422


@app.get("/sample-instructions")
def sample_instructions():
    return send_from_directory(BASE / "fixtures", "sample_valid.txt", mimetype="text/plain")


# ── PARSE  (1.txt Fix: validates DSL before PDF generation) ───────────────────
@app.route('/parse', methods=['POST'])
def parse_instruction():
    """
    Accepts JSON {'text': '...'} or raw body or file upload.
    Returns {'ok', 'nodes', 'errors', 'warnings'}.
    Called by the UI before Generate so grammar errors surface immediately.
    """
    if request.is_json:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not isinstance(payload.get('text'), str):
            return jsonify(ok=False, nodes=0, errors=['Expected a JSON text string'], warnings=[]), 400
        text = payload['text']
    elif 'file' in request.files:
        text = request.files['file'].read().decode('utf-8', errors='replace')
    else:
        text = request.get_data(as_text=True)

    text = text.removeprefix('\ufeff')
    if not text.strip():
        return jsonify({'ok': False, 'nodes': 0,
                        'errors': ['Empty input'], 'warnings': []})
    try:
        from struds.parser import parse_safe
        from struds.ir import transform, validate_all
        tree, err = parse_safe(text)
        if err:
            return jsonify({'ok': False, 'nodes': 0,
                            'errors': [str(err)], 'warnings': []})
        nodes = transform(tree)
        diags = validate_all(nodes)
        errors   = [str(d) for d in diags if d.sev.value == 'ERROR']
        warnings = [str(d) for d in diags if d.sev.value == 'WARN']
        return jsonify({'ok': len(errors) == 0, 'nodes': len(nodes),
                        'errors': errors, 'warnings': warnings})
    except Exception as e:
        return jsonify({'ok': False, 'nodes': 0,
                        'errors': [f'Internal: {e}'], 'warnings': []})


# ── Generate ──────────────────────────────────────────────────────────────────
@app.route('/generate/binder_a', methods=['POST'])
@app.route('/generate/binder_b', methods=['POST'])
@app.route('/generate/both', methods=['POST'])
def generation_on_hold():
    if FOOTING_HOLD:
        return jsonify(status='blocked', log=FOOTING_HOLD), 409
    return jsonify(status='released',
                   log='Construction issue released. Run the generators to produce PDFs.',
                   generation_hold=FOOTING_HOLD)


# ── Download ──────────────────────────────────────────────────────────────────
@app.route('/download/<filename>')
def download(filename):
    safe = Path(filename).name          # prevent path traversal
    path = OUT / safe
    if path.is_file() and path.suffix.lower() == '.pdf':
        return send_file(str(path), as_attachment=True, download_name=safe)
    return jsonify({'error': 'File not found'}), 404


@app.get("/collections/<filename>")
def download_collection(filename):
    if filename not in COLLECTION_FILENAMES:
        return jsonify(error="Collection not found"), 404
    return send_from_directory(COLLECTIONS, filename, as_attachment=True)


# ── Status ────────────────────────────────────────────────────────────────────
@app.route('/status')
def status():
    files = {f.name: f.stat().st_size
             for f in sorted(OUT.glob('*.pdf'), key=lambda p: p.stat().st_mtime,
                             reverse=True)[:20]}
    return jsonify(status='running', pdfs=files, generation_hold=FOOTING_HOLD)


# ── Launch ────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('StructCalc — http://localhost:5000')
    print('  POST /parse          — validate instruction.txt (Lark grammar)')
    print('  POST /generate/both  — report the footing issue hold')
    print('  GET  /download/<f>   — download a PDF')
    threading.Thread(target=lambda: (time.sleep(1.2),
                     webbrowser.open('http://localhost:5000')), daemon=True).start()
    app.run(host='127.0.0.1', port=5000, debug=False)
