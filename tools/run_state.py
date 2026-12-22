#!/usr/bin/env python3
"""Run state: agent attestation, stage receipts, staleness checks.

Implements STRUDS-RUNBOOK.md Â§1/Â§5. A run is a folder under output/runs/ with
an AGENT.json (who, which runbook version, when) and one receipt per stage.
"Done" requires evidence that has not changed since the stage receipt.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

STAGES = ("decode", "draft", "run", "list", "design", "aggregate")
RUNBOOK = Path("STRUDS-RUNBOOK.md")
ROOT = Path("output/runs")
EXIT_BLOCKED = 2


def runbook_version() -> str:
    """Version stamp from the runbook header, or '0' when absent."""
    if not RUNBOOK.exists():
        return "0"
    for line in RUNBOOK.read_text(encoding="utf-8").splitlines():
        if line.lower().startswith("runbook-version:"):
            return line.split(":", 1)[1].strip()
    return "0"


def _dir(run_id: str) -> Path:
    return ROOT / run_id


def _stamp() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def open_run(agent: str, note: str = "") -> Path:
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = _dir(run_id)
    path.mkdir(parents=True, exist_ok=True)
    (path / "AGENT.json").write_text(json.dumps({
        "agent": agent, "runbook_version": runbook_version(),
        "opened": _stamp(), "note": note,
    }, indent=2) + "\n", encoding="utf-8")
    return path


def attestation(run_id: str) -> dict | None:
    target = _dir(run_id) / "AGENT.json"
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding="utf-8"))


def require_open(run_id: str | None) -> dict:
    """Return the attestation or exit 2 with the fix."""
    if not run_id:
        print("no --run-id given; open one first: "
              "python tools/run_state.py open --agent <name>", file=sys.stderr)
        raise SystemExit(EXIT_BLOCKED)
    data = attestation(run_id)
    if data is None:
        print(f"run {run_id} has no AGENT.json; open it with "
              f"'python tools/run_state.py open --agent <name>'", file=sys.stderr)
        raise SystemExit(EXIT_BLOCKED)
    if data["runbook_version"] != runbook_version():
        print(f"run {run_id} was opened against runbook v{data['runbook_version']}, "
              f"current is v{runbook_version()} â€” re-read STRUDS-RUNBOOK.md, then "
              f"open a new run", file=sys.stderr)
        raise SystemExit(EXIT_BLOCKED)
    return data


def advance(run_id: str, stage: str, evidence: list[str] | None = None,
            payload: dict | None = None) -> Path:
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage}")
    run_dir = _dir(run_id)
    run_dir.mkdir(parents=True, exist_ok=True)
    target = run_dir / "receipts" / f"{stage}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "stage": stage, "at": _stamp(),
        "agent": (attestation(run_id) or {}).get("agent", "unknown"),
        "evidence": evidence or [], **(payload or {}),
    }, indent=2) + "\n", encoding="utf-8")
    return target


def append_evidence(run_id: str, stage: str, evidence: list[str]) -> Path:
    """Merge evidence into an existing receipt; creates it when absent.

    Stage receipts are per stage, but a stage may be served by many modules.
    Appending keeps every module's output visible to the staleness check
    instead of the last module overwriting the rest.
    """
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage}")
    target = _dir(run_id) / "receipts" / f"{stage}.json"
    if target.exists():
        data = json.loads(target.read_text(encoding="utf-8"))
    else:
        data = {"stage": stage, "at": _stamp(),
                "agent": (attestation(run_id) or {}).get("agent", "unknown"),
                "evidence": []}
    data["evidence"] = sorted(set(data.get("evidence", [])) | set(evidence))
    data["updated"] = _stamp()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return target


def status(run_id: str) -> int:
    run_dir = _dir(run_id)
    # Use the same verifier as both web apps, including in uninstalled checkouts.
    package = str(Path(__file__).resolve().parents[1] / "struds-design-automation" / "src")
    if package not in sys.path:
        sys.path.insert(0, package)
    from struds.web.workflow_checks import snapshot

    try:
        snapshot(run_id, 0, root=ROOT, version=runbook_version())
    except ValueError as exc:
        print(f"{run_id}: {exc}")
        return EXIT_BLOCKED
    worst = 0
    for stage in STAGES:
        receipt = run_dir / "receipts" / f"{stage}.json"
        if not receipt.is_file():
            print(f"{stage:10s} OPEN")
            worst = 1
            continue
        try:
            snapshot(run_id, 0, root=ROOT, stage_only=stage, version=runbook_version())
        except ValueError as exc:
            print(f"{stage:10s} STALE ({exc})")
            worst = 1
            continue
        # The runbook permits recording a completed analysis with a failed
        # engineering verdict. The register still blocks its use for issue.
        verdict = json.loads(receipt.read_text(encoding="utf-8-sig")).get("design_ok")
        note = " (design failed, review required)" if verdict is False else ""
        print(f"{stage:10s} CLOSED{note}")
    return worst


LOG_START = "<!-- RUN-LOG:START -->"
LOG_END = "<!-- RUN-LOG:END -->"
LOG_HEADER = ("| Run | Stage | Status | Agent | At | Note |\n"
              "|---|---|---|---|---|---|")


def _ensure_log(state: Path) -> str:
    text = state.read_text(encoding="utf-8") if state.exists() else "# STATE\n"
    if LOG_START not in text:
        text += f"\n## Run log\n\n{LOG_START}\n{LOG_HEADER}\n{LOG_END}\n"
    return text


def log(run_id: str, stage: str, status: str, note: str = "",
        state: Path = Path("STATE.md")) -> Path:
    """Append one run-log row inside the marker block."""
    text = _ensure_log(state)
    agent = (attestation(run_id) or {}).get("agent", "unknown")
    row = (f"| {run_id} | {stage} | {status} | {agent} | {_stamp()} | "
           f"{note.replace('|', '/')} |")
    head, tail = text.split(LOG_START, 1)
    body, rest = tail.split(LOG_END, 1)
    state.write_text(f"{head}{LOG_START}{body.rstrip()}\n{row}\n{LOG_END}{rest}",
                     encoding="utf-8")
    return state


def open_log(run_id: str, state: Path = Path("STATE.md")) -> Path:
    return log(run_id, "run", "opened", "attestation written", state)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)

    p_open = sub.add_parser("open", help="open a run with an agent attestation")
    p_open.add_argument("--agent", required=True)
    p_open.add_argument("--note", default="")

    p_adv = sub.add_parser("advance", help="write a stage receipt")
    p_adv.add_argument("run_id")
    p_adv.add_argument("stage", choices=STAGES)
    p_adv.add_argument("--evidence", action="append", default=[])

    p_stat = sub.add_parser("status", help="CLOSED / OPEN / STALE per stage")
    p_stat.add_argument("run_id")

    p_log = sub.add_parser("log", help="append a STATE.md run-log row")
    p_log.add_argument("run_id")
    p_log.add_argument("stage", choices=STAGES + ("run",))
    p_log.add_argument("status", choices=("opened", "started", "done", "failed", "blocked"))
    p_log.add_argument("--note", default="")

    args = ap.parse_args(argv)
    if args.action == "open":
        print(open_run(args.agent, args.note))
        return 0
    if args.action == "advance":
        print(advance(args.run_id, args.stage, args.evidence))
        return 0
    if args.action == "log":
        print(log(args.run_id, args.stage, args.status, args.note))
        return 0
    return status(args.run_id)


if __name__ == "__main__":
    raise SystemExit(main())
