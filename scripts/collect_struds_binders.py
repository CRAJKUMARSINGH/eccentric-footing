"""Collect STRUDS HTML reports and DXF drawings into indexed, printable binders."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from __future__ import annotations

import argparse
from base64 import b64decode
from contextlib import contextmanager
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf
import pymupdf as pdf
import websocket

ROOT = Path(__file__).resolve().parent.parent
TITLE = "STRUDS HTML Collection"
A4_WIDTH, A4_HEIGHT = (297 * 72 / 25.4, 210 * 72 / 25.4)
MARGIN = 15 * 72 / 25.4
PRINT_CSS = """
@media print {
  @page { size: A4 landscape; margin: 15mm; }
  html, body { width: auto !important; margin: 0 !important; overflow: visible !important; max-width: none !important; }
  * { color: black !important; background-color: white !important; background-image: none !important;
      border-color: black !important; box-shadow: none !important; text-shadow: none !important; }
  svg, img { filter: grayscale(1) contrast(200); }
  main, section, article, .container, .wrap { max-width: 100% !important; }
  table { max-width: 100% !important; }
  img, svg { max-width: 100% !important; height: auto !important; }
  thead { display: table-header-group; }
  h1, h2, h3 { break-after: avoid; }
}
"""


def natural_key(path):
    return [int(part) if part.isdigit() else part.casefold()
            for part in re.split(r"(\d+)", path.as_posix())]


def files(root, extensions):
    return sorted(
        (path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in extensions),
        key=lambda path: natural_key(path.relative_to(root)),
    )


def chrome_path():
    candidates = [shutil.which("chrome"), shutil.which("msedge")]
    for directory in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)")):
        if directory:
            candidates.extend(Path(directory) / name for name in (
                "Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"
            ))
    return next((str(candidate) for candidate in candidates if candidate and Path(candidate).is_file()), None)


@contextmanager
def browser(executable):
    with tempfile.TemporaryDirectory(prefix="struds-binder-", ignore_cleanup_errors=True) as folder:
        process = subprocess.Popen(
            [executable, "--headless", "--no-first-run", "--disable-background-networking",
             "--remote-debugging-port=0", f"--user-data-dir={folder}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        socket = None
        try:
            active = Path(folder) / "DevToolsActivePort"
            for _ in range(100):
                if active.is_file():
                    break
                if process.poll() is not None:
                    raise RuntimeError("Browser exited before starting the print session")
                time.sleep(0.1)
            port = int(active.read_text().splitlines()[0])
            with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                target = next(item for item in json.load(response) if item["type"] == "page")
            socket = websocket.create_connection(target["webSocketDebuggerUrl"],
                                                 timeout=30, suppress_origin=True)
            message_id = 0

            def call(method, **params):
                nonlocal message_id
                message_id += 1
                socket.send(json.dumps(dict(id=message_id, method=method, params=params)))
                while True:
                    reply = json.loads(socket.recv())
                    if reply.get("id") == message_id:
                        if "error" in reply:
                            raise RuntimeError(f"{method}: {reply['error']}")
                        return reply["result"]

            call("Network.enable")
            call("Network.setBlockedURLs", urls=["http://*", "https://*"])
            yield call
        finally:
            if socket:
                try:
                    socket.send(json.dumps({"id": 1_000_001, "method": "Browser.close"}))
                    process.wait(timeout=5)
                except (websocket.WebSocketException, subprocess.TimeoutExpired, OSError):
                    pass
                finally:
                    socket.close()
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


def print_html(call, path):
    uri = path.resolve().as_uri()
    call("Page.navigate", url=uri)
    for _ in range(200):
        status = call("Runtime.evaluate",
                      expression="document.readyState === 'complete' && location.href",
                      returnByValue=True)
        if status["result"].get("value") == uri:
            break
        time.sleep(0.05)
    else:
        raise RuntimeError(f"HTML report did not finish loading: {path}")
    call("Emulation.setEmulatedMedia", media="print")
    injection = f"document.head.appendChild(document.createElement('style')).textContent={json.dumps(PRINT_CSS)}"
    call("Runtime.evaluate", expression=injection)
    dimensions = call("Runtime.evaluate", expression="document.documentElement.scrollWidth",
                      returnByValue=True)
    available_pixels = (A4_WIDTH - 2 * MARGIN) / 72 * 96
    report_pixels = dimensions["result"]["value"]
    scale = min(1.0, available_pixels / report_pixels) if report_pixels else 1.0
    printed = call("Page.printToPDF", landscape=True, paperWidth=210 / 25.4,
                   paperHeight=297 / 25.4, marginTop=15 / 25.4, marginBottom=15 / 25.4,
                   marginLeft=15 / 25.4, marginRight=15 / 25.4,
                   preferCSSPageSize=True, printBackground=False, scale=max(0.1, scale))
    return b64decode(printed["data"])


def write_binder(path, title, subtitle, sources):
    """Merge source PDFs, adding click-through index entries and continuous folios."""
    per_page = 24
    parts = list(sources)
    index_pages = max(1, (len(parts) + per_page - 1) // per_page)
    entries = []
    with pdf.open() as binder:
        for _ in range(index_pages):
            binder.new_page(width=A4_WIDTH, height=A4_HEIGHT)
        for label, payload in parts:
            page_number = len(binder)
            with pdf.open(stream=payload, filetype="pdf") as source:
                if not len(source):
                    raise ValueError(f"No pages rendered for {label}")
                binder.insert_pdf(source)
            entries.append((label, page_number, len(binder) - page_number))
        binder.set_toc([[1, "Index", 1], *[[1, label, page+1] for label, page, _ in entries]])
        for index in range(index_pages):
            page = binder[index]
            page.insert_text((MARGIN, MARGIN + 12), "STRUDS DESIGN AUTOMATION  /  DOCUMENT COLLECTION", fontsize=10)
            page.insert_text((MARGIN, 87), title, fontsize=27, fontname="hebo")
            page.insert_text((MARGIN, 114), subtitle, fontsize=10)
            page.insert_text((MARGIN, 155), "SOURCE REPORT OR DRAWING", fontsize=9, fontname="hebo")
            page.insert_text((A4_WIDTH-MARGIN-55, 155), "PAGE", fontsize=9, fontname="hebo")
            for row, (label, start, count) in enumerate(entries[index*per_page:(index+1)*per_page]):
                y = 176 + row*15
                page.draw_line((MARGIN, y+4), (A4_WIDTH-MARGIN, y+4), color=(0,0,0), width=.4)
                page.insert_text((MARGIN, y), label, fontsize=9)
                span = str(start+1) if count == 1 else f"{start+1}-{start+count}"
                page.insert_text((A4_WIDTH-MARGIN-55, y), span, fontsize=9)
                page.insert_link({"kind": pdf.LINK_GOTO, "from": pdf.Rect(MARGIN, y-11, A4_WIDTH-MARGIN, y+4),
                                  "page": start})
        binder.set_metadata({"title": title, "subject": subtitle})
        temp = path.with_suffix(".tmp.pdf")
        binder.save(temp, garbage=4, deflate=True)
    temp.replace(path)
    return entries


def drawing_pdf(path):
    doc = ezdxf.readfile(path)
    settings = config.Configuration(color_policy=config.ColorPolicy.BLACK,
                                    background_policy=config.BackgroundPolicy.WHITE)
    for space in doc.layouts:
        if not len(space):
            continue
        backend = pymupdf.PyMuPdfBackend()
        Frontend(RenderContext(doc), backend, config=settings).draw_layout(space)
        plot = backend.get_pdf_bytes(layout.Page(297, 210, margins=layout.Margins.all(15)))
        yield f"{path.name} | {space.name}", plot


def collect_dxf(source_dir, output):
    drawings = files(source_dir, {".dxf"})
    if not drawings:
        raise ValueError(f"No DXFs found in {source_dir}")
    raw = output / "DXF Drawings"
    raw.mkdir(exist_ok=True)
    entries, plots = [], []
    for path in drawings:
        relative = path.relative_to(source_dir)
        target = raw / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.resolve() != target.resolve():
            shutil.copy2(path, target)
        page_data = list(drawing_pdf(target))
        if not page_data:
            raise ValueError(f"DXF contains no drawings: {relative}")
        entries.append((relative, sha256(target.read_bytes()).hexdigest()))
        plots.extend((f"{relative.parent.as_posix()}/{label}" if relative.parent != Path('.') else label,
                      data) for label, data in page_data)
    inventory = raw / "Drawing Index.html"
    rows = "".join(f'<li><a href="{escape(relative.as_posix())}">{escape(relative.as_posix())}</a>'
                   f"<br><small>SHA-256 {digest}</small></li>" for relative, digest in entries)
    inventory.write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>DXF index</title>'
        f'<h1>STRUDS DXF Drawing Index</h1><p>{len(entries)} source drawings</p><ol>{rows}</ol></html>',
        encoding="utf-8",
    )
    with ZipFile(output / "STRUDS DXF Drawing Collection.zip", "w", ZIP_DEFLATED) as archive:
        archive.write(inventory, inventory.name)
        for relative, _ in entries:
            archive.write(raw / relative, relative.as_posix())
    write_binder(output / "STRUDS DXF Print Binder.pdf", "STRUDS DXF Print Binder",
                 "A4 landscape | 15 mm margins | black linework | fit to page", plots)
    print(f"{len(entries)} DXFs, {len(plots)} indexed print sheets")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--html-dir", type=Path, action="append", default=[])
    cli.add_argument("--dxf-dir", type=Path)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--chrome", default=None)
    cli.add_argument("--html-order", metavar="N,N,...",
                     help="print only these inventory serials, in the given order")
    args = cli.parse_args()
    if not (args.html_dir or args.dxf_dir):
        cli.error("select --html-dir, --dxf-dir, or both")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.html_dir:
        reports = []
        for directory in args.html_dir:
            html_files = files(directory, {".html", ".htm"})
            if not html_files:
                cli.error(f"no HTML files in {directory}")
            reports.extend((f"{directory.name}/{path.relative_to(directory).as_posix()}", path)
                           for path in html_files)
        inventory = [
            {"serial": serial, "source": label}
            for serial, (label, _) in enumerate(reports, 1)
        ]
        (args.output / "HTML Report Inventory.json").write_text(
            json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if args.html_order is not None:
            try:
                order = [int(part) for part in args.html_order.split(",")]
            except ValueError:
                cli.error("--html-order accepts comma-separated serial numbers")
            if len(set(order)) != len(order) or any(i < 1 or i > len(reports) for i in order):
                cli.error(f"--html-order requires unique serials from 1 to {len(reports)}")
            reports = [reports[i - 1] for i in order]
        executable = args.chrome or chrome_path()
        if not executable:
            cli.error("Chrome or Edge is required to print HTML. Provide --chrome if needed.")
        with browser(executable) as call:
            entries = write_binder(args.output / "STRUDS HTML Collection.pdf", TITLE,
                                   "A4 landscape | site archive and separately identified tutorial reports",
                                   ((label, print_html(call, path)) for label, path in reports))
        print(f"{len(entries)} HTML reports, {sum(item[2] for item in entries)} report pages")
    if args.dxf_dir:
        collect_dxf(args.dxf_dir, args.output)


if __name__ == "__main__":
    main()
