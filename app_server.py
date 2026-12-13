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
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

try:
    from flask import Flask, jsonify, request, send_file, send_from_directory
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "flask", "-q"])
    from flask import Flask, jsonify, request, send_file, send_from_directory

BASE    = Path(__file__).parent
OUT_DIR = BASE / "RAJAT VILLA" / "FOOTING DESIGN"
DIST    = BASE / "dist"           # React build output
SRC_DIR = BASE / "src"            # React src/ for reference
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Add src/ so the struds grammar is importable
_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

app = Flask(__name__, static_folder=str(BASE), static_url_path="")


# ── Layer 2: Landing page ──────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(str(BASE), "structcalc_landing.html")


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
        text = (request.get_json() or {}).get("text", "")
    elif "file" in request.files:
        text = request.files["file"].read().decode("utf-8", errors="replace")
    else:
        text = request.get_data(as_text=True)

    if not text.strip():
        return jsonify({"ok": False, "nodes": 0, "errors": ["Empty input"], "warnings": []})

    try:
        from struds.parser import parse_safe
        from struds.ir import transform, validate_all

        tree, err = parse_safe(text)
        if err:
            return jsonify({"ok": False, "nodes": 0, "errors": [str(err)], "warnings": []})

        nodes  = transform(tree)
        diags  = validate_all(nodes)
        errors = [str(d) for d in diags if d.sev.value == "ERROR"]
        warns  = [str(d) for d in diags if d.sev.value == "WARN"]
        return jsonify({"ok": len(errors) == 0, "nodes": len(nodes),
                        "errors": errors, "warnings": warns})
    except ImportError:
        return jsonify({"ok": True, "nodes": 0, "errors": [],
                        "warnings": ["struds grammar not installed — parse skipped"]})
    except Exception as exc:
        return jsonify({"ok": False, "nodes": 0, "errors": [str(exc)], "warnings": []})


# ── PDF generation ─────────────────────────────────────────────────────────────
@app.route("/generate/binder_a", methods=["POST"])
def gen_a():
    _patch(request.get_json() or {})
    r = _run("generate_final_binder.py")   # always use the corrected binder
    f = _latest("RAJAT_VILLA_FINAL_BINDER")
    if r["ok"]:
        return jsonify({"status": "ok", "file": f, "size": _size(f), "log": r["log"]})
    return jsonify({"status": "error", "log": r["log"]}), 500


@app.route("/generate/binder_b", methods=["POST"])
def gen_b():
    _patch(request.get_json() or {})
    r = _run("generate_binder_B.py")
    f = _latest("BINDER_B")
    if r["ok"]:
        return jsonify({"status": "ok", "file": f, "size": _size(f), "log": r["log"]})
    return jsonify({"status": "error", "log": r["log"]}), 500


@app.route("/generate/both", methods=["POST"])
def gen_both():
    _patch(request.get_json() or {})
    r_a = _run("generate_final_binder.py")
    r_b = _run("generate_binder_B.py")
    fa  = _latest("RAJAT_VILLA_FINAL_BINDER")
    fb  = _latest("BINDER_B")
    return jsonify({
        "status": "ok" if (r_a["ok"] and r_b["ok"]) else "partial",
        "binder_a": {"ok": r_a["ok"], "file": fa, "size": _size(fa), "log": r_a["log"]},
        "binder_b": {"ok": r_b["ok"], "file": fb, "size": _size(fb), "log": r_b["log"]},
    })


# ── Download & status ──────────────────────────────────────────────────────────
@app.route("/download/<filename>")
def download(filename):
    safe = Path(filename).name
    path = OUT_DIR / safe
    if path.exists() and path.suffix == ".pdf":
        return send_file(str(path), as_attachment=True, download_name=safe)
    return jsonify({"error": "not found"}), 404


@app.route("/status")
def status():
    pdfs = {
        f.name: f.stat().st_size
        for f in sorted(OUT_DIR.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]
    }
    return jsonify({"status": "running", "pdfs": pdfs})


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
    p = BASE / script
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
    hits = sorted(OUT_DIR.glob(f"{prefix}*.pdf"), key=lambda p: p.stat().st_mtime)
    return hits[-1].name if hits else f"{prefix}.pdf"


def _size(name: str) -> int:
    p = OUT_DIR / name
    return p.stat().st_size if p.exists() else 0


def _patch(data: dict) -> None:
    if not data:
        return
    with open(BASE / "_project_override.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ── Launch ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("StructCalc — http://localhost:5000")
    print("  /            → landing page")
    print("  /app/        → React footing calculator (needs: pnpm build)")
    print("  /parse       → Lark grammar validation")
    print("  /generate/*  → PDF binders")
    print("  /status      → list PDFs")
    print("  /deploy-pack → offline deploy pack (copy make_pack.py, run it)")
    print()
    print("STRUDS engine  → start separately: uvicorn struds.web.app:app --port 8000")
    print()
    threading.Thread(
        target=lambda: (time.sleep(1.2), webbrowser.open("http://localhost:5000")),
        daemon=True,
    ).start()
    app.run(host="127.0.0.1", port=5000, debug=False)
