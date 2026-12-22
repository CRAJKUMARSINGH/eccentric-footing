"""Supplementary rectangular eccentric-pad geometry. Paper coordinates in mm, Y down."""
import io
import math
import re
from zipfile import ZIP_DEFLATED, ZipFile

PT = 72 / 25.4
MARGIN = 15
VIEWS = ("01  PLAN", "02  SECTION A-A", "03  SECTION B-B", "04  FRONT ELEVATION")


def number(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def validate(r):
    if not isinstance(r, dict) or not re.fullmatch(r"[A-Za-z0-9_-]{1,16}", str(r.get("mark", ""))):
        raise ValueError("Supply a unique footing mark of up to 16 letters, digits, underscores or hyphens.")
    for key in ("mark", "project", "revision"):
        if not isinstance(r.get(key), str) or not re.fullmatch(r"[ -~]{1,24}", r[key]) or not r[key].strip():
            raise ValueError(f"Invalid {key}. Use 1-24 printable ASCII characters.")
    for key in ("length", "width", "depth", "column_x", "column_y", "left", "front", "cover"):
        v = r.get(key)
        if type(v) not in (float, int) or not math.isfinite(v) or v < 0 or v > 10000 or round(v, 3) != v:
            raise ValueError(f"Invalid {key} in mm. Use at most three decimal places.")
        if key not in ("left", "front") and not v:
            raise ValueError(f"Missing positive {key}.")
    if r["depth"] <= 2 * r["cover"]:
        raise ValueError("Section too shallow for recorded cover.")
    for key in ("links",):
        if not isinstance(r.get(key, ""), str) or not re.fullmatch(r"[ -~]{0,30}", r.get(key, "")):
            raise ValueError(f"Invalid {key}. Use up to 30 printable characters.")
    if r.get("profile") != "flat":
        raise ValueError("Only uniform-depth rectangular pads are supported. Supply a separate detail.")
    x, y = r["left"], r["front"]
    right = round(r["length"] - x - r["column_x"], 3)
    rear = round(r["width"] - y - r["column_y"], 3)
    if min(right, rear) < 0:
        raise ValueError("Column extends outside pad.")
    if right == x and rear == y:
        raise ValueError("Concentric pad supplied to eccentric detail tool.")
    mesh(r)
    return right, rear


def mesh(r):
    """Bar centre coordinates measured from the front and left pad faces."""
    layers = []
    cover = r["cover"]
    bottom = cover
    for axis, transverse in (("x", r["width"]), ("y", r["length"])):
        data = r.get("mesh_" + axis)
        if not isinstance(data, dict):
            raise ValueError(f"Provide the bottom {axis.upper()} reinforcement schedule.")
        count, dia, scheduled = (data.get(k) for k in ("count", "diameter", "pitch"))
        if type(count) is not int or not 2 <= count <= 300 or any(
            type(v) not in (int, float) or not 0 < v <= 10000 for v in (dia, scheduled)
        ):
            raise ValueError("Invalid reinforcement count, diameter or scheduled pitch.")
        pitch = (transverse-2*cover-dia)/(count-1)
        if pitch <= dia or bottom+dia > r["depth"]-cover:
            raise ValueError("Bar layout conflicts with cover or overlaps. Review the schedule.")
        centres = [cover+dia/2+i*pitch for i in range(count)]
        layers.append((centres, bottom+dia/2, dia, pitch))
        bottom += dia
    return layers


class Sheet:
    """One source of linework for PDF and true-size millimetre DXF."""
    def __init__(self, page, scale):
        self.page = page
        self.scale = scale
        self.ops = []
        self.shape = page.new_shape()

    def line(self, x, y, u, v, width=0.2, layer="DETAIL"):
        self.ops.append((layer, x, y, u, v, width))
        gray = 0.62 if layer == "HATCH" else 0.34 if layer.startswith("PLAN-") else 0
        self.shape.draw_line((x * PT, y * PT), (u * PT, v * PT))
        self.shape.finish(width=width * PT, color=(gray,) * 3)

    def bar(self, x, y, radius, axis):
        self.ops.append(("BAR-"+axis, x, y, radius))
        self.shape.draw_circle((x * PT, y * PT), radius * PT)
        self.shape.finish(color=None, fill=(0, 0, 0))

    def commit(self):
        self.shape.commit()

    def box(self, x, y, w, h, pen=0.35, layer="CONCRETE"):
        self.line(x, y, x+w, y, pen, layer)
        self.line(x+w, y, x+w, y+h, pen, layer)
        self.line(x+w, y+h, x, y+h, pen, layer)
        self.line(x, y+h, x, y, pen, layer)

    def label(self, x, y, text, size=2.8, bold=False, middle=False, limit=174):
        width = len(text) * size * 0.6
        if width > limit + 0.001:
            size = limit / (len(text) * 0.6)
            width = limit
        if size < 2.4:
            raise ValueError(f"Label too long for A4. Shorten {text!r}.")
        if middle:
            x -= width / 2
        self.page.insert_text((x * PT, y * PT), text, fontname="cobo" if bold else "cour",
                              fontsize=size * PT)
        self.ops.append(("TEXT", x, y, text, size))

    def dim(self, x, y, span, value, vertical=False):
        end_x, end_y = (x, y+span) if vertical else (x+span, y)
        self.line(x, y, end_x, end_y, 0.16, "DIMS")
        for a, b in ((x, y), (end_x, end_y)):
            self.line(a-1, b+1, a+1, b-1, 0.22, "DIMS")
        if vertical:
            self.label(x-6, y+span/2+1, number(value), middle=True, limit=9)
        else:
            self.label(x+span/2, y+4, number(value), middle=True)

    def dxf(self):
        import ezdxf
        drawing = ezdxf.new("R2010", units=ezdxf.units.MM)
        m = drawing.modelspace()
        for layer in sorted({op[0] for op in self.ops}):
            drawing.layers.add(layer)
        def xy(x, y):
            return (x*self.scale, (297-y)*self.scale)
        for layer, x, y, *args in self.ops:
            if layer.startswith("BAR-"):
                m.add_circle(xy(x,y), args[0]*self.scale, dxfattribs={"layer": layer})
            elif layer == "TEXT":
                text, size = args
                m.add_text(text, height=size*self.scale*0.62,
                           dxfattribs={"layer": layer}).set_placement(xy(x, y))
            else:
                u, v, pen = args
                m.add_line(xy(x, y), xy(u, v), dxfattribs={"layer": layer, "lineweight":
                    min((13, 15, 18, 20, 25, 30, 35, 40, 50), key=lambda n: abs(n-pen*100))})
        drawing.set_modelspace_vport(height=297*self.scale, center=xy(105, 148.5))
        out = io.StringIO()
        drawing.write(out)
        return out.getvalue().encode("ascii")


def draw(page, r):
    right, rear = validate(r)
    length, width, depth = r["length"], r["width"], r["depth"]
    cx, cy = r["column_x"], r["column_y"]
    scale = next((n for n in (10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200)
                  if max(length, width)/n <= 66 and depth/n <= 32), None)
    if scale is None or min(cx, cy, depth)/scale < 3:
        raise ValueError("A4 cannot show these proportions legibly. Review the detail.")
    s = Sheet(page, scale)
    line, label = s.line, s.label
    # Outside edge of the frame is exactly 15 mm from every trimmed edge.
    s.box(15.2, 15.2, 179.6, 266.6, 0.4, "FRAME")
    for yy in (32, 136, 201, 260):
        line(15.2, yy, 194.8, yy, 0.3, "FRAME")
    for xx, lo, hi in ((115, 32, 136), (105, 136, 201), (115, 201, 260)):
        line(xx, lo, xx, hi, 0.22, "FRAME")
    label(19, 22, r["project"]+"  /  "+r["mark"], 4.2, True, limit=115)
    label(19, 28, "ECCENTRIC FOOTING  /  REINFORCEMENT REVIEW", 3.1)
    label(138, 22, "REV "+r["revision"], 3.1, True, limit=53)
    label(138, 28, f"A4  /  1:{scale}  /  mm", 3)
    label(19, 39, VIEWS[0]+"   +X RIGHT   +Y UP", 3.1, True)
    w, h, d = length/scale, width/scale, depth/scale
    x, y = 69-w/2, 83-h/2
    a, b = x+r["left"]/scale, y+rear/scale
    p, q = cx/scale, cy/scale
    s.box(x, y, w, h)
    bars = mesh(r)
    cover = r["cover"]/scale
    for u in bars[0][0]:
        line(x+cover, y+h-u/scale, x+w-cover, y+h-u/scale, 0.19, "PLAN-X")
    for u in bars[1][0]:
        line(x+u/scale, y+cover, x+u/scale, y+h-cover, 0.19, "PLAN-Y")
    s.box(a, b, p, q, 0.5, "COLUMN")
    for i in range(1, math.ceil((p+q)/2)):
        t = i*2
        line(a+max(0,t-q), b+min(q,t), a+min(p,t), b+max(0,t-p), 0.13, "HATCH")
    # Cutting planes through the actual column centre.
    ax, ay = a+p/2, b+q/2
    for start, stop, vertical in ((x-4, x+w+4, False), (y-4, y+h+4, True)):
        v = start
        while v < stop:
            end = min(v+3, stop)
            if vertical:
                line(ax,v,ax,end,0.18,"CUT")
            else:
                line(v,ay,end,ay,0.18,"CUT")
            v += 4
    for u in (x-6, x+w+6):
        label(u, ay+1, "A", 3, True, True)
    for v in (y-5, y+h+7):
        label(ax, v, "B", 3, True, True)
    s.dim(x, 126, w, length)
    s.dim(28, y, h, width, True)
    for u in (x,x+w):
        line(u,y+h+1,u,127,0.13,"DIMS")
    for v in (y,y+h):
        line(27,v,x-1,v,0.13,"DIMS")
    label(119, 39, "SETTING OUT  /  FACE TO FACE", 3.2, True)
    for i, (key, value) in enumerate((
        ("Pad X / Y", f"{number(length)} / {number(width)}"),
        ("Column X / Y", f"{number(cx)} / {number(cy)}"),
        ("Depth", number(depth)), ("Cover", number(r["cover"])),
        ("Left  / -X", number(r["left"])), ("Right / +X", number(right)),
        ("Front / -Y", number(r["front"])), ("Rear  / +Y", number(rear)),
        ("Offset X", number((r["left"]-right)/2)), ("Offset Y", number((r["front"]-rear)/2)),
    )):
        yy = 47+i*7.3
        label(119, yy, key)
        label(148, yy, value, 3.0, True, limit=42)
        line(119, yy+2, 190, yy+2, 0.13, "FRAME")
    label(119, 123, "Offsets from pad centre to column.")
    label(119, 129, "Front view looks along +Y.")
    for idx, (mid, base, span, off, col, name) in enumerate((
        (66, 187, w, r["left"]/scale, p, VIEWS[1]+"  /  X"),
        (156, 187, h, r["front"]/scale, q, VIEWS[2]+"  /  Y"),
        (69, 247, w, r["left"]/scale, p, VIEWS[3]+"  /  X"),
    )):
        xx, top = mid-span/2, base-d
        label((109 if idx==1 else 19), (208 if idx==2 else 143), name, 3.2, True)
        s.box(xx, top, span, d)
        for u in (xx+off, xx+off+col):
            line(u, top, u, top-7, 0.4, "COLUMN")
        u = xx+off
        for f,g,j,k in ((0,0,0.4,0),(0.4,0,0.47,-1),(0.47,-1,0.53,1),(0.53,1,0.6,0),(0.6,0,1,0)):
            line(u+col*f,top-7+g,u+col*j,top-7+k,0.2,"COLUMN")
        if idx < 2:
            for t in range(4, math.ceil(span+d), 4):
                line(xx+max(0,t-d),top+min(d,t),xx+min(span,t),top+max(0,t-span),0.13,"HATCH")
            _, z, dia, _ = bars[idx]
            s.box(xx+cover,base-(z+dia/2)/scale,span-2*cover,dia/scale,0.13,
                  "LONG-"+"XY"[idx])
            centres, z, dia, _ = bars[1-idx]
            for pos in centres:
                s.bar(xx+pos/scale,base-z/scale,dia/(2*scale),"YX"[idx])
            label(mid+16, 143, "Y CUT" if idx == 0 else "X CUT", 2.7)
        s.dim(xx-3.5, top, d, depth, True)
        for v in (top,base):
            line(xx-4.5,v,xx-0.5,v,0.13,"DIMS")
        s.dim(xx, base+4, span, width if idx==1 else length)
        for u in (xx,xx+span):
            line(u,base+1,u,base+5,0.13,"DIMS")
    label(119, 208, "BOTTOM MESH    PITCH / DRAWN c/c", 3.1, True)
    for i, (axis, key) in enumerate((("X","mesh_x"),("Y","mesh_y"))):
        spec = r[key]
        label(119, 216+i*6, f"{axis}  {spec['count']} T{number(spec['diameter'])}    "
              f"{number(spec['pitch'])} / {bars[i][3]:.2f} mm",limit=71)
    line(119,226,190,226,0.15,"FRAME")
    label(119,232,"LAYER KEY  /  A-A  /  NTS",3,True)
    s.box(120,241,24,1.8,0.25,"KEY")
    for u in (122,128,134,140):
        s.bar(u,240,1,"KEY")
    label(147,240,"Y cut above X")
    label(147,245,"X continuous")
    label(119,251,"X lower assumed. Check both depths.")
    label(119,256,"Straps: "+(r.get("links") or "check support schedule"), limit=71)
    label(19, 267, "REVIEW ONLY  /  NOT FOR CONSTRUCTION", 3.4, True)
    label(19, 273, "Verify pitch, bends, starters, strap axes and levels separately. Column shown broken.")
    label(19, 279, "Use stated dimensions. Print A4 at 100%  /  15 mm clear border.  Check line 20 mm")
    line(170,277.8,190,277.8,0.35)
    for u in (170,190):
        line(u,276.6,u,279,0.25)
    s.commit()
    return s


def verify(pdf, records):
    import pymupdf as fitz
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if len(doc) != len(records):
            raise ValueError("Expected one page per footing.")
        for page, record in zip(doc, records, strict=True):
            if abs(page.rect.width/PT-210)>0.01 or abs(page.rect.height/PT-297)>0.01:
                raise ValueError("A4 required.")
            text = page.get_text()
            if not all(k in text for k in (*VIEWS, "BOTTOM MESH", "LAYER KEY", "NOT FOR CONSTRUCTION")):
                raise ValueError("Incomplete views or review label.")
            if (record["project"]+"  /  "+record["mark"] not in text.splitlines()
                    or "REV "+record["revision"] not in text.splitlines()):
                raise ValueError("Project, revision or footing mark differs from the drawing register.")
            boxes = [(a,b,c,d) for a,b,c,d,*_ in page.get_text("words")]
            for path in page.get_drawings():
                a,b,c,d = path["rect"]
                pen = (path["width"] or 0)/2
                boxes.append((a-pen,b-pen,c+pen,d+pen))
            if any(min(a,b,page.rect.width-c,page.rect.height-d)/PT < MARGIN-0.01
                   for a,b,c,d in boxes):
                raise ValueError("Drawing extends into the 15 mm margin.")


def check_submission(pdf, project, revision, marks):
    try:
        import pymupdf as fitz
    except ImportError:
        raise ValueError("Install PyMuPDF to review supplementary sheets.") from None
    try:
        verify(pdf, [dict(project=project, revision=revision, mark=m) for m in marks])
    except (fitz.FileDataError, RuntimeError, OSError) as exc:
        raise ValueError("Attach the supplementary A4 PDF generated for this revision.") from exc


def render(records, package=False):
    import pymupdf as fitz
    if not isinstance(records, list) or not 1 <= len(records) <= 100:
        raise ValueError("Supply 1-100 flat eccentric pads.")
    for record in records:
        validate(record)
    if len({r["mark"].casefold() for r in records}) != len(records):
        raise ValueError("Duplicate footing mark.")
    stream = io.BytesIO()
    with fitz.open() as doc, ZipFile(stream,"w",ZIP_DEFLATED) as archive:
        for r in records:
            page = doc.new_page(width=210*PT,height=297*PT)
            sheet = draw(page, r)
            if package:
                with fitz.open() as one:
                    one.insert_pdf(doc,from_page=page.number,to_page=page.number)
                    single = one.tobytes(deflate=True,garbage=4)
                    verify(single,[r])
                    archive.writestr(r["mark"]+".pdf",single)
                archive.writestr(r["mark"]+".dxf",sheet.dxf())
        pdf = doc.tobytes(deflate=True,garbage=4)
        verify(pdf,records)
        if package:
            import json
            archive.writestr("ECCENTRIC-A4.pdf",pdf)
            archive.writestr("records.json",json.dumps(records,indent=2))
    return stream.getvalue() if package else pdf

