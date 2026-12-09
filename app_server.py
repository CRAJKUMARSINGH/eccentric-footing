#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app_server.py  —  Local Flask server for StructCalc PDF Generator
Serves the landing page and handles PDF generation requests.
Run: python app_server.py
Then open: http://localhost:5000
"""
import os, sys, json, subprocess, threading, webbrowser, time
from pathlib import Path

try:
    from flask import Flask, request, jsonify, send_file, send_from_directory
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'flask', '-q'])
    from flask import Flask, request, jsonify, send_file, send_from_directory

BASE = Path(__file__).parent
OUT  = BASE / 'RAJAT VILLA' / 'FOOTING DESIGN'
OUT.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, static_folder=str(BASE), static_url_path='')

# ── Serve landing page ────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory(str(BASE), 'structcalc_landing.html')

# ── Generate Binder A ─────────────────────────────────────────────────────────
@app.route('/generate/binder_a', methods=['POST'])
def gen_binder_a():
    data = request.json or {}
    _patch_design_data(data)
    result = _run_script('generate_binder_a.py')
    if result['ok']:
        return jsonify({'status': 'ok', 'file': 'BINDER_A_CALCULATIONS.pdf',
                        'size': _fsize('BINDER_A_CALCULATIONS.pdf'),
                        'log': result['log']})
    return jsonify({'status': 'error', 'log': result['log']}), 500

# ── Generate Binder B ─────────────────────────────────────────────────────────
@app.route('/generate/binder_b', methods=['POST'])
def gen_binder_b():
    data = request.json or {}
    _patch_design_data(data)
    result = _run_script('generate_binder_b.py')
    if result['ok']:
        return jsonify({'status': 'ok', 'file': 'BINDER_B_SCHEDULES_DRAWINGS.pdf',
                        'size': _fsize('BINDER_B_SCHEDULES_DRAWINGS.pdf'),
                        'log': result['log']})
    return jsonify({'status': 'error', 'log': result['log']}), 500

# ── Generate both ─────────────────────────────────────────────────────────────
@app.route('/generate/both', methods=['POST'])
def gen_both():
    data = request.json or {}
    _patch_design_data(data)
    r_a = _run_script('generate_binder_a.py')
    r_b = _run_script('generate_binder_b.py')
    ok = r_a['ok'] and r_b['ok']
    return jsonify({
        'status': 'ok' if ok else 'partial',
        'binder_a': {'ok': r_a['ok'], 'size': _fsize('BINDER_A_CALCULATIONS.pdf'), 'log': r_a['log']},
        'binder_b': {'ok': r_b['ok'], 'size': _fsize('BINDER_B_SCHEDULES_DRAWINGS.pdf'), 'log': r_b['log']},
    })

# ── Download PDFs ─────────────────────────────────────────────────────────────
@app.route('/download/<filename>')
def download(filename):
    safe = Path(filename).name   # prevent path traversal
    path = OUT / safe
    if path.exists() and path.suffix == '.pdf':
        return send_file(str(path), as_attachment=True, download_name=safe)
    return jsonify({'error': 'File not found'}), 404

# ── Health check ──────────────────────────────────────────────────────────────
@app.route('/status')
def status():
    files = {f.name: f.stat().st_size for f in OUT.glob('BINDER_*.pdf')}
    return jsonify({'status': 'running', 'pdfs': files})

# ── Helpers ───────────────────────────────────────────────────────────────────
def _run_script(script_name):
    """Run a generation script and capture output."""
    script = BASE / script_name
    if not script.exists():
        return {'ok': False, 'log': f'{script_name} not found'}
    try:
        r = subprocess.run(
            [sys.executable, '-B', str(script)],
            capture_output=True, text=True, cwd=str(BASE), timeout=120
        )
        log = (r.stdout + r.stderr).strip()
        return {'ok': r.returncode == 0, 'log': log or 'OK'}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'log': 'Timeout after 120 s'}
    except Exception as e:
        return {'ok': False, 'log': str(e)}

def _fsize(name):
    p = OUT / name
    return p.stat().st_size if p.exists() else 0

def _patch_design_data(data):
    """
    If the POST body contains project overrides (project_name, sbc, fck, fy etc.)
    write them into a temporary override JSON that design_data.py picks up.
    Currently a no-op stub — extend for multi-project support.
    """
    if not data:
        return
    override_path = BASE / '_project_override.json'
    with open(override_path, 'w') as f:
        json.dump(data, f, indent=2)

# ── Launch ────────────────────────────────────────────────────────────────────
def _open_browser():
    time.sleep(1.2)
    webbrowser.open('http://localhost:5000')

if __name__ == '__main__':
    print('StructCalc PDF Generator — starting on http://localhost:5000')
    print('Press Ctrl+C to stop.')
    t = threading.Thread(target=_open_browser, daemon=True)
    t.start()
    app.run(host='127.0.0.1', port=5000, debug=False)
