from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment
from . import theme as T

def draw(ws, row, L, B, D, label):
    """Scaled plan and section block. Proportions from the default inputs."""
    col0, span, depth_rows = 3, 9, 9
    def rect(r0, width_cells, height_rows, tag):
        for i in range(height_rows):
            for j in range(width_cells):
                c = ws.cell(row=r0 + i, column=col0 + j)
                c.fill = T.fill("FFFFFF")
                c.border = T.box("1F3864", "medium")
        ws.merge_cells(start_row=r0, start_column=col0,
                       end_row=r0 + height_rows - 1, end_column=col0 + width_cells - 1)
        cell = ws.cell(row=r0, column=col0)
        cell.value = tag
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.font = T.font(size=9, color="1F3864")
    w = max(4, int(span * min(1.0, L / max(L, B))))
    rect(row, w, depth_rows, label + " — plan")
    d_rows = max(2, int(depth_rows * min(1.0, D / max(L, B))))
    rect(row + depth_rows + 2, w, d_rows, "SECTION")
    return row + depth_rows + d_rows + 5
