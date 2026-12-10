#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app_server.py  —  Local Flask server for StructCalc PDF Generator
Serves the landing page and handles PDF generation requests.
Run: python app_server.py  → opens http://localhost:5000

1.txt connections wired here (3 of 3):
  POST /parse    — validates instruction.txt via Lark grammar before generation
  dated filenames — every output PDF carries YYYYMMDD_HHMM stamp
  /status        — lists all dated PDFs with sizes
"""
import os, sys, json, subprocess, threading, webbrowser, time
from pathlib import Path
from datetime import datetime

try:
    from flask import Flask, request, jsonify, send_file, send_from_directory
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'flask', '-q'])
    from flask import Flask, request, jsonify, send_file, send_from_directory

BASE = Path(__file__).parent
OUT  = BASE / 'RAJAT VILLA' / 'FOOTING DESIGN'
OUT.mkdir(parents=True, exist_ok=True)

# Add src/ so the struds package is importable at server start
_src = str(BASE / 'src')
if _src not in sys.path:
    sys.path.insert(0, _src)

app = Flask(__name__, static_folder=str(BASE), static_url_path='')


# ── Landing page ──────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory(str(BASE), 'structcalc_landing.html')


# ── PARSE  (1.txt Fix: validates DSL before PDF generation) ───────────────────
@app.route('/parse', methods=['POST'])
def parse_instruction():
    """
    Accepts JSON {'text': '...'} or raw body or file upload.
    Returns {'ok', 'nodes', 'errors', 'warnings'}.
    Called by the UI before Generate so grammar errors surface immediately.
    """
    if request.is_json:
        text = (request.json or {}).get('text', '')
    elif 'file' in request.files:
        text = request.files['file'].read().decode('utf-8', errors='replace')
    else:
        text = request.get_data(as_text=True)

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
def gen_binder_a():
    _patch_design_data(request.json or {})
    r = _run_script('generate_binder_a.py')
    fname = _latest_pdf('BINDER_A')
    if r['ok']:
        return jsonify({'status': 'ok', 'file': fname,
                        'size': _fsize(fname), 'log': r['log']})
    return jsonify({'status': 'error', 'log': r['log']}), 500


@app.route('/generate/binder_b', methods=['POST'])
def gen_binder_b():
    _patch_design_data(request.json or {})
    r = _run_script('generate_binder_b.py')
    fname = _latest_pdf('BINDER_B')
    if r['ok']:
        return jsonify({'status': 'ok', 'file': fname,
                        'size': _fsize(fname), 'log': r['log']})
    return jsonify({'status': 'error', 'log': r['log']}), 500


@app.route('/generate/both', methods=['POST'])
def gen_both():
    _patch_design_data(request.json or {})
    r_a = _run_script('generate_binder_a.py')
    r_b = _run_script('generate_binder_b.py')
    fa = _latest_pdf('BINDER_A')
    fb = _latest_pdf('BINDER_B')
    return jsonify({
        'status': 'ok' if (r_a['ok'] and r_b['ok']) else 'partial',
        'binder_a': {'ok': r_a['ok'], 'file': fa, 'size': _fsize(fa), 'log': r_a['log']},
        'binder_b': {'ok': r_b['ok'], 'file': fb, 'size': _fsize(fb), 'log': r_b['log']},
    })


# ── Download ──────────────────────────────────────────────────────────────────
@app.route('/download/<filename>')
def download(filename):
    safe = Path(filename).name          # prevent path traversal
    path = OUT / safe
    if path.exists() and path.suffix == '.pdf':
        return send_file(str(path), as_attachment=True, download_name=safe)
    return jsonify({'error': 'File not found'}), 404


# ── Status ────────────────────────────────────────────────────────────────────
@app.route('/status')
def status():
    files = {f.name: f.stat().st_size
             for f in sorted(OUT.glob('*.pdf'), key=lambda p: p.stat().st_mtime,
                             reverse=True)[:20]}
    return jsonify({'status': 'running', 'pdfs': files})


# ── Helpers ───────────────────────────────────────────────────────────────────
def _run_script(script_name):
    script = BASE / script_name
    if not script.exists():
        return {'ok': False, 'log': f'{script_name} not found'}
    try:
        r = subprocess.run(
            [sys.executable, '-B', str(script)],
            capture_output=True, text=True, cwd=str(BASE), timeout=180
        )
        return {'ok': r.returncode == 0, 'log': (r.stdout + r.stderr).strip() or 'OK'}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'log': 'Timeout after 180 s'}
    except Exception as e:
        return {'ok': False, 'log': str(e)}


def _latest_pdf(prefix):
    """Return name of most recently modified PDF starting with prefix."""
    matches = sorted(OUT.glob(f'{prefix}*.pdf'), key=lambda p: p.stat().st_mtime)
    return matches[-1].name if matches else f'{prefix}.pdf'


def _fsize(name):
    p = OUT / name
    return p.stat().st_size if p.exists() else 0


def _patch_design_data(data):
    if not data:
        return
    with open(BASE / '_project_override.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


# ── Launch ────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('StructCalc — http://localhost:5000')
    print('  POST /parse          — validate instruction.txt (Lark grammar)')
    print('  POST /generate/both  — build both dated PDFs')
    print('  GET  /download/<f>   — download a PDF')
    threading.Thread(target=lambda: (time.sleep(1.2),
                     webbrowser.open('http://localhost:5000')), daemon=True).start()
    app.run(host='127.0.0.1', port=5000, debug=False)
