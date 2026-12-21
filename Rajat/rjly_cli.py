"""rjly CLI — RAJAT VILLA footing review pipeline (jinly Part H port).

    python Rajat/rjly.py init        # create the folder skeleton
    python Rajat/rjly.py freeze      # copy + hash sources as RAJT0.*
    python Rajat/rjly.py fingerprint # signature probes of std/fds/cds
    python Rajat/rjly.py review      # IR + rule battery -> RAJT0 verdict
    python Rajat/rjly.py derive      # RAJT1 correction brief from the verdict
    python Rajat/rjly.py status

Rev 0 is the submitted package and stays frozen; revisions are monotonic
(``src/rjly/version.py``).  Nothing under ``RAJAT VILLA`` is ever written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "src"))

from rjly.io import reader                     # noqa: E402
from rjly.review import rules as rules_mod     # noqa: E402
from rjly.review.decide import decide          # noqa: E402
from rjly.analyse import fingerprint as fp     # noqa: E402

REPO = reader.REPO
PROJECT = reader.PROJECT

FOLDERS = ["00_inbox", "01_source_frozen", "02_ir", "03_fingerprint", "04_review",
           "05_design", "06_diff", "07_runs", "08_release",
           "agents/claims", "agents/freeze", "agents/handoffs",
           "schema", "src/rjly", "tests"]

FREEZE_SET = [
    ("RAJAT.std", "RAJT0.STD"),
    ("RAJAT.bld", "RAJT0.BLD"),
    ("RAJATD.fds", "RAJT0.FDS"),
    ("RAJATD.cds", "RAJT0.CDS"),
    ("RAJATFDR.html", "RAJT0.FDR.htm"),
    ("DETAILED FOOTING DESIGN.html", "RAJT0.RPT.htm"),
    ("project_basis.json", "RAJT0.PB.json"),
    ("FOOTING DESIGN/edge_corner_summary.csv", "RAJT0.PAD.csv"),
    ("FOOTING DESIGN/STRAP_BEAM_DESIGN.csv", "RAJT0.STR.csv"),
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_manifest(entries: dict[str, str]) -> None:
    lines = [f"{digest}  {name}" for name, digest in sorted(entries.items())]
    (BASE / "manifest.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_init() -> int:
    for folder in FOLDERS:
        (BASE / folder).mkdir(parents=True, exist_ok=True)
    for keep in FOLDERS:
        p = BASE / keep / ".gitkeep"
        if not p.exists():
            p.write_text("", encoding="utf-8")
    print(f"skeleton ready under {BASE}")
    return 0


def _clear_readonly(path: Path) -> None:
    try:
        import stat as st
        path.chmod(path.stat().st_mode | st.S_IWUSR)
    except OSError:
        pass


def cmd_freeze() -> int:
    out = BASE / "01_source_frozen"
    out.mkdir(parents=True, exist_ok=True)
    entries: dict[str, str] = {}
    copied = skipped = 0
    for src_name, dst_name in FREEZE_SET:
        src = PROJECT / src_name
        if not src.exists():
            print(f"skip (missing) {src_name}")
            continue
        dst = out / dst_name
        src_digest = _sha256(src)
        if dst.exists():
            _clear_readonly(dst)
            if dst.exists() and _sha256(dst) == src_digest:
                entries[dst_name] = src_digest
                skipped += 1
                continue
        shutil.copy2(src, dst)
        copied += 1
        digest = _sha256(dst)
        (dst.with_name(dst.name + ".sha256")).write_text(digest + "\n",
                                                         encoding="utf-8")
        try:
            import stat as st
            dst.chmod(dst.stat().st_mode & ~st.S_IWUSR & ~st.S_IWGRP & ~st.S_IWOTH)
        except OSError:
            pass
        entries[dst_name] = digest
    _write_manifest(entries)
    print(f"froze RAJT0 artefacts: {copied} copied, {skipped} unchanged "
          f"(read-only, hashed)")
    return 0


def cmd_fingerprint() -> int:
    out = BASE / "03_fingerprint"
    out.mkdir(parents=True, exist_ok=True)
    std = PROJECT / "RAJAT.std"
    result = {"generated": datetime.now().isoformat(timespec="seconds"),
              "std": fp.fingerprint_text(std.read_text(encoding="utf-8",
                                                       errors="replace"))
              if std.exists() else None,
              "fds": fp.fingerprint_binary(PROJECT / "RAJATD.fds")
              if (PROJECT / "RAJATD.fds").exists() else None,
              "cds": fp.fingerprint_binary(PROJECT / "RAJATD.cds")
              if (PROJECT / "RAJATD.cds").exists() else None}
    path = out / "rajat0_fingerprint.json"
    path.write_text(json.dumps(result, indent=2)[:400000], encoding="utf-8")
    print(f"fingerprint -> {path} "
          f"(std record kinds: {result['std']['record_kinds'] if result['std'] else 0}; "
          f"fds/cds text_parsable: "
          f"{bool(result['fds'] and result['fds']['text_parsable'])}/"
          f"{bool(result['cds'] and result['cds']['text_parsable'])})")
    return 0


def run_battery(ir: dict, cfg: dict) -> list:
    findings: list[rules_mod.Finding] = []
    for rid in sorted(rules_mod.REGISTRY):
        try:
            findings.extend(rules_mod.REGISTRY[rid](ir, cfg))
        except Exception as exc:  # noqa: BLE001 — fail closed, never silently
            findings.append(rules_mod.Finding(
                rid, "CRITICAL", "rule engine", rid, f"{type(exc).__name__}: {exc}",
                "rule executes", "fix the rule or its inputs", 0.0))
    return findings


def cmd_review() -> dict:
    ir = reader.build_ir()
    (BASE / "02_ir").mkdir(parents=True, exist_ok=True)
    (BASE / "02_ir" / "RAJT0.json").write_text(json.dumps(ir, indent=2),
                                                encoding="utf-8")

    gamma_s = 18.0
    cfg = {
        "fg_count": 10,
        "strap_rows": 10,
        "aspect_max": 2.0,
        "min_contact": 2.0 / 3.0,
        "assumed_front_setback_mm": 1300,
        "gross_sbc_kpa": ir["basis"]["net_sbc_kpa"]
        + gamma_s * ir["basis"]["founding_depth_mm"] / 1000.0,
    }
    findings = run_battery(ir, cfg)
    conf_floor = min(ir["basis"]["confidence"], ir["geometry"]["confidence"],
                     ir["loads"]["confidence"])
    verdict = decide(findings, conf_floor)
    verdict = {"job": "design-projects/rajat-villa/input", "rev": 0, "stem": "RAJT0",
               "generated": datetime.now().isoformat(timespec="seconds"),
               "config": cfg, **verdict}

    rev_dir = BASE / "04_review"
    rev_dir.mkdir(parents=True, exist_ok=True)
    (rev_dir / "RAJT0.REV.json").write_text(json.dumps(verdict, indent=2),
                                            encoding="utf-8")
    md = [f"# RAJT0 — RAJAT VILLA footing verdict: **{verdict['verdict']}**", "",
          f"Score {verdict['score']} · confidence floor {conf_floor} · "
          f"gates {verdict['gates_tripped'] or 'none'}", "",
          "| Severity | Rule | Clause | Location | Observed | Required | Remedy |",
          "|---|---|---|---|---|---|---|"]
    for f in sorted(findings, key=lambda f: (f.severity != "CRITICAL",
                                              f.severity != "MAJOR", f.rule_id)):
        md.append(f"| {f.severity} | {f.rule_id} | {f.clause} | {f.location} "
                  f"| {f.observed} | {f.required} | {f.remedy} |")
    (rev_dir / "RAJT0.REV.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"verdict {verdict['verdict']} (score {verdict['score']}); "
          f"{len(findings)} findings -> {rev_dir / 'RAJT0.REV.md'}")
    return verdict


def cmd_derive() -> int:
    verdict_path = BASE / "04_review" / "RAJT0.REV.json"
    if not verdict_path.exists():
        cmd_review()
    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
    design = BASE / "05_design"
    design.mkdir(parents=True, exist_ok=True)
    lines = [f"# RAJT1 — correction brief (parent RAJT0, verdict "
             f"{verdict['verdict']})", "",
             "Order of work; each block gates the next.", ""]
    seen: set[str] = set()
    for f in verdict["findings"]:
        if f["rule_id"] in seen:
            continue
        seen.add(f["rule_id"])
        lines.append(f"- **{f['rule_id']} ({f['severity']})** — {f['location']}: "
                     f"{f['observed']} → {f['required']}. Action: {f['remedy']}.")
    lines += ["",
              "Open inputs before RAJT1 can close: front/rear set-back split, "
              "controlling load combinations, biaxial column check, strap void "
              "confirmation, and decoding or formally de-scoping RAJATD.fds/.cds."]
    path = design / "RAJT1.CBR.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"correction brief -> {path}")
    return 0


def cmd_status() -> int:
    frozen = len(list((BASE / "01_source_frozen").glob("RAJT0.*")))
    rev = BASE / "04_review" / "RAJT0.REV.json"
    verdict = json.loads(rev.read_text(encoding="utf-8"))["verdict"] if rev.exists() \
        else "not run"
    print(f"RAJT0 artefacts frozen: {frozen}; verdict: {verdict}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "freeze", "fingerprint", "review", "derive", "status"):
        sub.add_parser(name)
    args = ap.parse_args(argv)
    return {"init": cmd_init, "freeze": cmd_freeze,
            "fingerprint": cmd_fingerprint, "review": lambda: (cmd_review(), 0)[1],
            "derive": cmd_derive, "status": cmd_status}[args.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
