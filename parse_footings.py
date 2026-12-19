"""Extract footing calculations from the detailed STRUDS HTML report."""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.project_paths import project_root

DEFAULT_REPORT = project_root() / "DETAILED FOOTING DESIGN.html"


def parse_report(path):
    content = Path(path).read_text(encoding="windows-1252")
    text = re.sub(r'<[^>]+>', ' ', content)
    text = re.sub(r'&nbsp;', ' ', text)
    text = re.sub(r'\s+', ' ', text)

    parts = re.split(r'Design of (FG\d+)', text)
    footings = {}
    for i in range(1, len(parts), 2):
        name = parts[i]
        body = parts[i+1]

        # Bug 12 fix: capture `body` by value via default argument so that any
        # deferred call to grab() searches the right section, not the last
        # iteration's body (Python closures capture by reference).
        def grab(pattern, default='N/A', _body=body):
            m = re.search(pattern, _body)
            return m.group(1).strip() if m else default

        col_size = grab(r'\(b x l\)\s*=\s*([\d\.x ]+m)', 'N/A')
        sbc      = grab(r'SBC of soil\s*=\s*([\d\.]+)\s*kN', 'N/A')
        number = r"([-+]?\d+(?:\.\d+)?)"
        P_w = grab(r"Working axial load on column,\s*\(P[\s_]*w\s*\)\s*=\s*" + number + r"\s*kN")
        P_fac = grab(r"Factored axial load on column,\s*\(P\s*\)\s*=\s*" + number + r"\s*kN")
        working_total = grab(r"Total Working load,\s*\(P\s*1\s*\)\s*=.*?=\s*" + number + r"\s*kN")
        ultimate_total = grab(r"Total Ultimate load,\s*\(P\s*u1\s*\)\s*=.*?=\s*" + number + r"\s*kN")
        WMx = grab(r"BM @ x-x\s*,\s*\(WM[\s_]*x\s*\)\s*=\s*" + number + r"\s*kN")
        WMy = grab(r"BM @ y-y\s*,\s*\(WM[\s_]*y\s*\)\s*=\s*" + number + r"\s*kN")
        ex = grab(r"Eccentricity @ x-x[^=]*=\s*WM[^=]*=\s*" + number + r"\s*m")
        ey = grab(r"Eccentricity @ y-y[^=]*=\s*WM[^=]*=\s*" + number + r"\s*m")
        size     = grab(r'Size,\(L x B\)\s*=\s*([\d\.]+ x [\d\.]+)\s*m', 'N/A')
        depth    = grab(r'Total depth assumed,\(D\)\s*=\s*([\d\.]+)\s*m', 'N/A')
        dmin     = grab(r'Minimum depth,\(D[_min]*\)\s*=\s*([\d\.]+)\s*m', 'N/A')
        summary  = grab(r'Provide isolated sloped footing of size\s*([\d\. /x]+m)', 'N/A')

        # get both steel lines
        steel_all = re.findall(r'Provide #(\d+ - \d+ nos[^)]*)', body)

        footings[name] = {
            'col_size': col_size,
            'SBC': sbc,
            'Pw': P_w,
            'P_factored': P_fac,
            'P1_working_total': working_total,
            'Pu1_ultimate_total': ultimate_total,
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


    return footings


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", nargs="?", type=Path, default=DEFAULT_REPORT)
    args = cli.parse_args()
    try:
        footings = parse_report(args.report)
    except (OSError, UnicodeError) as exc:
        cli.error(str(exc))
    if not footings:
        cli.error(f"No footing groups found in {args.report}")
    for mark, fields in footings.items():
        print(f"\n--- {mark} ---")
        for label, value in fields.items():
            print(f"  {label}: {value}")


if __name__ == "__main__":
    main()
