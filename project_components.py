"""Persistent draft component register for the local project."""
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4

LOCK = Lock()


def read(path):
    if not path.exists():
        return {"project": "design-projects/rajat-villa/input", "components": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, project):
    project["updated_utc"] = datetime.now(UTC).isoformat()
    payload = json.dumps(project, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        file.write(payload)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def strap_required(kind, inputs, result):
    return (kind == "eccentric_footing" and inputs.get("position", "center") != "center"
            and result.get("checks", {}).get("bearing_ok") is False)


def add(path, kind, mark, inputs, result):
    with LOCK:
        project = read(path)
        if any(item["kind"] == kind and item["mark"].casefold() == mark.casefold()
               for item in project["components"]):
            return None
        entry = {
            "id": f"CMP-{uuid4().hex}", "kind": kind, "mark": mark,
            "added_utc": datetime.now(UTC).isoformat(), "inputs": inputs, "result": result,
            "feasible": result.get("feasible"),
            "strap_required": strap_required(kind, inputs, result),
        }
        project["components"].append(entry)
        save(path, project)
        return entry


def remove(path, identifier):
    with LOCK:
        project = read(path)
        entries = project["components"]
        project["components"] = [item for item in entries if item["id"] != identifier]
        if len(entries) == len(project["components"]):
            return False
        save(path, project)
        return True


def draft_binder(entries, code, destination):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
    from xml.sax.saxutils import escape

    styles = getSampleStyleSheet()
    margin = 15 * mm
    width = landscape(A4)[0] - 2 * margin - 12
    doc = SimpleDocTemplate(str(destination), pagesize=landscape(A4),
                            topMargin=margin, bottomMargin=margin,
                            leftMargin=margin, rightMargin=margin,
                            title=f"Draft component register {code}")
    rows = [["Mark", "Component", "Review status"]]
    for entry in entries:
        status = "Review required" if entry["feasible"] is not True else "Checks passed"
        if entry["strap_required"]:
            status += " / strap review"
        rows.append([entry["mark"], entry["kind"].replace("_", " "), status])
    table = LongTable(rows, colWidths=[width * .2, width * .4, width * .4], repeatRows=1)
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .5, colors.black),
                              ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    story = [Paragraph(f"Draft component register {code}", styles["Title"]), table]
    if code == "A":
        for entry in entries:
            story.extend([Spacer(1, 8),
                          Paragraph(escape(entry["mark"]), styles["Heading2"])])
            for key, value in entry["result"].get("checks", {}).items():
                story.append(Paragraph(escape(f"{key}: {value}"), styles["BodyText"]))
    doc.build(story)
