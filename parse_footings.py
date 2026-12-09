"""Extract key design data for each footing from DETAILED FOOTING DESIGN.html"""
import re, json

content = open(r'C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\DETAILED FOOTING DESIGN.html', encoding='windows-1252').read()
text = re.sub(r'<[^>]+>', ' ', content)
text = re.sub(r'&nbsp;', ' ', text)
text = re.sub(r'\s+', ' ', text)

parts = re.split(r'Design of (FG\d+)', text)
footings = {}
for i in range(1, len(parts), 2):
    name = parts[i]
    body = parts[i+1]

    def grab(pattern, default='N/A'):
        m = re.search(pattern, body)
        return m.group(1).strip() if m else default

    col_size = grab(r'\(b x l\)\s*=\s*([\d\.x ]+m)', 'N/A')
    sbc      = grab(r'SBC of soil\s*=\s*([\d\.]+)\s*kN', 'N/A')
    P_w      = grab(r'Working axial load[^,]*,\(P[_w]*\)\s*=\s*([\d\.]+)\s*kN', 'N/A')
    P_fac    = grab(r'Factored axial load[^,]*,\(P\)\s*=\s*([\d\.]+)\s*kN', 'N/A')
    WMx      = grab(r'BM @ x-x[^,]*,\(WM[_x]*\)\s*=\s*([\d\.]+)\s*kN', 'N/A')
    WMy      = grab(r'BM @ y-y[^,]*,\(WM[_y]*\)\s*=\s*([\d\.]+)\s*kN', 'N/A')
    ex       = grab(r'Eccentricity @ x-x[^=]*=\s*WM[^=]*=\s*([\d\.]+)\s*m', 'N/A')
    ey       = grab(r'Eccentricity @ y-y[^=]*=\s*WM[^=]*=\s*([\d\.]+)\s*m', 'N/A')
    size     = grab(r'Size,\(L x B\)\s*=\s*([\d\.]+ x [\d\.]+)\s*m', 'N/A')
    depth    = grab(r'Total depth assumed,\(D\)\s*=\s*([\d\.]+)\s*m', 'N/A')
    dmin     = grab(r'Minimum depth,\(D[_min]*\)\s*=\s*([\d\.]+)\s*m', 'N/A')
    steel_x  = grab(r'Provide #(\d+ - \d+ nos[^\)]*)\)', 'N/A')
    steel_y  = grab(r'Provide #(\d+ - \d+ nos[^\)]*)\).*?Provide #(\d+ - \d+ nos[^\)]*)\)', 'N/A')
    summary  = grab(r'Provide isolated sloped footing of size\s*([\d\. /x]+m)', 'N/A')

    # get both steel lines
    steel_all = re.findall(r'Provide #(\d+ - \d+ nos[^)]*)', body)

    footings[name] = {
        'col_size': col_size,
        'SBC': sbc,
        'Pw': P_w,
        'P_factored': P_fac,
        'WMx': WMx,
        'WMy': WMy,
        'ex': ex,
        'ey': ey,
        'plan_size': size,
        'total_depth_D': depth,
        'min_depth_Dmin': dmin,
        'steel': steel_all,
        'summary': summary,
    }

for fg, d in footings.items():
    print(f"\n--- {fg} ---")
    for k, v in d.items():
        print(f"  {k}: {v}")
