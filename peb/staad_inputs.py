# -*- coding: utf-8 -*-
"""Export the STAAD input deck for every example PEB project into one folder.

    python -m peb.staad_inputs [--samples DIR] [--extra FILE] [--out DIR]

Reads all example project inputs (``peb/samples/*.json`` plus
``peb/example_input.json``), builds the deterministic portal-frame STAAD deck for
each via :func:`peb.generator.build_std`, and writes one ``<name>.std`` per project
into a single, separate ``--out`` folder (default ``staad_input/``), together with
an ``INDEX.md`` / ``INDEX.json`` mapping.

Kept as its own module so exporting STAAD input is independent of a design run.

Exit codes: 0 ok · 2 bad input.
"""
from __future__ import annotations
import argparse, glob, json, os, sys

from .schema import load_file, validate, unflatten
from .generator import build_std, build_summary

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_SAMPLES = os.path.join(HERE, "samples")
DEFAULT_EXTRA = os.path.join(HERE, "example_input.json")
DEFAULT_OUT = "staad_input"


def collect_inputs(samples_dir: str = DEFAULT_SAMPLES, extra: str | None = DEFAULT_EXTRA) -> list:
    """Example project input files in a deterministic order."""
    paths = sorted(glob.glob(os.path.join(samples_dir, "*.json")))
    if extra and os.path.isfile(extra):
        paths.append(extra)
    return paths


def load_example(path: str):
    """Load an example input, ignoring presentation-only keys (`_note`, `title`).

    The portfolio sample JSONs carry a `_note` caveat and a display `title` that
    the schema does not model; strip them the same way ``samples.py`` does.
    """
    if not path.lower().endswith(".json"):
        return load_file(path)
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if isinstance(d, dict):
        d = {k: v for k, v in d.items()
             if k != "title" and not (isinstance(k, str) and k.startswith("_"))}
        if any("." in k for k in d):
            d = unflatten(d)
            return validate(d)
    return validate(d)


def export(samples_dir: str = DEFAULT_SAMPLES, extra: str | None = DEFAULT_EXTRA,
           out: str = DEFAULT_OUT) -> dict:
    """Build a STAAD deck for each example project into ``out``. Returns the index."""
    os.makedirs(out, exist_ok=True)
    rows, errors = [], []
    for path in collect_inputs(samples_dir, extra):
        try:
            p = load_example(path)
        except (ValueError, OSError, json.JSONDecodeError) as e:
            errors.append((path, str(e)))
            continue
        fn = f"{p.name}.std"
        with open(os.path.join(out, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write(build_std(p))
        build_summary(p)  # validates the model builds cleanly
        rows.append({"name": p.name, "source": os.path.relpath(path, ROOT).replace(os.sep, "/"),
                     "file": fn, "span": p.span, "n_bays": p.n_bays, "bay_spacing": p.bay_spacing,
                     "eave_height": p.eave_height, "design_code": p.design_code})
    index = {"n_projects": len(rows), "n_errors": len(errors), "projects": rows,
             "errors": [{"source": s, "error": e} for s, e in errors]}
    _w_json(os.path.join(out, "INDEX.json"), index)
    _write_index_md(out, rows)
    return index


def _w_json(path: str, obj) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def _write_index_md(out: str, rows: list) -> None:
    L = ["# PEB — STAAD input decks for example projects", "",
         "Generated with `python -m peb.staad_inputs`. One `<name>.std` (STAAD command deck) per",
         "example project. Deterministic; regenerate any time. "
         "**Screening model — verify in STAAD before use.**", "",
         "| # | Project (name) | Source input | STAAD input | Span (m) | Bays | Bay (m) | Eave (m) | Code |",
         "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        L.append(f"| {i} | {r['name']} | `{r['source']}` | `{r['file']}` | {r['span']:g} | {r['n_bays']} | "
                 f"{r['bay_spacing']:g} | {r['eave_height']:g} | {r['design_code']} |")
    L += ["", f"{len(rows)} STAAD input deck(s).", ""]
    with open(os.path.join(out, "INDEX.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--samples", default=DEFAULT_SAMPLES, help="folder of example project .json inputs")
    ap.add_argument("--extra", default=DEFAULT_EXTRA, help="extra single input file (example_input.json)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="folder to write the STAAD input decks into")
    a = ap.parse_args(argv)
    index = export(a.samples, a.extra, a.out)
    for e in index["errors"]:
        print(f"ERROR: {e['source']}: {e['error']}", file=sys.stderr)
    print(f"{'OK' if not index['errors'] else 'PARTIAL'}: {index['n_projects']} STAAD input deck(s) "
          f"-> {a.out} ({index['n_errors']} error(s))")
    return 2 if index["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
